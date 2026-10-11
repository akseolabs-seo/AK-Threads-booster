"""Tests for voice-corpus hygiene, layout fingerprint and marker drift.

Guards against three ways a Brand Voice drifts from the author:
- headline-only (truncated) thread rows distorting rhythm and exemplars,
- AI-assisted posts feeding the model its own style back,
- old catchphrases frozen into drafting rules after the author stopped using them,
plus a line-break layout (one paragraph per line, no blank lines) that the
blank-line paragraph splitter cannot see.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from build_compiled_memory import exemplar_eligible  # noqa: E402
from build_voice_distillation import (  # noqa: E402
    build_voice_fingerprint,
    extract_user_replies,
    layout_stats,
    load_authorship,
    marker_drift,
    post_authorship,
    text_is_complete,
    voice_corpus,
)
from evaluate_voice_fidelity import text_features  # noqa: E402


LINE_POST = "我昨天測了一個新工具，真的很猛。\n而且它連設定都幫你做好了。\n結果我一個下午就把流程跑完。\n我自己覺得這才是重點。"
BLANK_POST = "幹，離譜了。\n\n估計很多人還不知道吧？\n\n這招以前超好用。\n\n現在呢？"


def make_post(idx: int, text: str, month: int, **extra):
    post = {
        "id": f"p{idx}",
        "created_at": f"2026-{month:02d}-{(idx % 27) + 1:02d}T10:00:00+08:00",
        "text": text,
        "content_type": "single",
        "metrics": {"views": 1000 + idx, "likes": 10, "replies": 1, "shares": 1},
    }
    post.update(extra)
    return post


class TextCompletenessTests(unittest.TestCase):
    def test_headline_only_thread_is_incomplete(self):
        post = {"text": "我打破了限流牆。", "content_type": "串文（13則）"}
        self.assertFalse(text_is_complete(post))

    def test_thread_parts_list_counts(self):
        post = {"text": "短" * 30, "thread_parts": ["a", "b", "c"]}
        self.assertFalse(text_is_complete(post))
        post["text"] = "長" * 200
        self.assertTrue(text_is_complete(post))

    def test_single_post_and_explicit_flag(self):
        self.assertTrue(text_is_complete({"text": "短文", "content_type": "single"}))
        self.assertTrue(text_is_complete({"text": "短", "content_type": "串文（9則）", "text_complete": True}))


class AuthorshipTests(unittest.TestCase):
    def test_sidecar_ids_ranges_and_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracker = Path(tmp) / "threads_daily_tracker.json"
            tracker.write_text("{}", encoding="utf-8")
            (Path(tmp) / "voice_authorship.json").write_text(json.dumps({
                "assisted_ids": ["a1"],
                "self_ids": ["s1"],
                "assisted_ranges": [["2026-06-01", "2026-06-30"]],
            }), encoding="utf-8")
            auth = load_authorship(tracker)
        self.assertEqual(post_authorship({"id": "a1"}, auth), "assisted")
        self.assertEqual(post_authorship({"id": "s1", "created_at": "2026-06-10"}, auth), "self")
        self.assertEqual(post_authorship({"id": "x", "created_at": "2026-06-10T00:00:00"}, auth), "assisted")
        self.assertEqual(post_authorship({"id": "y", "created_at": "2026-07-10"}, auth), "unknown")
        self.assertEqual(post_authorship({"id": "z", "authorship": "ghost"}), "assisted")

    def test_missing_sidecar_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            auth = load_authorship(Path(tmp) / "threads_daily_tracker.json")
        self.assertIsNone(auth["source"])


class VoiceCorpusTests(unittest.TestCase):
    def test_excludes_truncated_and_assisted(self):
        posts = [make_post(i, LINE_POST, 7) for i in range(12)]
        posts.append(make_post(50, "標題而已", 7, content_type="串文（8則）"))
        posts.append(make_post(51, LINE_POST, 7, authorship="assisted"))
        corpus, hygiene = voice_corpus(posts)
        ids = {post["id"] for post in corpus}
        self.assertNotIn("p50", ids)
        self.assertNotIn("p51", ids)
        self.assertEqual(hygiene["mode"], "complete_self_or_unknown")
        self.assertEqual(hygiene["excluded_incomplete_count"], 1)
        self.assertEqual(hygiene["excluded_assisted_count"], 1)

    def test_small_corpus_falls_back(self):
        posts = [make_post(i, LINE_POST, 7) for i in range(3)]
        corpus, hygiene = voice_corpus(posts)
        self.assertEqual(len(corpus), 3)
        self.assertEqual(hygiene["mode"], "all_posts_fallback")

    def test_exemplar_bank_skips_truncated_and_assisted(self):
        posts = [make_post(i, LINE_POST, 7) for i in range(4)]
        posts.append(make_post(60, "標題", 7, content_type="串文（6則）"))
        posts.append(make_post(61, LINE_POST, 7, authorship="assisted"))
        ids = {post["id"] for post in exemplar_eligible(posts)}
        self.assertNotIn("p60", ids)
        self.assertNotIn("p61", ids)


class LayoutTests(unittest.TestCase):
    def test_line_is_paragraph_detected(self):
        layout = layout_stats([make_post(i, LINE_POST, 7) for i in range(4)])
        self.assertEqual(layout["dominant_style"], "line_is_paragraph")
        self.assertEqual(layout["blank_gap_rate_median"], 0.0)

    def test_blank_line_paragraphs_detected(self):
        layout = layout_stats([make_post(i, BLANK_POST, 7) for i in range(4)])
        self.assertEqual(layout["dominant_style"], "blank_line_paragraphs")

    def test_evaluator_sees_blank_gaps(self):
        self.assertEqual(text_features(LINE_POST)["rhythm"]["blank_gap_rate"], 0.0)
        self.assertGreater(text_features(BLANK_POST)["rhythm"]["blank_gap_rate"], 0.9)


class MarkerDriftTests(unittest.TestCase):
    def test_fading_and_rising_markers(self):
        posts = [make_post(i, BLANK_POST, 2) for i in range(10)]
        posts += [make_post(100 + i, LINE_POST, 8) for i in range(5)]
        drift = marker_drift(posts)
        status = {row["marker"]: row["status"] for row in drift["markers"]}
        self.assertEqual(status.get("幹"), "fading")
        self.assertEqual(status.get("估計"), "fading")
        self.assertEqual(status.get("而且"), "rising")
        self.assertEqual(status.get("我自己"), "rising")

    def test_insufficient_posts(self):
        self.assertEqual(marker_drift([make_post(1, LINE_POST, 7)])["status"], "insufficient_posts")

    def test_fingerprint_exposes_new_blocks(self):
        posts = [make_post(i, BLANK_POST, 2) for i in range(10)]
        posts += [make_post(100 + i, LINE_POST, 8) for i in range(5)]
        with tempfile.TemporaryDirectory() as tmp:
            tracker = Path(tmp) / "threads_daily_tracker.json"
            tracker.write_text(json.dumps({"posts": posts}, ensure_ascii=False), encoding="utf-8")
            data = build_voice_fingerprint(tracker)
        self.assertIn("corpus_hygiene", data)
        self.assertEqual(data["recent_layout"]["dominant_style"], "line_is_paragraph")
        self.assertIn("layout", data["voice_fingerprint"]["all_posts"])
        self.assertEqual(data["marker_drift"]["status"], "ok")


class MyRepliesTests(unittest.TestCase):
    def test_my_replies_list_counts_as_author_voice(self):
        post = {"my_replies": ["對啊笑死😂", {"text": "沒錯，我也這樣測"}], "comments": ["路人留言"]}
        self.assertEqual(extract_user_replies(post), ["對啊笑死😂", "沒錯，我也這樣測"])

    def test_boolean_my_replies_ignored(self):
        self.assertEqual(extract_user_replies({"my_replies": True}), [])


if __name__ == "__main__":
    unittest.main()
