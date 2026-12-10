import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from voice_engine import api, learn  # noqa: E402
import _voice_fixture as fx  # noqa: E402

START, END = learn.START, learn.END


class DiffTest(unittest.TestCase):
    def test_diff_at_phrase_granularity(self):
        d = learn.diff_texts("其實我覺得這個方法很不錯，然而成本偏高。", "其實我認為這個方法很不錯，成本偏高。")
        self.assertIn({"from": "覺得", "to": "認為"}, d["replaced"])
        self.assertEqual(d["removed"], ["然而"])
        self.assertEqual(d["added"], [])
        self.assertTrue(0 < d["similarity"] < 1)

    def test_ops_under_two_characters_are_dropped(self):
        d = learn.diff_texts("今天天氣很好。", "今天天氣很好啊。")
        self.assertEqual((d["removed"], d["added"], d["replaced"]), ([], [], []))

    def test_identical_texts(self):
        d = learn.diff_texts("一樣的內容在這裡。", "一樣的內容在這裡。")
        self.assertEqual(d["similarity"], 1.0)
        self.assertEqual(d["removed"] + d["added"], [])


class LearnTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.posts = fx.make_posts(30)
        self.tracker = fx.write_tracker(self.root, self.posts, "dict")

    def tearDown(self):
        self.tmp.cleanup()

    def test_explicit_learn_creates_file_and_takes_effect_immediately(self):
        draft = "說真的，這件事值得注意的是索引。然而我們先放一邊啦。"
        final = "說真的，這件事先看索引。我們先放一邊啦。"
        out = api.learn(self.tracker, self.root, draft, final)
        self.assertEqual(out["new_edits"], 1)
        text = (self.root / "brand_voice.md").read_text(encoding="utf-8")
        for h in ("## 我的補充", "## 我不會這樣寫", "## 學到的偏好"):
            self.assertIn(h, text)
        block = text[text.index(START):text.index(END)]
        self.assertIn("你刪掉過「然而」", block)
        self.assertIn("1 次", block)
        edits = [json.loads(l) for l in (self.root / "voice_edits.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(edits[0]["origin"], "explicit")
        self.assertIn("然而", edits[0]["removed"][0] + "".join(edits[0]["removed"]))
        # a single edit already shows up in the next check
        res = api.check(self.tracker, "說真的，然而這件事先放一邊啦。")
        hits = [f for f in res["flags"] if f["kind"] == "learned_removed"]
        self.assertTrue(hits)
        a, b = hits[0]["span"]
        self.assertEqual("說真的，然而這件事先放一邊啦。"[a:b], "然而")

    def test_repeated_removal_counts_up_and_user_sections_survive(self):
        api.learn(self.tracker, self.root, "第一句話在這裡。然而第二句。", "第一句話在這裡。第二句。")
        path = self.root / "brand_voice.md"
        text = path.read_text(encoding="utf-8")
        text = text.replace("（寫下你想讓每篇草稿都遵守的事。這一區只有你會改。）", "我的手寫備註：不要用驚嘆號。")
        text = text.replace("（一行一個，例如：- 不是…而是）", "- 賦能\n- 不是…而是")
        path.write_text(text, encoding="utf-8")
        api.learn(self.tracker, self.root, "另一篇的開頭。然而結尾不同。", "另一篇的開頭。結尾不同。")
        after = path.read_text(encoding="utf-8")
        self.assertIn("我的手寫備註：不要用驚嘆號。", after)
        self.assertIn("- 賦能", after)
        self.assertIn("你刪掉過「然而」（2 次）", after)
        before_block, after_block = text.split(START)[0], after.split(START)[0]
        self.assertEqual(before_block, after_block)  # nothing outside the learned block changed
        self.assertEqual(api.read_voice_file(self.root)["never"], ["賦能", "不是…而是"])
        self.assertTrue(list(self.root.glob("brand_voice.md.bak-*")))  # backed up before rewrite

    def test_legacy_manual_refinements_are_migrated_verbatim(self):
        legacy = ("# Brand Voice\n\n## 舊的分析\n很長的舊分析。\n\n"
                  "## Manual Refinements (user-edited)\n- 我不用「然後呢」\n- 句尾偶爾用「啦」\n\n## 別的章節\n其他。\n")
        (self.root / "brand_voice.md").write_text(legacy, encoding="utf-8")
        self.assertTrue(api.read_voice_file(self.root)["legacy"])
        api.learn(self.tracker, self.root, "草稿裡有這個詞啊。", "草稿裡有這個詞啊。")
        new = (self.root / "brand_voice.md").read_text(encoding="utf-8")
        self.assertIn("## 我的補充\n\n- 我不用「然後呢」\n- 句尾偶爾用「啦」", new)
        self.assertNotIn("Manual Refinements", new)
        self.assertIn(START, new)
        backups = list(self.root.glob("brand_voice.md.bak-*"))
        self.assertTrue(backups)
        self.assertIn("很長的舊分析", backups[0].read_text(encoding="utf-8"))

    def test_log_draft_and_match_to_published_post(self):
        draft_text = "說真的，今天想聊聊排名這件事。然而我先說結論：別急著動。後面再補細節。"
        did = api.log_draft(self.root, {"brief": "排名", "format": "single", "text": draft_text, "exemplar_ids": ["syn001"],
                                        "source": "draft", "ts": "2026-03-01T00:00:00+00:00"})
        rows = [json.loads(l) for l in (self.root / "voice_drafts.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rows[0]["id"], did)
        self.assertEqual(rows[0]["exemplar_ids"], ["syn001"])
        posts = fx.make_posts(30)
        posts.append({"id": "published1", "text": "說真的，今天想聊聊排名這件事。我先說結論：別急著動。後面再補細節。",
                      "created_at": "2026-03-05T00:00:00+00:00", "content_type": "single"})
        posts.append({"id": "unrelated", "text": "完全無關的另一則貼文，講的是早餐和咖啡的日常。",
                      "created_at": "2026-03-06T00:00:00+00:00"})
        tp = fx.write_tracker(self.root, posts, "dict")
        out = api.learn(tp, self.root)
        self.assertEqual(out["new_edits"], 1)
        self.assertEqual(out["edits"][0]["post_id"], "published1")
        self.assertEqual(out["edits"][0]["draft_id"], did)
        self.assertEqual(out["edits"][0]["origin"], "matched")
        self.assertIn("然而", out["edits"][0]["removed"])
        again = api.learn(tp, self.root)  # already paired: no duplicate
        self.assertEqual(again["new_edits"], 0)
        self.assertEqual(len((self.root / "voice_edits.jsonl").read_text(encoding="utf-8").splitlines()), 1)

    def test_draft_published_before_it_was_logged_is_not_matched(self):
        api.log_draft(self.root, {"text": "說真的，今天想聊聊排名這件事。然而先說結論。", "ts": "2026-12-01T00:00:00+00:00"})
        posts = fx.make_posts(30)
        posts.append({"id": "early", "text": "說真的，今天想聊聊排名這件事。先說結論。", "created_at": "2026-02-01T00:00:00+00:00"})
        tp = fx.write_tracker(self.root, posts, "list")
        self.assertEqual(api.learn(tp, self.root)["new_edits"], 0)

    def test_replacements_are_recorded(self):
        api.learn(self.tracker, self.root, "我覺得這樣做比較穩。", "我認為這樣做比較穩。")
        lines = api.read_voice_file(self.root)["learned"]
        self.assertTrue(any("「覺得」→「認為」" in l for l in lines), lines)

    def test_write_never_roundtrip_and_legacy_corrections_are_read(self):
        res = api.write_never(self.root, ["說白了就是", "- 賦能", "說白了就是"])
        self.assertEqual(res["never"], ["說白了就是", "賦能"])
        self.assertEqual(api.read_voice_file(self.root)["never"], ["說白了就是", "賦能"])
        (self.root / "voice_corrections.jsonl").write_text(
            json.dumps({"rejected_text": "這個很重要所以請注意。", "preferred_text": "這個很重要。", "user_signal": "不像我"}, ensure_ascii=False) + "\n",
            encoding="utf-8")
        edits = learn.read_edits(self.root)
        self.assertEqual(edits[0]["origin"], "legacy")
        self.assertFalse((self.root / "voice_edits.jsonl").exists())  # legacy file is read, never written


if __name__ == "__main__":
    unittest.main()
