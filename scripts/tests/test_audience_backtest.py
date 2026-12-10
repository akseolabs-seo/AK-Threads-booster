import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _audience_fixture import Workspace, make_agents, make_tracker, valid_result  # noqa: E402
from audience_engine import api, backtest  # noqa: E402


def synthetic_key(n, actual, nn):
    return {"items": {f"loo_{i:02d}": {"post_id": f"p{i}", "actual_tier": actual[i], "rel_views": {"low": 0.4, "mid": 1.0, "high": 2.5}[actual[i]] + i * 0.001,
                                        "comment_mix": {}, "nn_tier": nn[i], "nn_median_rel_views": {"low": 0.4, "mid": 1.0, "high": 2.5}[nn[i]] if nn[i] else None}
                      for i in range(n)}}


class LooMakeScoreTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.addCleanup(self.ws.cleanup)
        self.out = self.ws.root / "loo"

    def test_make_writes_hidden_posts_briefs_and_separate_key(self):
        res = api.loo_make(self.ws.path, 5, self.out, seed=3)
        self.assertEqual(res["eligible"], 13)
        self.assertEqual(res["written"], 5)
        key_path = Path(res["key"])
        self.assertTrue(key_path.exists())
        self.assertNotEqual(key_path.parent, self.out)
        key = json.loads(key_path.read_text(encoding="utf-8"))
        manifest = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([m["id"] for m in manifest["items"]], sorted(key["items"]))
        self.assertNotIn("actual_tier", json.dumps(manifest))
        self.assertNotIn("p1", json.dumps(manifest["items"]).replace("loo_", ""))  # no real post ids leak into the manifest
        order = []
        for lid, item in key["items"].items():
            pid = item["post_id"]
            order.append(pid)
            idx = int(pid[1:])
            draft = (self.out / f"{lid}.draft.txt").read_text(encoding="utf-8")
            self.assertEqual(draft, self.ws.tracker["posts"][idx]["text"])
            brief = json.loads((self.out / f"{lid}.brief.json").read_text(encoding="utf-8"))
            seen = set()
            for k in ("nearest_neighbors", "top_quartile_analogs", "nearest_without_metrics"):
                seen |= {n["id"] for n in brief[k]}
            seen |= {n["id"] for n in brief["recent_fatigue_set"]["posts"]}
            self.assertTrue(all(int(s[1:]) < idx for s in seen), (pid, seen))
            self.assertEqual(brief["visible_posts"], idx)
            self.assertIn(item["actual_tier"], ("low", "mid", "high"))
        self.assertEqual(order, sorted(order))  # temporal order

    def test_round_trip_perfect_and_wrong_answers(self):
        res = api.loo_make(self.ws.path, 6, self.out, seed=1)
        key = json.loads(Path(res["key"]).read_text(encoding="utf-8"))
        perfect = {lid: {"tier": it["actual_tier"]} for lid, it in key["items"].items()}
        score = api.loo_score(res["key"], perfect)
        self.assertTrue(score["ok"])
        self.assertEqual(score["n"], 6)
        self.assertEqual(score["tercile_accuracy"]["agents"]["p"], 1.0)
        self.assertGreater(score["tercile_accuracy"]["agents"]["lo"], 0.5)
        mid = score["tercile_accuracy"]["account_median"]
        self.assertEqual(mid["k"], sum(1 for it in key["items"].values() if it["actual_tier"] == "mid"))
        self.assertIn("conclusion", score)
        flip = {"low": "high", "high": "low", "mid": "high"}
        wrong = {lid: {"tier": flip[it["actual_tier"]]} for lid, it in key["items"].items()}
        s2 = api.loo_score(res["key"], wrong)
        self.assertEqual(s2["tercile_accuracy"]["agents"]["k"], 0)
        # account_median never ranks anything: all pairs tie -> exactly half
        pw = s2["pairwise_ranking_accuracy"]["account_median"]
        if pw["n"]:
            self.assertEqual(pw["p"], 0.5)

    def test_missing_and_invalid_answers_are_reported(self):
        res = api.loo_make(self.ws.path, 3, self.out)
        score = api.loo_score(res["key"], {"loo_01": {"tier": "mid"}, "loo_02": {"tier": "bogus"}})
        self.assertEqual(score["n"], 1)
        self.assertEqual(len(score["problems"]), 2)
        self.assertFalse(api.loo_score(res["key"], {})["ok"])

    def test_not_enough_history_returns_zero_eligible(self):
        ws = Workspace(tracker=make_tracker(n=6))
        self.addCleanup(ws.cleanup)
        res = api.loo_make(ws.path, 5, ws.root / "loo")
        self.assertEqual(res["written"], 0)
        self.assertEqual(res["eligible"], 0)
        self.assertIn("warning", res)

    def test_all_zero_metric_posts_are_never_eligible(self):
        t = make_tracker(zero_first=24)
        ws = Workspace(tracker=t)
        self.addCleanup(ws.cleanup)
        self.assertEqual(api.loo_eligible(ws.path)["eligible"], 0)


