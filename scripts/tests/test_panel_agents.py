import json
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from panel_app import agents as A  # noqa: E402
from panel_app.data import ApiError, DataStore  # noqa: E402
from panel_app.tasks import TaskManager  # noqa: E402
import _voice_fixture as fx  # noqa: E402

NASTY = 'line one with "double" and \'single\' quotes\nsecond line & | > < %PATH% $HOME `tick` \\ back\n\n  indented 中文 😀'

FAKE = textwrap.dedent('''
    import sys, time
    prompt = sys.stdin.buffer.read().decode("utf-8") if "--stdin" in sys.argv else sys.argv[-1]
    sys.stdout.reconfigure(encoding="utf-8")
    if "__SLEEP__" in prompt:
        print("partial output", flush=True)
        time.sleep(120)
    elif "__FAIL__" in prompt:
        sys.stderr.write("please login first\\n")
        sys.exit(3)
    elif "__STREAM__" in prompt:
        for i in range(5):
            print("chunk", i, flush=True)
            time.sleep(0.4)
    elif "__ECHO_ARGV__" in prompt:
        print("ARGC=%d" % len(sys.argv))
    else:
        print("FAKE-OK", len(prompt))
''')


def make_env(tmp):
    root = Path(tmp)
    fx.write_tracker(root, fx.make_posts(30), "dict")
    store = DataStore(root)
    reg = A.AgentRegistry(store)
    script = root / "fake_agent.py"
    script.write_text(FAKE, encoding="utf-8")
    reg.save([
        {"id": "fake-stdin", "label": "Fake stdin", "argv": [sys.executable, str(script), "--stdin"], "prompt_via": "stdin"},
        {"id": "fake-arg", "label": "Fake arg", "argv": [sys.executable, str(script), "{prompt}"], "prompt_via": "arg"},
    ], "fake-stdin")
    return root, store, reg


