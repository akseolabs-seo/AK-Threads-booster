import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

import build_reader_personas as reader  # noqa: E402


class AuthorIdentityTest(unittest.TestCase):
    def test_recurring_reader_is_not_guessed_as_author(self):
        tracker = {"posts": [
            {"id": f"p{i}", "comments": [{"user": "loyal_reader", "text": "同意"}]}
            for i in range(3)
        ]}
        self.assertEqual(len(reader.all_comment_records(tracker)), 3)

    def test_explicit_account_handle_is_excluded(self):
        tracker = {
            "account": {"handle": "owner"},
            "posts": [{"id": "p1", "comments": [
                {"user": "owner", "text": "作者"},
                {"user": "reader", "text": "讀者"},
            ]}],
        }
        self.assertEqual([r["user"] for r in reader.all_comment_records(tracker)], ["reader"])


class ClassificationTest(unittest.TestCase):
    def test_but_agreement_is_not_skepticism(self):
        self.assertNotEqual(reader.classify_comment("但我超同意，這招真的有用"), "skepticism")

    def test_rhetorical_question_is_not_automatically_teach_me(self):
        text = "所以經營個人品牌不只是行銷面的事，也影響 SEO？這個觀點很新"
        self.assertEqual(reader.classify_comment(text), "agreement")


class ConfidenceTest(unittest.TestCase):
    def test_many_comments_from_one_post_are_directional(self):
        self.assertEqual(reader.confidence_for_evidence(20, 1), "Directional")

    def test_topic_requires_more_than_one_source_post(self):
        records = [
            {"post_id": "p1", "post_topics": ["seo"], "text": "同意", "comment_id": f"c{i}", "likes": 0}
            for i in range(4)
        ]
        self.assertEqual(reader.build_by_topic(records), [])


if __name__ == "__main__":
    unittest.main()
