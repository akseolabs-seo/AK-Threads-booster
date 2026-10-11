"""Tests for `scripts/build_voice_distillation.py` — Chinese lexicon extraction.

These guard the Fix A rewrite: CJK n-grams, sentence-final particles, embedded
Latin terms, and verbatim opener/closer sentences must carry real signal instead
of the old count=1 noise from treating a whole CJK run as one token.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

# Add scripts/ to path so we can import the builder directly.
SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from build_voice_distillation import (  # noqa: E402
    build_voice_fingerprint,
    cjk_ngrams_in_text,
    distinctive_ngrams,
    embedded_english_terms,
    extract_user_replies,
    lexicon,
    particle_stats,
    rhythm_stats,
    verbatim_boundaries,
    word_count,
)


# Eight synthetic posts. Planted, discoverable features:
#   - the 4-gram "說真的我" opens six posts (repeated n-gram),
#   - sentence-final particles 啦 / 欸 appear at clause ends,
#   - the embedded Latin term "SEO" (and LCP) sits in CJK context,
#   - each post's first sentence is a real, consistent opener.
SYNTHETIC_POSTS = [
    {
        "id": "p1",
        "text": "說真的我覺得這個 SEO 策略根本沒用啦。\n\n你看那些人整天在講排名，欸，結果自己的站都沒流量。\n\n我試過了，真的沒效啦。",
        "created_at": "2026-06-01T09:00:00+08:00",
        "metrics": {"views": 9000, "likes": 200, "replies": 40, "reposts": 10, "shares": 20},
    },
    {
        "id": "p2",
        "text": "說真的我最近在調 LCP，砍到 1.8 秒欸。\n\n這個 SEO 圈子太浮誇了啦，大家都在吹。\n\n我只想把頁面做快一點而已。",
        "created_at": "2026-06-03T09:00:00+08:00",
        "metrics": {"views": 12000, "likes": 300, "replies": 55, "reposts": 15, "shares": 30},
    },
    {
        "id": "p3",
        "text": "說真的我不懂為什麼大家都在搶 backlink 啦。\n\n內容爛成這樣，買再多連結也沒用欸。\n\n先把 SEO 基礎打好比較實際。",
        "created_at": "2026-06-05T09:00:00+08:00",
        "metrics": {"views": 8000, "likes": 150, "replies": 30, "reposts": 8, "shares": 12},
    },
    {
        "id": "p4",
        "text": "說真的我昨天看後台數據嚇到欸。\n\n一個月流量掉一半啦，但沒人告訴我原因。\n\n這種 SEO 我真的做不下去了。",
        "created_at": "2026-06-07T09:00:00+08:00",
        "metrics": {"views": 15000, "likes": 400, "replies": 70, "reposts": 20, "shares": 40},
    },
    {
        "id": "p5",
        "text": "說真的我覺得客戶很難搞啦。\n\n他們要排名又不給時間欸，很矛盾。\n\n做 SEO 就是要耐心啦。",
        "created_at": "2026-06-09T09:00:00+08:00",
        "metrics": {"views": 7000, "likes": 120, "replies": 25, "reposts": 6, "shares": 9},
    },
    {
        "id": "p6",
        "text": "說真的我對 AI 寫的文章很無感欸。\n\n那種東西 Google 一眼就看穿啦。\n\nSEO 還是要靠真人的判斷。",
        "created_at": "2026-06-11T09:00:00+08:00",
        "metrics": {"views": 11000, "likes": 260, "replies": 48, "reposts": 12, "shares": 22},
    },
    {
        "id": "p7",
        "text": "今天分享一個 Technical SEO 小技巧。\n\n把 sitemap 整理乾淨，crawl budget 會好很多。\n\n細節之後再補。",
        "created_at": "2026-06-13T09:00:00+08:00",
        "metrics": {"views": 5000, "likes": 80, "replies": 12, "reposts": 3, "shares": 5},
    },
    {
        "id": "p8",
        "text": "有人問我 keyword research 還重不重要。\n\n我的答案是重要，但別鑽牛角尖。\n\n先發文再優化比較快。",
        "created_at": "2026-06-15T09:00:00+08:00",
        "metrics": {"views": 6000, "likes": 90, "replies": 15, "reposts": 4, "shares": 7},
    },
]

PLANTED_NGRAM = "說真的我"
PLANTED_TERM = "SEO"


class CjkNgramTest(unittest.TestCase):
    def test_ngrams_cover_2_3_4(self):
        grams = set(cjk_ngrams_in_text("排名優化"))
        # 2-grams
        self.assertIn("排名", grams)
        # 3-grams
        self.assertIn("排名優", grams)
        # 4-grams
        self.assertIn("排名優化", grams)

    def test_latin_and_spaces_do_not_bridge_runs(self):
        # "頁面 SEO 排名" has two separate CJK runs; no gram should span the gap.
        grams = set(cjk_ngrams_in_text("頁面 SEO 排名"))
        self.assertIn("頁面", grams)
        self.assertIn("排名", grams)
        self.assertNotIn("面排", grams)


class DistinctiveNgramTest(unittest.TestCase):
    def test_planted_ngram_is_found(self):
        rows = distinctive_ngrams(SYNTHETIC_POSTS)
        grams = [row["gram"] for row in rows]
        self.assertIn(PLANTED_NGRAM, grams, f"planted n-gram missing; got {grams}")
        planted = next(row for row in rows if row["gram"] == PLANTED_NGRAM)
        # Appears once in each of the six planted posts.
        self.assertGreaterEqual(planted["df"], 3)
        self.assertGreaterEqual(planted["tf"], planted["df"])

    def test_pure_stopword_grams_are_suppressed(self):
        grams = [row["gram"] for row in distinctive_ngrams(SYNTHETIC_POSTS)]
        # "的我" is made only of stopword chars and must not surface as signal.
        self.assertNotIn("的我", grams)


class ParticleStatsTest(unittest.TestCase):
    def test_particle_counts_are_positive(self):
        stats = particle_stats(SYNTHETIC_POSTS)
        by_particle = {row["particle"]: row["count"] for row in stats["particles"]}
        self.assertGreater(by_particle.get("啦", 0), 0)
        self.assertGreater(by_particle.get("欸", 0), 0)
        self.assertGreater(stats["total_sentences"], 0)
        for row in stats["particles"]:
            self.assertIn("per_100_clauses", row)


class ChineseRhythmTest(unittest.TestCase):
    def test_chinese_text_counts_content_units_and_lines(self):
        text = "這是一句沒有空格的中文。\n第二行也沒有空格。\n第三行很短。"
        self.assertGreater(word_count(text), 10)
        rhythm = rhythm_stats([{"id": "p1", "text": text}])
        self.assertEqual(rhythm["nonempty_line_count_avg"], 3.0)
        self.assertGreater(rhythm["first_sentence_word_count_avg"], 1)


class AuthorReplyIsolationTest(unittest.TestCase):
    def test_bare_audience_comments_are_not_author_voice(self):
        post = {"comments": ["讀者留言", {"text": "也是讀者", "is_author": False}]}
        self.assertEqual(extract_user_replies(post), [])

    def test_explicit_author_reply_is_kept(self):
        post = {"comments": [{"text": "這是作者回覆", "is_author": True}]}
        self.assertEqual(extract_user_replies(post), ["這是作者回覆"])


class EmbeddedTermTest(unittest.TestCase):
    def test_embedded_term_is_captured(self):
        terms = {row["term"]: row["count"] for row in embedded_english_terms(SYNTHETIC_POSTS)}
        self.assertIn(PLANTED_TERM, terms)
        self.assertGreaterEqual(terms[PLANTED_TERM], 3)

    def test_hyphenated_term_stays_whole(self):
        posts = [{"id": "x", "text": "這個 E-E-A-T 很重要啦"}]
        terms = [row["term"] for row in embedded_english_terms(posts)]
        self.assertIn("E-E-A-T", terms)

    def test_pure_latin_post_is_ignored(self):
        # No CJK context -> not counted as code-switching.
        posts = [{"id": "x", "text": "pure english only SEO here"}]
        self.assertEqual(embedded_english_terms(posts), [])


class VerbatimBoundaryTest(unittest.TestCase):
    def test_openers_are_real_first_sentences(self):
        boundaries = verbatim_boundaries(SYNTHETIC_POSTS)
        openers = boundaries["first_sentences"]
        self.assertTrue(openers)
        # Highest-engagement planted post (p4) leads; its opener is a real
        # first sentence containing the planted n-gram.
        top = openers[0]
        self.assertTrue(top["sentence"].startswith(PLANTED_NGRAM))
        self.assertIsNotNone(top["id"])
        # Closers are real last sentences.
        self.assertTrue(boundaries["last_sentences"])


class LexiconIntegrationTest(unittest.TestCase):
    def test_lexicon_block_present_and_populated(self):
        lex = lexicon(SYNTHETIC_POSTS)
        self.assertIn(PLANTED_NGRAM, [row["gram"] for row in lex["distinctive_ngrams"]])
        self.assertTrue(lex["sentence_final_particles"]["particles"])
        self.assertIn(PLANTED_TERM, [row["term"] for row in lex["embedded_english_terms"]])
        self.assertTrue(lex["verbatim_openers"])
        self.assertTrue(lex["verbatim_closers"])

    def test_fingerprint_end_to_end_has_lexicon(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracker = Path(tmp) / "tracker.json"
            tracker.write_text(
                json.dumps({"posts": SYNTHETIC_POSTS}, ensure_ascii=False),
                encoding="utf-8",
            )
            data = build_voice_fingerprint(tracker)
        self.assertIn("lexicon", data)
        self.assertIn(PLANTED_NGRAM, [row["gram"] for row in data["lexicon"]["distinctive_ngrams"]])
        # code_switching now carries the actual embedded terms, not just a ratio.
        code_switch = data["voice_fingerprint"]["all_posts"]["phrases"]["code_switching"]
        self.assertIn("top_embedded_terms", code_switch)
        self.assertIn(PLANTED_TERM, [row["term"] for row in code_switch["top_embedded_terms"]])


if __name__ == "__main__":
    unittest.main()
