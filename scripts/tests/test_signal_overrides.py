"""Tests for `scripts/build_signal_overrides.py` — per-account S-signal falsification.

Guards two paths:
  1. A planted association (posts with replies > median get ~3x views) must be
     detected as an S2 "supports" override with the right magnitude and n.
  2. A too-small corpus (< 30 posts) must short-circuit every signal to
     "insufficient" and set global_status to "insufficient".
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from build_signal_overrides import build_report  # noqa: E402


def _post(pid: str, day: int, replies: int, viewcount: int) -> dict:
    return {
        "id": pid,
        "created_at": f"2026-06-{day:02d}T09:00:00+08:00",
        "text": f"post {pid}",
        "metrics": {
            "views": viewcount,
            "likes": 100,
            "replies": replies,
            "reposts": 0,
            "shares": 0,
        },
        "topics": ["seo"],
    }


def _write_tracker(posts: list) -> Path:
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8")
    json.dump({"posts": posts, "last_updated": "2026-06-30T00:00:00+08:00"}, tmp, ensure_ascii=False)
    tmp.close()
    return Path(tmp.name)


def _signal(payload: dict, signal_id: str) -> dict:
    for row in payload["signals"]:
        if row["signal_id"] == signal_id:
            return row
    raise AssertionError(f"signal {signal_id} not found")


class PlantedAssociationTest(unittest.TestCase):
    def setUp(self) -> None:
        # 40 posts: 20 high-reply (replies=10, views=30000), 20 low-reply
        # (replies=2, views=10000). Median reply count = 6, so the split is clean
        # and the high-reply group carries 3x the median views.
        posts = []
        for i in range(20):
            posts.append(_post(f"hi_{i}", (i % 28) + 1, replies=10, viewcount=30000))
        for i in range(20):
            posts.append(_post(f"lo_{i}", (i % 28) + 1, replies=2, viewcount=10000))
        self.tracker_path = _write_tracker(posts)
        self.payload = build_report(self.tracker_path)

    def tearDown(self) -> None:
        self.tracker_path.unlink(missing_ok=True)

    def test_corpus_is_active(self) -> None:
        self.assertEqual(self.payload["_meta"]["global_status"], "active")
        self.assertEqual(self.payload["_meta"]["posts_count"], 40)

    def test_reply_signal_supports_with_magnitude(self) -> None:
        s2 = _signal(self.payload, "S2")
        self.assertEqual(s2["strength"], "supports")
        self.assertEqual(s2["n_present"], 20)
        self.assertEqual(s2["n_absent"], 20)
        self.assertEqual(s2["present_median_views"], 30000.0)
        self.assertEqual(s2["absent_median_views"], 10000.0)
        self.assertEqual(s2["magnitude"], 3.0)
        self.assertEqual(s2["n"], 40)

    def test_unmeasurable_signal_is_insufficient(self) -> None:
        # No media_type on any post -> S6 has no measurable split.
        s6 = _signal(self.payload, "S6")
        self.assertEqual(s6["strength"], "insufficient")
        # No shares/reposts on any post -> S1 present group is empty.
        s1 = _signal(self.payload, "S1")
        self.assertEqual(s1["strength"], "insufficient")


class SmallCorpusTest(unittest.TestCase):
    def setUp(self) -> None:
        posts = [_post(f"p_{i}", i + 1, replies=10 if i % 2 else 2, viewcount=30000 if i % 2 else 10000) for i in range(5)]
        self.tracker_path = _write_tracker(posts)
        self.payload = build_report(self.tracker_path)

    def tearDown(self) -> None:
        self.tracker_path.unlink(missing_ok=True)

    def test_global_status_insufficient(self) -> None:
        self.assertEqual(self.payload["_meta"]["global_status"], "insufficient")
        self.assertEqual(self.payload["_meta"]["posts_count"], 5)

    def test_every_signal_insufficient(self) -> None:
        for row in self.payload["signals"]:
            self.assertEqual(
                row["strength"], "insufficient", msg=f"{row['signal_id']} should be insufficient in a 5-post corpus"
            )
            self.assertIn("不做數值調整", row["note"])
            self.assertFalse(row["adjustment_allowed"])


if __name__ == "__main__":
    unittest.main()
