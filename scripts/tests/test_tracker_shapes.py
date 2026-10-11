import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

from _post_features import tracker_posts  # noqa: E402
from build_reader_personas import build_report  # noqa: E402


class TrackerShapeTests(unittest.TestCase):
    def test_tracker_posts_accepts_array_and_index_map(self):
        posts = [{"id": "a"}, {"id": "b"}]
        self.assertEqual(tracker_posts({"posts": posts}), posts)
        self.assertEqual(tracker_posts({"posts": {"0": posts[0], "1": posts[1]}}), posts)
        self.assertEqual(tracker_posts({"posts": "invalid"}), [])

    def test_reader_distribution_accepts_legacy_index_map(self):
        tracker = {
            "account": {"handle": "@owner"},
            "posts": {
                "0": {
                    "id": "p1",
                    "text": "post",
                    "topics": ["AI"],
                    "metrics": {"views": 10, "shares": 2},
                    "comments": [
                        {"id": "c1", "user": "@reader", "text": "請問怎麼設定？"},
                        {"id": "c2", "user": "@owner", "text": "作者回覆"},
                    ],
                }
            },
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "threads_daily_tracker.json"
            path.write_text(json.dumps(tracker, ensure_ascii=False), encoding="utf-8")
            report = build_report(path)
        self.assertEqual(report["_meta"]["posts_count"], 1)
        self.assertEqual(report["_meta"]["comments_count"], 1)
        self.assertEqual(report["overall_distribution"][0]["comment_type"], "teach_me")


if __name__ == "__main__":
    unittest.main()
