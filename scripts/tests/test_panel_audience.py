import copy
import json
import os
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

from panel_app import audience as AU  # noqa: E402
from panel_app import server as S  # noqa: E402
from panel_app import tasks as T  # noqa: E402
from audience_engine import api as aud  # noqa: E402
import _audience_fixture as afx  # noqa: E402
from test_panel_server import Srv  # noqa: E402

TOKEN = "TKN-aud-do-not-persist-7788"
DRAFT = "Quarterly zeppelin audit notes: 3 checks before launch.\n1. fuel\n2. ropes\n3. weather"

# The fake agent answers with the n-th entry of answers.json (n = number of previous calls), so a test scripts
# the whole conversation.  Entries are raw strings.
FAKE = textwrap.dedent('''
    import json, os, sys
    root = os.path.dirname(os.path.abspath(__file__))
    prompt = sys.stdin.buffer.read().decode("utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    counter = os.path.join(root, "calls.txt")
    n = len(open(counter).read().split()) if os.path.exists(counter) else 0
    with open(counter, "a") as fh:
        fh.write("x\\n")
    with open(os.path.join(root, "prompts.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(prompt) + "\\n")
    answers = json.load(open(os.path.join(root, "answers.json"), encoding="utf-8"))
    text = answers[min(n, len(answers) - 1)]
    print(text.replace("__TOKEN__", os.environ.get("THREADS_ACCESS_TOKEN", "")))
''')


def all_positive(res):
    bad = copy.deepcopy(res)
    for a in bad["agents"]:
        a.update({"stop": "yes", "read_through": "yes", "comment": "yes", "save_forward": "yes"})
    return bad


