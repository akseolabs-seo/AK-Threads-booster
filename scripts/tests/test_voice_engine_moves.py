import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from voice_engine import moves as M  # noqa: E402
from voice_engine.profile import VoiceModel  # noqa: E402
from voice_engine import corpus  # noqa: E402
import _voice_fixture as fx  # noqa: E402

TH = dict(M.DEFAULT_THRESHOLDS)


def has(text, move, th=TH):
    return move in M.detect_all(text, th)


class MoveDetectorTest(unittest.TestCase):
    def test_openers_zh_and_en(self):
        self.assertTrue(has("為什麼大家都這樣？因為沒人檢查。", "open_question"))
        self.assertTrue(has("Why does this keep happening? Because nobody checks.", "open_question"))
        self.assertTrue(has("为什么会这样?因为没人检查。", "open_question"))
        self.assertFalse(has("這件事很重要。", "open_question"))
        self.assertTrue(has("這件事很重要。", "open_claim"))
        self.assertTrue(has("Most advice here is wrong.", "open_claim"))
        self.assertTrue(has("昨天我又試了一次。", "open_scene"))
        self.assertTrue(has("Yesterday I tried it again.", "open_scene"))
        self.assertTrue(has("3 個原因讓我放棄。", "open_number"))
        self.assertTrue(has("3 reasons I gave up.", "open_number"))
        self.assertFalse(has("1. 先做這個\n2. 再做那個", "open_number"))
        self.assertTrue(has("「別急」這句話我聽過很多次。", "open_quote"))
        self.assertTrue(has("\"Don't rush\" is what they always say.", "open_quote"))
        self.assertTrue(has("你一定遇過這種事。", "open_address"))
        self.assertTrue(has("You have probably seen this.", "open_address"))
        for t in ("為什麼會這樣？", "這件事很重要。", "Yesterday it rained."):
            self.assertEqual(sum(1 for m in M.detect_all(t, TH) if m.startswith("open_")), 1)

    def test_question_answer_and_mid_question(self):
        self.assertTrue(has("為什麼會這樣？因為沒人檢查。", "question_answer"))
        self.assertTrue(has("Why? Because nobody checks.", "question_answer"))
        self.assertFalse(has("沒人檢查。為什麼會這樣？", "question_answer"))
        self.assertTrue(has("我說了一件事。為什麼這樣？我不知道。結束了。", "mid_question"))
        self.assertFalse(has("為什麼會這樣？因為沒人檢查。", "mid_question"))
        self.assertFalse(has("Nobody checks. Why is that?", "mid_question"))

    def test_standalone_short_line(self):
        long_line = "這個做法其實很多人都在用，只是沒有人講明白為什麼它有效。"
        self.assertTrue(has(long_line + "\n\n沒用。", "short_line"))
        self.assertFalse(has(long_line, "short_line"))
        self.assertFalse(has(long_line + "\n\n這個結論跟前面的說法其實也差不多。", "short_line"))
        en = "Most people keep repeating the same advice about rankings without testing it.\n\nIt fails."
        self.assertTrue(has(en, "short_line", dict(TH, short_line=24)))
        self.assertFalse(has("1. one\n2. two\n" + long_line, "short_line"))

    def test_lists(self):
        self.assertTrue(has("重點：\n1. 先看流量\n2. 再看排名", "numbered_list"))
        self.assertTrue(has("一、先看流量\n二、再看排名", "numbered_list"))
        self.assertTrue(has("1) one\n2) two", "numbered_list"))
        self.assertFalse(has("只有 1.5 倍的差距", "numbered_list"))
        self.assertFalse(has("1. 只有一項\n然後是一段普通的文字", "numbered_list"))
        self.assertTrue(has("- 先看流量\n- 再看排名", "bullet_list"))
        self.assertTrue(has("✅ 先看流量\n✅ 再看排名", "bullet_list"))
        self.assertFalse(has("- 只有一項\n其他文字", "bullet_list"))
        self.assertFalse(has("沒有 - 符號開頭的行", "bullet_list"))

    def test_punctuation_moves(self):
        self.assertTrue(has("我想一想……還是算了", "ellipsis"))
        self.assertTrue(has("I thought... never mind", "ellipsis"))
        self.assertFalse(has("我想一想。還是算了", "ellipsis"))
        self.assertTrue(has("重點是：先做再說", "colon_lead"))
        self.assertTrue(has("Here is the thing: do it first", "colon_lead"))
        self.assertFalse(has("10:30 開會，網址 https://example.com/a", "colon_lead"))
        self.assertTrue(has("這個做法（雖然很少人用）其實有效", "aside"))
        self.assertTrue(has("This works (rarely used) in practice", "aside"))
        self.assertFalse(has("第 (1) 點與 (2024) 年", "aside"))
        self.assertTrue(has("這就是所謂的「斷點」問題", "quoted_term"))
        self.assertTrue(has("This is the \"cold start\" problem", "quoted_term"))
        self.assertFalse(has("這是一般的句子", "quoted_term"))

    def test_emoji_hashtag_link(self):
        self.assertTrue(has("好用 🔥", "emoji"))
        self.assertFalse(has("好用", "emoji"))
        self.assertTrue(has("今天的心得 #筆記", "hashtag"))
        self.assertTrue(has("Notes for today #seo", "hashtag"))
        self.assertFalse(has("排名第 #1 而已", "hashtag"))
        self.assertTrue(has("看這裡\nhttps://example.com/a", "link_line"))
        self.assertFalse(has("看這裡 https://example.com/a 然後繼續", "link_line"))

    def test_reader_address_and_stance_position(self):
        self.assertTrue(has("你可以試試看", "address_reader"))
        self.assertTrue(has("You can try it", "address_reader"))
        self.assertFalse(has("這可以試試看", "address_reader"))
        self.assertTrue(has("我覺得這件事很簡單，不需要想太多。後面還有很多話要補充說明一下。", "stance_early"))
        self.assertTrue(has("I think this is simple and short.", "stance_early"))
        late = "這個做法已經有很多人討論過，結論大致相同，沒有新的資訊可以補充，直到最後。我自己的看法是不用。"
        self.assertTrue(has(late, "stance_late"))
        self.assertFalse(has(late, "stance_early"))
        self.assertFalse(has("這個做法沒有人討論", "stance_early"))

    def test_closers(self):
        self.assertTrue(has("先講結論。\n你覺得呢？", "close_question"))
        self.assertTrue(has("The point is clear. What do you think?", "close_question"))
        self.assertTrue(has("先講結論。\n有想法歡迎留言告訴我。", "close_cta"))
        self.assertTrue(has("That is all. Follow me for more.", "close_cta"))
        self.assertTrue(has("完整說明在這裡\nhttps://example.com/a", "close_link"))
        self.assertTrue(has("事情是這樣，後來我想了很久很久……", "close_open"))
        self.assertTrue(has("這個做法其實很多人都在用，只是沒人講明白原因。\n\n沒用。", "close_verdict"))
        self.assertFalse(has("這個做法其實很多人都在用，只是沒人講明白原因。", "close_verdict"))
        # trailing hashtags are decoration, not the closing move
        self.assertTrue(has("先講結論。\n你覺得呢？\n#筆記", "close_question"))
        for t in ("先講結論。\n你覺得呢？", "Done. Follow me.", "普通的句子。"):
            self.assertLessEqual(sum(1 for m in M.detect_all(t, TH) if m.startswith("close_")), 1)

    def test_layout_and_length_contrast(self):
        self.assertTrue(has("第一段。\n\n第二段。\n\n第三段。", "layout_spaced"))
        self.assertTrue(has("第一句。第二句接著說。第三句也是。", "layout_dense"))
        self.assertFalse(has("1. 一\n2. 二\n3. 三", "layout_dense"))
        zh = "不行。這個方案在三個月的實測裡面不管怎麼調整參數都沒有辦法達到預期的效果。"
        self.assertTrue(has(zh, "length_contrast"))
        self.assertFalse(has("這個方案在三個月的實測裡面不管怎麼調整參數都沒有辦法達到預期的效果。另外一個方案也是一樣。", "length_contrast"))
        en = "No. " + "The plan never reached the expected result however much we tuned every single parameter."
        self.assertTrue(has(en, "length_contrast", dict(TH, short_sentence=10, long_sentence=50)))

    def test_spans_point_at_the_moves(self):
        t = "為什麼會這樣？因為沒人檢查。\n\n結論\n1. 先看\n2. 再看"
        found = M.detect_all(t, TH)
        a, b = found["numbered_list"][0]
        self.assertTrue(t[a:b].startswith("1. 先看") and t[a:b].endswith("再看"))
        a, b = found["open_question"][0]
        self.assertEqual(t[a:b], "為什麼會這樣")

    def test_empty_and_whitespace_text(self):
        self.assertEqual(M.detect_all("", TH), {})
        self.assertEqual(M.detect_all("  \n\n ", TH), {})

    def test_detectors_carry_no_topic_or_author_vocabulary(self):
        src = (SCRIPTS_DIR / "voice_engine" / "moves.py").read_text(encoding="utf-8")
        words = {w for ws in list(fx.TOPICS.values()) + list(fx.MOVE_TOPICS.values()) for w in ws}
        words |= {"說真的", "反正我"}
        self.assertEqual([w for w in words if w in src], [])


