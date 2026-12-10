import copy
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _audience_fixture import Workspace, day, make_agents, make_tracker, valid_result  # noqa: E402
import audience  # noqa: E402
from audience_engine import _util as U  # noqa: E402
from audience_engine import agents as A  # noqa: E402
from audience_engine import api  # noqa: E402


class AgentsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.addCleanup(self.ws.cleanup)

    def test_set_validates_real_quotes_and_required_fields(self):
        res, raw = make_agents(api, self.ws)
        self.assertTrue(res["ok"], res)
        bad = copy.deepcopy(raw)
        bad[0]["typical_comments"][0]["text"] = "an invented comment"
        bad[1]["typical_comments"][0]["utterance_id"] = "ghost:1"
        del bad[1]["evidence_bar"]
        out = api.agents_set(self.ws.path, bad)
        self.assertFalse(out["ok"])
        joined = " | ".join(out["errors"])
        self.assertIn("not verbatim", joined)
        self.assertIn("not a real reader comment", joined)
        self.assertIn("`evidence_bar` is required", joined)

    def test_data_agent_needs_labelled_comments_and_matching_quote(self):
        res, raw = make_agents(api, self.ws)
        no_evidence = copy.deepcopy(raw)
        no_evidence[0]["evidence"]["labels"] = ["status_signal"]  # defined label, zero comments
        out = api.agents_set(self.ws.path, no_evidence)
        self.assertFalse(out["ok"])
        self.assertIn("needs evidence.labels with labelled comments", " ".join(out["errors"]))
        wrong_label = copy.deepcopy(raw)
        wrong_label[0]["evidence"]["labels"] = ["skepticism"]  # quote is a teach_me comment
        out = api.agents_set(self.ws.path, wrong_label)
        self.assertFalse(out["ok"])
        self.assertIn("is labelled 'teach_me'", " ".join(out["errors"]))

    def test_mandatory_inferred_agents_auto_added_with_capped_prior(self):
        res, _ = make_agents(api, self.ws)
        by_id = {a["id"]: a for a in res["agents"]}
        self.assertIn(A.STRANGER_ID, by_id)
        self.assertIn(A.SAVER_ID, by_id)
        for aid in (A.STRANGER_ID, A.SAVER_ID):
            self.assertEqual(by_id[aid]["basis"], "inferred")
            self.assertLessEqual(by_id[aid]["weight"], A.INFERRED_CAP)
        self.assertEqual(by_id[A.STRANGER_ID]["weight"], 0.10)
        self.assertTrue(any("auto-added" in w for w in res["warnings"]))

    def test_weight_formula(self):
        res, _ = make_agents(api, self.ws)
        by_id = {a["id"]: a for a in res["agents"]}
        n = 9
        self.assertAlmostEqual(by_id["builder"]["weight"], round((3 / n) * n / (n + 10), 3), places=3)
        self.assertAlmostEqual(by_id["doubter"]["weight"], round((2 / n) * n / (n + 10), 3), places=3)
        self.assertEqual(by_id["builder"]["weight_basis"], "evidence_share")
        stored = api.agents_show(self.ws.path)
        b = [a for a in stored["agents"] if a["id"] == "builder"][0]
        self.assertEqual(b["evidence"]["n_comments"], 3)
        self.assertEqual(sorted(b["evidence"]["posts"]), ["p05", "p07", "p08"])
        # a shared label is split evenly between the data agents that list it
        agents = [
            {"id": "x1", "basis": "data", "evidence": {"labels": ["a"]}},
            {"id": "x2", "basis": "data", "evidence": {"labels": ["a", "b"]}},
        ]
        eff = {f"u{i}": {"label": "a"} for i in range(4)}
        eff.update({f"v{i}": {"label": "b"} for i in range(4)})
        A.compute_weights(agents, eff, None)
        self.assertAlmostEqual(agents[0]["weight"], round((2 / 8) * 8 / 18, 3), places=3)
        self.assertAlmostEqual(agents[1]["weight"], round(((2 + 4) / 8) * 8 / 18, 3), places=3)

    def test_inferred_prior_cap_and_silent_saver_from_shape(self):
        agents = [{"id": A.SAVER_ID, "basis": "inferred", "evidence": {"labels": []}},
                  {"id": "guess", "basis": "inferred", "evidence": {"labels": []}}]
        A.compute_weights(agents, {}, 0.9)
        self.assertEqual(agents[0]["weight"], A.INFERRED_CAP)
        self.assertEqual(agents[1]["weight"], 0.05)

    def test_user_agent_preserved_across_rebuild(self):
        res, raw = make_agents(api, self.ws)
        mine = {"id": "my_friend", "name": "My friend", "who": "Always reads.", "stop_triggers": ["my name"],
                "comment_triggers": [], "save_forward_triggers": [], "scroll_triggers": [],
                "evidence_bar": "none", "typical_comments": [], "evidence": {"labels": []}, "basis": "user", "weight": 0.42}
        out = api.agents_set(self.ws.path, raw + [mine])
        self.assertTrue(out["ok"], out)
        # rebuild without it, and with a conflicting non-user version of it
        clash = dict(mine, basis="inferred", name="Clobbered")
        out = api.agents_set(self.ws.path, raw + [clash])
        self.assertTrue(out["ok"], out)
        self.assertTrue(any("kept your edited agent" in w for w in out["warnings"]))
        out = api.agents_set(self.ws.path, raw)
        stored = {a["id"]: a for a in api.agents_show(self.ws.path)["agents"]}
        self.assertEqual(stored["my_friend"]["weight"], 0.42)
        self.assertEqual(stored["my_friend"]["name"], "My friend")
        self.assertEqual(stored["my_friend"]["basis"], "user")

    def test_too_many_agents_rejected(self):
        res, raw = make_agents(api, self.ws)
        many = []
        for i in range(12):
            a = copy.deepcopy(raw[0])
            a["id"] = f"agent_{i}"
            many.append(a)
        out = api.agents_set(self.ws.path, many)
        self.assertFalse(out["ok"])
        self.assertIn("too many agents", " ".join(out["errors"]))

    def test_todo_packet_has_what_an_llm_needs(self):
        make_agents(api, self.ws)
        todo = api.agents_todo(self.ws.path)
        for key in ("segment_mix", "label_examples", "per_topic_mix", "shape_distribution", "coverage", "existing_agents",
                    "input_schema", "rules"):
            self.assertIn(key, todo)
        ex = todo["label_examples"]["teach_me"]["examples"][0]
        self.assertIn("utterance_id", ex)
        self.assertTrue(len(todo["existing_agents"]) >= 4)


class BriefTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.addCleanup(self.ws.cleanup)
        self.draft = "zebra quokka narwhal"

    def ids(self, b):
        out = set()
        for key in ("nearest_neighbors", "top_quartile_analogs", "nearest_without_metrics"):
            out |= {n["id"] for n in b[key]}
        out |= {n["id"] for n in b["recent_fatigue_set"]["posts"]}
        return out

    def test_as_of_hides_later_posts_and_exclude_id(self):
        full = api.brief(self.ws.path, self.draft)
        self.assertEqual(full["visible_posts"], 24)
        self.assertIn("p12", {n["id"] for n in full["nearest_neighbors"]})
        early = api.brief(self.ws.path, self.draft, as_of=day(10))
        self.assertEqual(early["visible_posts"], 10)
        self.assertTrue(all(i < "p10" for i in self.ids(early)))
        self.assertNotIn("p12", self.ids(early))
        ex = api.brief(self.ws.path, self.draft, exclude_id="p12")
        self.assertEqual(ex["visible_posts"], 23)
        self.assertNotIn("p12", self.ids(ex))
        bad = api.brief(self.ws.path, self.draft, as_of="not a date")
        self.assertFalse(bad["ok"])

    def test_baseline_call_maths(self):
        b = api.brief(self.ws.path, self.draft)
        self.assertEqual({"p12", "p13", "p14"}, {n["id"] for n in b["nearest_neighbors"][:3]})
        call = b["baseline_call"]
        self.assertEqual(call["n"], 5)
        self.assertEqual(call["median_rel_views"], 3.0)
        self.assertEqual(call["tier"], "high")
        self.assertEqual(b["baseline"]["median_views"], 1000)
        self.assertEqual(b["baseline"]["n"], 21)  # 24 posts, 3 all-zero legacy posts ignored
        self.assertEqual(b["confidence"]["tier"], "Usable")
        for n in b["nearest_neighbors"]:
            self.assertIsNotNone(n["rel_views"])
        # before the 3x posts exist the call is mid
        early = api.brief(self.ws.path, self.draft, as_of=day(12))
        self.assertEqual(early["baseline_call"]["tier"], "mid")
        self.assertEqual(early["baseline_call"]["median_rel_views"], 1.0)

    def test_thin_data_degrades_without_raising(self):
        b = api.brief(self.ws.path, self.draft, as_of=day(2))
        self.assertIsNone(b["baseline_call"]["tier"])
        self.assertEqual(b["confidence"]["tier"], "Weak")
        self.assertIsNone(b["baseline"]["median_views"])
        empty = Workspace(tracker={"posts": []})
        self.addCleanup(empty.cleanup)
        b = api.brief(empty.path, "hello there")
        self.assertEqual(b["confidence"]["tier"], "Weak")
        self.assertEqual(b["nearest_neighbors"], [])
        missing = api.brief(self.ws.root / "nope.json", "hello")
        self.assertEqual(missing["visible_posts"], 0)

    def test_fewer_than_three_scored_neighbours_caps_at_directional(self):
        views = [0] * 24
        for i in range(24):
            views[i] = 1000
        t = make_tracker(views=views, zero_first=20)  # only 4 posts with metrics -> baseline too thin
        ws = Workspace(tracker=t)
        self.addCleanup(ws.cleanup)
        b = api.brief(ws.path, self.draft)
        self.assertIn(b["confidence"]["tier"], ("Weak", "Directional"))

    def test_hook_features_caps_and_lifting(self):
        draft = "just a short thought"
        b = api.brief(self.ws.path, draft)
        self.assertEqual(b["draft"]["hook"]["first_60"], draft)
        self.assertFalse(b["draft"]["features"]["has_link"])
        caps = {c["dimension"] for c in b["caps"]}
        self.assertTrue({"stop", "discourse", "spread"} <= caps)
        self.assertIn("depth", {c["dimension"] for c in b["caps_lifted_by_data"]})  # analogs are short too
        rich = api.brief(self.ws.path, "Result: 3 steps cut my time by 40%?\n1. one\n2. two https://x.example")
        self.assertEqual(rich["caps"], [])

    def test_fatigue_set_flags_near_duplicate(self):
        dup = self.ws.tracker["posts"][23]["text"]
        b = api.brief(self.ws.path, dup)
        self.assertEqual(len(b["recent_fatigue_set"]["posts"]), 10)
        self.assertGreaterEqual(b["recent_fatigue_set"]["max_text_cosine"], 0.9)
        self.assertIn("fatigue_risk", b["risk_floors"])

    def test_reader_mix_and_agent_weights_on_analogs(self):
        make_agents(api, self.ws)
        b = api.brief(self.ws.path, "set this up step by step? 3 things")
        self.assertFalse(b["agent_weights"]["roster_missing"])
        self.assertIn("builder", b["agent_weights"]["pooled"])
        self.assertIn("pooled", b["reader_comment_mix"])

    def test_cli_brief_json_and_status(self):
        draft_file = self.ws.root / "d.txt"
        draft_file.write_text(self.draft, encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = audience.main(["--tracker", str(self.ws.path), "brief", "--draft-file", str(draft_file), "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(buf.getvalue())["baseline_call"]["tier"], "high")
        buf = io.StringIO()
        with redirect_stdout(buf):
            audience.main(["--tracker", str(self.ws.path), "labels", "status"])
        self.assertIn("labelled 0/9", buf.getvalue())


class RecordTest(unittest.TestCase):
    DRAFT = "Result: 3 steps cut my time by 40%?\n1. one\n2. two https://x.example"

    def setUp(self):
        self.ws = Workspace()
        self.addCleanup(self.ws.cleanup)
        make_agents(api, self.ws)

    def rules(self, result, draft=None, **kw):
        out = api.record(self.ws.path, draft or self.DRAFT, result, **kw)
        return out, {e["rule"] for e in out.get("errors", [])}

    def test_valid_result_is_stored_with_baseline_and_simulation_flag(self):
        out, rules = self.rules(valid_result())
        self.assertTrue(out["ok"], out)
        self.assertEqual(rules, set())
        rows = U.read_jsonl(self.ws.root / "audience_runs.jsonl")
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["simulation"])
        self.assertIn("tier", rows[0]["baseline_call"])
        self.assertEqual(rows[0]["result"]["verdict"], "安全文")
        self.assertEqual(rows[0]["draft_text"], self.DRAFT)

    def test_rejections_are_not_stored(self):
        r = valid_result()
        r["agents"][0]["negative"] = "none"
        out, rules = self.rules(r)
        self.assertFalse(out["ok"])
        self.assertIn("NO_NEGATIVE", rules)
        self.assertFalse((self.ws.root / "audience_runs.jsonl").exists())

    def test_missing_negative_rejected(self):
        r = valid_result()
        del r["agents"][1]["negative"]
        self.assertIn("NO_NEGATIVE", self.rules(r)[1])

    def test_all_positive_rejected(self):
        r = valid_result()
        for a in r["agents"]:
            a.update(stop="yes", read_through="yes", comment="yes", save_forward="yes")
        out, rules = self.rules(r)
        self.assertIn("ALL_POSITIVE", rules)
        self.assertIn("no `no` or `maybe`", out["errors"][0]["message"])

    def test_abstain_allowed_but_not_all(self):
        r = valid_result()
        r["agents"][3] = {"agent_id": "silent_saver", "abstain": True, "abstain_reason": "not my kind of post"}
        self.assertTrue(self.rules(r)[0]["ok"])
        r2 = valid_result()
        r2["agents"] = [{"agent_id": a["agent_id"], "abstain": True, "abstain_reason": "no"} for a in r2["agents"]]
        self.assertIn("ALL_ABSTAIN", self.rules(r2)[1])

    def test_top_verdict_with_stranger_no(self):
        r = valid_result()
        r["hook_gate"][0].update(stop="no", reason="Needs background.")
        r["verdict"] = "真爆文候選"
        self.assertIn("TOP_VERDICT_STRANGER_NO", self.rules(r)[1])
        ok = valid_result()
        ok["hook_gate"][0].update(stop="no", reason="Needs background.")
        ok["verdict"] = "中高機率"
        self.assertNotIn("TOP_VERDICT_STRANGER_NO", self.rules(ok)[1])
        r3 = valid_result()
        r3["hook_gate"][0].update(stop="no", reason="x")
        r3["tiers"]["stop"] = "high"
        self.assertIn("STOP_TIER_STRANGER_NO", self.rules(r3)[1])

    def test_confidence_above_brief_rejected(self):
        r = valid_result()
        r["confidence"] = "Strong"
        out, rules = self.rules(r)
        self.assertIn("CONFIDENCE_CAP", rules)
        self.assertIn("Usable", [e["message"] for e in out["errors"] if e["rule"] == "CONFIDENCE_CAP"][0])
        self.assertEqual(out["allowed_confidence"], "Usable")
        # thin history caps lower: only two visible posts
        r2 = valid_result()
        r2["confidence"] = "Usable"
        self.assertIn("CONFIDENCE_CAP", self.rules(r2, as_of=day(4))[1])

    def test_tier_cap_and_fatigue_floor(self):
        r = valid_result()
        r["tiers"]["stop"] = "high"
        out, rules = self.rules(r, draft="just a short thought")
        self.assertIn("TIER_CAP", rules)
        dup = self.ws.tracker["posts"][23]["text"]
        r2 = valid_result()
        out, rules = self.rules(r2, draft=dup)
        self.assertIn("RISK_FLOOR", rules)

    def test_fabricated_reader_comments_rejected_and_real_accepted(self):
        real = api.labels_todo(self.ws.path)  # all labelled; use the corpus instead
        utts = api.readers(self.ws.path)["utterances"]
        u = utts[0]
        r = valid_result()
        r["discourse"]["typical_comment"] = {"utterance_id": u["id"], "text": "something nobody said"}
        self.assertIn("FABRICATED_COMMENT", self.rules(r)[1])
        r = valid_result()
        r["discourse"]["typical_comment"] = {"utterance_id": "ghost", "text": "x"}
        self.assertIn("FABRICATED_COMMENT", self.rules(r)[1])
        r = valid_result()
        r["agents"][0]["first_reaction"] = "Would write 「這篇真的太神了我馬上收藏」 under it."
        self.assertIn("FABRICATED_COMMENT", self.rules(r)[1])
        ok = valid_result()
        ok["discourse"]["typical_comment"] = {"utterance_id": u["id"], "text": u["text"][:20]}
        ok["agents"][0]["first_reaction"] = f"Echoes the real comment 「{u['text'][:12]}」 type."
        out, rules = self.rules(ok)
        self.assertTrue(out["ok"], out)
        _ = real

    def test_shape_errors_are_precise(self):
        r = valid_result()
        r["counterfactuals"] = r["counterfactuals"][:2]
        r["three_edits"] = ["only one"]
        r["agents"].append({"agent_id": "ghost_agent", "stop": "yes", "read_through": "yes", "comment": "yes",
                            "save_forward": "yes", "first_reaction": "a", "positive": "b", "negative": "something wrong", "change": "d"})
        r["hook_gate"] = [{"agent_id": "builder", "stop": "yes", "reason": "ok"}]
        out, rules = self.rules(r)
        self.assertTrue({"COUNTERFACTUALS", "SHAPE", "UNKNOWN_AGENT", "HOOK_GATE_NO_STRANGER"} <= rules)
        _, rules = self.rules("not an object")
        self.assertEqual(rules, {"SHAPE"})


if __name__ == "__main__":
    unittest.main()
