"""agent-pack, voice seed and patrol material (all on a synthetic corpus)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _voice_fixture as fx  # noqa: E402
import post_checks as P  # noqa: E402
from voice_engine import api  # noqa: E402

SEED = {
    "samples": ["欸這個我試過啦，沒想像中難喔", "先看數據再說，不要憑感覺啦", "我自己是覺得，簡單的做法最耐用欸"],
    "answers": {"opener": "直接講結論", "ending": "常用啦、喔", "never_words": "賦能、乾貨、讓我們一起", "tone": "輕鬆", "emoji": "不用"},
}


class SeedTest(unittest.TestCase):
    def test_seed_set_and_show_derives_rules_and_never_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = api.seed_set(tmp, SEED)
            self.assertTrue(out["ok"], out)
            self.assertIn("賦能", out["seed"]["never"])
            self.assertIn("啦", out["seed"]["endings"])
            self.assertEqual(api.seed_show(tmp)["seed"]["samples"], SEED["samples"])

    def test_seed_needs_three_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = api.seed_set(tmp, {"samples": ["一句"], "answers": {}})
            self.assertFalse(out["ok"])
            self.assertFalse((Path(tmp) / "voice_seed.json").exists())

    def test_under_ten_posts_uses_the_seed_instead_of_skipping_the_voice_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(4), "dict")
            api.seed_set(tmp, SEED)
            res = P.run_checks("這是一個賦能大家的好方法！！", tp, tmp)
            self.assertIsNotNone(res["voice"])
            self.assertEqual(res["voice"]["basis"], "seed")
            self.assertTrue(any(f["kind"] == "never" for f in res["voice"]["flags"]))
            self.assertNotEqual(res["voice"]["verdict"], "like")

    def test_seed_check_without_any_tracker(self):
        with tempfile.TemporaryDirectory() as tmp:
            api.seed_set(tmp, SEED)
            res = P.run_checks("我自己試過啦，沒那麼難", data_root=tmp)
            self.assertEqual(res["voice"]["basis"], "seed")

    def test_seed_respects_emoji_answer_sentence_length_and_sample_whitelist(self):
        with tempfile.TemporaryDirectory() as tmp:
            long_seed = {
                "samples": [
                    "先說結論，這套流程我們跑了三個月才把所有細節都對齊，中間踩過的坑多到可以寫一本書",
                    "每次客戶問我為什麼排名掉下來，我都先叫他打開後台看索引覆蓋率跟內部連結有沒有斷掉",
                    "與其一直改標題，不如先把整站的主題架構跟每一頁要回答的搜尋意圖重新梳一遍",
                ],
                "answers": {"opener": "先下結論", "ending": "", "never_words": "賦能", "tone": "直接", "emoji": "會"},
            }
            out = api.seed_set(tmp, long_seed)
            self.assertTrue(out["ok"], out)
            self.assertTrue(out["seed"]["uses_emoji"])
            self.assertTrue(any("偏長" in r for r in out["seed"]["rules"]), out["seed"]["rules"])
            res = P.run_checks("先說結論，這招確實有效。", data_root=tmp)
            self.assertFalse(any("先說結論" in f["message"] for f in res["voice"]["flags"]))


class AgentPackTest(unittest.TestCase):
    def test_pack_has_never_list_mind_rules_and_guardrails(self):
        with tempfile.TemporaryDirectory() as tmp:
            posts, neutrals = fx.make_move_posts(30)
            tp = fx.write_tracker(tmp, posts, "dict")
            api.write_never(tmp, ["賦能"])
            added = api.pairs_add(tp, [{"post_id": k, "neutral": v} for k, v in list(neutrals.items())[:16]])
            self.assertTrue(added["accepted"], added)
            pkg = api.agent_pack(tp)
            self.assertEqual(pkg["posts_count"], 30)
            self.assertIn("賦能", pkg["never"])
            md = pkg["markdown"]
            for needle in ("Owner Voice Bundle", "不會這樣寫", "平淡版", "不要捏造", "不代發", "賦能", "/patrol"):
                self.assertIn(needle, md, needle)
            self.assertLessEqual(len(md), 14000)

    def test_pack_works_from_seed_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            api.seed_set(tmp, SEED)
            pkg = api.agent_pack(Path(tmp) / "threads_daily_tracker.json")
            self.assertEqual(pkg["basis"], "seed")
            self.assertIn("欸這個我試過啦", pkg["markdown"])

    def test_pack_includes_layout_contract_rule_examples_and_reply_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            posts, neutrals = fx.make_move_posts(20)
            posts[0]["my_replies"] = [
                {"text": "這點我實測過，正文放外連確實會拉低停留時間，放第一則留言穩很多", "context": "有人問外連會不會限流"}
            ]
            tp = fx.write_tracker(tmp, posts, "dict")
            api.pairs_add(tp, [{"post_id": k, "neutral": v} for k, v in list(neutrals.items())[:12]])
            p1, p2 = posts[0], posts[1]
            api.rules_set(tp, [{
                "name": "口語收斂",
                "description": "把書面說法改成本人口語",
                "examples": [
                    {"post_id": p1["id"], "neutral": neutrals[p1["id"]][:10], "real": p1["text"][:10]},
                    {"post_id": p2["id"], "neutral": neutrals[p2["id"]][:10], "real": p2["text"][:10]},
                ],
            }])
            pkg = api.agent_pack(tp)
            md = pkg["markdown"]
            self.assertIn("排版契約", md)
            self.assertIn("我的真實回覆範例", md)
            self.assertIn("放第一則留言穩很多", md)
            self.assertIn("平淡：", md)

    def test_cli_writes_md_and_json(self):
        env = dict(os.environ, PYTHONIOENCODING="cp950")
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(20), "dict")
            for fmt, name in (("md", "p.md"), ("json", "p.json")):
                out = Path(tmp) / name
                r = subprocess.run([sys.executable, str(SCRIPTS / "voice.py"), "--tracker", str(tp), "agent-pack",
                                    "--format", fmt, "--out", str(out)], capture_output=True, env=env, timeout=240)
                self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
                body = out.read_text(encoding="utf-8")
                if fmt == "json":
                    self.assertIn("pairs", json.loads(body))
                else:
                    self.assertTrue(body.startswith("# Owner Voice Bundle"))


class PatrolTest(unittest.TestCase):
    def test_same_circle_target_scores_higher_than_unrelated_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(30), "dict")
            near = api.patrol(tp, "排名跟關鍵字索引最近掉很多，爬蟲外連流量都要看")
            far = api.patrol(tp, "今天股市大跌，匯率和房貸利率讓人睡不著，投資組合要調整")
            self.assertIn(near["level"], ("in", "edge"))
            self.assertEqual(far["level"], "out")
            self.assertGreater(near["score"], far["score"])
            self.assertTrue(near["evidence"], "real posts to ground a reply")

    def test_case_insensitive_topic_match_classifies_short_post_as_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            posts = fx.make_posts(20)
            for p in posts:
                p["topics"] = ["SEO"]
            tp = fx.write_tracker(tmp, posts, "dict")
            res = api.patrol(tp, "請問做 seo 的時候，索引掉很快要怎麼排查排名？")
            self.assertEqual(res["level"], "in")
            self.assertIn("SEO", res["topics"])

    def test_unknown_without_enough_posts(self):
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(3), "dict")
            self.assertEqual(api.patrol(tp, "任何文字")["level"], "unknown")


if __name__ == "__main__":
    unittest.main()