class ThresholdAndProfileTest(unittest.TestCase):
    def test_short_line_threshold_comes_from_the_author_and_is_bounded(self):
        terse = ["短短一行。\n\n另一行很短。"] * 20
        wordy = ["這是一行寫得非常非常長而且沒有打算停下來的句子需要很多字才行。\n\n第二行同樣也寫得很長很長很長很長。"] * 20
        t1, t2 = M.fit_thresholds(terse), M.fit_thresholds(wordy)
        self.assertEqual(t2["short_line"], 16)  # upper bound
        self.assertGreaterEqual(t1["short_line"], 4)
        self.assertLess(t1["short_line"], t2["short_line"])

    def test_latin_text_scales_the_bounds(self):
        en = ["Short line here.\n\nAnother fairly short one."] * 20
        self.assertGreater(M.fit_thresholds(en)["scale"], 1.0)
        self.assertEqual(M.fit_thresholds([]), M.DEFAULT_THRESHOLDS)

    def test_base_rates_per_register_with_real_examples(self):
        posts, _ = fx.make_move_posts(60)
        usable, _ = corpus.build_corpus({"posts": posts})
        model = VoiceModel(usable)
        prof = M.compute_profile(model.posts, model._register_index)
        overall = prof["registers"]["*|*|*"]
        self.assertEqual(overall["n"], 60)
        self.assertGreater(overall["rates"]["open_question"], 0.4)
        self.assertGreater(overall["rates"]["numbered_list"], 0.15)
        self.assertEqual(overall["rates"]["hashtag"], 0.0)
        self.assertIn("single|*|*", prof["registers"])
        by_id = {p["id"]: p["text"] for p in model.posts}
        for mid, exs in overall["examples"].items():
            self.assertLessEqual(len(exs), 3)
            for ex in exs:
                a, b = ex["span"]
                self.assertEqual(by_id[ex["post_id"]][a:b].replace("\n", " ⏎ ")[:59], ex["text"][:59].rstrip("…"))
        self.assertNotIn("hashtag", overall["examples"])

    def test_skeleton_plan_orders_moves_and_names_them_in_chinese(self):
        posts, _ = fx.make_move_posts(60)
        usable, _ = corpus.build_corpus({"posts": posts})
        model = VoiceModel(usable)
        plan = M.skeleton_plan(posts[0]["text"], model)
        ids = [m["id"] for m in plan]
        self.assertEqual(ids[0], "open_question")
        self.assertIn("question_answer", ids)
        self.assertEqual(plan[0]["name"], "開頭用問句")
        self.assertTrue(all(0.0 <= m["rate"] <= 1.0 for m in plan))
        self.assertIn("%", plan[0]["text"])
        # whole-post moves come after positioned ones
        glob = [i for i, m in enumerate(ids) if m in M.GLOBAL_MOVES]
        self.assertTrue(all(g >= len(ids) - len(glob) for g in glob))
        # the same call works with just the profile dict
        self.assertEqual([m["id"] for m in M.skeleton_plan(posts[0]["text"], M.profile_for(model))], ids)

    def test_frequency_distance(self):
        orig = ["為什麼會這樣？因為沒人檢查。"] * 4
        same = M.frequency_distance(orig, orig)
        diff = M.frequency_distance(orig, ["這件事很重要，沒什麼好說的"] * 4)
        self.assertEqual(same["distance"], 0.0)
        self.assertGreater(diff["distance"], 0.2)


if __name__ == "__main__":
    unittest.main()
