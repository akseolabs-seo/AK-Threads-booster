import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from voice_engine import api, corpus  # noqa: E402
import _voice_fixture as fx  # noqa: E402


class CorpusTest(unittest.TestCase):
    def test_both_tracker_shapes_load_identically(self):
        posts = fx.make_posts(12)
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            ta = fx.write_tracker(a, posts, "dict")
            tb = fx.write_tracker(b, posts, "list")
            ua, _ = corpus.build_corpus(corpus.load_tracker(ta))
            ub, _ = corpus.build_corpus(corpus.load_tracker(tb))
        self.assertEqual([p["id"] for p in ua], [p["id"] for p in ub])
        self.assertEqual(len(ua), 12)

    def test_whitespace_is_preserved_verbatim(self):
        text = "第一行這樣寫。\n\n\n空兩行之後再來。\n  縮排的一行也留著。"
        usable, _ = corpus.build_corpus({"posts": [{"id": "w", "text": text, "created_at": "2026-01-01T00:00:00Z"}]})
        self.assertEqual(usable[0]["text"], text)
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(10) + [{"id": "w", "text": text, "created_at": "2026-06-01T00:00:00Z"}], "list")
            api.build(tp)
            rows = [json.loads(l) for l in (Path(tmp) / "compiled" / "voice" / "corpus.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual({r["id"]: r["text"] for r in rows}["w"], text)

    def test_authorship_sidecar_excludes_assisted_and_reports_counts(self):
        posts = fx.make_posts(12)
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, posts, "dict")
            (Path(tmp) / "voice_authorship.json").write_text(
                json.dumps({"assisted_ids": ["syn001", "syn002"], "assisted_ranges": [["2026-01-28", "2026-02-05"]]}), encoding="utf-8")
            out = api.build(tp)
        h = out["corpus_hygiene"]
        self.assertGreaterEqual(h["excluded"]["assisted"], 2)
        self.assertEqual(h["authorship"]["assisted"], h["excluded"]["assisted"])
        self.assertEqual(h["usable_posts"] + sum(h["excluded"].values()), h["total_posts"])
        self.assertGreater(h["unknown_authorship_used"], 0)  # unknown authorship is still used

    def test_truncated_thread_rows_and_reply_fragments_are_excluded(self):
        posts = fx.make_posts(10) + [
            {"id": "trunc", "text": "只剩一個標題而已", "content_type": "串文（5則）", "created_at": "2026-05-01T00:00:00Z"},
            {"id": "frag", "text": "這是串文的第二則內容而已，不是完整貼文。", "content_type": "串文（2則，第2則）",
             "created_at": "2026-05-02T00:00:00Z"},
            {"id": "rp", "text": "回覆別人的一句話，不算自己的貼文。", "is_reply_post": True, "created_at": "2026-05-03T00:00:00Z"},
        ]
        usable, h = corpus.build_corpus({"posts": posts})
        ids = {p["id"] for p in usable}
        self.assertNotIn("trunc", ids)
        self.assertNotIn("frag", ids)
        self.assertNotIn("rp", ids)
        self.assertEqual(h["excluded"]["truncated"], 1)
        self.assertEqual(h["excluded"]["reply_only"], 2)

    def test_confidence_tiers_and_thin_data_never_raises(self):
        self.assertEqual([corpus.confidence_tier(n) for n in (0, 4, 5, 19, 20, 59, 60)],
                         ["none", "none", "low", "low", "ok", "ok", "good"])
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, [], "list")
            out = api.build(tp)
            self.assertEqual(out["confidence"], "none")
            self.assertEqual(api.packet(tp, "任何主題")["exemplars"], [])
            res = api.check(tp, "說白了就是，不是 A 而是 B。")
            self.assertIsNone(res["score"])
            self.assertEqual(res["verdict"], "unknown")
            self.assertTrue(any(f["kind"] == "ai_tell" for f in res["flags"]))
            self.assertEqual(api.evaluate(tp)["confidence"], "none")
            self.assertEqual(api.profile(tp)["confidence"], "none")
        with tempfile.TemporaryDirectory() as tmp:  # missing tracker file
            self.assertEqual(api.build(Path(tmp) / "nope.json")["confidence"], "none")
        with tempfile.TemporaryDirectory() as tmp:  # 8 posts: low confidence but fully functional
            tp = fx.write_tracker(tmp, fx.make_posts(8), "list")
            self.assertEqual(api.build(tp)["confidence"], "low")
            self.assertIsNotNone(api.check(tp, fx.make_posts(1)[0]["text"])["score"])


if __name__ == "__main__":
    unittest.main()
