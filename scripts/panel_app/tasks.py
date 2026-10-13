"""Task queue: small worker pool, persisted, cancellable, streamed output."""

from __future__ import annotations

import queue
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import _atomic

from . import agents as A
from .data import ApiError, DataStore, read_json, utc_now

MAX_INPUT = 20000
MAX_OUTPUT = 200_000
KEEP_TASKS = 200
PERSIST_EVERY = 1.0  # seconds between disk writes while output streams
LIVE_STATES = ("queued", "running")


def _summary(task: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in task.items() if k not in ("output", "input", "result")}


class TaskManager:
    def __init__(self, store: DataStore, registry: A.AgentRegistry, workers: int = 2, timeout: float = 900.0,
                 timeouts: Optional[Dict[str, float]] = None):
        self.store = store
        self.registry = registry
        self.timeout = timeout
        self.timeouts: Dict[str, float] = dict(timeouts or {})  # per-action override (long builds)
        self.dir = store.state_dir / "tasks"
        self._lock = threading.RLock()
        self._io = threading.Lock()
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._events: Dict[str, threading.Event] = {}
        self._procs: Dict[str, subprocess.Popen] = {}
        self._extra: Dict[str, Dict[str, Any]] = {}
        self._last_write: Dict[str, float] = {}
        self._queue: "queue.Queue[str]" = queue.Queue()
        self.on_done = None  # callable(task, extra) run after a task reaches a final state
        self.post_process = None  # callable(task, extra) -> patch; runs while the task is still "running"
        self.post_actions: set = set()  # actions whose output is validated by post_process before the task is final
        self._load()
        self._threads = [threading.Thread(target=self._worker, daemon=True, name=f"akb-task-{i}") for i in range(workers)]
        for t in self._threads:
            t.start()

    # ------------------------------------------------------------ persistence --
    def _load(self) -> None:
        if not self.dir.exists():
            return
        files = sorted(self.dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[KEEP_TASKS:]:
            try:
                old.unlink()
            except OSError:
                pass
        for p in files[:KEEP_TASKS]:
            t = read_json(p, None)
            if not isinstance(t, dict) or not t.get("id"):
                continue
            if t.get("status") in LIVE_STATES:
                t.update({"status": "failed", "error": "The panel server restarted while this task was running.",
                          "hint": "請重新送出這個動作。", "updated_at": utc_now()})
                self._write(t)
            self._tasks[t["id"]] = t

    def _write(self, task: Dict[str, Any]) -> None:
        with self._io:
            try:
                _atomic.atomic_write_json(self.dir / f"{task['id']}.json", task, backup=False)
            except (OSError, RuntimeError):
                pass
        self._last_write[task["id"]] = time.monotonic()

    def _touch(self, task: Dict[str, Any], force: bool = False) -> None:
        """Caller holds self._lock.  updated_at moves on every change; disk writes are throttled."""
        task["updated_at"] = utc_now()
        if force or time.monotonic() - self._last_write.get(task["id"], 0) >= PERSIST_EVERY:
            self._write(dict(task))

    # ------------------------------------------------------------------- API --
    def timeout_for(self, action: str) -> float:
        return float(self.timeouts.get(action, self.timeout))

    def create(self, body: Dict[str, Any], *, follow_up_of: Optional[str] = None, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        action = str(body.get("action") or "")
        if action not in A.ACTIONS:
            raise ApiError(400, "bad_action", f"Unknown action: {action!r}", "可用動作：" + ", ".join(A.ACTIONS))
        text = body.get("input")
        text = "" if text is None else str(text)
        if len(text) > MAX_INPUT:
            raise ApiError(413, "input_too_long", f"Input is longer than {MAX_INPUT} characters", "請縮短輸入或分段處理。")
        if not text.strip() and action not in A.NO_INPUT_ACTIONS:
            raise ApiError(400, "empty_input", "Input is empty", "請先輸入文字或主題。")
        self.registry.detect()
        agent_id = body.get("agent") or self.registry.default_agent()
        agent = self.registry.get(agent_id)
        if not agent:
            raise ApiError(400, "no_agent", "No agent selected", "請到「設定」安裝並選擇一個代理。")
        if not (self.registry._detected.get(agent["id"]) or {}).get("detected"):
            raise ApiError(409, "agent_missing", f"{agent['label']} is not installed", "請到「設定」按「重新偵測」，或換一個代理。")
        model = body.get("model") or None
        if model is not None:
            A.build_argv(["x"], "stdin", "", model=str(model))  # validates the name
        depth = body.get("depth") if body.get("depth") in ("standard", "deep") else None
        now = utc_now()
        task = {"id": uuid.uuid4().hex[:12], "action": action, "status": "queued", "agent": agent["id"], "model": model,
                "depth": depth, "draft_id": body.get("draft_id"), "input": text, "created_at": now, "updated_at": now,
                "output": "", "error": None, "hint": None, "ms": 0, "exit_code": None}
        with self._lock:
            self._tasks[task["id"]] = task
            self._events[task["id"]] = threading.Event()
            self._extra[task["id"]] = {"follow_up_of": follow_up_of, **(extra or {})}
            self._write(dict(task))
        self._queue.put(task["id"])
        return _summary(task) | {"output": ""}

    def follow_up(self, task_id: str, question: str) -> Dict[str, Any]:
        prev = self.get(task_id)
        if not prev:
            raise ApiError(404, "no_task", "Task not found")
        if not str(question or "").strip():
            raise ApiError(400, "empty_input", "Question is empty", "請輸入要追問的內容。")
        t = self.create({"action": "free", "input": question, "agent": prev["agent"], "model": prev.get("model")}, follow_up_of=task_id)
        with self._lock:
            self._extra[t["id"]]["previous"] = prev.get("output", "")
        return t

    def get(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            t = self._tasks.get(task_id)
            return dict(t) if t else None

    def list(self, limit: int = 20, since: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            rows = [_summary(t) for t in self._tasks.values() if not since or t["updated_at"] > since]
        rows.sort(key=lambda t: t["created_at"], reverse=True)
        return rows[: max(1, min(int(limit), 100))]

    def cancel(self, task_id: str) -> Dict[str, Any]:
        with self._lock:
            t = self._tasks.get(task_id)
            if not t:
                raise ApiError(404, "no_task", "Task not found")
            ev = self._events.get(task_id)
            if t["status"] == "queued":
                t.update({"status": "cancelled", "error": None})
                self._touch(t, force=True)
            elif t["status"] == "running" and ev:
                ev.set()  # the worker kills the process tree and records the state
            return _summary(t) | {"output": t.get("output", "")}

    def shutdown(self) -> None:
        with self._lock:
            for ev in self._events.values():
                ev.set()
        for p in list(self._procs.values()):
            A.kill_tree(p)

    # ---------------------------------------------------------------- worker --
    def _worker(self) -> None:
        while True:
            tid = self._queue.get()
            try:
                self._run(tid)
            except Exception as exc:  # never let a worker die
                with self._lock:
                    t = self._tasks.get(tid)
                    if t and t["status"] in LIVE_STATES:
                        t.update({"status": "failed", "error": f"Internal error: {type(exc).__name__}", "hint": "請重試；若持續發生請回報。"})
                        self._touch(t, force=True)

    def _fail(self, task: Dict[str, Any], message: str, hint: str, extra_tail: str = "") -> None:
        err = message + (f"。{hint}" if hint else "")
        if extra_tail.strip():
            err += "\n" + extra_tail.strip()[-600:]
        task.update({"status": "failed", "error": err, "hint": hint})

    def _run(self, tid: str) -> None:
        with self._lock:
            task = self._tasks.get(tid)
            if not task or task["status"] != "queued":
                return
            task["status"] = "running"
            task["started_at"] = utc_now()
            self._touch(task, force=True)
        started = time.monotonic()
        ev = self._events[tid]
        extra = self._extra.setdefault(tid, {})
        agent = self.registry.get(task["agent"])
        result: Dict[str, Any] = {}
        limit = self.timeout_for(task["action"])
        try:
            if not agent:
                raise ApiError(404, "no_agent", "Agent no longer exists", "請到「設定」重新選擇代理。")
            prompt = prepare_prompt(self.store, task, extra)
            mode = "scripts" if task["action"] in A.SCRIPT_ACTIONS else "readonly"
            argv, stdin = self.registry.build_command(agent, prompt, model=task.get("model"), mode=mode, data_root=self.store.data_root)
            argv = self.registry.resolve(argv, agent["prompt_via"])
            if len(subprocess.list2cmdline(argv)) > A.CMDLINE_LIMIT:
                raise ApiError(413, "prompt_too_long", "Prompt is too long to pass as an argument", "請改用 stdin 類型的代理，或縮短輸入。")

            def on_output(chunk: str) -> None:
                with self._lock:
                    task["output"] = (task["output"] + chunk)[-MAX_OUTPUT:]
                    task["ms"] = int((time.monotonic() - started) * 1000)
                    self._touch(task)

            def on_start(proc: subprocess.Popen) -> None:
                self._procs[tid] = proc

            result = A.execute(argv, stdin, self.store.data_root, timeout=limit, on_output=on_output, cancel=ev, on_start=on_start)
        except ApiError as e:
            with self._lock:
                self._fail(task, e.message, e.hint)
                task["finished_at"] = utc_now()
                task["ms"] = int((time.monotonic() - started) * 1000)
                self._touch(task, force=True)
            return
        finally:
            self._procs.pop(tid, None)

        pending = False
        with self._lock:
            task["ms"] = result.get("ms", 0)
            task["exit_code"] = result.get("exit_code")
            label = agent["label"]
            if result.get("cancelled"):
                task.update({"status": "cancelled", "error": None})
            elif result.get("timed_out"):
                self._fail(task, f"{label} timed out after {int(limit // 60) or 1} min", A.failure_hint(label, result))
            elif result.get("launch_error"):
                self._fail(task, f"Could not start {label}", A.failure_hint(label, result), result.get("stderr", ""))
            elif result.get("exit_code") != 0:
                self._fail(task, f"{label} exited with code {result.get('exit_code')}", A.failure_hint(label, result), result.get("stderr", ""))
            elif not task["output"].strip():
                self._fail(task, f"{label} returned no output", "代理沒有回覆內容。請確認它已登入且能在終端機正常回答。", result.get("stderr", ""))
            elif self.post_process and task["action"] in self.post_actions:
                task["phase"] = "validating"  # still "running": the script check decides the final state
                pending = True
            else:
                task["status"] = "done"
            if not pending:
                task["finished_at"] = utc_now()
            self._touch(task, force=True)
            snapshot = dict(task)
        if pending:
            try:
                patch = dict(self.post_process(snapshot, extra) or {})
            except Exception as exc:  # a validator bug must not leave the task running forever
                patch = {"status": "failed", "error": f"Result check crashed: {type(exc).__name__}", "hint": "請重試；若持續發生請回報。"}
            patch.setdefault("status", "done")
            with self._lock:
                task.update(patch)
                task.pop("phase", None)
                task["finished_at"] = utc_now()
                self._touch(task, force=True)
                snapshot = dict(task)
        if self.on_done and not pending:
            try:
                logged = self.on_done(snapshot, extra)
                if logged:
                    with self._lock:
                        task.update(logged)
                        self._touch(task, force=True)
            except Exception:
                pass


def prepare_prompt(store: DataStore, task: Dict[str, Any], extra: Dict[str, Any]) -> str:
    """Assemble the prompt: skill pointer + data root + precomputed material."""
    import post_checks
    from voice_engine import api as voice_api

    action, text = task["action"], task["input"]
    tracker = store.tracker_path()
    packet_md = checks = notes = None
    if action == "audience":
        from . import audience as AU
        return AU.audience_prompt(store, text, extra)
    if action in ("audience_build", "voice_build"):
        from . import audience as AU
        notes = AU.build_notes(action, store)
    if action == "draft" and tracker:
        packet = voice_api.packet(tracker, text, k=4, out_dir=store.compiled_dir(), data_root=store.home())
        packet_md = packet.get("markdown") or ""
        extra["exemplar_ids"] = [e.get("id") for e in packet.get("exemplars", []) if e.get("id")]
        sk = packet.get("skeleton") or {}
        extra["skeleton_id"] = sk.get("id")
        extra["move_plan"] = [m.get("id") for m in packet.get("move_plan", []) if m.get("id")]
    elif action in ("analyze", "predict") and text.strip():
        res = post_checks.run_checks(text, tracker, store.home(), out_dir=store.compiled_dir())
        checks = A.render_checks(res)
    return A.build_prompt(action, text, data_root=store.data_root, tracker_path=tracker, depth=task.get("depth"),
                          packet_md=packet_md, checks=checks, previous=extra.get("previous"), notes=notes)