def wait_final(tm, tid, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        t = tm.get(tid)
        if t["status"] not in ("queued", "running"):
            return t
        time.sleep(0.1)
    raise AssertionError("task did not finish: %r" % tm.get(tid)["status"])


class PresetArgvTests(unittest.TestCase):
    def test_presets_load_with_required_fields(self):
        presets = A.load_presets()
        self.assertEqual([p["id"] for p in presets], ["claude", "codex", "pi", "grok", "gemini"])
        for p in presets:
            self.assertIn(p["prompt_via"], ("stdin", "arg"))
            self.assertIn(p["sandbox"], ("tools", "read-only", "workspace", "none"))
            self.assertTrue(p["note"])
        self.assertFalse(next(p for p in presets if p["id"] == "grok")["verified"])

    def test_every_preset_builds_argv_with_prompt_as_one_element(self):
        for p in A.load_presets():
            for mode_key in ("argv", "argv_scripts"):
                template = p.get(mode_key)
                if not template:
                    continue
                argv, stdin = A.build_argv(template, p["prompt_via"], NASTY, repo=Path("R:/repo"), data_root=Path("R:/data"))
                if p["prompt_via"] == "stdin":
                    self.assertEqual(stdin, NASTY.encode("utf-8"), p["id"])
                    self.assertNotIn(NASTY, argv)
                else:
                    self.assertIsNone(stdin)
                    self.assertEqual(argv.count(NASTY), 1, p["id"])  # whole prompt, one element
                    self.assertEqual(len(argv), len(template))
                for el in argv:
                    self.assertNotIn("{repo}", el)
                    self.assertNotIn("{data_root}", el)
                self.assertTrue(all(isinstance(x, str) for x in argv))

    def test_script_variants_differ_only_where_declared(self):
        by_id = {p["id"]: p for p in A.load_presets()}
        self.assertIn("Bash(python *voice.py*)", " ".join(by_id["claude"]["argv_scripts"]))
        self.assertNotIn("Bash", " ".join(by_id["claude"]["argv"]))
        self.assertIn("read-only", by_id["codex"]["argv"])
        self.assertIn("workspace-write", by_id["codex"]["argv_scripts"])
        self.assertIn("bash", by_id["pi"]["argv_scripts"][-1])
        self.assertNotIn("bash", by_id["pi"]["argv"][-1])

    def test_model_flag_is_inserted_before_stdin_dash_and_validated(self):
        codex = next(p for p in A.load_presets() if p["id"] == "codex")
        argv, _ = A.build_argv(codex["argv"], "stdin", "hi", model="gpt-5", model_flag="-m")
        self.assertEqual(argv[-3:], ["-m", "gpt-5", "-"])
        claude = next(p for p in A.load_presets() if p["id"] == "claude")
        argv, _ = A.build_argv(claude["argv"], "stdin", "hi", model="opus", model_flag="--model")
        self.assertEqual(argv[-2:], ["--model", "opus"])
        for bad in ("--evil", "a b", "x;y", "$(id)"):
            with self.assertRaises(ApiError):
                A.build_argv(claude["argv"], "stdin", "hi", model=bad, model_flag="--model")

    def test_explicit_model_placeholder(self):
        argv, _ = A.build_argv(["tool", "--m", "{model}", "{prompt}"], "arg", "p q", model="x1")
        self.assertEqual(argv, ["tool", "--m", "x1", "p q"])
        argv, _ = A.build_argv(["tool", "--m", "{model}", "{prompt}"], "arg", "p q")
        self.assertEqual(argv, ["tool", "p q"])

    def test_placeholder_inside_an_element_stays_one_element(self):
        argv, _ = A.build_argv(["tool", "--prompt={prompt}"], "arg", "a b\nc")
        self.assertEqual(argv, ["tool", "--prompt=a b\nc"])


class RegistryTests(unittest.TestCase):
    def test_save_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            reg = A.AgentRegistry(DataStore(tmp))
            ok = {"id": "mine", "label": "Mine", "argv": ["mycli", "{prompt}"], "prompt_via": "arg"}
            reg.save([ok], "mine")
            self.assertIn("mine", [a["id"] for a in reg.listing()["agents"]])
            for bad in (
                {**ok, "id": "claude"},                       # collides with a built-in
                {**ok, "id": "Bad Id"},
                {**ok, "argv": ["mycli"]},                    # arg mode without {prompt}
                {**ok, "argv": []},
                {**ok, "prompt_via": "pipe"},
            ):
                with self.assertRaises(ApiError, msg=str(bad)):
                    reg.save([bad], None)
            with self.assertRaises(ApiError):
                reg.save([ok, ok], None)  # duplicate

    def test_custom_agents_are_flagged_unrestricted_and_unverified(self):
        with tempfile.TemporaryDirectory() as tmp:
            reg = A.AgentRegistry(DataStore(tmp))
            reg.save([{"id": "mine", "label": "Mine", "argv": [sys.executable, "-c", "pass"], "prompt_via": "stdin"}], None)
            mine = next(a for a in reg.listing()["agents"] if a["id"] == "mine")
            self.assertFalse(mine["builtin"])
            self.assertFalse(mine["verified"])
            self.assertEqual(mine["sandbox"], "none")
            self.assertTrue(mine["detected"])

    def test_detect_reports_missing_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            reg = A.AgentRegistry(DataStore(tmp))
            reg.save([{"id": "ghost", "label": "Ghost", "argv": ["definitely-not-a-real-cli-xyz", "{prompt}"], "prompt_via": "arg"}], None)
            ghost = next(a for a in reg.listing()["agents"] if a["id"] == "ghost")
            self.assertFalse(ghost["detected"])

    def test_npm_cmd_shim_resolves_to_node_script(self):
        if sys.platform != "win32":
            self.skipTest("Windows shims only")
        with tempfile.TemporaryDirectory() as tmp:
            js = Path(tmp) / "node_modules" / "pkg" / "cli.js"
            js.parent.mkdir(parents=True)
            js.write_text("//", encoding="utf-8")
            shim = Path(tmp) / "fakecli.cmd"
            shim.write_text('@ECHO off\r\nSET "_prog=node"\r\nendLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  "%dp0%\\node_modules\\pkg\\cli.js" %*\r\n', encoding="utf-8")
            import os
            old = os.environ["PATH"]
            os.environ["PATH"] = tmp + os.pathsep + old
            try:
                prefix = A.resolve_executable("fakecli")
            finally:
                os.environ["PATH"] = old
            self.assertEqual(len(prefix), 2)
            self.assertTrue(prefix[1].lower().endswith("cli.js"))

    def test_redact_hides_masked_keys(self):
        masked = "Incorrect API key provided: sk-proj-" + "*" * 40 + "AbCd. See docs"
        out = A.redact(masked)
        self.assertNotIn("*" * 8, out)
        self.assertIn("[hidden]", out)


class PromptTests(unittest.TestCase):
    def test_prompt_names_skill_data_root_and_input(self):
        for action, skill in (("ideas", "topics"), ("draft", "draft"), ("analyze", "analyze"), ("predict", "predict"),
                              ("review", "review"), ("voice", "voice"), ("today", "today")):
            p = A.build_prompt(action, "my input 你好", data_root=Path("R:/data"), tracker_path=Path("R:/data/t.json"))
            self.assertIn(str(A.REPO_ROOT / "skills" / skill / "SKILL.md"), p, action)
            self.assertIn("R:\\data", p.replace("/", "\\"))
            self.assertIn("my input 你好", p)
            self.assertIn("Reply in the user's language", p)
            self.assertIn("Output the result only", p)
            self.assertIn("Do NOT write or modify threads_daily_tracker.json", p)
        free = A.build_prompt("free", "hello", data_root=Path("R:/data"), tracker_path=None)
        self.assertNotIn("SKILL.md", free)
        with self.assertRaises(ApiError):
            A.build_prompt("nope", "x", data_root=Path("R:/data"), tracker_path=None)

    def test_read_only_actions_say_no_commands(self):
        p = A.build_prompt("analyze", "x", data_root=Path("R:/d"), tracker_path=None)
        self.assertIn("read-only", p)
        p2 = A.build_prompt("draft", "x", data_root=Path("R:/d"), tracker_path=None, packet_md="# PACKET BODY")
        self.assertIn("# PACKET BODY", p2)
        self.assertIn("voice.py", p2)


class TaskLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root, self.store, self.reg = make_env(self.tmp.name)
        self.tm = TaskManager(self.store, self.reg, workers=2, timeout=30)

    def tearDown(self):
        self.tm.shutdown()
        time.sleep(0.3)
        try:
            self.tmp.cleanup()
        except OSError:
            pass

    def test_done_via_stdin_and_arg_with_nasty_prompt(self):
        for agent in ("fake-stdin", "fake-arg"):
            t = self.tm.create({"action": "free", "input": NASTY, "agent": agent})
            self.assertEqual(t["status"], "queued")
            done = wait_final(self.tm, t["id"])
            self.assertEqual(done["status"], "done", done)
            self.assertIn("FAKE-OK", done["output"])
            self.assertEqual(done["exit_code"], 0)
            self.assertGreaterEqual(done["ms"], 0)

    def test_arg_prompt_arrives_as_exactly_one_argument(self):
        t = self.tm.create({"action": "free", "input": "__ECHO_ARGV__ " + NASTY, "agent": "fake-arg"})
        self.assertIn("ARGC=2", wait_final(self.tm, t["id"])["output"])  # script + one prompt argument

    def test_failure_surfaces_exit_code_stderr_and_hint(self):
        t = self.tm.create({"action": "free", "input": "__FAIL__", "agent": "fake-stdin"})
        done = wait_final(self.tm, t["id"])
        self.assertEqual(done["status"], "failed")
        self.assertEqual(done["exit_code"], 3)
        self.assertIn("code 3", done["error"])
        self.assertIn("please login first", done["error"])
        self.assertIn("登入", done["hint"])

    def test_streaming_updates_output_and_updated_at(self):
        t = self.tm.create({"action": "free", "input": "__STREAM__", "agent": "fake-stdin"})
        seen_outputs, stamps = set(), set()
        end = time.time() + 30
        while time.time() < end:
            cur = self.tm.get(t["id"])
            seen_outputs.add(len(cur["output"]))
            stamps.add(cur["updated_at"])
            if cur["status"] not in ("queued", "running"):
                break
            time.sleep(0.1)
        self.assertEqual(cur["status"], "done")
        self.assertGreater(len(seen_outputs), 2)   # output grew while running
        self.assertGreater(len(stamps), 2)         # updated_at moved with it
        # the list endpoint returns summaries without output and honours ?since
        summaries = self.tm.list(20)
        self.assertNotIn("output", summaries[0])
        self.assertEqual(self.tm.list(20, since=cur["updated_at"]), [])

    def test_disk_writes_are_throttled(self):
        writes = []
        orig = self.tm._write
        self.tm._write = lambda task: (writes.append(task["status"]), orig(task))[1]
        t = self.tm.create({"action": "free", "input": "__STREAM__", "agent": "fake-stdin"})
        wait_final(self.tm, t["id"])
        self.assertLess(len(writes), 10)  # ~2 s of output = a handful of writes, not one per line

    def test_cancel_running_kills_process_tree(self):
        t = self.tm.create({"action": "free", "input": "__SLEEP__", "agent": "fake-stdin"})
        end = time.time() + 20
        while time.time() < end and "partial" not in self.tm.get(t["id"])["output"]:
            time.sleep(0.1)
        self.assertEqual(self.tm.get(t["id"])["status"], "running")
        started = time.time()
        self.tm.cancel(t["id"])
        done = wait_final(self.tm, t["id"], 20)
        self.assertEqual(done["status"], "cancelled")
        self.assertLess(time.time() - started, 15)
        self.assertIn("partial output", done["output"])

    def test_cancel_queued_task(self):
        tm = TaskManager(self.store, self.reg, workers=0, timeout=30)  # nothing consumes the queue
        t = tm.create({"action": "free", "input": "x", "agent": "fake-stdin"})
        out = tm.cancel(t["id"])
        self.assertEqual(out["status"], "cancelled")

    def test_timeout_kills_and_reports(self):
        tm = TaskManager(self.store, self.reg, workers=1, timeout=1.5)
        try:
            t = tm.create({"action": "free", "input": "__SLEEP__", "agent": "fake-stdin"})
            done = wait_final(tm, t["id"], 30)
            self.assertEqual(done["status"], "failed")
            self.assertIn("timed out", done["error"])
            self.assertIn("partial output", done["output"])
        finally:
            tm.shutdown()

    def test_missing_cli_is_a_clean_error(self):
        self.reg.save([{"id": "ghost", "label": "Ghost", "argv": ["definitely-not-a-real-cli-xyz", "{prompt}"], "prompt_via": "arg"}], None)
        with self.assertRaises(ApiError) as cm:
            self.tm.create({"action": "free", "input": "x", "agent": "ghost"})
        self.assertEqual(cm.exception.code, "agent_missing")

    def test_validation(self):
        for body in ({"action": "nope", "input": "x"}, {"action": "free", "input": ""}, {"action": "free", "input": "x" * 20001}):
            with self.assertRaises(ApiError):
                self.tm.create({**body, "agent": "fake-stdin"})

    def test_tasks_persist_and_interrupted_ones_are_failed_on_restart(self):
        t = self.tm.create({"action": "free", "input": "hello", "agent": "fake-stdin"})
        wait_final(self.tm, t["id"])
        stuck = self.store.state_dir / "tasks" / "stuck000.json"
        stuck.write_text(json.dumps({"id": "stuck000", "status": "running", "action": "free", "created_at": "2026-01-01T00:00:00Z",
                                     "updated_at": "2026-01-01T00:00:00Z", "output": "x"}), encoding="utf-8")
        tm2 = TaskManager(self.store, self.reg, workers=0)
        self.assertEqual(tm2.get(t["id"])["status"], "done")
        self.assertEqual(tm2.get("stuck000")["status"], "failed")

    def test_follow_up_carries_previous_output(self):
        t = self.tm.create({"action": "free", "input": "hello", "agent": "fake-stdin"})
        wait_final(self.tm, t["id"])
        f = self.tm.follow_up(t["id"], "and then?")
        done = wait_final(self.tm, f["id"])
        self.assertEqual(done["status"], "done")
        self.assertEqual(done["agent"], "fake-stdin")

    def test_secret_env_is_not_passed_to_agents(self):
        import os
        env = A._clean_env()
        os.environ["THREADS_ACCESS_TOKEN"] = "SHOULD-NOT-LEAK"
        try:
            self.assertNotIn("THREADS_ACCESS_TOKEN", A._clean_env())
        finally:
            del os.environ["THREADS_ACCESS_TOKEN"]
        self.assertEqual(env["PYTHONUTF8"], "1")


if __name__ == "__main__":
    unittest.main()
