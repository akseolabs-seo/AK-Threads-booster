"""Voice 2: holdout, pairs, distinctiveness, rules, mind, packet v2, check v2, judge."""

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from voice_engine import api, corpus, holdout as H, judge as J, learn, moves as M, pairs as P  # noqa: E402
import _voice_fixture as fx  # noqa: E402

BELIEF_QUOTE = "從來沒有人回頭檢查"  # present in the first style of the synthetic author
SEARCH_BRIEF = "排名 關鍵字 索引 外連 爬蟲 流量"
DAILY_BRIEF = "咖啡 通勤 早餐 週末 雨天 耳機"


def fresh(n=60):
    tmp = tempfile.TemporaryDirectory()
    posts, neutrals = fx.make_move_posts(n)
    tracker = fx.write_tracker(tmp.name, posts, "dict")
    return tmp, Path(tmp.name), tracker, posts, neutrals


def add_all_pairs(tracker, posts, neutrals, held=()):
    items = [{"post_id": p["id"], "neutral": neutrals[p["id"]]} for p in posts if p["id"] not in held]
    return api.pairs_add(tracker, items)


class HoldoutTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root, self.tracker, self.posts, self.neutrals = fresh()

    def tearDown(self):
        self.tmp.cleanup()

    def test_init_is_stratified_fixed_and_refuses_overwrite(self):
        res = api.holdout_init(self.tracker)
        self.assertTrue(res["ok"])
        self.assertEqual(res["count"], 12)
        ids = H.ids(self.root)
        self.assertEqual(len(ids), 12)
        usable, _ = corpus.build_corpus(corpus.load_tracker(self.tracker))
        strata = {}
        for p in usable:
            strata.setdefault(corpus.register_key(p["format"], p["length"], p["layout"]), []).append(p["id"])
        for key, members in strata.items():
            got = len(ids & set(members))
            self.assertLessEqual(abs(got - 0.2 * len(members)), 1.0, key)
        again = api.holdout_init(self.tracker)
        self.assertFalse(again["ok"])
        self.assertIn("--force", again["error"])
        self.assertEqual(H.ids(self.root), ids)
        forced = api.holdout_init(self.tracker, force=True)
        self.assertTrue(forced["ok"])
        self.assertEqual(H.ids(self.root), ids)  # same seed, same posts -> same holdout
        api.holdout_init(self.tracker, seed=99, force=True)
        self.assertNotEqual(H.ids(self.root), ids)

    def test_choice_is_stable_when_posts_are_added(self):
        usable, _ = corpus.build_corpus(corpus.load_tracker(self.tracker))
        small = H.choose(usable[:40], 0.25, 13)
        picked = {i for v in small.values() for i in v}
        self.assertEqual(len(picked), 10)
        self.assertEqual({i for v in H.choose(usable[:40], 0.25, 13).values() for i in v}, picked)

    def test_bad_arguments_and_tiny_corpus(self):
        self.assertFalse(api.holdout_init(self.tracker, fraction=0.9)["ok"])
        self.assertFalse(api.holdout_init(self.tracker, fraction=0)["ok"])
        tmp = tempfile.TemporaryDirectory()
        try:
            tp = fx.write_tracker(tmp.name, fx.make_move_posts(6)[0], "dict")
            self.assertFalse(api.holdout_init(tp)["ok"])
        finally:
            tmp.cleanup()

    def test_status_and_todo(self):
        self.assertFalse(api.holdout_status(self.tracker)["exists"])
        api.holdout_init(self.tracker)
        st = api.holdout_status(self.tracker)
        self.assertEqual((st["count"], st["still_usable"], st["missing_from_tracker"]), (12, 12, 0))
        todo = api.holdout_todo(self.tracker, limit=5)
        self.assertEqual((todo["count"], todo["shown"]), (12, 5))
        self.assertEqual(set(todo["items"][0]), {"post_id", "text", "text_hash", "target_chars"})
        self.assertTrue(all(i["post_id"] in H.ids(self.root) for i in todo["items"]))

    def test_holdout_is_excluded_everywhere_end_to_end(self):
        api.build(self.tracker)  # built before the holdout exists
        api.holdout_init(self.tracker)
        held = H.ids(self.root)
        prof = api.profile(self.tracker)  # the stale manifest must trigger a rebuild without holdout posts
        self.assertEqual(prof["posts_count"], 48)
        self.assertEqual(prof["corpus_hygiene"]["holdout_excluded"], 12)
        self.assertEqual(prof["corpus_hygiene"]["excluded"]["holdout"], 12)
        h = prof["corpus_hygiene"]
        self.assertEqual(h["usable_posts"] + sum(h["excluded"].values()), h["total_posts"])
        rows = [json.loads(l) for l in (self.root / "compiled" / "voice" / "corpus.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual({r["id"] for r in rows} & held, set())
        self.assertEqual(prof["eval"]["n_author"], 48)  # calibration is built from the 48 only
        # retrieval, moves examples, packet pairs and copy-leak never name a holdout post
        pkt = api.packet(self.tracker, SEARCH_BRIEF + " " + DAILY_BRIEF, k=60, max_chars=100000)
        self.assertEqual({e["id"] for e in pkt["exemplars"]} & held, set())
        examples = {ex["post_id"] for reg in prof["moves"]["registers"].values() for exs in reg["examples"].values() for ex in exs}
        self.assertEqual(examples & held, set())
        held_text = next(p["text"] for p in self.posts if p["id"] in held)
        self.assertNotIn(api.check(self.tracker, held_text)["copy_leak"]["post_id"], held)
        # pairs, rules and mind refuse holdout citations
        hid = sorted(held)[0]
        res = api.pairs_add(self.tracker, [{"post_id": hid, "neutral": self.neutrals[hid]}])
        self.assertEqual(res["accepted"], [])
        self.assertEqual(res["rejected"][0]["reason"], "holdout_post")
        self.assertEqual(api.pairs_todo(self.tracker)["remaining"], 48)
        mind = api.mind_set(self.tracker, {"beliefs": [{"statement": "x", "evidence": [{"post_id": hid, "quote": "為什麼"}], "tentative": True}]})
        self.assertEqual(mind["rejected"][0]["reason"], "quote_not_found")
        self.assertIn("non-holdout", mind["rejected"][0]["detail"])


class PairsTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root, self.tracker, self.posts, self.neutrals = fresh(30)

    def tearDown(self):
        self.tmp.cleanup()

    def test_todo_shape_limit_and_target(self):
        t = api.pairs_todo(self.tracker, limit=4)
        self.assertEqual((t["remaining"], t["shown"], len(t["items"])), (30, 4, 4))
        it = t["items"][0]
        self.assertEqual(set(it), {"post_id", "text", "text_hash", "target_chars"})
        self.assertEqual(it["text_hash"], P.text_hash(it["text"]))
        self.assertEqual(it["target_chars"], len("".join(it["text"].split())))
        self.assertEqual(api.pairs_todo(self.tracker)["shown"], 30)

    def test_add_accepts_valid_and_rejects_each_failure_with_a_reason(self):
        p0, p1, p2, p3, p4, p5 = self.posts[:6]
        n = self.neutrals
        items = [
            {"post_id": p0["id"], "neutral": n[p0["id"]]},
            {"post_id": p1["id"], "neutral": n[p1["id"]], "text_hash": P.text_hash(p1["text"])},
            {"post_id": "nope", "neutral": "任何文字"},
            {"post_id": p2["id"], "neutral": p2["text"]},
            {"post_id": p3["id"], "neutral": "太短"},
            {"post_id": p4["id"], "neutral": n[p4["id"]] * 4},
            {"post_id": p5["id"], "neutral": "   "},
            {"post_id": self.posts[6]["id"], "neutral": n[self.posts[6]["id"]], "text_hash": "deadbeef"},
            {"post_id": self.posts[7]["id"]},
            "not an object",
            {"post_id": p0["id"], "neutral": n[p0["id"]]},
        ]
        res = api.pairs_add(self.tracker, items)
        self.assertEqual(res["accepted"], [p0["id"], p1["id"]])
        reasons = {r["post_id"] or "?": r["reason"] for r in res["rejected"]}
        self.assertEqual(reasons["nope"], "unknown_post")
        self.assertEqual(reasons[p2["id"]], "copy_of_original")
        self.assertEqual(reasons[p3["id"]], "too_short")
        self.assertEqual(reasons[p4["id"]], "too_long")
        self.assertEqual(reasons[p5["id"]], "empty_neutral")
        self.assertEqual(reasons[self.posts[6]["id"]], "hash_mismatch")
        self.assertEqual(reasons[self.posts[7]["id"]], "bad_item")
        self.assertEqual(reasons["?"], "bad_item")
        self.assertTrue(any(r["reason"] == "duplicate_in_batch" for r in res["rejected"]))
        self.assertTrue(all(r["detail"] for r in res["rejected"]))
        self.assertEqual(res["status"]["current"], 2)
        self.assertEqual(api.pairs_todo(self.tracker)["remaining"], 28)

    def test_append_only_with_last_wins_and_stale_pairs(self):
        p = self.posts[0]
        api.pairs_add(self.tracker, [{"post_id": p["id"], "neutral": self.neutrals[p["id"]]}])
        better = self.neutrals[p["id"]].replace("原因", "緣由")
        api.pairs_add(self.tracker, [{"post_id": p["id"], "neutral": better}])
        lines = (self.root / "voice_pairs.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)  # append-only
        self.assertEqual(P.read_rows(self.root)[p["id"]]["neutral"], better)  # last wins
        self.assertEqual(set(json.loads(lines[0])), {"post_id", "neutral", "text_hash", "ts"})
        # the post is edited in the tracker: its pair is no longer current and the post is on the todo list again
        edited = [dict(x) for x in self.posts]
        edited[0]["text"] = edited[0]["text"] + "\n\n補一句。"
        fx.write_tracker(self.root, edited, "dict")
        st = api.pairs_status(self.tracker)
        self.assertEqual((st["current"], st["stale"]), (0, 1))
        self.assertIn(p["id"], [i["post_id"] for i in api.pairs_todo(self.tracker)["items"]])

    def test_distinctiveness_needs_15_pairs_and_ranks_by_log_odds(self):
        before = api.profile(self.tracker)
        self.assertEqual(before["habit_basis"], "generic")
        self.assertTrue(all(h["basis"] == "generic" for h in before["habit_phrases"]))
        eval_before = before["eval"]
        add_all_pairs(self.tracker, self.posts, self.neutrals, held=[x["id"] for x in self.posts[14:]])
        self.assertEqual(api.pairs_status(self.tracker)["distinctiveness"], "generic")  # 14 pairs: not enough yet
        api.pairs_add(self.tracker, [{"post_id": self.posts[14]["id"], "neutral": self.neutrals[self.posts[14]["id"]]}])
        self.assertEqual(api.pairs_status(self.tracker)["distinctiveness"], "pairs")
        after = api.profile(self.tracker)  # pairs_add refreshed the display without a rebuild
        self.assertEqual(after["habit_basis"], "pairs")
        rows = after["habit_phrases"]
        self.assertTrue(rows and all(h["basis"] == "pairs" for h in rows))
        top = rows[0]
        self.assertTrue(top["supported"] and top["z"] > 0 and top["neutral_df"] < top["real_df"], top)
        zs = [h["z"] for h in rows if h["supported"]]
        self.assertEqual(zs, sorted(zs, reverse=True))
        self.assertTrue(after["distinct_vocab"])
        v = after["distinct_vocab"][0]
        self.assertTrue(v["real_df"] > v["neutral_df"] and v["z"] > 1.64)
        topical = {w for ws in fx.MOVE_TOPICS.values() for w in ws}
        self.assertNotIn(v["term"], topical)  # content words appear in both versions, so they do not rank
        # the packet's wording hints use it; the likeness calibration does not
        pkt = api.packet(self.tracker, "排名", k=2)
        self.assertEqual(pkt["habit_basis"], "pairs")
        self.assertTrue(pkt["vocab"])
        rebuilt = api.build(self.tracker)
        self.assertEqual(rebuilt["eval"]["auc"], eval_before["auc"])
        self.assertEqual(rebuilt["habit_basis"], "pairs")

    def test_log_odds_smoothing(self):
        lo, z = P.log_odds(0, 0, 20)
        self.assertEqual((lo, z), (0.0, 0.0))
        lo, z = P.log_odds(10, 0, 20)
        self.assertGreater(lo, 2.0)
        self.assertGreater(z, 2.0)
        self.assertLess(P.log_odds(0, 10, 20)[0], 0)


class _Built(unittest.TestCase):
    """A built corpus with holdout, pairs for every non-holdout post, shared by read-mostly tests."""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root, cls.tracker, cls.posts, cls.neutrals = fresh(60)
        api.holdout_init(cls.tracker)
        cls.held = H.ids(cls.root)
        add_all_pairs(cls.tracker, cls.posts, cls.neutrals, cls.held)
        api.build(cls.tracker)
        cls.by_id = {p["id"]: p for p in cls.posts}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def style0(self, topic_idx, n=2):
        return [p for i, p in enumerate(self.posts) if i % 4 == 0 and i % 3 == topic_idx and p["id"] not in self.held][:n]


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root, self.tracker, self.posts, self.neutrals = fresh(30)
        add_all_pairs(self.tracker, self.posts, self.neutrals)
        self.s0 = [p for i, p in enumerate(self.posts) if i % 4 == 0][:3]

    def tearDown(self):
        self.tmp.cleanup()

    def ex(self, post, neutral="原因在於多數人", real="因為大家每天都"):
        return {"post_id": post["id"], "neutral": neutral, "real": real}

    def rule(self, name="先拋問題再給原因", **kw):
        r = {"name": name, "description": "平淡的因果句改成問題加答案", "examples": [self.ex(self.s0[0]), self.ex(self.s0[1])]}
        r.update(kw)
        return r

    def test_valid_rule_is_stored_and_support_is_computed_not_trusted(self):
        res = api.rules_set(self.tracker, [self.rule(support=99)])
        self.assertTrue(res["written"])
        self.assertEqual(res["accepted"], ["先拋問題再給原因"])
        stored = json.loads((self.root / "voice_rules.json").read_text(encoding="utf-8"))
        self.assertEqual(stored["rules"][0]["support"], 2)
        shown = api.rules_show(self.root)
        self.assertEqual(shown["rules"][0]["name"], "先拋問題再給原因")
        text = (self.root / "brand_voice.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("<!-- akb:rules:start -->"), 1)
        self.assertEqual(text.count("<!-- akb:rules:end -->"), 1)
        self.assertIn("## 改寫規則", text)
        self.assertIn("先拋問題再給原因", text)
        self.assertIn("平淡：原因在於多數人 → 你的：因為大家每天都", text)

    def test_each_failure_is_rejected_individually(self):
        s0 = self.s0
        bad = [
            self.rule("neutral 不存在", examples=[self.ex(s0[0], neutral="這句話不在平淡版"), self.ex(s0[1])]),
            self.rule("real 不存在", examples=[self.ex(s0[0]), self.ex(s0[1], real="這句話不在原文")]),
            self.rule("只有一則", examples=[self.ex(s0[0])]),
            self.rule("四則", examples=[self.ex(s0[0])] * 4),
            self.rule("同一篇", examples=[self.ex(s0[0]), self.ex(s0[0], real="沒有。")]),
            self.rule("不存在的貼文", examples=[self.ex(s0[0]), dict(self.ex(s0[1]), post_id="ghost")]),
            self.rule("缺說明", description=""),
            "壞掉的項目",
            self.rule("好的規則"),
        ]
        res = api.rules_set(self.tracker, bad)
        self.assertEqual(res["accepted"], ["好的規則"])
        why = {r["rule"]: r["reason"] for r in res["rejected"]}
        self.assertEqual(why["neutral 不存在"], "quote_not_found")
        self.assertEqual(why["real 不存在"], "quote_not_found")
        self.assertEqual(why["只有一則"], "too_few_examples")
        self.assertEqual(why["四則"], "too_many_examples")
        self.assertEqual(why["同一篇"], "single_post_needs_tentative")
        self.assertEqual(why["不存在的貼文"], "quote_not_found")
        self.assertEqual(why["缺說明"], "missing_field")
        self.assertEqual(why["#9"] if "#9" in why else why["#8"], "bad_item")
        # the same single-post rule passes when it is marked tentative
        ok = api.rules_set(self.tracker, [self.rule("同一篇", examples=[self.ex(s0[0]), self.ex(s0[0], real="沒有。")], tentative=True)])
        self.assertEqual(ok["accepted"], ["同一篇"])
        self.assertEqual(api.rules_show(self.root)["rules"][0]["support"], 1)

    def test_rule_limit_and_untouched_file_when_nothing_valid(self):
        many = [self.rule(f"規則{i}") for i in range(14)]
        res = api.rules_set(self.tracker, many)
        self.assertEqual(res["accepted_count"], 12)
        self.assertEqual({r["reason"] for r in res["rejected"]}, {"over_limit"})
        before = (self.root / "voice_rules.json").read_bytes()
        none = api.rules_set(self.tracker, [self.rule("壞", examples=[self.ex(self.s0[0], neutral="沒有這句"), self.ex(self.s0[1])])])
        self.assertFalse(none["written"])
        self.assertEqual((self.root / "voice_rules.json").read_bytes(), before)

    def test_quote_matching_normalises_whitespace_but_keeps_line_breaks(self):
        post = self.s0[0]
        ex = lambda real: self.rule("換行", examples=[self.ex(post, real=real), self.ex(self.s0[1])])  # noqa: E731
        ok = api.rules_set(self.tracker, [ex("沒有。 \r\n\r\n 就這樣啦。")])
        self.assertEqual(ok["accepted"], ["換行"])
        bad = api.rules_set(self.tracker, [ex("沒有。\n就這樣啦。")])  # one break where the post has a blank line
        self.assertEqual(bad["accepted"], [])
        self.assertEqual(bad["rejected"][0]["reason"], "quote_not_found")
        from voice_engine import blocks
        self.assertEqual(blocks.normalize("a 　 b\r\n \r\n c"), "a b\n\nc")


class RulesAndMindBlocksTest(unittest.TestCase):
    def test_brand_voice_user_content_and_existing_blocks_survive(self):
        tmp, root, tracker, posts, neutrals = fresh(30)
        try:
            user_file = (
                "# Brand Voice\n\n## 我的補充\n\n我的堅持：句子要短。這行是使用者寫的。\n\n"
                "## 我不會這樣寫\n\n- 賦能\n- 不是…而是\n\n## 學到的偏好\n\n"
                "<!-- akb:learned:start -->\n- 你刪掉過「總之」（2 次）\n<!-- akb:learned:end -->\n\n"
                "## 隨筆\n\n自由文字 abc，機器不能動。\n")
            (root / "brand_voice.md").write_text(user_file, encoding="utf-8")
            add_all_pairs(tracker, posts, neutrals)
            s0 = [p for i, p in enumerate(posts) if i % 4 == 0][:3]
            rules = [{"name": "規則甲", "description": "說明", "examples": [
                {"post_id": p["id"], "neutral": "原因在於多數人", "real": "因為大家每天都"} for p in s0[:2]]}]
            beliefs = [{"statement": f"信念{n}", "evidence": [{"post_id": p["id"], "quote": BELIEF_QUOTE} for p in s0[:2]]} for n in range(3)]
            api.rules_set(tracker, rules)
            api.mind_set(tracker, {"beliefs": beliefs})
            api.rules_set(tracker, rules)  # a second run replaces the block, it does not append another
            text = (root / "brand_voice.md").read_text(encoding="utf-8")
            for keep in ("我的堅持：句子要短。這行是使用者寫的。", "- 賦能\n- 不是…而是", "- 你刪掉過「總之」（2 次）", "自由文字 abc，機器不能動。"):
                self.assertIn(keep, text)
            for marker in ("learned", "rules", "mind"):
                self.assertEqual(text.count(f"<!-- akb:{marker}:start -->"), 1, marker)
                self.assertEqual(text.count(f"<!-- akb:{marker}:end -->"), 1, marker)
            self.assertIn("## 改寫規則", text)
            self.assertIn("## 我怎麼想", text)
            self.assertIn("信念2", text)
            voice = learn.read_voice_file(root)
            self.assertEqual(voice["never"], ["賦能", "不是…而是"])
            self.assertEqual(voice["learned"], ["- 你刪掉過「總之」（2 次）"])
            self.assertIn("句子要短", voice["notes"])
            self.assertTrue(list(root.glob("brand_voice.md.bak-*")), "brand_voice.md must be backed up first")
            # the learned block still rewrites cleanly afterwards
            learn.write_learned_block(root, ["- 新的一行"])
            after = (root / "brand_voice.md").read_text(encoding="utf-8")
            self.assertIn("- 新的一行", after)
            self.assertIn("規則甲", after)
            self.assertIn("自由文字 abc，機器不能動。", after)
        finally:
            tmp.cleanup()

    def test_blocks_are_created_when_brand_voice_is_missing(self):
        tmp, root, tracker, posts, neutrals = fresh(30)
        try:
            add_all_pairs(tracker, posts, neutrals)
            self.assertFalse((root / "brand_voice.md").exists())
            s0 = [p for i, p in enumerate(posts) if i % 4 == 0][:2]
            api.mind_set(tracker, {"frames": [{"statement": "要看證據", "evidence": [{"post_id": p["id"], "quote": BELIEF_QUOTE} for p in s0]}]})
            text = (root / "brand_voice.md").read_text(encoding="utf-8")
            self.assertIn("## 我的補充", text)
            self.assertIn("<!-- akb:mind:start -->", text)
            self.assertIn("### 判斷框架", text)
        finally:
            tmp.cleanup()


class MindTest(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root, self.tracker, self.posts, self.neutrals = fresh(30)
        self.s0 = [p for i, p in enumerate(self.posts) if i % 4 == 0][:3]

    def tearDown(self):
        self.tmp.cleanup()

    def item(self, statement="先檢查再下結論", posts=None, quote=BELIEF_QUOTE, **kw):
        it = {"statement": statement, "evidence": [{"post_id": p["id"], "quote": quote} for p in (posts or self.s0[:2])]}
        it.update(kw)
        return it

    def test_accepts_validated_items_and_computes_support_and_recency(self):
        data = {"beliefs": [self.item(f"信念{i}", support=50, recency="2000-01-01") for i in range(3)],
                "tensions": [self.item("既要快又要穩", posts=self.s0[:3])]}
        res = api.mind_set(self.tracker, data)
        self.assertTrue(res["written"])
        self.assertEqual(res["accepted"]["beliefs"], 3)
        self.assertEqual(res["rejected"], [])
        self.assertEqual(res["warnings"], [])
        stored = json.loads((self.root / "voice_mind.json").read_text(encoding="utf-8"))
        self.assertEqual(stored["beliefs"][0]["support"], 2)
        self.assertEqual(stored["tensions"][0]["support"], 3)
        latest = max(str(p["created_at"])[:10] for p in self.s0[:3])
        self.assertEqual(stored["tensions"][0]["recency"], latest)
        self.assertNotEqual(stored["beliefs"][0]["recency"], "2000-01-01")
        text = (self.root / "brand_voice.md").read_text(encoding="utf-8")
        self.assertIn("<!-- akb:mind:start -->", text)
        self.assertIn("### 信念", text)
        self.assertIn("### 同時持有的兩種立場", text)
        self.assertEqual(api.mind_show(self.root)["stored"], 4)

    def test_rejections_and_tentative_rule(self):
        data = {"beliefs": [
            self.item("引文不存在", quote="這句話不在任何貼文"),
            self.item("只有一篇", posts=self.s0[:1]),
            self.item("只有一篇但暫定", posts=self.s0[:1], tentative=True),
            {"statement": "沒有證據", "evidence": []},
            self.item("不存在的貼文", posts=[{"id": "ghost"}]),
            {"statement": "", "evidence": []},
            "壞掉",
            self.item("好的信念"),
        ]}
        res = api.mind_set(self.tracker, data)
        got = {r["item"]: r["reason"] for r in res["rejected"]}
        self.assertEqual(got["引文不存在"], "quote_not_found")
        self.assertEqual(got["只有一篇"], "single_post_needs_tentative")
        self.assertEqual(got["沒有證據"], "no_evidence")
        self.assertEqual(got["不存在的貼文"], "quote_not_found")
        self.assertEqual(got["beliefs[5]"], "missing_statement")
        self.assertEqual(got["beliefs[6]"], "missing_statement")
        self.assertNotIn("只有一篇但暫定", got)
        self.assertEqual(res["accepted"]["beliefs"], 2)
        self.assertTrue(any("3-9" in w for w in res["warnings"]))
        stored = json.loads((self.root / "voice_mind.json").read_text(encoding="utf-8"))
        tent = [b for b in stored["beliefs"] if b["tentative"]]
        self.assertEqual((len(tent), tent[0]["support"]), (1, 1))

    def test_belief_limit_unknown_keys_and_untouched_when_empty(self):
        res = api.mind_set(self.tracker, {"beliefs": [self.item(f"b{i}") for i in range(11)], "mystery": []})
        self.assertEqual(res["accepted"]["beliefs"], 9)
        self.assertEqual({r["reason"] for r in res["rejected"]}, {"over_limit"})
        self.assertTrue(any("mystery" in w for w in res["warnings"]))
        before = (self.root / "voice_mind.json").read_bytes()
        none = api.mind_set(self.tracker, {"beliefs": [self.item("壞", quote="不存在")]})
        self.assertFalse(none["written"])
        self.assertEqual((self.root / "voice_mind.json").read_bytes(), before)

    def test_user_can_strike_an_item_under_my_notes(self):
        api.mind_set(self.tracker, {"beliefs": [self.item("信念甲"), self.item("信念乙"), self.item("信念丙")]})
        path = self.root / "brand_voice.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("## 我的補充\n", "## 我的補充\n\n我不同意：信念乙\n", 1), encoding="utf-8")
        shown = api.mind_show(self.root)
        self.assertEqual(shown["struck"], 1)
        self.assertEqual([b["statement"] for b in shown["mind"]["beliefs"]], ["信念甲", "信念丙"])


class PacketV2Test(_Built):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.s0 = {t: cls.style0(cls, t) for t in range(3)}
        topics = {0: "搜尋", 1: "模型", 2: "日常"}
        beliefs = [{"statement": f"{topics[t]}的看法要先檢查再相信", "evidence": [{"post_id": p["id"], "quote": BELIEF_QUOTE} for p in ps]}
                   for t, ps in cls.s0.items()]
        cls.mind_res = api.mind_set(cls.tracker, {"beliefs": beliefs})
        rule = {"name": "先拋問題再給原因", "description": "d", "examples": [
            {"post_id": p["id"], "neutral": "原因在於多數人", "real": "因為大家每天都"} for p in cls.s0[0]]}
        cls.rule_res = api.rules_set(cls.tracker, [rule])

    def test_setup_accepted_everything(self):
        self.assertEqual(self.mind_res["accepted_count"], 3)
        self.assertEqual(self.rule_res["accepted_count"], 1)

    def test_shape_keeps_old_keys_and_adds_new_ones(self):
        pkt = api.packet(self.tracker, SEARCH_BRIEF, k=4)
        for key in ("exemplars", "card", "checklist", "never", "learned", "notes", "confidence", "markdown",
                    "pairs", "skeleton", "move_plan", "rules", "mind", "vocab"):
            self.assertIn(key, pkt)
        ids = [e["id"] for e in pkt["exemplars"]]
        self.assertEqual(len(ids), 4)
        self.assertEqual(set(ids) & self.held, set())
        self.assertEqual([p["id"] for p in pkt["pairs"]], ids)  # every corpus post has a pair here
        for pr in pkt["pairs"]:
            self.assertEqual(set(pr), {"id", "neutral", "real"})
            self.assertEqual(pr["real"], self.by_id[pr["id"]]["text"])
            self.assertEqual(pr["neutral"], self.neutrals[pr["id"]])

    def test_skeleton_is_a_retrieved_exemplar_and_says_why(self):
        pkt = api.packet(self.tracker, SEARCH_BRIEF, fmt="single", k=4)
        sk = pkt["skeleton"]
        self.assertIn(sk["id"], [e["id"] for e in pkt["exemplars"]])
        self.assertEqual(sk["moves"], [m["id"] for m in pkt["move_plan"]])
        self.assertIn("format match", sk["rule"])
        self.assertTrue(sk["why"])
        self.assertTrue(all(M.NAMES[m["id"]] == m["name"] and 0 <= m["rate"] <= 1 for m in pkt["move_plan"]))
        # structurally: the plan is the exemplar's own move list, positioned moves first
        ex_text = self.by_id[sk["id"]]["text"]
        self.assertEqual(set(sk["moves"]), set(M.present_ids(ex_text, api.profile(self.tracker)["moves"]["thresholds"])))

    def test_skeleton_prefers_typical_structure(self):
        pkt = api.packet(self.tracker, SEARCH_BRIEF, fmt="single", k=4)
        prof = api.profile(self.tracker)["moves"]
        typical = set(M.typical_set(prof, "single|short|*"))
        best = max(pkt["exemplars"], key=lambda e: len(set(M.present_ids(e["text"], prof["thresholds"])) & typical)
                   / max(1, len(set(M.present_ids(e["text"], prof["thresholds"])) | typical)))
        chosen = next(e for e in pkt["exemplars"] if e["id"] == pkt["skeleton"]["id"])
        score = lambda e: len(set(M.present_ids(e["text"], prof["thresholds"])) & typical) / max(1, len(set(M.present_ids(e["text"], prof["thresholds"])) | typical))  # noqa: E731
        self.assertAlmostEqual(score(chosen), score(best))  # every exemplar is single/short here, so structure decides

    def test_rules_and_mind_follow_the_brief(self):
        pkt = api.packet(self.tracker, DAILY_BRIEF, k=3)
        self.assertEqual([r["name"] for r in pkt["rules"]], ["先拋問題再給原因"])
        self.assertTrue(1 <= len(pkt["mind"]) <= 5)
        self.assertTrue(pkt["mind"][0]["statement"].startswith("日常"), pkt["mind"][0])
        self.assertEqual(set(pkt["mind"][0]), {"kind", "kind_name", "statement", "support", "tentative", "recency", "relevance", "evidence"})
        search = api.packet(self.tracker, SEARCH_BRIEF, k=3)
        self.assertTrue(search["mind"][0]["statement"].startswith("搜尋"))
        self.assertEqual(api.packet(self.tracker, "完全無關 xyzzy", k=3)["mind"], [])

    def test_markdown_renders_pairs_plan_rules_and_mind(self):
        pkt = api.packet(self.tracker, DAILY_BRIEF, k=3)
        md = pkt["markdown"]
        for heading in ("平淡版", "你的原文", "結構計畫", "改寫規則", "我怎麼想"):
            self.assertIn(heading, md)
        for e in pkt["exemplars"]:
            self.assertIn(e["text"], md)
        for pr in pkt["pairs"]:
            self.assertIn(pr["neutral"], md)
        self.assertLess(md.index("平淡版"), md.index("結構計畫"))
        self.assertLess(md.index("結構計畫"), md.index("改寫規則"))
        self.assertLess(md.index("改寫規則"), md.index("我怎麼想"))

    def test_max_chars_drops_pairs_last_to_first_and_never_cuts_a_post(self):
        full = api.packet(self.tracker, SEARCH_BRIEF, k=4, max_chars=100000)
        ex_total = sum(len(e["text"]) for e in full["exemplars"])
        budget = ex_total + len(full["pairs"][0]["neutral"]) + len(full["pairs"][1]["neutral"]) + 1
        small = api.packet(self.tracker, SEARCH_BRIEF, k=4, max_chars=budget)
        self.assertEqual([e["id"] for e in small["exemplars"]], [e["id"] for e in full["exemplars"]])
        self.assertEqual([p["id"] for p in small["pairs"]], [p["id"] for p in full["pairs"]][:2])
        for e in small["exemplars"]:
            self.assertEqual(e["text"], self.by_id[e["id"]]["text"])  # verbatim, never truncated
        tight = api.packet(self.tracker, SEARCH_BRIEF, k=4, max_chars=ex_total)
        self.assertEqual(tight["pairs"], [])
        self.assertEqual([e["text"] for e in tight["exemplars"]], [e["text"] for e in full["exemplars"]])
        self.assertNotIn("平淡版", tight["markdown"])
        one = api.packet(self.tracker, SEARCH_BRIEF, k=4, max_chars=5)  # the first exemplar is kept whole even over budget
        self.assertEqual(len(one["exemplars"]), 1)
        self.assertEqual(one["exemplars"][0]["text"], self.by_id[one["exemplars"][0]["id"]]["text"])
        self.assertEqual(one["pairs"], [])

    def test_packet_without_pairs_rules_or_mind_degrades(self):
        tmp, root, tracker, posts, _ = fresh(30)
        try:
            pkt = api.packet(tracker, SEARCH_BRIEF, k=3)
            self.assertEqual((pkt["pairs"], pkt["rules"], pkt["mind"]), ([], [], []))
            self.assertTrue(pkt["skeleton"] and pkt["move_plan"])
            self.assertNotIn("平淡版", pkt["markdown"])
        finally:
            tmp.cleanup()


class CheckV2Test(_Built):
    def test_plan_ids_report_present_and_missing(self):
        text = self.by_id[next(p["id"] for i, p in enumerate(self.posts) if i % 4 == 1 and p["id"] not in self.held)]["text"]
        res = api.check(self.tracker, text, plan=["open_question", "numbered_list", "bogus_move"])
        for key in ("score", "percentile", "verdict", "flags", "copy_leak", "metrics", "confidence"):
            self.assertIn(key, res)
        mv = res["moves"]
        self.assertEqual([m["id"] for m in mv["planned"]], ["open_question", "numbered_list"])  # unknown ids are ignored
        self.assertEqual([m["id"] for m in mv["missing"]], ["open_question"])
        self.assertIn("numbered_list", [m["id"] for m in mv["present"]])
        self.assertEqual(mv["missing"][0]["name"], "開頭用問句")
        self.assertEqual(mv["unusual"], [])  # these are the author's own moves

    def test_plan_derived_from_an_exemplar(self):
        q_post = next(p for i, p in enumerate(self.posts) if i % 4 == 0 and p["id"] not in self.held)
        res = api.check(self.tracker, "這件事很重要。\n\n沒有。", exemplar_id=q_post["id"])
        planned = {m["id"] for m in res["moves"]["planned"]}
        self.assertIn("open_question", planned)
        self.assertIn("open_question", {m["id"] for m in res["moves"]["missing"]})
        self.assertNotIn("plan_error", res["moves"])
        held_id = sorted(self.held)[0]
        bad = api.check(self.tracker, "任何文字", exemplar_id=held_id)
        self.assertIn("plan_error", bad["moves"])
        self.assertEqual(bad["moves"]["planned"], [])
        self.assertEqual(api.check(self.tracker, "任何文字", exemplar_id="nope")["moves"]["planned"], [])

    def test_unusual_moves_use_the_authors_own_rates(self):
        draft = "今天心得 🔥\n- 第一點\n- 第二點\n#筆記 #seo"
        mv = api.check(self.tracker, draft)["moves"]
        un = {m["id"]: m for m in mv["unusual"]}
        for mid in ("bullet_list", "hashtag", "emoji"):
            self.assertIn(mid, un)
            self.assertLess(un[mid]["rate"], 0.05)
        self.assertGreaterEqual(mv["register_posts"], 20)

    def test_too_few_posts_means_no_unusual_verdict(self):
        tmp, root, tracker, posts, _ = fresh(15)
        try:
            mv = api.check(tracker, "- 一\n- 二\n#筆記")["moves"]
            self.assertEqual(mv["unusual"], [])
            self.assertTrue(mv["unusual_note"])
        finally:
            tmp.cleanup()

    def test_profile_and_evaluate_report_moves(self):
        prof = api.profile(self.tracker)
        self.assertEqual(prof["holdout_excluded"], len(self.held))
        rates = prof["moves"]["registers"]["single|*|*"]["rates"]
        self.assertGreater(rates["open_question"], 0.3)
        self.assertEqual(rates["bullet_list"], 0.0)
        self.assertIsNotNone(prof["eval"])  # AUC is still reported
        orig = [self.by_id[p["id"]]["text"] for p in self.posts if p["id"] not in self.held][:6]
        gen = ["這件事很重要，我認為大家都應該注意。"] * 6
        ev = api.evaluate(self.tracker, pairs=[{"original": o, "generated": g} for o, g in zip(orig, gen)])
        self.assertIn("auc", ev)
        s = ev["pairs_summary"]
        self.assertGreater(s["move_frequency_distance"], 0.1)
        self.assertGreater(s["mean_move_jaccard_distance"], 0.3)
        self.assertIn("open_question", ev["move_frequency"])
        self.assertIn("original_only", ev["pairs"][0]["moves"])
        same = api.evaluate(self.tracker, pairs=[{"original": o, "generated": o} for o in orig])
        self.assertEqual(same["pairs_summary"]["move_frequency_distance"], 0.0)


class JudgeTest(_Built):
    def build_input(self, n=10):
        data = []
        pool = [p for p in self.posts if p["id"] not in self.held]
        for p in pool[:n]:
            data.append({"id": p["id"], "original": p["text"],
                         "candidates": {"草稿X": self.neutrals[p["id"]], "草稿Y": p["text"].replace("為什麼", "怎麼")}})
        return data

    def make(self, data=None, **kw):
        dest = Path(tempfile.mkdtemp(dir=self.root))
        res = api.judge_make(self.tracker, data or self.build_input(), dest, **kw)
        return res, dest, json.loads((dest / "items.json").read_text(encoding="utf-8")), json.loads((dest / "key.json").read_text(encoding="utf-8"))

    def test_items_and_key_are_separate_and_anonymised(self):
        res, dest, items, key = self.make(k=3, seed=5)
        self.assertEqual(res["items"], 10 * (2 + 2))  # per id: 2 original-vs-candidate + 2 ordered candidate pairs
        self.assertEqual(len(items["items"]), 40)
        self.assertIn("same author", items["question"])
        raw = (dest / "items.json").read_text(encoding="utf-8")
        for secret in ("草稿X", "草稿Y", '"original"', "correct", "candidate_vs_candidate"):
            self.assertNotIn(secret, raw)
        for it in items["items"]:
            self.assertEqual(set(it), {"item_id", "references", "A", "B"})
            self.assertEqual(len(it["references"]), 3)
            self.assertIn(it["item_id"], key["items"])
        types = {k["type"] for k in key["items"].values()}
        self.assertEqual(types, {J.T_ORIG, J.T_CAND})
        orig_keys = [k for k in key["items"].values() if k["type"] == J.T_ORIG]
        self.assertEqual(len(orig_keys), 20)
        self.assertEqual({k["correct"] for k in orig_keys}, {"A", "B"})  # order is randomised
        for item_id, k in key["items"].items():
            it = next(i for i in items["items"] if i["item_id"] == item_id)
            if k["type"] == J.T_ORIG:
                src = self.by_id[k["id"]]["text"]
                self.assertEqual(it[k["correct"]], src)

    def test_references_never_include_the_original_or_holdout(self):
        pid = next(p["id"] for p in self.posts if p["id"] not in self.held)
        orig = self.by_id[pid]["text"]
        _, _, items, _ = self.make([{"id": pid, "original": orig, "candidates": {"c": "別的文字"}}], k=40, seed=2)
        banned = {pid}
        for it in items["items"]:
            for ref in it["references"]:
                self.assertNotIn(ref["id"], banned | self.held)
                self.assertNotEqual(ref["text"], orig)

    def test_seeded_and_malformed_inputs(self):
        a = self.make(k=3, seed=5)[2]
        b = self.make(k=3, seed=5)[2]
        c = self.make(k=3, seed=6)[2]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        res, _, items, _ = self.make([{"id": "x"}, {"id": "y", "original": "t", "candidates": {}}, "bad"])
        self.assertEqual(res["items"], 0)
        self.assertEqual(len(res["skipped"]), 3)

    def test_score_round_trip_with_a_known_key(self):
        res, dest, items, key = self.make(k=3, seed=5)
        ky = key["items"]
        # a perfect judge: picks the original in every original-vs-candidate item, and prefers 草稿X in candidate pairs
        answers = []
        for item_id, k in ky.items():
            if k["type"] == J.T_ORIG:
                answers.append({"item_id": item_id, "choice": k["correct"]})
            else:
                answers.append({"item_id": item_id, "choice": "A" if k["A"] == "草稿X" else "B"})
        out = api.judge_score(key, answers)
        o = out["by_type"][J.T_ORIG]
        self.assertEqual((o["n"], o["correct"], o["accuracy"]), (20, 20, 1.0))
        self.assertGreater(o["wilson95"][0], 0.8)
        self.assertEqual(o["wilson95"][1], 1.0)
        self.assertEqual(set(o["by_candidate"]), {"草稿X", "草稿Y"})
        c = out["by_type"][J.T_CAND]["by_candidate"]
        self.assertEqual((c["草稿X"]["rate"], c["草稿Y"]["rate"]), (1.0, 0.0))
        self.assertEqual((out["answered"], out["unanswered"]), (40, 0))
        # an always-"A" judge scores exactly the share of items whose original sits in A
        a_all = {item_id: "A" for item_id in ky}
        out2 = api.judge_score(key, a_all)
        expect = sum(1 for k in ky.values() if k["type"] == J.T_ORIG and k["correct"] == "A")
        self.assertEqual(out2["by_type"][J.T_ORIG]["correct"], expect)
        # partial / unknown / invalid answers are counted, not guessed
        part = api.judge_score(key, [{"item_id": "j0001", "choice": "A"}, {"item_id": "zzz", "choice": "B"},
                                      {"item_id": "j0002", "choice": "unsure"}])
        self.assertEqual((part["answered"], part["unanswered"], part["unknown_ids"]), (2, 39, ["zzz"]))

    def test_wilson_interval_values(self):
        lo, hi = J.wilson(8, 10)
        self.assertAlmostEqual(lo, 0.49, places=2)
        self.assertAlmostEqual(hi, 0.943, places=2)
        self.assertEqual(J.wilson(0, 0), None)
        self.assertEqual(J.wilson(10, 10)[1], 1.0)
        self.assertEqual(J.wilson(0, 10)[0], 0.0)

    def test_validate_mode_uses_holdout_posts_and_gates_on_wilson(self):
        held = sorted(self.held)
        data = [{"id": h, "neutral": self.neutrals[h]} for h in held[:8]]
        data += [{"id": next(p["id"] for p in self.posts if p["id"] not in self.held), "neutral": "x" * 40},
                 {"id": held[8], "neutral": next(p["text"] for p in self.posts if p["id"] == held[8])}]
        dest = Path(tempfile.mkdtemp(dir=self.root))
        res = api.judge_make(self.tracker, data, dest, k=4, seed=3, validate=True)
        self.assertEqual(res["items"], 8)
        self.assertEqual({s["id"] for s in res["skipped"]}, {data[8]["id"], held[8]})
        self.assertTrue(any("copy_of_original" in s["reason"] for s in res["skipped"]))
        items = json.loads((dest / "items.json").read_text(encoding="utf-8"))["items"]
        key = json.loads((dest / "key.json").read_text(encoding="utf-8"))
        for it in items:
            k = key["items"][it["item_id"]]
            self.assertEqual(k["type"], J.T_VALID)
            self.assertIn(k["id"], self.held)
            self.assertEqual(it[k["correct"]], self.by_id[k["id"]]["text"])
            self.assertEqual(set(r["id"] for r in it["references"]) & self.held, set())
        good = api.judge_score(key, {i: key["items"][i]["correct"] for i in key["items"]})
        self.assertEqual(good["by_type"][J.T_VALID]["accuracy"], 1.0)
        self.assertTrue(good["validation_ok"])
        wrong = {i: ("B" if key["items"][i]["correct"] == "A" else "A") for i in key["items"]}
        bad = api.judge_score(key, wrong)
        self.assertFalse(bad["validation_ok"])
        chance = api.judge_score(key, {i: ("A" if n % 2 else key["items"][i]["correct"]) for n, i in enumerate(key["items"])})
        self.assertFalse(chance["validation_ok"] and chance["by_type"][J.T_VALID]["accuracy"] < 0.7)

    def test_validate_mode_needs_a_holdout(self):
        tmp, root, tracker, posts, neutrals = fresh(30)
        try:
            res = api.judge_make(tracker, [{"id": "mv001", "neutral": neutrals["mv001"]}], Path(root) / "j", validate=True)
            self.assertIn("holdout", res["error"])
        finally:
            tmp.cleanup()


class CliV2Test(unittest.TestCase):
    def test_new_subcommands_round_trip(self):
        import os
        import subprocess
        cli = SCRIPTS_DIR / "voice.py"

        def run(args, expect=0):
            env = dict(os.environ, PYTHONIOENCODING="cp950")
            env.pop("PYTHONUTF8", None)
            r = subprocess.run([sys.executable, str(cli)] + args, capture_output=True, env=env, timeout=240)
            self.assertEqual(r.returncode, expect, r.stderr.decode("utf-8", "replace") + r.stdout.decode("utf-8", "replace")[:500])
            return r.stdout.decode("utf-8")

        tmp, root, tracker, posts, neutrals = fresh(40)
        try:
            base = ["--tracker", str(tracker)]
            init = json.loads(run(base + ["holdout", "init"]))
            self.assertEqual(init["count"], 8)
            self.assertFalse(json.loads(run(base + ["holdout", "init"], expect=1))["ok"])
            self.assertEqual(json.loads(run(base + ["holdout", "status"]))["count"], 8)
            todo = json.loads(run(base + ["pairs", "todo", "--limit", "3", "--json"]))
            self.assertEqual((todo["remaining"], todo["shown"]), (32, 3))
            self.assertEqual(set(todo["items"][0]), {"post_id", "text", "text_hash", "target_chars"})
            human = run(base + ["pairs", "todo", "--limit", "1"])
            self.assertIn("lack a neutral version", human)
            held = H.ids(root)
            pf = root / "pairs_in.json"
            pf.write_text(json.dumps([{"post_id": p["id"], "neutral": neutrals[p["id"]]} for p in posts if p["id"] not in held],
                                     ensure_ascii=False), encoding="utf-8")
            added = json.loads(run(base + ["pairs", "add", "--file", str(pf)]))
            self.assertEqual(added["accepted_count"], 32)
            self.assertEqual(json.loads(run(base + ["pairs", "status"]))["current"], 32)
            s0 = [p for i, p in enumerate(posts) if i % 4 == 0 and p["id"] not in held][:2]
            rf = root / "rules_in.json"
            rf.write_text(json.dumps([{"name": "規則", "description": "d", "examples": [
                {"post_id": p["id"], "neutral": "原因在於多數人", "real": "因為大家每天都"} for p in s0]}], ensure_ascii=False), encoding="utf-8")
            self.assertEqual(json.loads(run(base + ["rules", "set", "--file", str(rf)]))["accepted"], ["規則"])
            self.assertEqual(json.loads(run(base + ["rules", "show"]))["rules"][0]["support"], 2)
            mf = root / "mind_in.json"
            mf.write_text(json.dumps({"beliefs": [{"statement": "信念", "evidence": [{"post_id": p["id"], "quote": BELIEF_QUOTE} for p in s0]}]},
                                     ensure_ascii=False), encoding="utf-8")
            self.assertEqual(json.loads(run(base + ["mind", "set", "--file", str(mf)]))["accepted_count"], 1)
            self.assertEqual(json.loads(run(base + ["mind", "show"]))["stored"], 1)
            pkt = json.loads(run(base + ["packet", "--brief", "排名 索引", "--k", "3", "--json"]))
            self.assertTrue(pkt["pairs"] and pkt["skeleton"] and pkt["rules"])
            plan = root / "plan.json"
            plan.write_text(json.dumps(["open_question", "hashtag"]), encoding="utf-8")
            draft = root / "d.txt"
            draft.write_text("這件事很重要。", encoding="utf-8")
            chk = json.loads(run(base + ["check", "--draft-file", str(draft), "--plan-file", str(plan), "--json"]))
            self.assertEqual([m["id"] for m in chk["moves"]["missing"]], ["open_question", "hashtag"])
            chk2 = json.loads(run(base + ["check", "--draft-file", str(draft), "--exemplar-id", skeleton_id(pkt), "--json"]))
            self.assertTrue(chk2["moves"]["planned"])
            run(base + ["check", "--draft-file", str(draft), "--plan-file", str(plan)])  # human output on a cp950 console
            jp = root / "judge_in.json"
            jp.write_text(json.dumps([{"id": posts[1]["id"], "original": posts[1]["text"], "candidates": {"x": neutrals[posts[1]["id"]]}}],
                                     ensure_ascii=False), encoding="utf-8")
            out = root / "judge"
            made = json.loads(run(base + ["judge", "make", "--pairs", str(jp), "--out", str(out), "--k", "3"]))
            self.assertEqual(made["items"], 1)
            key = json.loads((out / "key.json").read_text(encoding="utf-8"))
            (out / "answers.json").write_text(json.dumps({i: k["correct"] for i, k in key["items"].items()}), encoding="utf-8")
            scored = json.loads(run(base + ["judge", "score", "--key", str(out / "key.json"), "--answers", str(out / "answers.json")]))
            self.assertEqual(scored["by_type"][J.T_ORIG]["accuracy"], 1.0)
            vp = root / "validate_in.json"
            vp.write_text(json.dumps([{"id": sorted(held)[0], "neutral": neutrals[sorted(held)[0]]}], ensure_ascii=False), encoding="utf-8")
            v = json.loads(run(base + ["judge", "make", "--validate", "--pairs", str(vp), "--out", str(root / "jv")]))
            self.assertEqual(v["items"], 1)
            self.assertEqual(json.loads(run(base + ["holdout", "todo", "--limit", "2"]))["shown"], 2)
        finally:
            tmp.cleanup()


def skeleton_id(pkt):
    return pkt["skeleton"]["id"]


if __name__ == "__main__":
    unittest.main()
