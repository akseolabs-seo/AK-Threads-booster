"""Tracker discovery + normalisation, workspace file, panel state directory."""

from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import _atomic
from _post_features import tracker_posts

TRACKER_NAME = "threads_daily_tracker.json"
WORKSPACE_NAME = "threads_workspace.json"
STATE_DIR = ".ak-panel"
SKIP_DIRS = {"compiled", "node_modules", ".git", STATE_DIR, "__pycache__"}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, hint: str = "", extra: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.status, self.code, self.message, self.hint = status, code, message, hint
        self.extra = extra or {}  # merged into the error body (e.g. the engine's rejection list)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def read_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


# ------------------------------------------------------------ normalisation --

_PARTS_RE = re.compile(r"(\d+)\s*則")
_METRICS = ("views", "likes", "replies", "reposts", "quotes", "shares")


def _num(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _metric(post: Dict[str, Any], name: str) -> Optional[int]:
    m = post.get("metrics") if isinstance(post.get("metrics"), dict) else {}
    for value in (m.get(name), post.get(name), post.get(f"{name}_count")):
        n = _num(value)
        if n is not None:
            return n
    return None


def _clean_metrics(m: Dict[str, Optional[int]]) -> Dict[str, Optional[int]]:
    """A published post cannot have 0 views: legacy imports store 0 for 'not captured yet'.  Report those
    as unknown (None) so baselines and rankings are not dragged to zero; likes etc. stay only if > 0 elsewhere."""
    if m.get("views") == 0:
        m = dict(m, views=None)
        if all((v or 0) == 0 for v in m.values()):
            m = {k: None for k in m}
    return m


def _parts(post: Dict[str, Any]) -> int:
    n = 0
    tp = post.get("thread_parts")
    if isinstance(tp, list):
        n = len(tp)
    m = _PARTS_RE.search(str(post.get("content_type") or ""))
    if m:
        n = max(n, int(m.group(1)))
    ct = str(post.get("content_type") or "").lower()
    if not n and ("串文" in ct or ct.startswith("thread")):
        n = 2
    return max(1, n)


def _snapshot_time(post: Dict[str, Any], snap: Dict[str, Any]) -> Optional[str]:
    for key in ("at", "captured_at", "timestamp", "ts"):
        if snap.get(key):
            return str(snap[key])
    hours = _num(snap.get("hours_since_publish"))
    created = str(post.get("created_at") or "")
    if hours is not None and created:
        try:
            base = datetime.fromisoformat(created.replace("Z", "+00:00"))
            return (base + timedelta(hours=hours)).isoformat()
        except ValueError:
            return None
    return None


def normalize_post(post: Dict[str, Any], index: int, handle: str = "") -> Dict[str, Any]:
    pid = str(post.get("id") or f"idx{index}")
    text = ""
    for field in ("text", "caption", "content", "body", "desc", "message"):
        v = post.get(field)
        if isinstance(v, str) and v.strip():
            text = v.strip()
            break
    parts = _parts(post)
    permalink = str(post.get("permalink") or post.get("url") or "")
    if not permalink and handle and re.fullmatch(r"[A-Za-z0-9_-]{6,}", pid):
        permalink = f"https://www.threads.net/@{handle.lstrip('@')}/post/{pid}"
    comments = post.get("comments")
    comments_count = _num(post.get("comments_count") if post.get("comments_count") is not None else post.get("comment_count"))
    if comments_count is None and isinstance(comments, list):
        comments_count = len(comments)
    snaps = []
    for s in post.get("snapshots") or []:
        if not isinstance(s, dict):
            continue
        at = _snapshot_time(post, s)
        if at:
            snaps.append({"at": at, "views": _num(s.get("views")), "likes": _num(s.get("likes"))})
    topics = post.get("topics") if isinstance(post.get("topics"), list) else []
    return {
        "id": pid, "text": text, "created_at": post.get("created_at") or None, "permalink": permalink,
        "format": "thread" if parts >= 2 else "single", "parts": parts,
        "content_type": str(post.get("content_type") or ""),
        "topics": [str(t) for t in topics if str(t).strip()],
        "metrics": _clean_metrics({k: _metric(post, k) for k in _METRICS}),
        "comments_count": comments_count, "snapshots": snaps,
    }


# --------------------------------------------------------------- the store --

class DataStore:
    def __init__(self, data_root):
        self.data_root = Path(data_root).resolve()
        self.state_dir = self.data_root / STATE_DIR
        self._lock = threading.RLock()
        self._ws_lock = threading.Lock()
        self._tracker: Optional[Path] = None
        self._searched_at = 0.0
        self._key: Optional[Tuple[str, int, int]] = None
        self._raw: Dict[str, Any] = {}
        self._normalized: Optional[Dict[str, Any]] = None
        self._hash: Optional[str] = None

    # tracker location: resolved once, re-searched (at most every 5 s) only while none is known
    def tracker_path(self, refresh: bool = False) -> Optional[Path]:
        with self._lock:
            if self._tracker and self._tracker.exists() and not refresh:
                return self._tracker
            if not refresh and not self._tracker and time.time() - self._searched_at < 5:
                return None
            self._searched_at = time.time()
            found = None
            direct = self.data_root / TRACKER_NAME
            if direct.exists():
                found = direct
            else:
                try:
                    for child in sorted(self.data_root.iterdir()):
                        if child.is_dir() and child.name not in SKIP_DIRS and not child.name.startswith("."):
                            cand = child / TRACKER_NAME
                            if cand.exists():
                                found = cand
                                break
                except OSError:
                    pass
            self._tracker = found
            return found

    def tracker_target(self) -> Path:
        return self.tracker_path() or (self.data_root / TRACKER_NAME)

    def home(self) -> Path:
        """Directory holding the user's files (tracker dir, else the data root)."""
        p = self.tracker_path()
        return p.parent if p else self.data_root

    def compiled_dir(self) -> Path:
        return self.home() / "compiled"

    def _refresh_cache(self) -> None:
        path = self.tracker_path()
        if not path:
            self._key, self._raw, self._normalized, self._hash = None, {}, None, None
            return
        try:
            st = path.stat()
        except OSError:
            self._key = None
            return
        key = (str(path), st.st_mtime_ns, st.st_size)
        if key == self._key:
            return
        raw = read_json(path, {})
        self._raw = raw if isinstance(raw, dict) else {}
        self._key, self._normalized, self._hash = key, None, None

    def raw(self) -> Dict[str, Any]:
        with self._lock:
            self._refresh_cache()
            return self._raw

    def tracker_hash(self) -> str:
        with self._lock:
            self._refresh_cache()
            if self._hash is None and self._key:
                from voice_engine import corpus as C
                self._hash = C.tracker_hash(self._key[0])
            return self._hash or ""

    def tracker(self) -> Dict[str, Any]:
        with self._lock:
            self._refresh_cache()
            if self._normalized is None:
                raw = self._raw
                account = raw.get("account") if isinstance(raw.get("account"), dict) else {}
                handle = str(account.get("handle") or raw.get("account_handle") or "")
                posts = [normalize_post(p, i, handle) for i, p in enumerate(tracker_posts(raw))]
                posts.sort(key=lambda p: _atomic.post_sort_key({"created_at": p["created_at"]}))
                meta = raw.get("_meta") if isinstance(raw.get("_meta"), dict) else {}
                self._normalized = {
                    "posts": posts, "account": account or None,
                    "last_updated": raw.get("last_updated") or meta.get("last_updated") or None,
                }
            return self._normalized

    def tracker_status(self) -> Dict[str, Any]:
        path = self.tracker_path()
        if not path:
            return {"found": False, "posts": 0, "last_updated": None, "hash": "", "handle": ""}
        t = self.tracker()
        acct = t.get("account") or {}
        return {"found": True, "posts": len(t["posts"]), "last_updated": t["last_updated"],
                "hash": self.tracker_hash(), "handle": acct.get("handle") or "", "path": str(path)}

    def invalidate(self) -> None:
        with self._lock:
            self._key = None
            self._normalized = None
            self._hash = None
            self._tracker = None
            self._searched_at = 0.0

    # ------------------------------------------------------------ workspace --
    def workspace_path(self) -> Path:
        return self.home() / WORKSPACE_NAME

    def get_workspace(self) -> Dict[str, Any]:
        raw = read_json(self.workspace_path(), {})
        raw = raw if isinstance(raw, dict) else {}
        out = dict(raw)
        out["revision"] = _num(raw.get("revision")) or 0
        for key in ("ideas", "drafts", "queue"):
            out[key] = [x for x in raw.get(key, []) if isinstance(x, dict)] if isinstance(raw.get(key), list) else []
        return out

    def put_workspace(self, body: Dict[str, Any]) -> Dict[str, Any]:
        for key in ("ideas", "drafts", "queue"):
            if not isinstance(body.get(key), list) or not all(isinstance(x, dict) for x in body[key]):
                raise ApiError(400, "bad_workspace", f"'{key}' must be a list of objects", "請重新整理頁面後再儲存。")
        sent = body.get("revision")
        with self._ws_lock:
            current = self.get_workspace()
            if _num(sent) != current["revision"]:
                raise ApiError(409, "stale_revision", "The workspace changed since you loaded it",
                               "工作區在別處（例如聊天技能）被改過，請重新載入後再儲存。")
            merged = {k: v for k, v in current.items() if k not in ("ideas", "drafts", "queue", "revision")}
            merged.update({"revision": current["revision"] + 1, "ideas": body["ideas"], "drafts": body["drafts"],
                           "queue": body["queue"], "updated_at": utc_now()})
            _atomic.atomic_write_json(self.workspace_path(), merged, backup=True)
            return self.get_workspace()

    # ------------------------------------------------------------- config ----
    def _state_file(self, name: str) -> Path:
        return self.state_dir / name

    def read_state(self, name: str, fallback: Any) -> Any:
        return read_json(self._state_file(name), fallback)

    def write_state(self, name: str, obj: Any) -> None:
        _atomic.atomic_write_json(self._state_file(name), obj, backup=False)
