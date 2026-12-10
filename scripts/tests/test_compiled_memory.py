import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

import build_compiled_memory as memory  # noqa: E402
from _post_features import engagement_score  # noqa: E402


class SharedEngagementTest(unittest.TestCase):
    def test_shared_engagement_score_and_non_text_field(self):
        posts = [
            {"id": "likes", "caption": "caption voice", "metrics": {"views": 10, "likes": 1000}},
            {"id": "views", "text": "plain text", "metrics": {"views": 1000, "likes": 0}},
        ]
        self.assertEqual(memory.post_score(posts[0]), engagement_score(posts[0]))
        self.assertGreater(memory.post_score(posts[0]), memory.post_score(posts[1]))


class WriteOutputsUsesVoiceEngineTest(unittest.TestCase):
    def test_write_outputs_builds_voice_engine_cache_and_drops_exemplar_files(self):
        posts = {str(i): {"id": f"p{i}", "text": f"這是第 {i} 篇貼文，其實我覺得工具只是工具。\n\n先做再說。", "topics": ["AI"],
                          "created_at": f"2026-01-{i + 1:02d}T00:00:00Z", "metrics": {"views": 10 + i}}
                 for i in range(8)}
        with tempfile.TemporaryDirectory() as tmp:
            tracker = Path(tmp) / "threads_daily_tracker.json"
            tracker.write_text(json.dumps({"account": {"handle": "@t"}, "posts": posts}, ensure_ascii=False), encoding="utf-8")
            out = Path(tmp) / "compiled"
            memory.write_outputs(tracker, out)
            for name in ("corpus.jsonl", "profile.json", "profile.md", "manifest.json"):
                self.assertTrue((out / "voice" / name).exists(), name)
            self.assertTrue((out / "account_wiki.md").exists())
            summary = json.loads((out / "audience_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["coverage"]["reader_comments"], 0)
            self.assertFalse((out / "reader_personas.json").exists())
            self.assertFalse((out / "exemplar_bank.md").exists())
            self.assertFalse((out / "voice_fingerprint.json").exists())
            manifest = json.loads((out / "voice" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["posts_count"], 8)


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