class AudienceEnv:
    """Server on the synthetic audience tracker, labelled and with a roster; a scripted fake agent."""

    def __init__(self, answers=None, roster=True):
        self.ws = afx.Workspace(n=24)
        self.root = self.ws.root
        if roster:
            res, _ = afx.make_agents(aud, self.ws)
            assert res["ok"], res
        self.set_answers(answers or [])
        (self.root / "fake_agent.py").write_text(FAKE, encoding="utf-8")
        self.srv = Srv.__new__(Srv)
        self.srv.root = self.root
        self.srv.server, self.srv.port = S.make_server(self.root, 0)
        threading.Thread(target=self.srv.server.serve_forever, daemon=True).start()
        self.app = self.srv.server.app
        self.app.registry.save([{"id": "fake", "label": "Fake", "argv": [sys.executable, str(self.root / "fake_agent.py")],
                                 "prompt_via": "stdin"}], "fake")

    def set_answers(self, answers):
        (self.root / "answers.json").write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")

    def req(self, *a, **kw):
        return self.srv.req(*a, **kw)

    def wait(self, tid, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            st, t, _ = self.req("GET", f"/api/tasks/{tid}")
            if t["status"] not in ("queued", "running"):
                return t
            time.sleep(0.1)
        raise AssertionError("task did not finish")

    def audience_tasks(self):
        _, body, _ = self.req("GET", "/api/tasks?limit=50")
        return [t for t in body["tasks"] if t["action"] == "audience"]

    def close(self):
        self.srv.server.shutdown()
        self.app.close()
        self.srv.server.server_close()
        time.sleep(0.2)
        self.ws.cleanup()


class ExtractJsonTests(unittest.TestCase):
    OBJ = {"verdict": "安全文", "tiers": {"stop": "mid"}, "note": "braces { } inside"}

    def test_plain_object(self):
        self.assertEqual(AU.extract_json(json.dumps(self.OBJ)), self.OBJ)

    def test_fenced_block(self):
        text = "```json\n" + json.dumps(self.OBJ, ensure_ascii=False) + "\n```"
        self.assertEqual(AU.extract_json(text), self.OBJ)

    def test_prefixed_and_trailing_prose(self):
        text = "好的，這是結果：\n" + json.dumps(self.OBJ, ensure_ascii=False) + "\n以上就是分析，希望有幫助 {not json}"
        self.assertEqual(AU.extract_json(text), self.OBJ)

    def test_fence_with_surrounding_prose_prefers_fence(self):
        text = "Here {\"a\": 1} first.\n```\n" + json.dumps(self.OBJ) + "\n```\nbye"
        self.assertEqual(AU.extract_json(text), self.OBJ)

    def test_largest_object_wins_over_fragments(self):
        text = '{"x": 1} then ' + json.dumps(self.OBJ)
        self.assertEqual(AU.extract_json(text), self.OBJ)

    def test_invalid(self):
        for bad in ("", "no json here", "{broken: json", "[1, 2, 3]", None):
            self.assertIsNone(AU.extract_json(bad), bad)


class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = AudienceEnv(roster=False)

    @classmethod
    def tearDownClass(cls):
        cls.e.close()

    def test_empty_state_then_labelled_roster(self):
        st, body, _ = self.e.req("GET", "/api/audience")
        self.assertEqual(st, 200)
        self.assertTrue(body["has_tracker"])
        self.assertEqual(body["agents"], [])
        self.assertGreater(body["coverage"]["reader_comments"], 0)
        self.assertEqual(body["coverage"]["labelled"], 0)
        self.assertEqual(body["runs"], [])
        self.assertIsNone(body["review"])
        self.assertIsNone(body["loo"])
        for key in ("labels", "shapes", "runs_total", "skill_file"):
            self.assertIn(key, body)
        self.assertEqual(body["labels"]["labelled"], 0)
        self.assertEqual(body["labels"]["total"], body["coverage"]["reader_comments"])
        afx.make_agents(aud, self.e.ws)
        st, body, _ = self.e.req("GET", "/api/audience")
        self.assertGreater(body["labels"]["labelled"], 0)
        self.assertTrue(body["labels"]["mix_overall"]["share"])
        self.assertTrue(body["labels"]["mix_by_topic"])
        ids = {a["id"] for a in body["agents"]}
        self.assertTrue({"builder", "doubter", "cold_start_stranger", "silent_saver"} <= ids)
        self.assertTrue(all("weight" in a and "basis" in a for a in body["agents"]))

    def test_put_agents_passes_validator_rejections_verbatim(self):
        afx.make_agents(aud, self.e.ws)
        _, cur, _ = self.e.req("GET", "/api/audience")
        agents = copy.deepcopy(cur["agents"])
        bad = copy.deepcopy(next(a for a in agents if a["id"] == "builder"))
        bad["basis"] = "user"
        bad["typical_comments"] = [{"utterance_id": "p05:mr0", "text": "an invented sentence nobody wrote"}]
        st, body, _ = self.e.req("PUT", "/api/audience/agents", {"agents": [bad]})
        self.assertEqual(st, 422)
        self.assertEqual(body["error"]["code"], "agents_rejected")
        self.assertTrue(body["errors"])
        engine_says = aud.agents_set(self.e.ws.path, [bad], data_root=self.e.root)
        self.assertFalse(engine_says["ok"])
        self.assertEqual(body["errors"], engine_says["errors"])  # the engine's words, unchanged
        self.assertIn("not verbatim", " ".join(body["errors"]))
        # nothing was stored
        _, after, _ = self.e.req("GET", "/api/audience")
        self.assertEqual({a["id"]: a["basis"] for a in after["agents"]}, {a["id"]: a["basis"] for a in cur["agents"]})

    def test_put_agents_saves_user_basis(self):
        afx.make_agents(aud, self.e.ws)
        _, cur, _ = self.e.req("GET", "/api/audience")
        edited = copy.deepcopy(next(a for a in cur["agents"] if a["id"] == "builder"))
        edited["basis"] = "user"
        edited["who"] = "Edited by the user."
        extra = {"id": "user_extra", "name": "My reader", "who": "Someone I know.", "stop_triggers": ["a story"],
                 "comment_triggers": [], "save_forward_triggers": [], "scroll_triggers": [], "evidence_bar": "needs a face",
                 "typical_comments": [], "evidence": {"labels": []}, "basis": "user", "weight": 0.2}
        st, body, _ = self.e.req("PUT", "/api/audience/agents", {"agents": [edited, extra]})
        self.assertEqual(st, 200, body)
        self.assertTrue(body["ok"])
        by = {a["id"]: a for a in body["agents"]}
        self.assertEqual(by["builder"]["basis"], "user")
        self.assertEqual(by["builder"]["who"], "Edited by the user.")
        self.assertEqual(by["user_extra"]["weight"], 0.2)
        st, _, _ = self.e.req("PUT", "/api/audience/agents", {"agents": []})
        self.assertEqual(st, 400)

    def test_brief_endpoint_is_deterministic_and_shaped(self):
        st, a, _ = self.e.req("POST", "/api/audience/brief", {"text": DRAFT})
        self.assertEqual(st, 200)
        for key in ("baseline_call", "nearest_neighbors", "caps", "confidence", "recent_fatigue_set", "coverage", "draft"):
            self.assertIn(key, a)
        self.assertIn("n", a["baseline_call"])
        _, b, _ = self.e.req("POST", "/api/audience/brief", {"text": DRAFT})
        self.assertEqual(a, b)
        st, body, _ = self.e.req("POST", "/api/audience/brief", {"text": "  "})
        self.assertEqual(st, 400)
        self.assertEqual(body["error"]["code"], "empty_draft")

    def test_runs_endpoint_404_and_write_guard(self):
        st, body, _ = self.e.req("GET", "/api/audience/runs/r20260101000000-abcdef")
        self.assertEqual(st, 404)
        self.assertEqual(body["error"]["code"], "no_run")
        st, body, _ = self.e.req("POST", "/api/audience/brief", {"text": DRAFT}, raw_headers=True,
                                 headers={"content-type": "application/json"})
        self.assertEqual(st, 403)
        st, _, _ = self.e.req("PUT", "/api/audience/agents", {"agents": []}, raw_headers=True)
        self.assertEqual(st, 403)
        st, _, _ = self.e.req("DELETE", "/api/audience")
        self.assertEqual(st, 405)

    def test_stored_loo_and_judge_files_are_surfaced(self):
        loo = {"ok": True, "n": 24, "conclusion": "No demonstrated advantage over the nearest-neighbour baseline."}
        (self.e.root / "audience_loo.json").write_text(json.dumps(loo), encoding="utf-8")
        try:
            _, body, _ = self.e.req("GET", "/api/audience")
            self.assertEqual(body["loo"]["conclusion"], loo["conclusion"])
        finally:
            (self.e.root / "audience_loo.json").unlink()


class AudienceTaskTests(unittest.TestCase):
    def setUp(self):
        self.valid = afx.valid_result()
        self.env = None

    def tearDown(self):
        if self.env:
            self.env.close()

    def run_task(self, answers, **kw):
        self.env = AudienceEnv(answers)
        st, task, _ = self.env.req("POST", "/api/tasks", {"action": "audience", "input": DRAFT, "agent": "fake"})
        self.assertEqual(st, 200, task)
        return self.env.wait(task["id"]), task["id"]

    def test_first_answer_valid_is_recorded_once(self):
        first, tid = self.run_task(["Here you go:\n```json\n" + json.dumps(self.valid, ensure_ascii=False) + "\n```\nDone."])
        self.assertEqual(first["status"], "done")
        self.assertEqual(first["rejections"], [])
        self.assertTrue(first["run_id"].startswith("r"))
        self.assertEqual(first["result"]["verdict"], "安全文")
        self.assertIn("tier", first["baseline_call"])
        self.assertEqual(len(self.env.audience_tasks()), 1)
        st, run, _ = self.env.req("GET", f"/api/audience/runs/{first['run_id']}")
        self.assertEqual(st, 200)
        self.assertTrue(run["simulation"])
        _, aud_state, _ = self.env.req("GET", "/api/audience")
        self.assertEqual(aud_state["runs_total"], 1)
        self.assertEqual(aud_state["runs"][0]["verdict"], "安全文")

    def test_invalid_then_valid_retries_exactly_once(self):
        bad = json.dumps(all_positive(self.valid), ensure_ascii=False)
        good = json.dumps(self.valid, ensure_ascii=False)
        first, tid = self.run_task([bad, good])
        self.assertEqual(first["status"], "done")
        self.assertIsNone(first["result"])
        self.assertTrue(any(r["rule"] == "ALL_POSITIVE" for r in first["rejections"]))
        retry = self.env.wait(first["retry_task_id"])
        self.assertEqual(retry["status"], "done")
        self.assertEqual(retry["result"]["verdict"], "安全文")
        self.assertEqual(retry["rejections"], [])
        self.assertTrue(retry["run_id"])
        self.assertIn("baseline_call", retry)
        tasks = self.env.audience_tasks()
        self.assertEqual(len(tasks), 2)
        self.assertEqual(len((self.env.root / "calls.txt").read_text().split()), 2)
        prompts = [json.loads(l) for l in (self.env.root / "prompts.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertNotIn("REJECTED", prompts[0])
        self.assertIn("ALL_POSITIVE", prompts[1])
        self.assertIn("REJECTED", prompts[1])
        # only the accepted run is stored
        self.assertEqual(len((self.env.root / "audience_runs.jsonl").read_text(encoding="utf-8").strip().splitlines()), 1)

    def test_invalid_twice_ends_failed_with_rejections_and_no_third_try(self):
        bad = json.dumps(all_positive(self.valid), ensure_ascii=False)
        first, tid = self.run_task([bad, bad, bad])
        retry = self.env.wait(first["retry_task_id"])
        self.assertEqual(retry["status"], "failed")
        self.assertTrue(any(r["rule"] == "ALL_POSITIVE" for r in retry["rejections"]))
        self.assertIsNone(retry["result"])
        self.assertIn("baseline_call", retry)
        time.sleep(0.5)
        self.assertEqual(len(self.env.audience_tasks()), 2)
        self.assertFalse((self.env.root / "audience_runs.jsonl").exists())

    def test_prose_without_json_is_rejected_then_retried(self):
        first, tid = self.run_task(["I think this is a good post.", json.dumps(self.valid, ensure_ascii=False)])
        self.assertEqual(first["rejections"][0]["rule"], "NO_JSON")
        retry = self.env.wait(first["retry_task_id"])
        self.assertEqual(retry["status"], "done")

    def test_result_is_never_edited_by_the_server(self):
        weird = copy.deepcopy(self.valid)
        weird["best_fix"] = "  keep   my   spacing  "
        first, _ = self.run_task([json.dumps(weird, ensure_ascii=False)])
        self.assertEqual(first["result"], weird)

    def test_prompt_is_self_contained_and_names_the_contract(self):
        first, _ = self.run_task([json.dumps(self.valid, ensure_ascii=False)])
        prompt = json.loads((self.env.root / "prompts.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertIn(str(AU.skill_file()), prompt)
        self.assertIn("`run` mode", prompt)
        self.assertIn("=== RESULT JSON SKELETON", prompt)
        self.assertIn("Output ONLY the JSON object", prompt)
        self.assertIn(DRAFT.splitlines()[0], prompt)
        for needle in ("builder", "doubter", "cold_start_stranger", "baseline_call", "nearest_neighbors"):
            self.assertIn(needle, prompt)

    def test_no_roster_is_refused_up_front(self):
        self.env = AudienceEnv([], roster=False)
        st, body, _ = self.env.req("POST", "/api/tasks", {"action": "audience", "input": DRAFT, "agent": "fake"})
        self.assertEqual(st, 409)
        self.assertEqual(body["error"]["code"], "no_roster")
        self.assertEqual(self.env.audience_tasks(), [])

    def test_no_secret_is_persisted(self):
        os.environ["THREADS_ACCESS_TOKEN"] = TOKEN
        try:
            leaky = copy.deepcopy(self.valid)
            leaky["inference_notes"] = "token seen by child: __TOKEN__"
            first, _ = self.run_task([json.dumps(leaky, ensure_ascii=False)])
            self.assertEqual(first["status"], "done")
        finally:
            os.environ.pop("THREADS_ACCESS_TOKEN", None)
        hits = [p for p in self.env.root.rglob("*") if p.is_file() and TOKEN.encode() in p.read_bytes()]
        self.assertEqual(hits, [])


class BuildActionTests(unittest.TestCase):
    def test_long_actions_get_a_longer_limit_and_may_have_empty_input(self):
        env = AudienceEnv(["done"], roster=False)
        try:
            tm = env.app.tasks
            self.assertEqual(tm.timeout_for("voice_build"), 3600.0)
            self.assertEqual(tm.timeout_for("audience_build"), 3600.0)
            self.assertEqual(tm.timeout_for("draft"), tm.timeout)
            for action in ("voice_build", "audience_build"):
                st, task, _ = env.req("POST", "/api/tasks", {"action": action, "input": "", "agent": "fake"})
                self.assertEqual(st, 200, task)
                self.assertEqual(env.wait(task["id"])["status"], "done")
            prompts = [json.loads(l) for l in (env.root / "prompts.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertTrue(any("audience.py" in p and "labels todo" in p for p in prompts))
            self.assertTrue(any("voice.py" in p and "pairs" in p and "holdout" in p for p in prompts))
            st, _, _ = env.req("POST", "/api/tasks", {"action": "analyze", "input": "", "agent": "fake"})
            self.assertEqual(st, 400)
        finally:
            env.close()

    def test_timeout_is_configurable(self):
        env_root = tempfile.TemporaryDirectory()
        try:
            app = S.PanelApp(env_root.name, long_task_minutes=5)
            try:
                self.assertEqual(app.tasks.timeout_for("voice_build"), 900.0)  # never below the normal limit
                app2 = S.PanelApp(env_root.name, long_task_minutes=120)
                self.assertEqual(app2.tasks.timeout_for("voice_build"), 7200.0)
                app2.close()
            finally:
                app.close()
        finally:
            env_root.cleanup()


class VoiceV2PayloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Srv()

    @classmethod
    def tearDownClass(cls):
        cls.s.close()

    def test_voice_payload_before_build_has_the_new_keys(self):
        fresh = Srv()
        try:
            st, v, _ = fresh.get("/api/voice")
        finally:
            fresh.close()
        self.assertEqual(st, 200)
        self.assertFalse(v["built"])
        for key in ("moves", "rules", "mind", "pairs_status", "holdout", "judge", "habit_basis"):
            self.assertIn(key, v)
        self.assertEqual(v["rules"], [])

    def test_voice_payload_after_build_check_and_moves(self):
        st, b, _ = self.s.req("POST", "/api/voice/build", {})
        self.assertEqual(st, 200, b)
        st, v, _ = self.s.get("/api/voice")
        self.assertTrue(v["built"])
        self.assertEqual(v["habit_basis"], "generic")
        self.assertIsNotNone(v["moves"])
        overall = v["moves"]["overall"]
        self.assertGreater(overall["n"], 0)
        self.assertTrue(all({"id", "name", "rate"} <= set(i) for i in overall["items"]))
        self.assertTrue(any(i.get("example") for i in overall["items"]))
        self.assertEqual(v["pairs_status"]["current"], 0)
        self.assertEqual(v["pairs_status"]["distinctiveness"], "generic")
        self.assertFalse(v["holdout"]["exists"])
        # check v2: planned moves for a skeleton exemplar
        st, pk, _ = self.s.req("POST", "/api/voice/packet", {"brief": "說真的 搜尋 排名", "k": 3})
        sk = pk["skeleton"]
        self.assertIsNotNone(sk)
        st, c, _ = self.s.req("POST", "/api/check", {"text": "說真的，這件事我不想再解釋了啦。\n\n反正我就直接做。", "exemplar_id": sk["id"]})
        self.assertEqual(st, 200)
        mv = c["voice"]["moves"]
        self.assertTrue(mv["planned"])
        self.assertEqual({m["id"] for m in mv["planned"]}, {m["id"] for m in mv["planned"]} & set(sk["moves"]))
        self.assertIn("missing", mv)
        st, bad, _ = self.s.req("POST", "/api/check", {"text": "x", "plan": "nope"})
        self.assertEqual(st, 400)
        st, bad, _ = self.s.req("POST", "/api/check", {"text": "x", "exemplar_id": 5})
        self.assertEqual(st, 400)

    def test_rules_mind_and_judge_files_are_surfaced(self):
        root = self.s.root
        (root / "voice_judge.json").write_text(json.dumps({"validation_ok": True, "answered": 6, "by_type": {}}), encoding="utf-8")
        try:
            st, v, _ = self.s.get("/api/voice")
            self.assertTrue(v["judge"]["validation_ok"])
        finally:
            (root / "voice_judge.json").unlink()

    def test_draft_task_carries_skeleton_id(self):
        root = self.s.root
        (root / "answers.json").write_text(json.dumps(["草稿：說真的，這件事我不想再解釋了。"]), encoding="utf-8")
        (root / "fake_agent.py").write_text(FAKE, encoding="utf-8")
        app = self.s.server.app
        app.registry.save([{"id": "fake", "label": "Fake", "argv": [sys.executable, str(root / "fake_agent.py")], "prompt_via": "stdin"}], "fake")
        st, task, _ = self.s.req("POST", "/api/tasks", {"action": "draft", "input": "說真的 搜尋 排名", "agent": "fake"})
        end = time.time() + 60
        while time.time() < end:
            _, t, _ = self.s.get(f"/api/tasks/{task['id']}")
            if t["status"] not in ("queued", "running") and t.get("skeleton_id"):
                break
            time.sleep(0.2)
        self.assertEqual(t["status"], "done")
        self.assertTrue(t["skeleton_id"])
        self.assertTrue(t["move_plan"])
        self.assertTrue(t["logged_draft_id"])


if __name__ == "__main__":
    unittest.main()
