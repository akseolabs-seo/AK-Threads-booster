"""Agent registry (presets + user-defined), argv building, prompts, subprocess execution."""

from __future__ import annotations

import codecs
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import REPO_ROOT
from .data import ApiError, DataStore

PRESETS_FILE = Path(__file__).with_name("presets.toml")
SECRET_ENV = ("THREADS_ACCESS_TOKEN", "THREADS_APP_SECRET")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,79}$")
ACTIONS = ("ideas", "draft", "analyze", "predict", "review", "voice", "today", "free", "audience", "audience_build", "voice_build")
SCRIPT_ACTIONS = {"draft", "today", "voice", "review", "audience_build", "voice_build"}
# actions that may be started with an empty input box (they work from the data root)
NO_INPUT_ACTIONS = {"today", "audience_build", "voice_build"}
SKILL_FOR = {"ideas": "topics", "draft": "draft", "analyze": "analyze", "predict": "predict", "review": "review",
             "voice": "voice", "today": "today", "audience": "audience", "audience_build": "audience", "voice_build": "voice"}
CMDLINE_LIMIT = 30000  # CreateProcess hard limit is 32767 characters


# ------------------------------------------------------------------- presets --

def load_presets() -> List[Dict[str, Any]]:
    with PRESETS_FILE.open("rb") as fh:
        raw = tomllib.load(fh)
    out = []
    for a in raw.get("agent", []):
        out.append({
            "id": a["id"], "label": a["label"], "command": a.get("command") or a["argv"][0], "argv": list(a["argv"]),
            "argv_scripts": list(a["argv_scripts"]) if a.get("argv_scripts") else None,
            "prompt_via": a["prompt_via"], "model_flag": a.get("model_flag"), "models": list(a.get("models") or []),
            "verified": bool(a.get("verified")), "sandbox": a.get("sandbox", "none"), "note": a.get("note", ""),
            "builtin": True,
        })
    return out


# ------------------------------------------------------- executable resolving --

_SHIM_JS_RE = re.compile(r'"%_prog%"\s+"%dp0%[\\/]+(?P<js>[^"]+?\.(?:c|m)?js)"', re.I)


def resolve_executable(name: str) -> Optional[List[str]]:
    """argv prefix that launches ``name``.  On Windows an npm ``.cmd`` shim is replaced by
    ``node <script>`` so no argument ever passes through cmd.exe.  None when not found."""
    found = shutil.which(name)
    if not found:
        return None
    if os.name == "nt" and found.lower().endswith((".cmd", ".bat")):
        try:
            body = Path(found).read_text(encoding="utf-8", errors="replace")
        except OSError:
            body = ""
        m = _SHIM_JS_RE.search(body)
        if m:
            js = (Path(found).parent / m.group("js").replace("\\", os.sep)).resolve()
            node_local = Path(found).parent / "node.exe"
            node = str(node_local) if node_local.exists() else shutil.which("node")
            if js.exists() and node:
                return [node, str(js)]
        return [found]  # unresolved shim: callers refuse arg-mode prompts for it
    if os.name == "nt" and found.lower().endswith(".ps1"):
        return ["powershell", "-NoProfile", "-File", found]
    return [found]


def _is_cmd_shim(prefix: List[str]) -> bool:
    return len(prefix) == 1 and prefix[0].lower().endswith((".cmd", ".bat"))


