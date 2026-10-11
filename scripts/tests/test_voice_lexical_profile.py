import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

import build_voice_distillation as voice  # noqa: E402


def post(pid, text, topic, content_type="note", views=100):
    return {
        "id": pid,
        "text": text,
        "topics": [topic],
        "content_type": content_type,
        "metrics": {"views": views},
        "created_at": f"2026-0{1 + (int(pid[1:]) % 6)}-01T00:00:00Z",
    }


class CrossTopicLexiconTest(unittest.TestCase):
    def setUp(self):
        self.posts = [
            post("p1", "其實 SEO 排名優化真的不難啦。", "seo"),
            post("p2", "其實 API 串接真的不難啦。", "api"),
            post("p3", "其實寫 Threads 真的不難啦。", "threads"),
            post("p4", "SEO 排名優化要先看索引。", "seo"),
            post("p5", "SEO 排名優化還要看內鏈。", "seo"),
            post("p6", "SEO 排名優化最後看內容。", "seo"),
        ]

    def test_cross_topic_habit_is_not_domain_term(self):
        rows = {row["surface"]: row for row in voice.lexical_phrase_profiles(self.posts, limit=100)}
        self.assertNotEqual(rows["其實"]["kind"], "domain_term")
        self.assertGreaterEqual(rows["其實"]["topic_cluster_count"], 3)

    def test_topic_concentrated_phrase_is_domain_term(self):
        rows = {row["surface"]: row for row in voice.lexical_phrase_profiles(self.posts, limit=100)}
        self.assertEqual(rows["排名優化"]["kind"], "domain_term")
        self.assertTrue(rows["排名優化"]["source_ids"])

    def test_cross_topic_content_word_is_not_promoted_to_voice(self):
        posts = [
            post("p1", "內容要有證據。", "seo"),
            post("p2", "內容要能執行。", "api"),
            post("p3", "內容不要太長。", "threads"),
        ]
        rows = {row["surface"]: row for row in voice.lexical_phrase_profiles(posts, limit=100)}
        self.assertEqual(rows["內容"]["kind"], "unverified_phrase")


class EndingAndEnglishTest(unittest.TestCase):
    def test_clause_denominator_and_multi_character_ending(self):
        stats = voice.particle_stats([{"id": "p1", "text": "可以啦，真的欸，這樣而已。"}])
        rows = {row["particle"]: row for row in stats["particles"]}
        self.assertEqual(stats["total_clauses"], 3)
        self.assertAlmostEqual(rows["啦"]["per_100_clauses"], 33.33, places=2)
        self.assertIn("而已", rows)

    def test_english_terms_casefold_and_keep_preferred_surface(self):
        rows = voice.embedded_english_terms([
            {"id": "p1", "text": "中文 SEO seo Seo SEO 測試"},
            {"id": "p2", "text": "我還是寫 SEO"},
        ])
        seo = next(row for row in rows if row["canonical"] == "seo")
        self.assertEqual(seo["count"], 5)
        self.assertEqual(seo["term"], "SEO")
        self.assertEqual(seo["df"], 2)


class CorrectionMemoryTest(unittest.TestCase):
    def test_invalid_skipped_repeated_candidate_and_confirmed_hard(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice_corrections.jsonl"
            rows = [
                {"ts": "1", "rejected_text": "因此我們可以", "preferred_text": "所以就", "user_signal": "不像我"},
                {"ts": "2", "rejected_text": "因此我們可以", "preferred_text": "所以就", "user_signal": "我不會這樣寫"},
                {"ts": "3", "rejected_text": "總而言之", "preferred_text": "就這樣", "user_signal": "這才像我", "confirmed": True},
            ]
            content = "not-json\n" + "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
            path.write_text(content, encoding="utf-8")
            result = voice.load_voice_corrections(path)
        self.assertEqual(result["invalid_count"], 1)
        self.assertEqual(result["entries"][0]["status"], "candidate")
        self.assertEqual(result["entries"][1]["status"], "candidate")
        self.assertEqual(result["entries"][2]["status"], "confirmed")

    def test_generation_feedback_needs_three_explicit_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice_generation_feedback.jsonl"
            rows = [
                {"exemplar_ids": ["good"], "outcome": "accepted"},
                {"exemplar_ids": ["good"], "outcome": "accepted"},
                {"exemplar_ids": ["bad"], "outcome": "rejected"},
                {"exemplar_ids": ["bad"], "outcome": "rejected"},
            ]
            path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
            first = voice.load_generation_feedback(path)
            self.assertTrue(all(row["status"] == "insufficient" for row in first["exemplars"]))
            with path.open("a", encoding="utf-8") as handle:
                handle.write("\n" + json.dumps({"exemplar_ids": ["good"], "outcome": "accepted"}))
                handle.write("\n" + json.dumps({"exemplar_ids": ["bad"], "outcome": "rejected"}))
            second = {row["id"]: row for row in voice.load_generation_feedback(path)["exemplars"]}
            self.assertEqual(second["good"]["status"], "useful")
            self.assertEqual(second["bad"]["status"], "avoid")


class RuntimePackTest(unittest.TestCase):
    def test_runtime_pack_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tracker = root / "threads_daily_tracker.json"
            tracker.write_text(json.dumps({"posts": [
                post(f"p{i}", f"其實第{i}篇內容啦。", "seo" if i % 2 else "ai", views=100 + i)
                for i in range(1, 13)
            ]}, ensure_ascii=False), encoding="utf-8")
            out = root / "compiled"
            voice.write_outputs(tracker, out)
            pack = out / "voice_runtime_pack.md"
            self.assertTrue(pack.exists())
            self.assertLessEqual(pack.stat().st_size, 8192)

    def test_thread_count_variants_share_one_register(self):
        posts = [
            post("p1", "其實第一篇啦。", "seo", content_type="串文（2則）"),
            post("p2", "其實第二篇啦。", "api", content_type="串文（3則）"),
            post("p3", "其實第三篇啦。", "threads", content_type="串文（6則）"),
        ]
        registers = voice.register_profiles(posts)
        self.assertEqual(len(registers), 1)
        self.assertEqual(registers[0]["register"], "thread")
        self.assertEqual(registers[0]["post_count"], 3)


if __name__ == "__main__":
    unittest.main()
