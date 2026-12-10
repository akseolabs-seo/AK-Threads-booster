"""3.0 checks: external links, topic tags, opening focus, reply (patrol) mode."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import post_checks as P  # noqa: E402


def kinds(res):
    return [f["kind"] for f in res["flags"]]


class ExternalLinkTest(unittest.TestCase):
    def test_external_link_in_body_warns_and_suggests_first_comment(self):
        res = P.run_checks("整理了一份清單\n\nhttps://example.com/guide", data_root=Path(__file__).parent)
        hit = [f for f in res["flags"] if f["kind"] == "external_link"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["severity"], "warn")
        self.assertIn("第一則留言", hit[0]["message"])
        self.assertEqual(res["text_without_links"], "整理了一份清單")
        self.assertEqual(res["first_comment"], "https://example.com/guide")

    def test_bare_domain_is_a_link_but_threads_links_are_not(self):
        self.assertIn("external_link", kinds(P.run_checks("看 akseo.com 就知道", data_root=Path(__file__).parent)))
        self.assertNotIn("external_link", kinds(P.run_checks("https://www.threads.com/@a/post/x", data_root=Path(__file__).parent)))
        self.assertNotIn("external_link", kinds(P.run_checks("沒有任何連結", data_root=Path(__file__).parent)))


class TagTest(unittest.TestCase):
    def test_one_topic_tag_is_fine_but_a_row_of_hashtags_warns(self):
        self.assertNotIn("tag_count", kinds(P.run_checks("今天聊 #SEO", data_root=Path(__file__).parent)))
        res = P.run_checks("今天聊 #SEO #行銷 #流量", data_root=Path(__file__).parent)
        self.assertIn("tag_count", kinds(res))


class OpeningFocusTest(unittest.TestCase):
    def test_a_long_unfocused_opening_is_flagged(self):
        long = "我" * 60 + "。" + "你" * 60 + "。\n結尾。"
        self.assertIn("opening_focus", kinds(P.run_checks(long, data_root=Path(__file__).parent)))
        self.assertNotIn("opening_focus", kinds(P.run_checks("先說結論。\nSEO 沒死。\n後面再談。", data_root=Path(__file__).parent)))


class ReplyModeTest(unittest.TestCase):
    def test_low_effort_replies_are_errors(self):
        for text in ("推", "同意！", "學習了", "太讚了，受益良多", "+1"):
            res = P.run_checks(text, data_root=Path(__file__).parent, reply=True)
            self.assertIn("low_effort_reply", kinds(res), text)

    def test_a_substantive_reply_passes_and_is_not_flagged_as_post(self):
        text = "我自己在客戶站上試過一次，改了內部連結之後索引從兩週縮到三天，不過這只對舊站有效，新站我沒看到差別。"
        res = P.run_checks(text, data_root=Path(__file__).parent, reply=True)
        self.assertNotIn("low_effort_reply", kinds(res))
        self.assertNotIn("opening_focus", kinds(res))


if __name__ == "__main__":
    unittest.main()
