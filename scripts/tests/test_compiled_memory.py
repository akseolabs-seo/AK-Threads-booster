import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

import build_compiled_memory as memory  # noqa: E402
import build_voice_distillation as voice  # noqa: E402


class ExemplarBankStrataTest(unittest.TestCase):
    def test_recent_full_posts_survive_old_top_posts(self):
        now = datetime.now(timezone.utc)
        posts = []
        for index in range(30):
            recent = index >= 25
            posts.append({
                "id": f"p{index}",
                "created_at": (now - timedelta(days=29 - index)).isoformat(),
                "text": f"FULL_TEXT_{index}_" + ("近期內容" if recent else "歷史內容"),
                "metrics": {"views": 10 if recent else 100000 - index},
            })

        meta = {
            "generated_at": "2026-07-11T00:00:00Z",
            "source_tracker_hash": "x",
            "posts_count": len(posts),
            "confidence_level": "Strong",
            "coverage_notes": "fixture",
        }
        rendered = memory.render_exemplar_bank(meta, posts, limit=20)
        for index in range(25, 30):
            self.assertIn(f"FULL_TEXT_{index}_近期內容", rendered)

    def test_shared_engagement_score_and_non_text_field(self):
        posts = [
            {"id": "likes", "caption": "caption voice", "metrics": {"views": 10, "likes": 1000}},
            {"id": "views", "text": "plain text", "metrics": {"views": 1000, "likes": 0}},
        ]
        self.assertEqual(memory.post_score(posts[0]), voice.engagement_score(posts[0]))
        self.assertGreater(memory.post_score(posts[0]), memory.post_score(posts[1]))
        rendered = memory.render_exemplar_bank({
            "generated_at": "2026-07-11T00:00:00Z",
            "source_tracker_hash": "x",
            "posts_count": 2,
            "confidence_level": "Weak",
            "coverage_notes": "fixture",
        }, posts, limit=2)
        self.assertIn("caption voice", rendered)

    def test_exemplar_index_keeps_all_topics_for_targeted_selection(self):
        posts = [
            {"id": "old-top", "text": "old", "topics": ["seo"], "metrics": {"views": 9999}, "created_at": "2025-01-01T00:00:00Z"},
            {"id": "niche", "content": "rare topic full text", "topics": ["radio"], "content_type": "field-note", "metrics": {"views": 2}, "created_at": "2026-01-01T00:00:00Z"},
        ]
        meta = {"generated_at": "x", "source_tracker_hash": "x", "posts_count": 2, "confidence_level": "Weak", "coverage_notes": "fixture"}
        index = memory.render_exemplar_index(meta, posts)
        self.assertIn('"id": "niche"', index)
        self.assertIn('"semantic_cluster": "radio"', index)
        self.assertIn('"voice_register": "field-note"', index)
        self.assertIn('"full_text_length": 20', index)


class DecisionLayerProjectionTest(unittest.TestCase):
    def test_decision_hypothesis_is_projected_into_compiled_post_index(self):
        post = {
            "id": "planned-1",
            "text": "一個可獨立理解的觀點。",
            "decision_hypothesis": {
                "objective": "qualified replies",
                "target_reader_context": "第一次看到我的陌生讀者",
                "proposition": "把機制說清楚",
                "semantic_neighborhood": ["機制", "案例", "結果"],
                "distribution_hypothesis": "semantic fit",
                "evidence_label": "operational_inference",
                "primary_action": "substantive reply",
                "stage_bottleneck": "action",
                "slate_role": "original discovery",
                "test_variable": "case-first opener",
                "measurement_window": "24h",
                "private_note": "must not enter the compiled contract",
            },
        }
        row = memory.post_feature_row(post)
        self.assertEqual(row["decision_hypothesis"]["stage_bottleneck"], "action")
        self.assertEqual(row["decision_hypothesis"]["semantic_neighborhood"], ["機制", "案例", "結果"])
        self.assertNotIn("private_note", row["decision_hypothesis"])

    def test_next_move_queue_exposes_stage_and_test_contract(self):
        meta = {
            "generated_at": "x",
            "source_tracker_hash": "x",
            "posts_count": 0,
            "confidence_level": "Directional",
            "coverage_notes": "fixture",
        }
        rendered = memory.render_next_move_queue(meta, [])
        self.assertIn("Stage Hypothesis:", rendered)
        self.assertIn("Distribution Hypothesis:", rendered)
        self.assertIn("Primary Action:", rendered)
        self.assertIn("Test Variable:", rendered)


if __name__ == "__main__":
    unittest.main()
