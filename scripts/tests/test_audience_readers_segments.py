import copy
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _audience_fixture import DEFAULT_MAPPING, Workspace, label_all, make_tracker  # noqa: E402
from audience_engine import _util as U  # noqa: E402
from audience_engine import api, readers, segments  # noqa: E402


class ReaderCollectionTest(unittest.TestCase):
    def test_both_conventions_and_author_own_exclusion(self):
        got = readers.collect(make_tracker())
        cov = got["coverage"]
        self.assertEqual(cov["reader_comments"], 9)
        self.assertEqual(cov["by_source"], {"my_replies": 8, "comments": 1})
        self.assertEqual(cov["handles"], 7)
        self.assertEqual(cov["posts_with_reader_text"], 5)
        self.assertEqual(cov["posts_total"], 24)
        self.assertEqual(cov["excluded_by_reason"]["no_user"], 2)
        self.assertEqual(cov["excluded_by_reason"]["account_handle"], 1)
        self.assertEqual(cov["author_own_excluded"], 3)
        texts = [u["text"] for u in got["utterances"]]
        self.assertNotIn("author continuing own thread", texts)
        self.assertNotIn("author with handle", texts)
        api_row = [u for u in got["utterances"] if u["source_field"] == "comments"][0]
        self.assertEqual(api_row["handle"], "@api_reader")
        self.assertEqual(api_row["id"], "p10:c:c1")
        mr = [u for u in got["utterances"] if u["source_field"] == "my_replies"][0]
        self.assertTrue(mr["handle"].startswith("@reader_"))
        self.assertTrue(cov["bias_note"])

    def test_only_my_replies_reports_bias_and_ids_are_unique(self):
        t = make_tracker()
        for p in t["posts"]:
            p.pop("comments", None)
        got = readers.collect(t)
        self.assertIn("replied to", got["coverage"]["bias_note"])
        ids = [u["id"] for u in got["utterances"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_duplicate_reader_comment_counted_once(self):
        t = make_tracker()
        t["posts"][5]["my_replies"].append(copy.deepcopy(t["posts"][5]["my_replies"][0]))
        self.assertEqual(readers.collect(t)["coverage"]["reader_comments"], 9)

    def test_thin_and_broken_trackers_do_not_raise(self):
        for t in ({}, {"posts": []}, {"posts": {"0": {"id": "x", "my_replies": ["str", 3, None]}}}):
            cov = readers.collect(t)["coverage"]
            self.assertEqual(cov["reader_comments"], 0)
            self.assertEqual(cov["confidence"], "Weak")


class LabelsTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.addCleanup(self.ws.cleanup)
        self.utts = readers.collect(self.ws.tracker)["utterances"]

    def test_quote_validation_accept_and_reject(self):
        u = self.utts[0]
        ok = api.labels_add(self.ws.path, [{"utterance_id": u["id"], "label": "teach_me", "quote": u["text"][:12]}])
        self.assertEqual(ok["accepted"], 1)
        bad = api.labels_add(self.ws.path, [
            {"utterance_id": u["id"], "label": "teach_me", "quote": "never said this"},
            {"utterance_id": "nope", "label": "teach_me", "quote": "x"},
            {"utterance_id": u["id"], "label": "brand_new", "quote": u["text"][:5]},
            {"utterance_id": u["id"], "label": "bad label!", "quote": u["text"][:5]},
            {"utterance_id": u["id"], "label": "other", "quote": ""},
        ])
        self.assertEqual(bad["accepted"], 0)
        msgs = " | ".join(r["error"] for r in bad["rejected"])
        self.assertIn("not a verbatim span", msgs)
        self.assertIn("not in the reader corpus", msgs)
        self.assertIn("needs a `definition`", msgs)
        self.assertIn("1-40 word characters", msgs)
        self.assertIn("quote is required", msgs)

    def test_new_label_with_definition_and_last_wins(self):
        u = self.utts[0]
        api.labels_add(self.ws.path, [{"utterance_id": u["id"], "label": "teach_me", "quote": u["text"][:5]}])
        api.labels_add(self.ws.path, [{"utterance_id": u["id"], "label": "my_new", "quote": u["text"][:5], "definition": "a custom function"}])
        st = api.labels_status(self.ws.path)
        self.assertEqual(st["counts"], {"my_new": 1})
        self.assertIn("my_new", st["custom_labels"])
        self.assertEqual(st["labelled"], 1)
        self.assertEqual(st["pending"], 8)
        # append-only: both rows still on disk
        self.assertEqual(len(segments.load_label_rows(self.ws.root)), 2)

    def test_label_goes_stale_when_text_changes(self):
        label_all(api, self.ws, DEFAULT_MAPPING)
        self.assertEqual(api.labels_status(self.ws.path)["pending"], 0)
        self.ws.tracker["posts"][5]["my_replies"][0]["context"] += " (edited)"
        self.ws.write()
        st = api.labels_status(self.ws.path)
        self.assertEqual(st["pending"], 1)
        self.assertGreaterEqual(st["stale_or_orphaned"], 1)

    def test_mix_overall_topic_post_with_sample_sizes(self):
        label_all(api, self.ws, DEFAULT_MAPPING)
        m = api.mix(self.ws.path)
        self.assertEqual(m["overall"]["n_labelled"], 9)
        self.assertAlmostEqual(sum(m["overall"]["share"].values()), 1.0, places=1)
        self.assertEqual(m["overall"]["counts"]["teach_me"], 3)
        self.assertEqual(m["per_post"]["p05"]["n_labelled"], 2)
        # p05, p07 even -> alpha ; p06, p08, p10 -> beta/alpha by index parity
        self.assertEqual(sum(t["n_comments"] for t in m["per_topic"].values()), 9)
        self.assertTrue(all("posts" in t for t in m["per_topic"].values()))


class ShapeTest(unittest.TestCase):
    def test_all_zero_metrics_are_unknown_not_zero(self):
        t = make_tracker()
        posts = U.usable_posts(t)
        self.assertFalse(U.has_metrics(posts[0]))
        info = U.annotate(posts)
        self.assertIsNone(info["p00"]["views"])
        self.assertIsNone(info["p00"]["rel_views"])
        sh = segments.shapes(posts)
        self.assertEqual(sh["per_post"]["p00"]["shape"], "unknown")
        # unknown posts must not drag the baseline to zero
        self.assertEqual(info["p07"]["baseline_views"], 1000)

    def test_silent_save_comes_from_shape_only(self):
        t = make_tracker(n=20, zero_first=0)
        for p in t["posts"]:
            p["metrics"] = {"views": 1000, "likes": 50, "replies": 10, "reposts": 2, "shares": 0}
        t["posts"][10]["metrics"] = {"views": 1000, "likes": 50, "replies": 1, "reposts": 40, "shares": 10}
        t["posts"][11]["metrics"] = {"views": 1000, "likes": 50, "replies": 40, "reposts": 2, "shares": 0}
        sh = segments.shapes(U.usable_posts(t))["per_post"]
        self.assertEqual(sh["p10"]["shape"], "share_heavy")
        self.assertTrue(sh["p10"]["silent_save"])
        self.assertEqual(sh["p11"]["shape"], "reply_heavy")
        self.assertFalse(sh["p11"]["silent_save"])
        self.assertFalse(sh["p03"]["silent_save"])

    def test_too_few_measurable_posts_gives_unknown(self):
        t = make_tracker(n=4, zero_first=0)
        sh = segments.shapes(U.usable_posts(t))
        self.assertTrue(all(v["shape"] == "unknown" for v in sh["per_post"].values()))


class WilsonTest(unittest.TestCase):
    def test_wilson_values(self):
        w = U.wilson(5, 10)
        self.assertAlmostEqual(w["lo"], 0.2366, places=3)
        self.assertAlmostEqual(w["hi"], 0.7634, places=3)
        self.assertEqual(U.wilson(10, 10)["hi"], 1.0)
        self.assertAlmostEqual(U.wilson(10, 10)["lo"], 0.7225, places=3)
        self.assertIsNone(U.wilson(0, 0)["p"])


if __name__ == "__main__":
    unittest.main()
