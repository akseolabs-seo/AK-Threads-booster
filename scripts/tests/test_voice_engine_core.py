import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from voice_engine import api, corpus, features, learn  # noqa: E402
from voice_engine._bundled import AI_TELL_PHRASES, IMPOSTORS  # noqa: E402
import _voice_fixture as fx  # noqa: E402


class CoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.posts = fx.make_posts(60)
        cls.tracker = fx.write_tracker(cls.tmp.name, cls.posts, "dict")
        cls.manifest = api.build(cls.tracker)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_build_writes_compiled_voice_files(self):
        vdir = Path(self.tmp.name) / "compiled" / "voice"
        for name in ("corpus.jsonl", "profile.json", "profile.md", "manifest.json"):
            self.assertTrue((vdir / name).exists(), name)
        self.assertEqual(self.manifest["posts_count"], 60)
        self.assertEqual(self.manifest["confidence"], "good")

    def test_habit_phrases_are_measured_and_cross_topic(self):
        usable, _ = corpus.build_corpus({"posts": self.posts})
        habits = {h["phrase"]: h for h in features.discover_habits(usable)}
        self.assertTrue(any("說真的" in p or "反正我" in p for p in habits), list(habits)[:20])
        topical = {w for ws in fx.TOPICS.values() for w in ws}
        # a topic word confined to one topic cannot outrank the cross-topic habits
        top5 = list(habits)[:5]
        self.assertFalse(any(p in topical for p in top5), top5)
        for h in habits.values():
            self.assertGreaterEqual(h["dispersion"], 0.5)

    def test_clause_finals_are_measured_from_data(self):
        stats = features.text_stats("我就是不想解釋啦。\n你們自己看吧！\n結束了")
        self.assertEqual(stats["finals"], ["啦", "吧", "了"])
        self.assertEqual(stats["terms"], ["。", "！", "END"])

    def test_retrieval_prefers_same_topic_and_same_format(self):
        res = api.packet(self.tracker, "想寫一篇關於提示詞和上下文的看法", fmt="single", k=3)
        topics = {p["id"]: p["topics"][0] for p in self.posts}
        self.assertEqual(len(res["exemplars"]), 3)
        self.assertGreaterEqual(sum(topics[e["id"]] == "模型" for e in res["exemplars"]), 2)
        self.assertTrue(all(e["format"] == "single" for e in res["exemplars"]))
        res2 = api.packet(self.tracker, "咖啡 通勤 串文", k=2)
        self.assertEqual(res2["exemplars"][0]["format"], "thread")
        self.assertTrue(all(topics[e["id"]] == "日常" for e in res2["exemplars"]))
        by_id = {p["id"]: p["text"] for p in self.posts}
        for e in res["exemplars"]:
            self.assertEqual(e["text"], by_id[e["id"]])  # verbatim, line breaks intact
            self.assertIn("\n", e["text"])
        self.assertIn("```text", res["markdown"])
        self.assertEqual(res["confidence"], "good")

    def test_retrieval_is_diverse(self):
        res = api.packet(self.tracker, "排名 關鍵字 索引", k=4)
        self.assertEqual(len({e["id"] for e in res["exemplars"]}), 4)

    def test_check_flags_never_list_and_ai_tells_with_spans(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(self.tracker, tmp)
            tp = Path(tmp) / "threads_daily_tracker.json"
            api.write_never(tmp, ["不是…而是", "賦能"])
            draft = "說真的，這不是流量問題，而是賦能的問題。然而我們值得注意的是索引。"
            res = api.check(tp, draft)
        kinds = {f["kind"] for f in res["flags"]}
        self.assertIn("never", kinds)
        self.assertIn("ai_tell", kinds)
        for f in res["flags"]:
            if f["kind"] in ("never", "ai_tell"):
                a, b = f["span"]
                self.assertTrue(0 <= a < b <= len(draft))
        never_texts = [draft[f["span"][0]:f["span"][1]] for f in res["flags"] if f["kind"] == "never"]
        self.assertTrue(any("賦能" == t for t in never_texts))
        self.assertTrue(any(t.startswith("不是") and t.endswith("而是") for t in never_texts))
        self.assertTrue(any(draft[f["span"][0]:f["span"][1]] == "然而" for f in res["flags"] if f["kind"] == "ai_tell"))

    def test_author_phrase_is_not_flagged_as_foreign(self):
        # "說真的" never appears in the AI-tell list; a bundled phrase the author uses must not flag either
        author_text = "然而我還是說真的覺得這樣比較好。"
        corpus_with_ranhou = fx.make_posts(40)
        for p in corpus_with_ranhou[:10]:
            p["text"] += "\n\n然而最後還是照做。"
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, corpus_with_ranhou, "list")
            res = api.check(tp, author_text)
        self.assertFalse(any(f["kind"] == "ai_tell" and "然而" in author_text[f["span"][0]:f["span"][1]] for f in res["flags"]))

    def test_new_reversal_and_reveal_patterns_flag(self):
        cases = {
            "you_think": "你以為流量很重要，其實留言才是重點。",
            "seems_actually": "看似很簡單，實則每一步都有坑。",
            "rather_than": "與其說是技巧，不如說是習慣。",
            "not_important": "工具不重要，重要的是你怎麼用。",
            "dash_reveal": "我試了三個月，結果——沒用。",
            "dun_pile": "標題、開頭、結尾都要改。",
            "nominalize": "我們完成了對首頁的改版。",
        }
        model = api._load(self.tracker)[0]
        for pid, text in cases.items():
            ids = {h["id"] for h in model.ai_tell_hits(text)}
            self.assertIn(pid, ids, text)
        self.assertFalse(model.ai_tell_hits("我今天去買咖啡，順便看了一下排名。"))

    def test_twin_sentences_flag_only_above_author_rate(self):
        twins, pairs = features.twin_pairs("流量會騙人，數字會說謊。留言會騙人，按讚會說謊。分享會騙人，收藏會說謊。")
        self.assertEqual((len(twins), pairs), (2, 2))
        model = api._load(self.tracker)[0]
        self.assertIsNotNone(model.twin_p90)
        draft = "說真的我覺得流量會騙人啦。我覺得留言也會騙人啦。我覺得分享也會騙人啦。我覺得收藏也會騙人啦。"
        res = api.check(self.tracker, draft)
        self.assertTrue(any(f["kind"] == "rhythm" and "結構幾乎一樣" in f["message"] for f in res["flags"]))
        res2 = api.check(self.tracker, "說真的，這次的內容完全是新的。\n\n換個角度寫啦，反正我也沒差。")
        self.assertFalse(any("結構幾乎一樣" in f["message"] for f in res2["flags"]))

    def test_copy_leak_is_flagged_not_rewarded(self):
        exemplar = self.posts[7]["text"]
        res = api.check(self.tracker, exemplar)
        self.assertGreaterEqual(res["copy_leak"]["max_ratio"], 0.9)
        self.assertEqual(res["copy_leak"]["post_id"], self.posts[7]["id"])
        self.assertTrue(any(f["kind"] == "copy_leak" and f["severity"] == "high" for f in res["flags"]))
        self.assertNotEqual(res["verdict"], "like")
        fresh = api.check(self.tracker, "說真的，這次的內容完全是新的。\n\n換個角度寫啦。")
        self.assertLess(fresh["copy_leak"]["max_ratio"], 0.5)

    def test_check_discriminates_author_from_impostors(self):
        author = fx.make_posts(1, seed=99)[0]["text"]
        res_a = api.check(self.tracker, author)
        res_i = [api.check(self.tracker, t) for t in IMPOSTORS[:8]]
        self.assertGreater(res_a["percentile"], max(r["percentile"] for r in res_i))
        self.assertIn(res_a["verdict"], ("like", "mixed"))
        self.assertTrue(all(r["verdict"] in ("mixed", "unlike") for r in res_i))
        for r in res_i:
            self.assertLessEqual(r["score"], 1.0)
            self.assertGreaterEqual(r["score"], 0.0)

    def test_evaluate_reports_auc_overall_and_per_family(self):
        res = api.evaluate(self.tracker)
        self.assertGreater(res["auc"]["overall"], 0.8)
        for fam in ("layout", "rhythm", "endings", "habits", "lexical", "ai_tells"):
            self.assertIn(fam, res["auc"]["by_family"])
        self.assertEqual(res["n_impostor"], len(IMPOSTORS))

    def test_bundled_data_shape(self):
        self.assertGreaterEqual(len(IMPOSTORS), 40)
        self.assertTrue(all(80 <= len(t) <= 500 for t in IMPOSTORS))
        self.assertGreater(len(AI_TELL_PHRASES), 30)

    def test_stale_cache_rebuilds_when_tracker_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(12), "list")
            api.build(tp)
            self.assertEqual(api.profile(tp)["posts_count"], 12)
            fx.write_tracker(tmp, fx.make_posts(20), "list")
            self.assertEqual(api.profile(tp)["posts_count"], 20)


if __name__ == "__main__":
    unittest.main()