class ScoreMathTest(unittest.TestCase):
    def test_agents_beat_baseline_with_non_overlapping_intervals(self):
        n = 30
        actual = ["low", "mid", "high"] * 10
        key = synthetic_key(n, actual, ["mid"] * n)
        answers = {f"loo_{i:02d}": {"tier": actual[i]} for i in range(n)}
        s = backtest.loo_score(key, answers)
        self.assertEqual(s["tercile_accuracy"]["agents"]["p"], 1.0)
        self.assertAlmostEqual(s["tercile_accuracy"]["nearest_neighbour"]["p"], 1 / 3, places=3)
        self.assertGreater(s["tercile_accuracy"]["agents"]["lo"], s["tercile_accuracy"]["nearest_neighbour"]["hi"])
        self.assertTrue(s["conclusion"].startswith("Agents beat"))
        self.assertGreater(s["pairwise_ranking_accuracy"]["agents"]["p"], 0.8)  # within-tier pairs tie and earn half credit
        self.assertEqual(s["pairwise_ranking_accuracy"]["account_median"]["p"], 0.5)

    def test_overlapping_intervals_say_no_advantage(self):
        n = 9
        actual = ["low", "mid", "high"] * 3
        nn = list(actual)
        key = synthetic_key(n, actual, nn)
        answers = {f"loo_{i:02d}": {"tier": actual[i] if i % 3 else "mid"} for i in range(n)}
        s = backtest.loo_score(key, answers)
        self.assertTrue(s["conclusion"].startswith("No demonstrated advantage"))

    def test_baseline_beats_agents(self):
        n = 30
        actual = ["low", "mid", "high"] * 10
        key = synthetic_key(n, actual, actual)
        answers = {f"loo_{i:02d}": {"tier": "mid"} for i in range(n)}
        s = backtest.loo_score(key, answers)
        self.assertTrue(s["conclusion"].startswith("The nearest-neighbour baseline beats"))

    def test_comment_mix_distance(self):
        key = synthetic_key(2, ["mid", "mid"], ["mid", "mid"])
        key["items"]["loo_00"]["comment_mix"] = {"n_labelled": 4, "share": {"teach_me": 1.0}}
        key["items"]["loo_01"]["comment_mix"] = {"n_labelled": 4, "share": {"agreement": 1.0}}
        s = backtest.loo_score(key, {"loo_00": {"tier": "mid", "discourse": "求教"}, "loo_01": {"tier": "mid", "discourse": "求教"}})
        self.assertEqual(s["comment_mix_distance"]["n"], 2)
        self.assertEqual(s["comment_mix_distance"]["mean_total_variation"], 0.5)


class ReviewTest(unittest.TestCase):
    def test_review_pairs_run_with_published_post_and_classifies_error(self):
        draft = "Result: 3 steps cut my time by 40%?\n1. one\n2. two https://x.example"
        t = type("T", (), {})()
        t.ws = Workspace()
        self.addCleanup(t.ws.cleanup)
        make_agents(api, t.ws)
        out = api.record(t.ws.path, draft, valid_result())
        self.assertTrue(out["ok"], out)
        now = datetime.now(timezone.utc)
        published = {"id": "pub1", "text": draft + " (edited)", "created_at": now.isoformat(),
                     "topics": ["alpha_topic"], "metrics": {"views": 3000, "likes": 100, "replies": 5, "reposts": 2, "shares": 1}}
        t.ws.tracker["posts"].append(published)
        t.ws.write()
        young = api.review(t.ws.path)
        self.assertEqual(young["paired"], 1)
        self.assertEqual(young["pairs"][0]["status"], "pending")
        later = backtest.review(t.ws.tracker, t.ws.root, now=now + timedelta(days=10))
        row = later["pairs"][0]
        self.assertEqual(row["post_id"], "pub1")
        self.assertEqual(row["status"], "scored")
        self.assertEqual(row["predicted_tier"], "mid")
        self.assertEqual(row["actual_tier"], "high")
        self.assertEqual(row["error_type"], "agent_underestimated")
        self.assertEqual(later["tercile_accuracy"]["n"], 1)
        self.assertEqual(later["tercile_accuracy"]["k"], 0)

    def test_review_with_no_runs(self):
        ws = Workspace()
        self.addCleanup(ws.cleanup)
        out = api.review(ws.path)
        self.assertEqual(out["paired"], 0)
        self.assertEqual(out["tercile_accuracy"]["n"], 0)


if __name__ == "__main__":
    unittest.main()