def _clean_env(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env = dict(os.environ)
    for k in SECRET_ENV:
        env.pop(k, None)  # an agent never needs the Threads token
    env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"})
    if extra:
        env.update(extra)
    return env


_SECRET_RES = (re.compile(r"[A-Za-z0-9_-]{0,12}\*{8,}[A-Za-z0-9_-]{0,8}"), re.compile(r"(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}"),
               re.compile(r"(?i)(?:bearer|token|api[_-]?key)[=: ]+[A-Za-z0-9._~+/-]{20,}"))


def redact(text: str) -> str:
    """Agent CLIs sometimes echo (masked) credentials in error text; never pass that on to the UI or disk."""
    for rx in _SECRET_RES:
        text = rx.sub("[hidden]", text)
    return text


def _probe_version(prefix: List[str]) -> str:
    try:
        r = subprocess.run(prefix + ["--version"], capture_output=True, timeout=15, stdin=subprocess.DEVNULL,
                           env=_clean_env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        text = (r.stdout or r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        return text[0][:80] if text else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


# ------------------------------------------------------------------ registry --

class AgentRegistry:
    def __init__(self, store: DataStore, default_arg: Optional[str] = None):
        self.store = store
        self.presets = load_presets()
        self._detected: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._cli_default = default_arg

    # ---- persisted custom agents
    def _custom_raw(self) -> Dict[str, Any]:
        raw = self.store.read_state("agents.json", {})
        return raw if isinstance(raw, dict) else {}

    def custom(self) -> List[Dict[str, Any]]:
        out = []
        for a in self._custom_raw().get("agents", []):
            if isinstance(a, dict) and a.get("id") and isinstance(a.get("argv"), list):
                out.append({
                    "id": str(a["id"]), "label": str(a.get("label") or a["id"]), "command": str(a["argv"][0]) if a["argv"] else "",
                    "argv": [str(x) for x in a["argv"]], "argv_scripts": None,
                    "prompt_via": "stdin" if a.get("prompt_via") == "stdin" else "arg",
                    "model_flag": a.get("model_flag") or None, "models": [str(m) for m in a.get("models") or []],
                    "verified": False, "sandbox": "none", "note": "", "builtin": False,
                })
        return out

    def all(self) -> List[Dict[str, Any]]:
        return self.presets + self.custom()

    def get(self, agent_id: Optional[str]) -> Optional[Dict[str, Any]]:
        return next((a for a in self.all() if a["id"] == agent_id), None)

    # ---- detection
    def detect(self, force: bool = False) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            agents = self.all()
            todo = [a for a in agents if force or a["id"] not in self._detected or self._detected[a["id"]].get("command") != a["command"]]
            results: Dict[str, Dict[str, Any]] = {}

            def probe(a):
                prefix = resolve_executable(a["command"]) if a["command"] else None
                results[a["id"]] = {"command": a["command"], "detected": bool(prefix),
                                    "version": _probe_version(prefix) if prefix else "", "prefix": prefix}

            threads = [threading.Thread(target=probe, args=(a,), daemon=True) for a in todo]
            for t in threads:
                t.start()
            for t in threads:
                t.join(30)
            for a in todo:
                self._detected[a["id"]] = results.get(a["id"]) or {"command": a["command"], "detected": False, "version": ""}
            return dict(self._detected)

    def public(self, a: Dict[str, Any]) -> Dict[str, Any]:
        det = self._detected.get(a["id"]) or {}
        out = {k: a[k] for k in ("id", "label", "argv", "prompt_via", "model_flag", "models", "verified", "builtin", "sandbox", "note")}
        out["detected"] = bool(det.get("detected"))
        if det.get("version"):
            out["version"] = det["version"]
        if a.get("argv_scripts"):
            out["argv_scripts"] = a["argv_scripts"]
        return out

    def listing(self) -> Dict[str, Any]:
        self.detect()
        return {"agents": [self.public(a) for a in self.all()], "default_agent": self.default_agent()}

    def default_agent(self) -> Optional[str]:
        want = self._custom_raw().get("default_agent") or (self._cli_default if self._cli_default != "auto" else None)
        if want and self.get(want) and (self._detected.get(want) or {}).get("detected"):
            return want
        for a in self.all():
            if (self._detected.get(a["id"]) or {}).get("detected"):
                return a["id"]
        return want if want and self.get(want) else None

    def save(self, agents: Any, default_agent: Any) -> None:
        if not isinstance(agents, list):
            raise ApiError(400, "bad_agents", "'agents' must be a list", "請重新整理頁面後再試。")
        builtin_ids = {a["id"] for a in self.presets}
        clean, seen = [], set()
        for a in agents:
            if not isinstance(a, dict):
                raise ApiError(400, "bad_agent", "Each agent must be an object")
            aid = str(a.get("id") or "").strip().lower()
            argv = a.get("argv")
            via = a.get("prompt_via")
            if not ID_RE.match(aid) or aid in builtin_ids or aid in seen:
                raise ApiError(400, "bad_agent_id", f"Invalid or duplicate agent id: {aid!r}", "代號只能用小寫英數、底線、連字號，且不能和內建代理重複。")
            if not isinstance(argv, list) or not argv or not all(isinstance(x, str) and x for x in argv) or len(argv) > 60:
                raise ApiError(400, "bad_argv", "argv must be a non-empty list of strings", "指令範本不能是空的。")
            if via not in ("stdin", "arg"):
                raise ApiError(400, "bad_prompt_via", "prompt_via must be 'stdin' or 'arg'")
            if via == "arg" and not any("{prompt}" in x for x in argv):
                raise ApiError(400, "no_prompt_slot", "argv has no {prompt} slot", "用參數傳送提示時，指令範本裡要有 {prompt}。")
            mf = a.get("model_flag")
            clean.append({"id": aid, "label": str(a.get("label") or aid)[:40], "argv": argv, "prompt_via": via,
                          "model_flag": str(mf) if mf else None, "models": [str(m) for m in (a.get("models") or [])][:30]})
            seen.add(aid)
        if default_agent is not None and default_agent != "" and not (default_agent in builtin_ids or default_agent in seen):
            raise ApiError(400, "bad_default", f"Unknown default agent: {default_agent!r}")
        self.store.write_state("agents.json", {"agents": clean, "default_agent": default_agent or None})
        self.detect()

    # ---- building a command
    def build_command(self, agent: Dict[str, Any], prompt: str, *, model: Optional[str] = None, mode: str = "readonly",
                      data_root: Optional[Path] = None) -> Tuple[List[str], Optional[bytes]]:
        template = agent["argv_scripts"] if mode == "scripts" and agent.get("argv_scripts") else agent["argv"]
        return build_argv(template, agent["prompt_via"], prompt, model=model, model_flag=agent.get("model_flag"),
                          repo=REPO_ROOT, data_root=data_root or self.store.data_root)

    def resolve(self, argv: List[str], prompt_via: str) -> List[str]:
        prefix = resolve_executable(argv[0])
        if not prefix:
            raise ApiError(404, "cli_not_found", f"Command not found: {argv[0]}", "請先安裝這個 CLI，或到「設定」按「重新偵測」。")
        if _is_cmd_shim(prefix) and prompt_via == "arg":
            raise ApiError(400, "unsafe_shim", f"{argv[0]} is a .cmd shim and cannot receive the prompt as an argument safely",
                           "請改用 stdin 傳送提示，或指向真正的 .exe。")
        return prefix + argv[1:]


def build_argv(template: List[str], prompt_via: str, prompt: str, *, model: Optional[str] = None,
               model_flag: Optional[str] = None, repo=REPO_ROOT, data_root=None) -> Tuple[List[str], Optional[bytes]]:
    """Substitute placeholders into ONE argv element each.  Returns (argv, stdin_bytes)."""
    if model is not None and model != "" and not MODEL_RE.match(str(model)):
        raise ApiError(400, "bad_model", f"Invalid model name: {model!r}", "模型名稱只能含英數與 . _ : / @ + -，且不能以 - 開頭。")
    subs = {"{repo}": str(repo), "{data_root}": str(data_root or "")}
    argv: List[str] = []
    model_used = False
    for el in template:
        if "{model}" in el:
            model_used = True
            if not model:
                if argv and argv[-1].startswith("-") and el == "{model}":
                    argv.pop()  # drop the flag whose value is missing
                continue
            el = el.replace("{model}", str(model))
        for k, v in subs.items():
            el = el.replace(k, v)
        if "{prompt}" in el:
            el = el.replace("{prompt}", prompt)
        argv.append(el)
    if model and not model_used and model_flag:
        extra = [model_flag, str(model)]
        if argv and argv[-1] == "-":
            argv[-1:-1] = extra
        else:
            argv += extra
    return argv, (prompt.encode("utf-8") if prompt_via == "stdin" else None)


# --------------------------------------------------------------- subprocess --

def kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:  # pragma: no cover
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass


def execute(argv: List[str], stdin_bytes: Optional[bytes], cwd, *, timeout: float,
            on_output: Optional[Callable[[str], None]] = None, cancel: Optional[threading.Event] = None,
            on_start: Optional[Callable[[subprocess.Popen], None]] = None, env_extra: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Run argv, stream decoded stdout through on_output, honour cancel + timeout.  Never uses a shell."""
    started = time.monotonic()
    kwargs: Dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:  # pragma: no cover
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(argv, cwd=str(cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=_clean_env(env_extra), shell=False, **kwargs)
    except OSError as exc:
        return {"exit_code": None, "stdout": "", "stderr": str(exc), "timed_out": False, "cancelled": False,
                "ms": 0, "launch_error": True}
    if on_start:
        on_start(proc)

    out_parts: List[str] = []
    err_parts: List[str] = []

    def pump_out():
        dec = codecs.getincrementaldecoder("utf-8")("replace")
        assert proc.stdout
        while True:
            chunk = proc.stdout.read1(4096) if hasattr(proc.stdout, "read1") else proc.stdout.read(4096)
            if not chunk:
                break
            s = dec.decode(chunk)
            if s:
                out_parts.append(s)
                if on_output:
                    on_output(s)
        tail = dec.decode(b"", final=True)
        if tail:
            out_parts.append(tail)
            if on_output:
                on_output(tail)

    def pump_err():
        assert proc.stderr
        data = proc.stderr.read()
        err_parts.append(data.decode("utf-8", "replace"))

    def feed():
        try:
            assert proc.stdin
            if stdin_bytes:
                proc.stdin.write(stdin_bytes)
            proc.stdin.close()
        except (OSError, ValueError):
            pass

    threads = [threading.Thread(target=f, daemon=True) for f in (pump_out, pump_err, feed)]
    for t in threads:
        t.start()
    timed_out = cancelled = False
    while proc.poll() is None:
        if cancel is not None and cancel.is_set():
            cancelled = True
            kill_tree(proc)
            break
        if time.monotonic() - started > timeout:
            timed_out = True
            kill_tree(proc)
            break
        time.sleep(0.05)
    for t in threads[:2]:
        t.join(5)
    for stream in (proc.stdout, proc.stderr, proc.stdin):
        try:
            if stream:
                stream.close()
        except OSError:
            pass
    return {"exit_code": proc.returncode, "stdout": "".join(out_parts), "stderr": redact("".join(err_parts))[-4000:],
            "timed_out": timed_out, "cancelled": cancelled, "ms": int((time.monotonic() - started) * 1000)}


def failure_hint(agent_label: str, result: Dict[str, Any]) -> str:
    blob = ((result.get("stderr") or "") + "\n" + (result.get("stdout") or ""))[-3000:].lower()
    if result.get("launch_error"):
        return "找不到或無法啟動這個 CLI。請確認已安裝，並到「設定」按「重新偵測」。"
    if result.get("timed_out"):
        return "執行超過時間上限，已停止。請縮短輸入，或換一個代理再試。"
    if re.search(r"not logged in|please log ?in|login|/login|unauthori[sz]ed|401|invalid[_ ]api[_ ]key|incorrect api key|api key|authenticat|credential", blob):
        return f"{agent_label} 還沒登入或金鑰無效。請先在終端機登入該 CLI（或更新它的 API 金鑰），再回來測試。"
    if re.search(r"rate limit|429|quota|overloaded", blob):
        return "代理的額度或速率達到上限，請稍後再試。"
    if re.search(r"unknown (?:option|argument)|unrecognized|invalid (?:option|argument)|usage:", blob):
        return "這個 CLI 不認得指令範本裡的旗標，可能是版本不同。請到「設定」檢查指令範本。"
    return "代理程式異常結束。上方「錯誤」欄有它輸出的最後幾行。"


# ------------------------------------------------------------------- prompts --

def skill_path(action: str) -> Optional[Path]:
    name = SKILL_FOR.get(action)
    return (REPO_ROOT / "skills" / name / "SKILL.md") if name else None


def build_prompt(action: str, user_input: str, *, data_root: Path, tracker_path: Optional[Path], depth: Optional[str] = None,
                 packet_md: Optional[str] = None, checks: Optional[str] = None, previous: Optional[str] = None,
                 notes: Optional[str] = None) -> str:
    if action not in ACTIONS:
        raise ApiError(400, "bad_action", f"Unknown action: {action!r}", "可用動作：" + ", ".join(ACTIONS))
    lines: List[str] = ["You are operating AK-Threads-Booster for the user's own Threads account."]
    sp = skill_path(action)
    if sp is not None:
        if sp.exists():
            lines.append(f"Read this skill file first and follow it for this task: {sp}")
            lines.append(f"(Related shared files live under {REPO_ROOT / 'knowledge'} and {sp.parent}.)")
        else:
            lines.append(f"The skill file {sp} does not exist yet; follow {REPO_ROOT / 'SKILL.md'} for the '{action}' workflow.")
    else:
        lines.append("There is no skill file for this free-form request; answer it directly using the user's data.")
    lines += [f"Task: {action}", f"Data root (tracker and the user's files): {data_root}"]
    if tracker_path:
        lines.append(f"Tracker: {tracker_path}")
    if depth in ("standard", "deep"):
        lines.append(f"Depth: {depth}")
    if action in SCRIPT_ACTIONS:
        scripts = REPO_ROOT / "scripts"
        lines.append(
            f"If you can run commands, the repository scripts are {scripts / 'voice.py'}, {scripts / 'audience.py'} and {scripts / 'post_checks.py'} "
            f"(run with `python`, add `--tracker \"{tracker_path}\"`). If you cannot run commands, work from the material below.")
    else:
        lines.append("This run is read-only: you cannot run commands. Use only file reading and the material below.")
    lines.append("Do NOT write or modify threads_daily_tracker.json or any file in the data root. Never invent data or sample comments.")
    if notes:
        lines += ["", notes.strip()]
    if packet_md:
        lines += ["", "=== VOICE PACKET (precomputed from the user's real posts; write from these exemplars) ===", packet_md.strip(),
                  "=== END VOICE PACKET ==="]
    if checks:
        lines += ["", "=== DETERMINISTIC CHECKS (precomputed by scripts/post_checks.py; red-line items are candidates that need your judgment) ===",
                  checks.strip(), "=== END CHECKS ==="]
    if previous:
        lines += ["", "=== PREVIOUS RESULT (the user is following up on it) ===", previous.strip()[:8000], "=== END PREVIOUS RESULT ==="]
    lines += ["", "=== USER INPUT ===", (user_input or "").strip() or "(none)", "=== END USER INPUT ===", ""]
    if action == "draft":
        lines.append("Output only the post text, ready to publish. No preamble, no explanation, no code fences.")
    lines.append("Reply in the user's language (match the input; default Traditional Chinese). Output the result only: no preamble, no narration of your steps.")
    return "\n".join(lines)


def render_checks(res: Dict[str, Any]) -> str:
    c = res["counts"]
    out = [f"characters {c['chars']}/{c['limit']}, links {c['links']}/{c['link_limit']}, fold at {c['fold'] if c['fold'] >= 0 else 'none'}"]
    for f in res["flags"]:
        out.append(f"- [{f['severity']}] {f['kind']}: {f['message']}")
    v = res.get("voice")
    if v:
        out.append(f"voice check: {v['verdict']} (percentile {v['percentile']}, copy-leak {v['copy_leak']['max_ratio']})")
        out += [f"  - [{f['severity']}] {f['kind']}: {f['message']}" for f in v["flags"][:8]]
    else:
        out.append("voice check: unavailable (profile not built or too few posts)")
    return "\n".join(out)
