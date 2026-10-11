"""Threads API validate/sync (background job), tracker import, compiled-memory + voice rebuild.

The access token lives in this process's memory only: it is passed to ``fetch_threads.py`` through the
environment, never written to a file, never put in a log line or an error message.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import _atomic
from _post_features import tracker_posts

from . import REPO_ROOT, SCRIPTS_DIR
from .data import ApiError, DataStore, read_json, utc_now

API_BASE = "https://graph.threads.net/v1.0"
FETCH_TIMEOUT = 3600
HIDE = "[hidden]"


def scrub(text: str, *secrets: Optional[str]) -> str:
    out = str(text or "")
    for s in secrets:
        if s:
            out = out.replace(s, HIDE)
    return out


# ------------------------------------------------------------------- rebuild --

def rebuild_all(store: DataStore, run_memory: bool = True) -> Dict[str, Any]:
    """Compiled memory + voice profile + edit learning.  Never raises on a thin tracker."""
    from voice_engine import api as voice_api

    tracker = store.tracker_path(refresh=True)
    if not tracker:
        raise ApiError(404, "no_tracker", "No threads_daily_tracker.json found", "請先在「設定」同步或匯入你的貼文資料。")
    out: Dict[str, Any] = {}
    compiled = store.compiled_dir()
    if run_memory:
        script = SCRIPTS_DIR / "build_compiled_memory.py"
        try:
            r = subprocess.run([sys.executable, str(script), "--tracker", str(tracker), "--output-dir", str(compiled)],
                               cwd=str(REPO_ROOT), capture_output=True, timeout=300, stdin=subprocess.DEVNULL,
                               env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            out["memory"] = {"ok": r.returncode == 0}
            if r.returncode != 0:
                out["memory"]["error"] = (r.stderr or r.stdout or b"").decode("utf-8", "replace")[-500:]
        except subprocess.TimeoutExpired:
            out["memory"] = {"ok": False, "error": "timed out after 300 s"}
    store.invalidate()
    manifest = voice_api.build(tracker, out_dir=compiled, data_root=store.home())
    out["voice"] = {k: manifest.get(k) for k in ("posts_count", "confidence", "generated_at")}
    try:
        learned = voice_api.learn(tracker, store.home())
        out["learned"] = {"new_edits": learned.get("new_edits", 0), "unmatched_drafts": learned.get("unmatched_drafts", 0)}
    except Exception as exc:
        out["learned"] = {"error": type(exc).__name__}
    return out


# --------------------------------------------------------------------- merge --

def merge_trackers(existing: Dict[str, Any], fetched: Dict[str, Any], now: Optional[datetime] = None) -> Tuple[Dict[str, Any], Dict[str, int]]:
    """Fold freshly fetched posts into the user's tracker without losing curated fields
    (topics, snapshots, hook/ending labels, my_replies...).  Existing shape (list or dict-keyed) is kept."""
    now = now or datetime.now(timezone.utc)
    merged = json.loads(json.dumps(existing)) if existing else {"posts": []}
    container = merged.get("posts")
    if not isinstance(container, (list, dict)):
        container = merged["posts"] = []
    by_id = {str(p.get("id")): p for p in tracker_posts(merged) if p.get("id")}  # same objects as in the container
    added = updated = 0
    for f in tracker_posts(fetched):
        pid = str(f.get("id") or "")
        if not pid:
            continue
        cur = by_id.get(pid)
        if cur is None:
            by_id[pid] = f
            if isinstance(container, dict):
                container[pid] = f
            else:
                container.append(f)
            added += 1
            continue
        updated += 1
        if not (cur.get("text") or "").strip() and f.get("text"):
            cur["text"] = f["text"]
        for key in ("permalink", "created_at", "media_type"):
            if not cur.get(key) and f.get(key):
                cur[key] = f[key]
        fm = f.get("metrics") if isinstance(f.get("metrics"), dict) else {}
        cm = cur.setdefault("metrics", {}) if isinstance(cur.get("metrics", {}), dict) else {}
        if cm is not cur.get("metrics"):
            cur["metrics"] = cm
        changed = False
        for k, v in fm.items():
            if v is not None and cm.get(k) != v:
                cm[k] = v
                changed = True
        if changed:
            snaps = cur.setdefault("snapshots", [])
            try:
                hours = int((now - datetime.fromisoformat(str(cur.get("created_at")).replace("Z", "+00:00"))).total_seconds() // 3600)
            except (TypeError, ValueError):
                hours = None
            snap = {"captured_at": now.isoformat(timespec="seconds"), "hours_since_publish": hours}
            snap.update({k: cm.get(k) for k in ("views", "likes", "replies", "reposts", "shares", "quotes")})
            snaps.append(snap)
    acct = fetched.get("account") if isinstance(fetched.get("account"), dict) else {}
    if acct.get("handle"):
        merged.setdefault("account", {}).setdefault("handle", acct["handle"])
    merged["last_updated"] = now.astimezone().isoformat(timespec="seconds")
    meta = merged.setdefault("_meta", {}) if isinstance(merged.get("_meta", {}), dict) else {}
    meta.update({"total_posts_tracked": len(by_id), "last_updated": now.astimezone().date().isoformat()})
    merged["_meta"] = meta
    return merged, {"added": added, "updated": updated, "total": len(by_id)}


# --------------------------------------------------------------------- sync --

class ThreadsSync:
    def __init__(self, store: DataStore, fetch_script: Optional[Path] = None):
        self.store = store
        self.fetch_script = Path(fetch_script) if fetch_script else SCRIPTS_DIR / "fetch_threads.py"
        self._token: Optional[str] = None
        self._lock = threading.Lock()
        self.state: Dict[str, Any] = {"state": "idle", "message": "", "finished_at": None}
        self.rebuild = rebuild_all

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self.state)

    def _token_from(self, body: Dict[str, Any]) -> str:
        given = body.get("access_token") if isinstance(body, dict) else None
        if isinstance(given, str) and given.strip():
            self._token = given.strip()
        token = self._token or os.environ.get("THREADS_ACCESS_TOKEN", "").strip()
        if not token or len(token) > 4096:
            raise ApiError(400, "no_token", "No Threads access token", "請在「設定」貼上 Threads 存取權杖，或先設定環境變數 THREADS_ACCESS_TOKEN。")
        return token

    def validate(self, body: Dict[str, Any]) -> Dict[str, Any]:
        try:
            token = self._token_from(body)
        except ApiError as e:
            return {"ok": False, "message": e.message + "。" + e.hint}
        query = urllib.parse.urlencode({"fields": "id,username", "access_token": token})
        req = urllib.request.Request(f"{API_BASE}/me?{query}", headers={"User-Agent": "AK-Threads-Booster/3.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = json.loads(exc.read().decode("utf-8")).get("error", {}).get("message", "")
            except Exception:
                pass
            return {"ok": False, "message": scrub(f"Meta 回應 {exc.code}。{detail}", token) + " 請檢查權杖、Threads 測試人員邀請與 threads_basic 權限。"}
        except (urllib.error.URLError, OSError, ValueError) as exc:
            return {"ok": False, "message": scrub(f"無法連到 Meta：{type(exc).__name__}", token)}
        if not payload.get("id"):
            return {"ok": False, "message": "Meta 沒有回傳 Threads 使用者 ID。"}
        return {"ok": True, "username": str(payload.get("username") or ""), "message": ""}

    def start(self, body: Dict[str, Any]) -> Dict[str, Any]:
        token = self._token_from(body)
        with self._lock:
            if self.state["state"] == "running":
                raise ApiError(409, "sync_running", "A sync is already running", "請等目前這次同步結束。")
            self.state = {"state": "running", "message": "Fetching from Threads", "started_at": utc_now(), "finished_at": None}
        threading.Thread(target=self._run, args=(token,), daemon=True, name="akb-threads-sync").start()
        return self.status()

    def _finish(self, state: str, message: str, token: str) -> None:
        with self._lock:
            self.state = {"state": state, "message": scrub(message, token), "finished_at": utc_now()}

    def _run(self, token: str) -> None:
        staged = self.store.state_dir / "imports" / f"threads-{uuid.uuid4().hex[:8]}.json"
        try:
            staged.parent.mkdir(parents=True, exist_ok=True)
            env = {**os.environ, "THREADS_ACCESS_TOKEN": token, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
            try:
                r = subprocess.run([sys.executable, str(self.fetch_script), "--output", str(staged)], cwd=str(self.store.data_root),
                                   env=env, capture_output=True, timeout=FETCH_TIMEOUT, stdin=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired:
                return self._finish("error", "Sync stopped after 60 minutes.", token)
            tail = scrub((r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace"), token).strip().splitlines()
            if r.returncode != 0 or not staged.exists():
                return self._finish("error", f"fetch_threads exited with code {r.returncode}. " + (tail[-1] if tail else ""), token)
            fetched = read_json(staged, None)
            if not isinstance(fetched, dict) or not tracker_posts(fetched):
                return self._finish("error", "Threads returned no posts; your tracker was not changed.", token)
            target = self.store.tracker_target()
            existing = read_json(target, {}) if target.exists() else {}
            merged, stats = merge_trackers(existing if isinstance(existing, dict) else {}, fetched)
            _atomic.atomic_write_json(target, merged, backup=True)  # backs up the old tracker first
            self.store.invalidate()
            try:
                self.rebuild(self.store)
            except Exception as exc:
                return self._finish("error", f"Tracker updated ({stats['added']} new) but the rebuild failed: {type(exc).__name__}", token)
            self._finish("idle", f"Synced: {stats['added']} new, {stats['updated']} updated, {stats['total']} total", token)
        except Exception as exc:  # pragma: no cover - OS boundary
            self._finish("error", f"Sync failed: {type(exc).__name__}", token)
        finally:
            try:
                staged.unlink()
            except OSError:
                pass

    def import_tracker(self, body: Any) -> Dict[str, Any]:
        if not isinstance(body, dict) or not tracker_posts(body):
            raise ApiError(400, "bad_tracker", "This file does not look like a tracker (no posts found)", "請選擇 threads_daily_tracker.json。")
        target = self.store.tracker_target()
        _atomic.atomic_write_json(target, body, backup=True)  # backup of the previous tracker first
        self.store.invalidate()
        res = self.rebuild(self.store)
        return {"ok": True, "posts": len(tracker_posts(body)), "rebuild": res}
