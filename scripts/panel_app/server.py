"""HTTP server: static panel, JSON API, security headers.  Stdlib only."""

from __future__ import annotations

import argparse
import http.server
import json
import mimetypes
import re
import socket
import socketserver
import sys
import threading
import traceback
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import _atomic

from . import PANEL_DIR, VERSION
from . import agents as A
from . import audience as AU
from .data import ApiError, DataStore
from .sync import ThreadsSync, rebuild_all
from .tasks import TaskManager

MAX_BODY = 512 * 1024
# A full tracker export is far larger than any other request; only the import route may send it.
MAX_IMPORT_BODY = 32 * 1024 * 1024
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
CHECK_MAX_CHARS = 30000
LONG_TASK_MINUTES = 60.0  # voice_build / audience_build: they label or paraphrase every post
LONG_ACTIONS = ("voice_build", "audience_build")
AGENT_TEST_TIMEOUT = 60.0
MIME = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".html": "text/html; charset=utf-8",
        ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon",
        ".webp": "image/webp", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".map": "application/json"}


# ------------------------------------------------------------------- the app --


def _wording_for_display(prof: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Wording shown on the voice view.  With neutral pairs, lead with the terms the author uses
    and no neutral version does (the clearest signal), then other distinctive terms; otherwise
    fall back to the measured habit phrases."""
    vocab = [v for v in (prof.get("distinct_vocab") or []) if v.get("term")]
    if prof.get("habit_display_basis") == "pairs" and vocab:
        return [{"phrase": v["term"], "count": v.get("real_df"), "author_only": bool(v.get("author_only"))} for v in vocab[:40]]
    return [{"phrase": h.get("phrase"), "count": h.get("df")}
            for h in (prof.get("habit_display") or prof.get("habit_phrases", [])) if h.get("phrase")][:40]


class PanelApp:
    """Everything the handlers need; built once per server (and per test)."""

    def __init__(self, data_root, *, default_agent: Optional[str] = None, task_timeout: float = 900.0,
                 workers: int = 2, fetch_script: Optional[Path] = None, panel_dir: Path = PANEL_DIR,
                 long_task_minutes: float = LONG_TASK_MINUTES):
        self.store = DataStore(data_root)
        self.panel_dir = Path(panel_dir).resolve()
        self.registry = A.AgentRegistry(self.store, default_agent)
        long_s = max(60.0, float(long_task_minutes) * 60.0)
        self.tasks = TaskManager(self.store, self.registry, workers=workers, timeout=task_timeout,
                                 timeouts={a: max(long_s, task_timeout) for a in LONG_ACTIONS})
        self.tasks.on_done = self._task_done
        self.tasks.post_process = self._task_post
        self.tasks.post_actions = {"audience"}
        self.sync = ThreadsSync(self.store, fetch_script)
        self.rebuild_lock = threading.Lock()
        self.agent_test_timeout = AGENT_TEST_TIMEOUT
        threading.Thread(target=self.registry.detect, daemon=True, name="akb-detect").start()

    # a finished draft task is logged so `learn` can later pair it with the published post
    def _task_done(self, task: Dict[str, Any], extra: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if task.get("action") != "draft" or task.get("status") != "done":
            return None
        from voice_engine import api as voice_api
        text = (task.get("output") or "").strip()
        if not text:
            return None
        did = voice_api.log_draft(self.store.home(), {"brief": task.get("input", ""), "text": text,
                                                       "exemplar_ids": extra.get("exemplar_ids") or [], "source": "panel"})
        # the skeleton exemplar lets the check rail compare the draft with its planned moves
        return {"logged_draft_id": did, "skeleton_id": extra.get("skeleton_id"), "move_plan": extra.get("move_plan") or []}

    def _task_post(self, task: Dict[str, Any], extra: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Runs while an audience task is still 'running': validate the JSON answer with the engine."""
        if task.get("action") != "audience":
            return None

        def retry(rejections, previous_output):
            return self.tasks.create({"action": "audience", "input": task.get("input", ""), "agent": task.get("agent"),
                                      "model": task.get("model")}, follow_up_of=task["id"],
                                     extra={"audience_attempt": 2, "rejections": rejections, "previous_output": previous_output})

        return AU.post_audience(self.store, task, extra, retry)

    def create_task(self, body: Dict[str, Any]) -> Dict[str, Any]:
        if body.get("action") == "audience":
            AU.precheck_audience_task(self.store)
            return self.tasks.create(body, extra={"audience_attempt": 1})
        return self.tasks.create(body)

    def close(self) -> None:
        self.tasks.shutdown()

    # --------------------------------------------------------------- status --
    def status(self) -> Dict[str, Any]:
        import post_checks
        listing = self.registry.listing()
        tracker = self.store.tracker_status()
        vs = post_checks.voice_state(self.store.tracker_path(), self.store.home(), self.store.compiled_dir())
        return {"version": VERSION, "data_root": str(self.store.data_root), "tracker": tracker,
                "voice": {"built": vs["built"], "stale": vs["stale"], "posts_used": vs["posts_used"], "confidence": vs.get("confidence")},
                "agents": listing["agents"], "default_agent": listing["default_agent"], "sync": self.sync.status()}

    # ---------------------------------------------------------------- voice --
    def _need_tracker(self) -> Path:
        t = self.store.tracker_path()
        if not t:
            raise ApiError(404, "no_tracker", "No threads_daily_tracker.json found", "請先在「設定」同步或匯入你的貼文資料。")
        return t

    def voice_get(self) -> Dict[str, Any]:
        from voice_engine import api as voice_api, learn as L
        import post_checks
        home = self.store.home()
        vf = voice_api.read_voice_file(home)
        edits = list(reversed(L.read_edits(home)))[:50]
        out: Dict[str, Any] = {"built": False, "stale": False, "confidence": "none", "card": {}, "registers": {}, "habit_phrases": [],
                               "notes": vf["notes"], "never": vf["never"], "learned": vf["learned"], "edits": edits, "eval": None}
        tracker = self.store.tracker_path()
        vs = post_checks.voice_state(tracker, home, self.store.compiled_dir())
        prof: Dict[str, Any] = {}
        if vs["built"]:
            prof = ApiHelpers.read_profile(self.store.compiled_dir())
            out.update(ApiHelpers.shape_profile(prof))
            out.update({"built": True, "stale": vs["stale"], "notes": vf["notes"], "never": vf["never"], "learned": vf["learned"], "edits": edits})
        out.update(AU.voice_v2(self.store, bool(vs["built"]), bool(vs["stale"]), prof))
        return out

    def check(self, text: str, exemplar_id: Optional[str] = None, plan: Optional[list] = None) -> Dict[str, Any]:
        import post_checks
        res = post_checks.run_checks(text, self.store.tracker_path(), self.store.home(), out_dir=self.store.compiled_dir())
        if (exemplar_id or plan) and res.get("voice"):
            from voice_engine import api as voice_api
            full = voice_api.check(self.store.tracker_path(), text, out_dir=self.store.compiled_dir(), data_root=self.store.home(),
                                   plan=plan, exemplar_id=exemplar_id)
            if full.get("moves") is not None:
                res["voice"]["moves"] = full["moves"]
        return res

    def agent_test(self, agent_id: str) -> Dict[str, Any]:
        self.registry.detect()
        agent = self.registry.get(agent_id)
        if not agent:
            raise ApiError(404, "no_agent", f"Unknown agent: {agent_id!r}", "請重新整理頁面。")
        if not (self.registry._detected.get(agent["id"]) or {}).get("detected"):
            return {"ok": False, "output": "", "ms": 0, "error": f"{agent['label']} is not installed",
                    "hint": "找不到這個 CLI。請先安裝，再按「重新偵測」。"}
        prompt = "Reply with the single word OK."
        argv, stdin = self.registry.build_command(agent, prompt, mode="readonly", data_root=self.store.data_root)
        argv = self.registry.resolve(argv, agent["prompt_via"])
        res = A.execute(argv, stdin, self.store.data_root, timeout=self.agent_test_timeout)
        out = A.redact((res["stdout"] or "").strip())
        ok = res["exit_code"] == 0 and bool(out) and not res["timed_out"]
        reply = {"ok": ok, "output": out[:500], "ms": res["ms"]}
        if not ok:
            reply["error"] = (f"{agent['label']} timed out after {int(self.agent_test_timeout)} s" if res["timed_out"]
                              else f"{agent['label']} exited with code {res['exit_code']}")
            reply["stderr"] = (res["stderr"] or "")[-500:]
            reply["hint"] = A.failure_hint(agent["label"], res)
            if not reply["output"]:
                reply["output"] = (res["stderr"] or "").strip()[-200:]
        return reply


class ApiHelpers:
    @staticmethod
    def read_profile(compiled: Path) -> Dict[str, Any]:
        from .data import read_json
        p = read_json(Path(compiled) / "voice" / "profile.json", {})
        return p if isinstance(p, dict) else {}

    @staticmethod
    def shape_profile(prof: Dict[str, Any]) -> Dict[str, Any]:
        """voice_engine profile.json -> the shape panel/views/voice.js reads (labels in Traditional Chinese)."""
        summary = prof.get("summary") or {}
        o = summary.get("overall") or {}
        length = o.get("length_chars") or {}
        layout = o.get("layout") or {}
        sentence = o.get("sentence") or {}
        names = {"statement": "陳述", "question": "提問", "short": "短句", "number": "數字", "quote": "引用"}
        styles = {"dense": "密集", "airy": "留白", "list": "清單"}
        card: Dict[str, Any] = {}
        if length:
            card["typical_length"] = f"中位 {int(length.get('p50', 0))} 字（中間一半落在 {int(length.get('p25', 0))}–{int(length.get('p75', 0))} 字）"
        if layout.get("styles"):
            card["layout"] = "、".join(f"{styles.get(k, k)} {v} 篇" for k, v in sorted(layout["styles"].items(), key=lambda kv: -kv[1]) if v)                 + f"；中位 {layout.get('median_lines', '?')} 行，每行約 {int(layout.get('median_line_chars') or 0)} 字"
        if sentence:
            card["sentence"] = f"句子中位 {int(sentence.get('median_chars', 0))} 字，九成不超過 {int(sentence.get('p90_chars', 0))} 字"
        if o.get("openers"):
            card["opener"] = "、".join(f"{names.get(k, k)} {v}" for k, v in sorted(o["openers"].items(), key=lambda kv: -kv[1]) if v)
        if o.get("punctuation"):
            card["punctuation"] = "　".join(f"{x['char']} {x['per_100']}" for x in o["punctuation"][:6]) + "（每百字）"
        if o.get("clause_finals"):
            card["endings"] = "、".join(f"{ {'<latin>': '英文字母', '<digit>': '數字'}.get(x['char'], x['char']) }（{round(x['share'] * 100, 1)}%）" for x in o["clause_finals"][:6])
        if o.get("emoji_per_100") is not None:
            card["emoji"] = f"每百字 {o['emoji_per_100']} 個"
        n = o.get("n_posts") or prof.get("posts_count")
        if length and layout.get("styles"):
            top = max(layout["styles"].items(), key=lambda kv: kv[1])[0]
            card["summary"] = (f"從你 {n} 篇貼文量出來：多半 {int(length.get('p50', 0))} 字上下、{layout.get('median_lines', '?')} 行，"
                               f"版面以「{styles.get(top, top)}」居多，句子中位 {int(sentence.get('median_chars', 0))} 字。")
        fmt = {"single": "單則", "thread": "串文"}
        ln = {"short": "短", "medium": "中", "long": "長"}
        counts = summary.get("register_counts") or {}
        registers = []
        for name, st in (summary.get("registers") or {}).items():
            if name == "*|*|*":
                continue
            f, l, y = (name.split("|") + ["*", "*"])[:3]
            label = " · ".join(x for x in (fmt.get(f), ln.get(l), styles.get(y)) if x) or name
            sent = (st or {}).get("sentence") or {}
            lay = (st or {}).get("layout") or {}
            stats = {k: v for k, v in (("length_p50", (st or {}).get("length_p50")), ("median_lines", lay.get("median_lines")),
                                      ("sentence_median", sent.get("median_chars")), ("blank_gap_rate", lay.get("blank_gap_rate")))
                     if isinstance(v, (int, float))}
            registers.append({"name": label, "n": counts.get(name, (st or {}).get("n")), "stats": stats})
        registers.sort(key=lambda r: -(r["n"] or 0))
        ev = prof.get("eval") or None
        eval_out = None
        if ev and isinstance(ev.get("auc"), dict):
            eval_out = {"auc": ev["auc"].get("overall"), "n": ev.get("n_author") or n, "families": ev["auc"].get("by_family")}
        return {"confidence": prof.get("confidence", "none"), "posts_count": prof.get("posts_count", 0), "card": card,
                "registers": registers[:12], "eval": eval_out, "generated_at": prof.get("generated_at"),
                "habit_phrases": _wording_for_display(prof)}


# ------------------------------------------------------------------- handler --

def err_body(code: str, message: str, hint: str = "") -> Dict[str, Any]:
    return {"error": {"code": code, "message": message, "hint": hint}}


Route = Tuple[str, "re.Pattern[str]", str]


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "AKBPanel/" + VERSION
    protocol_version = "HTTP/1.1"
    app: PanelApp  # set on the server

    # --- plumbing
    def log_message(self, fmt: str, *args: Any) -> None:  # request lines can hold ids; keep the console quiet
        return

    @property
    def panel(self) -> PanelApp:
        return self.server.app  # type: ignore[attr-defined]

    def _headers_common(self, content_type: str, length: int) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)

    def send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._headers_common("application/json; charset=utf-8", len(body))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status: int, code: str, message: str, hint: str = "") -> None:
        self.send_json(status, err_body(code, message, hint))

    # --- security
    def _hostname(self, value: str) -> str:
        value = (value or "").strip().lower()
        if value.startswith("["):
            return value[1:].split("]")[0]
        return value.rsplit(":", 1)[0] if value.count(":") == 1 else value

    def check_security(self, write: bool) -> Optional[Tuple[int, str, str, str]]:
        if self._hostname(self.headers.get("Host", "")) not in LOOPBACK:
            return 403, "bad_host", "Host is not loopback", "這個面板只接受 127.0.0.1 / localhost 的連線。"
        origin = self.headers.get("Origin")
        if origin is not None:
            host = urllib.parse.urlparse(origin).hostname or ""
            if host.lower() not in LOOPBACK:
                return 403, "bad_origin", "Origin is not allowed", "請從面板本身（http://127.0.0.1）發出請求。"
        if write and self.headers.get("x-akb-panel") != "1":
            return 403, "missing_header", "Missing x-akb-panel header", "寫入請求必須帶 x-akb-panel: 1。"
        return None

    def read_body(self) -> Dict[str, Any]:
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            raise ApiError(411, "length_required", "Chunked bodies are not supported", "請改用 Content-Length。")
        raw_len = self.headers.get("Content-Length")
        try:
            length = int(raw_len) if raw_len else 0
        except ValueError:
            raise ApiError(400, "bad_length", "Invalid Content-Length")
        if length < 0:
            raise ApiError(400, "bad_length", "Invalid Content-Length")
        limit = MAX_IMPORT_BODY if self.path.split("?", 1)[0] == "/api/import/tracker" else MAX_BODY
        if length > limit:
            self.close_connection = True
            raise ApiError(413, "body_too_large", f"Body is larger than {limit // 1024} KB", "內容太大，請縮小後再試。")
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "bad_json", "Body is not valid JSON", "請求內容必須是 JSON。")
        if not isinstance(body, dict):
            raise ApiError(400, "bad_json", "Body must be a JSON object")
        return body

    # --- dispatch
    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def do_HEAD(self) -> None:
        self.send_error_json(405, "method_not_allowed", "HEAD is not supported")

    def _drain_small_body(self) -> None:
        """Discard a small unread body before answering a rejected request.

        Closing a socket with unread data makes Windows reset the connection, and the
        client then sees a network error instead of the 403.  Large bodies are not read."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return
        if 0 < length <= MAX_BODY:
            try:
                self.rfile.read(length)
            except OSError:
                pass

    def do_OPTIONS(self) -> None:
        self.send_error_json(405, "method_not_allowed", "No CORS: this API is same-origin only")

    def _dispatch(self, method: str) -> None:
        try:
            write = method != "GET"
            bad = self.check_security(write)
            if bad:
                if write:
                    self.close_connection = True
                    self._drain_small_body()
                return self.send_error_json(*bad)
            parsed = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(parsed.path)
            if path.startswith("/api/") or path == "/api":
                return self.api(method, path, urllib.parse.parse_qs(parsed.query))
            if method != "GET":
                return self.send_error_json(405, "method_not_allowed", "Only GET is served outside /api")
            return self.static(path)
        except ApiError as e:
            if e.status in (411, 413):
                self.close_connection = True
            self.send_json(e.status, {**err_body(e.code, e.message, e.hint), **e.extra})
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:  # pragma: no cover
            traceback.print_exc(file=sys.stderr)
            try:
                self.send_error_json(500, "internal", "Internal server error", "請看終端機的錯誤訊息，或重新啟動面板。")
            except OSError:
                pass

    # --- static files (path traversal impossible: resolved path must stay under panel/)
    def static(self, path: str) -> None:
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        if "\x00" in rel or "\\" in rel:
            return self.send_error_json(404, "not_found", "Not found")
        root = self.panel.panel_dir
        target = (root / rel).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            return self.send_error_json(404, "not_found", "Not found", "")
        body = target.read_bytes()
        ctype = MIME.get(target.suffix.lower()) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self.send_response(200)
        self._headers_common(ctype, len(body))
        self.end_headers()
        self.wfile.write(body)

    # --- API
    def api(self, method: str, path: str, query: Dict[str, Any]) -> None:
        app = self.panel
        body: Dict[str, Any] = self.read_body() if method in ("POST", "PUT") else {}
        route = (method, path.rstrip("/") or "/")
        simple: Dict[Tuple[str, str], Callable[[], Any]] = {
            ("GET", "/api/status"): app.status,
            ("GET", "/api/tracker"): lambda: self.tracker(),
            ("GET", "/api/workspace"): app.store.get_workspace,
            ("PUT", "/api/workspace"): lambda: app.store.put_workspace(body),
            ("POST", "/api/check"): lambda: self.check(body),
            ("GET", "/api/voice"): app.voice_get,
            ("POST", "/api/voice/build"): lambda: self.voice_build(),
            ("POST", "/api/voice/packet"): lambda: self.voice_packet(body),
            ("PUT", "/api/voice/never"): lambda: self.voice_never(body),
            ("POST", "/api/voice/learn"): lambda: self.voice_learn(body),
            ("GET", "/api/agents"): app.registry.listing,
            ("PUT", "/api/agents"): lambda: self.agents_save(body),
            ("POST", "/api/agents/detect"): lambda: (app.registry.detect(force=True), app.registry.listing())[1],
            ("POST", "/api/agents/test"): lambda: app.agent_test(str(body.get("id") or "")),
            ("POST", "/api/tasks"): lambda: app.create_task(body),
            ("GET", "/api/audience"): lambda: AU.audience_get(app.store),
            ("PUT", "/api/audience/agents"): lambda: AU.put_agents(app.store, body),
            ("POST", "/api/audience/brief"): lambda: AU.brief_for(app.store, body.get("text")),
            ("GET", "/api/tasks"): lambda: {"tasks": app.tasks.list(self._int(query, "limit", 20), (query.get("since") or [None])[0])},
            ("POST", "/api/threads/validate"): lambda: app.sync.validate(body),
            ("POST", "/api/threads/sync"): lambda: app.sync.start(body),
            ("GET", "/api/threads/sync"): app.sync.status,
            ("POST", "/api/rebuild"): lambda: self.rebuild(),
            ("POST", "/api/import/tracker"): lambda: app.sync.import_tracker(body),
        }
        fn = simple.get(route)
        if fn is None:
            mr = re.fullmatch(r"/api/audience/runs/([^/]{1,80})", route[1])
            if mr and method == "GET":
                return self.send_json(200, AU.run_get(app.store, mr.group(1)))
            m = re.fullmatch(r"/api/tasks/([A-Za-z0-9_-]{1,64})(?:/(cancel|follow-up))?", route[1])
            if m:
                tid, sub = m.group(1), m.group(2)
                if method == "GET" and not sub:
                    t = app.tasks.get(tid)
                    if not t:
                        raise ApiError(404, "no_task", "Task not found", "這個任務已不存在。")
                    return self.send_json(200, t)
                if method == "POST" and sub == "cancel":
                    return self.send_json(200, app.tasks.cancel(tid))
                if method == "POST" and sub == "follow-up":
                    return self.send_json(200, app.tasks.follow_up(tid, str(body.get("question") or body.get("input") or "")))
            known = {p for (_, p) in simple}
            if route[1] in known:
                raise ApiError(405, "method_not_allowed", f"{method} is not supported on {route[1]}")
            raise ApiError(404, "not_found", f"Unknown API route: {route[1]}", "")
        self.send_json(200, fn())

    @staticmethod
    def _int(query: Dict[str, Any], key: str, default: int) -> int:
        try:
            return int((query.get(key) or [default])[0])
        except (TypeError, ValueError):
            return default

    # --- endpoint bodies
    def tracker(self) -> Dict[str, Any]:
        return self.panel.store.tracker()

    def check(self, body: Dict[str, Any]) -> Dict[str, Any]:
        text = body.get("text")
        if not isinstance(text, str):
            raise ApiError(400, "bad_text", "'text' must be a string", "請傳入要檢查的文字。")
        if len(text) > CHECK_MAX_CHARS:
            raise ApiError(413, "text_too_long", "Text is too long to check", "請分段檢查。")
        ex = body.get("exemplar_id")
        plan = body.get("plan")
        if ex is not None and (not isinstance(ex, str) or len(ex) > 80):
            raise ApiError(400, "bad_exemplar", "'exemplar_id' must be a short string")
        if plan is not None and (not isinstance(plan, list) or len(plan) > 40 or not all(isinstance(x, str) and len(x) <= 40 for x in plan)):
            raise ApiError(400, "bad_plan", "'plan' must be a list of move ids")
        return self.panel.check(text, exemplar_id=ex or None, plan=plan or None)

    def voice_build(self) -> Dict[str, Any]:
        from voice_engine import api as voice_api
        app = self.panel
        t = app._need_tracker()
        with app.rebuild_lock:
            m = voice_api.build(t, out_dir=app.store.compiled_dir(), data_root=app.store.home())
        return {k: m.get(k) for k in ("posts_count", "confidence", "generated_at", "source_tracker_hash", "engine_version", "corpus_hygiene", "eval")}

    def voice_packet(self, body: Dict[str, Any]) -> Dict[str, Any]:
        from voice_engine import api as voice_api
        app = self.panel
        brief = str(body.get("brief") or "").strip()
        if not brief:
            raise ApiError(400, "empty_brief", "'brief' is empty", "請先寫下主題或一段文字。")
        t = app._need_tracker()
        k = max(1, min(8, int(body.get("k") or 4)))
        return voice_api.packet(t, brief[:4000], fmt=body.get("format"), length=body.get("length"), k=k,
                                out_dir=app.store.compiled_dir(), data_root=app.store.home())

    def voice_never(self, body: Dict[str, Any]) -> Dict[str, Any]:
        from voice_engine import api as voice_api
        items = body.get("items")
        if not isinstance(items, list) or len(items) > 200 or not all(isinstance(x, str) and len(x) <= 80 for x in items):
            raise ApiError(400, "bad_items", "'items' must be a list of short strings", "每個詞最多 80 字。")
        return voice_api.write_never(self.panel.store.home(), items)

    def voice_learn(self, body: Dict[str, Any]) -> Dict[str, Any]:
        from voice_engine import api as voice_api
        draft, final = body.get("draft"), body.get("final")
        if not isinstance(draft, str) or not isinstance(final, str) or not draft.strip() or not final.strip():
            raise ApiError(400, "bad_pair", "Both 'draft' and 'final' are required", "請提供草稿和你實際發出的版本。")
        app = self.panel
        out = voice_api.learn(app.store.tracker_path(), app.store.home(), draft, final)
        rec = dict(out["edits"][0]) if out.get("edits") else {}
        rec["learned"] = out.get("learned", [])
        return rec

    def agents_save(self, body: Dict[str, Any]) -> Dict[str, Any]:
        self.panel.registry.save(body.get("agents", []), body.get("default_agent"))
        return self.panel.registry.listing()

    def rebuild(self) -> Dict[str, Any]:
        app = self.panel
        with app.rebuild_lock:
            res = rebuild_all(app.store)
        return {"ok": True, **res}


# ---------------------------------------------------------------- server/main --

class PanelServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # on Windows SO_REUSEADDR would let two servers share a port
    app: PanelApp


def make_server(data_root, port: int = 8765, *, host: str = "127.0.0.1", scan: int = 50, **app_kwargs) -> Tuple[PanelServer, int]:
    if host not in LOOPBACK:
        raise SystemExit("The panel dispatches local agents; bind to 127.0.0.1 only.")
    app = PanelApp(data_root, **app_kwargs)
    last: Optional[OSError] = None
    for candidate in range(port, port + scan if port else port + 1):
        try:
            server = PanelServer((host, candidate), Handler)
        except OSError as exc:
            last = exc
            continue
        server.app = app
        return server, server.server_address[1]
    app.close()
    raise SystemExit(f"No free port found from {port} ({last})")


def main(argv=None) -> int:
    _atomic.configure_utf8_stdout()
    p = argparse.ArgumentParser(description="AK-Threads-Booster local panel.")
    p.add_argument("--data-root", help="folder with threads_daily_tracker.json (default: current directory)")
    p.add_argument("--port", type=int, default=8765, help="preferred port (default 8765; scans upward when busy)")
    p.add_argument("--open", action="store_true", help="open the panel in the default browser")
    p.add_argument("--agent", default="auto", help="default agent id (claude, codex, pi, grok, gemini, or a custom id)")
    p.add_argument("--long-task-minutes", type=float, default=LONG_TASK_MINUTES,
                   help=f"time limit for the long build tasks voice_build / audience_build (default {LONG_TASK_MINUTES:g})")
    a = p.parse_args(argv)
    data_root = Path(a.data_root).resolve() if a.data_root else Path.cwd()
    if not data_root.is_dir():
        raise SystemExit(f"--data-root is not a folder: {data_root}")
    server, port = make_server(data_root, a.port, default_agent=a.agent, long_task_minutes=a.long_task_minutes)
    url = f"http://127.0.0.1:{port}/"
    print(f"AK Threads Booster panel: {url}", flush=True)
    print(f"Data root: {data_root}", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    if a.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
    finally:
        server.app.close()
        server.server_close()
    return 0
