#!/usr/bin/env python3
"""
AK-Threads-Booster: Build deterministic voice fingerprint files from a tracker.

Usage:
    python scripts/build_voice_distillation.py --tracker threads_daily_tracker.json
    python scripts/build_voice_distillation.py --tracker threads_daily_tracker.json --output-dir compiled

Outputs:
    compiled/voice_fingerprint.json
    compiled/voice_fingerprint.md

The tracker remains the source of truth. These files are derived runtime caches
for `/voice` and `/draft`; they provide statistics and source anchors, not final
brand-voice interpretation.
"""

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Make sibling scripts importable regardless of cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _atomic import configure_utf8_stdout  # noqa: E402
from _post_features import (  # noqa: E402
    engagement_score as shared_engagement_score,
    metric as shared_metric,
    post_text as shared_post_text,
    tracker_posts,
)
from typing import Any, Dict, Iterable, List, Optional, Tuple


WORD_RE = re.compile(r"[A-Za-z0-9_\-\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7f]+")

# --- Chinese-aware lexicon extraction (Fix A) --------------------------------
# A contiguous CJK run has no spaces, so WORD_RE treats it as one token. The
# lexicon layer below works on CJK runs directly: character n-grams, sentence-
# final particles, embedded Latin terms, and verbatim opener/closer sentences.
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
# Latin-script terms kept in CJK context, e.g. LCP, SEO, WebP, E-E-A-T, self-host.
LATIN_TERM_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[.\-&][A-Za-z0-9]+)*")
# Sentence boundaries for the per-100-sentence particle normalization.
SENTENCE_SPLIT_RE = re.compile(r"[\u3002\uff01\uff1f!?\n]+")
# Clause boundaries: particles are measured at the end of each clause segment,
# including before natural commas.
CLAUSE_SPLIT_RE = re.compile(r"[\u3002\uff01\uff1f!?\n\uff0c,\u3001\uff1b;\uff1a:]+")

# Sentence/clause-final particles \u2014 the strongest discriminative signal for a
# Chinese personal voice. Measured as the final character of a clause segment.
SENTENCE_FINAL_PARTICLES = (
    "\u5566", "\u5594", "\u55b2", "\u5537", "\u8036", "\u6b38", "\u8a92", "\u5427", "\u5440", "\u554a", "\u561b",
    "\u9f41", "\u54a7", "\u5167", "\u634f", "\u9912", "\u54e6", "\u56c9", "\u5462", "\u5504", "\u54a9", "\u563f", "\u5662",
)
PARTICLE_SET = set(SENTENCE_FINAL_PARTICLES)

# N-gram sizes extracted from CJK runs.
NGRAM_SIZES = (2, 3, 4)
# High-frequency function characters. An n-gram made up ONLY of these is
# suppressed as low-signal noise when ranking distinctive n-grams.
CJK_STOPWORD_CHARS = set(
    "\u7684\u4e86\u662f\u6211\u4f60\u4ed6\u5979\u5b83\u5011\u5730\u5f97\u7740\u8457\u5728\u6709\u548c\u8207\u8ddf\u5c31\u90fd\u4e5f\u4e0d\u6c92\u5f88\u592a\u9019\u90a3\u500b\u4e4b\u5176"
    "\u800c\u4f46\u4e26\u4e14\u6216\u9084\u6703\u8981\u80fd\u53ef\u4ee5\u628a\u88ab\u8b93\u5c0d\u65bc\u70ba\u4ee5\u53ca\u5230\u5f9e\u5411\u5982\u679c\u56e0\u6240\u7136\u5f8c"
    "\u4ec0\u9ebc\u600e\u9ebc\u9019\u6a23\u90a3\u6a23\u81ea\u5df1\u77e5\u9053\u89ba\u5f97\u5011\u4e00"
)
SENTENCE_RE = re.compile(r"[^。！？!?.\n]+[。！？!?.]?")
EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U00002600-\U000026FF"
    "]+",
    flags=re.UNICODE,
)

TEXT_FIELDS = ("text", "caption", "content", "body", "desc", "message")

JUDGMENT_MARKERS = [
    "我覺得",
    "我觉得",
    "我認為",
    "我认为",
    "我相信",
    "說白了",
    "说白了",
    "老實說",
    "老实说",
    "坦白說",
    "坦白说",
    "其實",
    "其实",
    "本質",
    "本质",
    "真正",
    "不是",
    "而是",
    "不只是",
    "不要",
    "不能",
    "應該",
    "应该",
    "必須",
    "必须",
    "最好",
    "honestly",
    "to be honest",
    "i think",
    "i believe",
    "the point is",
    "the key is",
]

AI_TEMPLATE_PATTERNS = [
    "總結來說",
    "总结来说",
    "綜上所述",
    "综上所述",
    "在這個快速變化的時代",
    "在这个快速变化的时代",
    "不僅如此",
    "不仅如此",
    "更重要的是",
    "moreover",
    "furthermore",
    "in today's world",
    "ultimately",
]

# High-value lexical habits. These are functional choices, not topic terms.
STYLE_PHRASE_GROUPS = {
    "stance_frame": ["我覺得", "我認為", "我看", "對我來說", "說真的", "老實說", "坦白說"],
    "connective": ["但", "不過", "可是", "所以", "因此", "反而", "結果", "而且", "至少", "再來"],
    "hedge": ["可能", "大概", "有點", "不一定", "某種程度", "我不確定"],
    "intensifier": ["其實", "真的", "根本", "超", "完全", "幾乎", "直接"],
    "reader_address": ["大家", "你們", "你", "我們"],
    "explanation_frame": ["簡單說", "換句話說", "問題是", "重點是", "這也是為什麼"],
}

MULTI_CHAR_ENDINGS = ("而已", "對吧", "好嗎", "是不是", "就這樣", "大概是這樣", "吧", "啦", "欸", "喔", "呀")

FORM_PREFERENCE_SETS = {
    "post_noun": ["貼文", "帖子", "文章", "文"],
    "contrast": ["但", "不過", "可是", "然而"],
    "causality": ["所以", "因此", "因而", "這也是為什麼"],
    "opinion": ["我覺得", "我認為", "我看", "對我來說"],
    "reader_address": ["大家", "你們", "各位"],
}

TRANSITION_CANDIDATES = [
    "但",
    "但是",
    "可是",
    "所以",
    "因為",
    "因为",
    "然後",
    "然后",
    "其實",
    "其实",
    "說真的",
    "说真的",
    "老實說",
    "老实说",
    "換句話說",
    "换句话说",
    "反過來說",
    "反过来说",
    "問題是",
    "问题是",
    "重點是",
    "重点是",
    "anyway",
    "honestly",
    "but",
    "so",
    "because",
]


def parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


def sort_key(post: Dict[str, Any]) -> datetime:
    return parse_iso(str(post.get("created_at") or "")) or datetime.min.replace(tzinfo=timezone.utc)


def tracker_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def summarize_text(text: str, limit: int = 140) -> str:
    compact = compact_space(text)
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "..."


def post_text(post: Dict[str, Any]) -> str:
    return shared_post_text(post)


def metric(post: Dict[str, Any], name: str) -> int:
    if name == "shares":
        return (shared_metric(post, "shares") or 0) + (shared_metric(post, "reposts") or 0)
    return shared_metric(post, name) or 0


def engagement_score(post: Dict[str, Any]) -> int:
    return shared_engagement_score(post)


def word_tokens(text: str) -> List[str]:
    return [token.lower() for token in WORD_RE.findall(text) if token.strip()]


def word_count(text: str) -> int:
    # Space-delimited token counts collapse a whole Chinese sentence to one.
    # Use CJK characters as content units and normal tokens for the remainder.
    cjk_chars = sum(len(run) for run in CJK_RUN_RE.findall(text))
    non_cjk_text = CJK_RUN_RE.sub(" ", text)
    return cjk_chars + len(word_tokens(non_cjk_text))


def split_paragraphs(text: str) -> List[str]:
    return [p.strip() for p in re.split(r"\n\s*\n|\r\n\s*\r\n", text.strip()) if p.strip()]


def split_sentences(text: str) -> List[str]:
    sentences = [m.group(0).strip() for m in SENTENCE_RE.finditer(text) if m.group(0).strip()]
    return sentences or ([text.strip()] if text.strip() else [])


def percentile(values: List[int], pct: float) -> Optional[float]:
    if not values:
        return None
    values = sorted(values)
    if len(values) == 1:
        return float(values[0])
    position = (len(values) - 1) * pct
    low = math.floor(position)
    high = math.ceil(position)
    if low == high:
        return float(values[low])
    return values[low] + (values[high] - values[low]) * (position - low)


def stable_mean(values: Iterable[int]) -> Optional[float]:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(float(statistics.mean(clean)), 2)


def phase_name(index: int) -> str:
    return ("early", "middle", "recent")[index]


def top_engagement_posts(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not posts:
        return []
    limit = max(3, math.ceil(len(posts) * 0.2))
    limit = min(limit, 25)
    return sorted(posts, key=engagement_score, reverse=True)[:limit]


def phase_posts(posts: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    ordered = sorted(posts, key=sort_key)
    if not ordered:
        return {"early": [], "middle": [], "recent": []}
    phases = {"early": [], "middle": [], "recent": []}
    for idx, post in enumerate(ordered):
        bucket = min(2, int(idx * 3 / len(ordered)))
        phases[phase_name(bucket)].append(post)
    return phases


def classify_opening(text: str) -> str:
    first = split_sentences(text)[0] if text.strip() else ""
    lowered = first.lower()
    if "?" in first or "？" in first:
        return "question_opening"
    if re.search(r"\b\d+|\d+\b|[一二三四五六七八九十]+個|[一二三四五六七八九十]+个", first):
        return "number_or_result_opening"
    if any(marker in lowered for marker in ("我", "最近", "昨天", "today", "i ")):
        return "personal_experience_opening"
    if any(marker in first for marker in ("不是", "不只是", "其實", "其实", "說白了", "说白了")):
        return "judgment_or_contrast_opening"
    if any(marker in lowered for marker in ("how to", "怎麼", "怎么", "如何")):
        return "how_to_opening"
    return "direct_statement_opening"


def classify_ending(text: str) -> str:
    last = split_sentences(text)[-1] if text.strip() else ""
    lowered = last.lower()
    if "?" in last or "？" in last:
        return "question_ending"
    if any(marker in last for marker in ("留言", "告訴我", "告诉我", "分享", "你覺得", "你觉得")):
        return "explicit_cta_ending"
    if any(marker in last for marker in ("不要", "別", "别", "記得", "记得", "可以先", "試試", "试试")):
        return "action_advice_ending"
    if any(marker in last for marker in ("。", ".", "！", "!")) and len(last) <= 28:
        return "clean_cut_ending"
    if any(marker in lowered for marker in ("honestly", "anyway", "that's it")):
        return "personal_aside_ending"
    return "soft_landing_ending"


def pattern_inventory(posts: List[Dict[str, Any]], classifier, label: str) -> List[Dict[str, Any]]:
    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    high_ids = {p.get("id") for p in top_engagement_posts(posts)}
    for post in posts:
        text = post_text(post)
        if not text:
            continue
        buckets[classifier(text)].append(post)
    inventory = []
    for pattern, bucket in sorted(buckets.items(), key=lambda item: (-len(item[1]), item[0])):
        best = sorted(bucket, key=engagement_score, reverse=True)[:3]
        inventory.append({
            "pattern": pattern,
            "count": len(bucket),
            "high_engagement_count": sum(1 for post in bucket if post.get("id") in high_ids),
            "examples": [
                {
                    "id": post.get("id"),
                    "score": engagement_score(post),
                    "excerpt": summarize_text(post_text(post), 120),
                }
                for post in best
            ],
            "label": label,
        })
    return inventory


def top_counter(counter: Counter, limit: int = 20) -> List[Dict[str, Any]]:
    return [{"value": key, "count": value} for key, value in counter.most_common(limit)]


def phrase_inventory(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    openers = Counter()
    closers = Counter()
    transitions = Counter()
    tokens = Counter()
    emoji = Counter()
    punctuation = Counter()
    code_switch_posts = 0
    posts_with_emoji = 0
    for post in posts:
        text = post_text(post)
        if not text:
            continue
        compact = compact_space(text)
        openers[compact[:18]] += 1
        closers[compact[-18:]] += 1
        for candidate in TRANSITION_CANDIDATES:
            count = text.lower().count(candidate.lower())
            if count:
                transitions[candidate] += count
        for token in word_tokens(text):
            if len(token) >= 2:
                tokens[token] += 1
        emojis = EMOJI_RE.findall(text)
        if emojis:
            posts_with_emoji += 1
        for chunk in emojis:
            for char in chunk:
                emoji[char] += 1
        if re.search(r"[A-Za-z]{3,}", text) and re.search(r"[\u4e00-\u9fff]", text):
            code_switch_posts += 1
        for mark in ("?", "？", "!", "！", "...", "…", "(", ")", "（", "）", ":", "："):
            punctuation[mark] += text.count(mark)
    return {
        "openers": top_counter(openers, 15),
        "closers": top_counter(closers, 15),
        "transition_words": top_counter(transitions, 20),
        "content_words": top_counter(tokens, 30),
        "emoji_usage": {
            "posts_with_emoji": posts_with_emoji,
            "usage_pct": round(posts_with_emoji / max(len(posts), 1) * 100, 1),
            "top_emoji": top_counter(emoji, 15),
        },
        "punctuation": top_counter(punctuation, 20),
        "code_switching": {
            "posts_with_mixed_latin_cjk": code_switch_posts,
            "usage_pct": round(code_switch_posts / max(len(posts), 1) * 100, 1),
            "top_embedded_terms": embedded_english_terms(posts, limit=20),
        },
    }


# --- Lexicon extraction (Fix A) ----------------------------------------------

def cjk_ngrams_in_text(text: str, sizes: Tuple[int, ...] = NGRAM_SIZES) -> List[str]:
    """Character-level n-grams inside each contiguous CJK run."""
    grams: List[str] = []
    for run in CJK_RUN_RE.findall(text):
        for n in sizes:
            if len(run) < n:
                continue
            for i in range(len(run) - n + 1):
                grams.append(run[i : i + n])
    return grams


def is_stopword_gram(gram: str) -> bool:
    return all(char in CJK_STOPWORD_CHARS for char in gram)


def distinctive_ngrams(posts: List[Dict[str, Any]], limit: int = 30) -> List[Dict[str, Any]]:
    """Frequency + document-frequency filtered CJK n-grams, ranked by TF.

    Keeps only n-grams appearing in at least `df_threshold` posts (>=3 posts,
    or ~10% for small corpora), drops all-stopword grams, then ranks by term
    frequency. This replaces the count=1 noise from treating a CJK run as one
    token.
    """
    tf: Counter = Counter()
    df: Counter = Counter()
    text_posts = 0
    for post in posts:
        text = post_text(post)
        if not text:
            continue
        text_posts += 1
        grams = cjk_ngrams_in_text(text)
        for gram in grams:
            tf[gram] += 1
        for gram in set(grams):
            df[gram] += 1
    if text_posts == 0:
        return []
    df_threshold = 3 if text_posts >= 30 else max(2, math.ceil(text_posts * 0.10))
    rows = [
        {"gram": gram, "tf": freq, "df": df[gram], "n": len(gram)}
        for gram, freq in tf.items()
        if df[gram] >= df_threshold and not is_stopword_gram(gram)
    ]
    rows.sort(key=lambda row: (-row["tf"], -row["df"], -row["n"], row["gram"]))
    return rows[:limit]


def post_topic_cluster(post: Dict[str, Any]) -> str:
    signals = post.get("algorithm_signals") if isinstance(post.get("algorithm_signals"), dict) else {}
    freshness = signals.get("topic_freshness") if isinstance(signals.get("topic_freshness"), dict) else {}
    cluster = freshness.get("semantic_cluster")
    if cluster:
        return str(cluster).strip().lower()
    topics = post.get("topics") or []
    if topics:
        return " / ".join(str(topic).strip().lower() for topic in topics[:2] if str(topic).strip())
    return str(post.get("content_type") or "uncategorized").strip().lower()


def recent_scope(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    dated = [(sort_key(post), post) for post in posts if sort_key(post).year > 1900]
    if not dated:
        count = max(3, math.ceil(len(posts) / 3)) if posts else 0
        return list(posts[-count:]) if count else []
    latest = max(item[0] for item in dated)
    recent = [post for created, post in dated if created >= latest - timedelta(days=90)]
    if len(recent) >= 3:
        return recent
    return [post for _, post in sorted(dated, key=lambda item: item[0], reverse=True)[: min(5, len(dated))]]


def phrase_context(text: str, phrase: str, limit: int = 120) -> str:
    for sentence in split_sentences(text):
        if phrase.lower() in sentence.lower():
            return summarize_text(sentence, limit)
    return summarize_text(text, limit)


def phrase_position(text: str, phrase: str) -> str:
    index = text.lower().find(phrase.lower())
    if index < 0:
        return "unknown"
    ratio = index / max(len(text), 1)
    if ratio <= 0.2:
        return "open"
    if ratio >= 0.8:
        return "close"
    return "mid"


def lexical_form_preferences(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    for choice_id, variants in FORM_PREFERENCE_SETS.items():
        counts: Counter = Counter()
        sources: Dict[str, List[str]] = defaultdict(list)
        for post in posts:
            text = post_text(post)
            pid = str(post.get("id") or "unknown")
            for variant in variants:
                count = text.lower().count(variant.lower())
                if count:
                    counts[variant] += count
                    if pid not in sources[variant] and len(sources[variant]) < 5:
                        sources[variant].append(pid)
        total = sum(counts.values())
        if not total:
            continue
        preferred, top_count = counts.most_common(1)[0]
        rows.append({
            "choice_id": choice_id,
            "preferred_surface": preferred,
            "share": round(top_count / total, 3),
            "total_count": total,
            "status": "preferred" if total >= 3 and top_count / total >= 0.6 else "mixed",
            "variants": [
                {"surface": variant, "count": count, "source_ids": sources[variant]}
                for variant, count in counts.most_common()
            ],
        })
    return rows


def lexical_phrase_profiles(posts: List[Dict[str, Any]], limit: int = 50) -> List[Dict[str, Any]]:
    recent_ids = {post.get("id") for post in recent_scope(posts)}
    high_ids = {post.get("id") for post in top_engagement_posts(posts)}
    clusters = {post_topic_cluster(post) for post in posts if post_text(post)}
    curated_kind = {
        phrase: kind for kind, phrases in STYLE_PHRASE_GROUPS.items() for phrase in phrases
    }
    candidates = set(curated_kind) | set(MULTI_CHAR_ENDINGS)
    candidates.update(row["gram"] for row in distinctive_ngrams(posts, limit=120))
    rows = []
    for phrase in candidates:
        tf = 0
        sources = []
        source_clusters = set()
        positions: Counter = Counter()
        examples = []
        recent_df = 0
        high_df = 0
        for post in posts:
            text = post_text(post)
            count = text.lower().count(phrase.lower())
            if not count:
                continue
            tf += count
            pid = post.get("id")
            if pid not in sources:
                sources.append(pid)
            source_clusters.add(post_topic_cluster(post))
            positions[phrase_position(text, phrase)] += 1
            if pid in recent_ids:
                recent_df += 1
            if pid in high_ids:
                high_df += 1
            if len(examples) < 3:
                examples.append({"id": pid, "text": phrase_context(text, phrase)})
        df = len(sources)
        if df < 2:
            continue
        dispersion = round(len(source_clusters) / max(len(clusters), 1), 3)
        matched_kinds = [kind_name for marker, kind_name in curated_kind.items() if marker in phrase]
        if matched_kinds:
            kind = matched_kinds[0]
        elif any(phrase.endswith(ending) for ending in MULTI_CHAR_ENDINGS):
            kind = "ending"
        elif len(clusters) >= 3 and len(source_clusters) >= 2 and dispersion >= 0.4:
            # Cross-topic spread is necessary but not sufficient: domain words
            # can span many clusters. Keep them unverified until a correction
            # pair/user confirmation or a functional-frame rule promotes them.
            kind = "unverified_phrase"
        else:
            kind = "domain_term"
        if df >= 5 and recent_df and kind not in {"domain_term", "unverified_phrase"}:
            confidence = "Strong"
        elif df >= 3 and kind not in {"domain_term", "unverified_phrase"}:
            confidence = "Usable"
        else:
            confidence = "Directional"
        rows.append({
            "surface": phrase,
            "canonical": phrase.casefold(),
            "kind": kind,
            "tf": tf,
            "df": df,
            "post_rate": round(df / max(len(posts), 1), 3),
            "source_ids": sources[:5],
            "positions": dict(positions),
            "scopes": {"recent_df": recent_df, "high_engagement_df": high_df},
            "topic_cluster_count": len(source_clusters),
            "topic_dispersion": dispersion,
            "examples": examples,
            "confidence": confidence,
        })
    rows.sort(key=lambda row: (
        row["kind"] == "domain_term",
        -row["topic_cluster_count"],
        -row["df"],
        -row["tf"],
        row["surface"],
    ))
    return rows[:limit]


def register_profiles(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for post in posts:
        register = normalize_register(post.get("content_type"))
        buckets[register].append(post)
    rows = []
    for register, bucket in sorted(buckets.items(), key=lambda item: len(item[1]), reverse=True):
        if register == "unknown" or len(bucket) < 3:
            continue
        phrases = [row for row in lexical_phrase_profiles(bucket, limit=20) if row["kind"] not in {"domain_term", "unverified_phrase"}]
        rows.append({
            "register": register,
            "post_count": len(bucket),
            "source_ids": [post.get("id") for post in sorted(bucket, key=engagement_score, reverse=True)[:8]],
            "rhythm": rhythm_stats(bucket),
            "top_phrases": phrases[:8],
            "form_preferences": lexical_form_preferences(bucket),
            "particles": particle_stats(bucket),
        })
    return rows


def normalize_register(value: Any) -> str:
    register = str(value or "unknown").strip().lower()
    if "串文" in register or register.startswith("thread"):
        return "thread"
    if any(marker in register for marker in ("reply", "回覆", "留言")):
        return "reply"
    if any(marker in register for marker in ("tutorial", "教學", "how-to", "how_to")):
        return "tutorial"
    if any(marker in register for marker in ("field", "實測", "心得", "case")):
        return "field-note"
    return register


def particle_stats(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Clause-final particle frequency with clause and post denominators."""
    counts: Counter = Counter()
    total_sentences = 0
    total_clauses = 0
    posts_with: Counter = Counter()
    for post in posts:
        text = post_text(post)
        if not text:
            continue
        sentences = [s for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
        total_sentences += len(sentences)
        seen_in_post = set()
        for clause in CLAUSE_SPLIT_RE.split(text):
            stripped = EMOJI_RE.sub("", clause).strip()
            if not stripped:
                continue
            total_clauses += 1
            for ending in MULTI_CHAR_ENDINGS:
                if stripped.endswith(ending):
                    counts[ending] += 1
                    seen_in_post.add(ending)
                    break
        for ending in seen_in_post:
            posts_with[ending] += 1
    particles = [
        {
            "particle": particle,
            "count": count,
            "per_100_clauses": round(count / total_clauses * 100, 2) if total_clauses else 0.0,
            "posts_with": posts_with[particle],
            "post_rate": round(posts_with[particle] / max(len(posts), 1), 3),
        }
        for particle, count in counts.most_common()
    ]
    return {"total_sentences": total_sentences, "total_clauses": total_clauses, "particles": particles}


def embedded_english_terms(posts: List[Dict[str, Any]], limit: int = 20) -> List[Dict[str, Any]]:
    """Latin terms with casefolded counts, preferred surface, provenance and context."""
    counts: Counter = Counter()
    variants: Dict[str, Counter] = defaultdict(Counter)
    sources: Dict[str, List[str]] = defaultdict(list)
    examples: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for post in posts:
        text = post_text(post)
        if not text or not CJK_RUN_RE.search(text):
            continue
        pid = str(post.get("id") or "unknown")
        for term in LATIN_TERM_RE.findall(text):
            if len(term) < 2:
                continue
            canonical = term.casefold()
            counts[canonical] += 1
            variants[canonical][term] += 1
            if pid not in sources[canonical] and len(sources[canonical]) < 5:
                sources[canonical].append(pid)
            if len(examples[canonical]) < 3:
                examples[canonical].append({"id": pid, "text": phrase_context(text, term)})
    rows = []
    for canonical, count in counts.most_common(limit):
        preferred = variants[canonical].most_common(1)[0][0]
        rows.append({
            "term": preferred,
            "canonical": canonical,
            "count": count,
            "df": len(sources[canonical]),
            "variants": [{"surface": surface, "count": n} for surface, n in variants[canonical].most_common()],
            "source_ids": sources[canonical],
            "examples": examples[canonical],
        })
    return rows


def verbatim_boundaries(posts: List[Dict[str, Any]], limit: int = 10) -> Dict[str, Any]:
    """Verbatim first and last sentences from the highest-engagement posts."""
    openers: List[Dict[str, Any]] = []
    closers: List[Dict[str, Any]] = []
    seen_open: set = set()
    seen_close: set = set()
    for post in sorted(posts, key=engagement_score, reverse=True):
        text = post_text(post)
        if not text:
            continue
        sentences = split_sentences(text)
        if not sentences:
            continue
        first = sentences[0].strip()
        last = sentences[-1].strip()
        if first and first not in seen_open and len(openers) < limit:
            seen_open.add(first)
            openers.append({"id": post.get("id"), "score": engagement_score(post), "sentence": first[:160]})
        if last and last not in seen_close and len(closers) < limit:
            seen_close.add(last)
            closers.append({"id": post.get("id"), "score": engagement_score(post), "sentence": last[:160]})
    return {"first_sentences": openers, "last_sentences": closers}


def lexicon(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    boundaries = verbatim_boundaries(posts)
    return {
        "distinctive_ngrams": distinctive_ngrams(posts),
        "sentence_final_particles": particle_stats(posts),
        "embedded_english_terms": embedded_english_terms(posts),
        "verbatim_openers": boundaries["first_sentences"],
        "verbatim_closers": boundaries["last_sentences"],
        "instruction": (
            "Counts are deterministic, but raw n-grams may be topic vocabulary. Only functional "
            "phrases/endings with provenance or explicit corrections enter voice_core. English-term "
            "casing and verbatim boundaries are evidence anchors, not automatic copy rules."
        ),
    }


def rhythm_stats(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    word_counts = []
    paragraph_counts = []
    sentence_counts = []
    first_sentence_lengths = []
    nonempty_line_counts = []
    line_lengths = []
    single_line_paragraphs = 0
    total_paragraphs = 0
    for post in posts:
        text = post_text(post)
        if not text:
            continue
        paragraphs = split_paragraphs(text)
        sentences = split_sentences(text)
        nonempty_lines = [line.strip() for line in text.splitlines() if line.strip()]
        word_counts.append(word_count(text))
        paragraph_counts.append(len(paragraphs))
        sentence_counts.append(len(sentences))
        if sentences:
            first_sentence_lengths.append(word_count(sentences[0]))
        nonempty_line_counts.append(len(nonempty_lines))
        line_lengths.extend(word_count(line) for line in nonempty_lines)
        for paragraph in paragraphs:
            total_paragraphs += 1
            if "\n" not in paragraph and len(paragraph) <= 70:
                single_line_paragraphs += 1
    return {
        "word_count": {
            "avg": stable_mean(word_counts),
            "p25": percentile(word_counts, 0.25),
            "p50": percentile(word_counts, 0.5),
            "p75": percentile(word_counts, 0.75),
        },
        "paragraph_count_avg": stable_mean(paragraph_counts),
        "sentence_count_avg": stable_mean(sentence_counts),
        "first_sentence_word_count_avg": stable_mean(first_sentence_lengths),
        "nonempty_line_count_avg": stable_mean(nonempty_line_counts),
        "line_length": {
            "avg": stable_mean(line_lengths),
            "p25": percentile(line_lengths, 0.25),
            "p50": percentile(line_lengths, 0.5),
            "p75": percentile(line_lengths, 0.75),
        },
        "single_line_paragraph_ratio": round(single_line_paragraphs / max(total_paragraphs, 1), 3),
    }


THREAD_PARTS_RE = re.compile(r"(\d+)\s*則")
AUTHORSHIP_SIDECAR = "voice_authorship.json"
MIN_CHARS_PER_THREAD_PART = 60
MIN_VOICE_CORPUS = 10

# Generic cross-topic voice markers tracked for drift. Topic words are
# deliberately excluded so a fading subject never reads as a fading habit.
DRIFT_MARKERS = (
    "真的", "其實", "直接", "根本", "反而", "結果", "而且", "所以", "但是", "不過", "甚至",
    "基本上", "估計", "老實說", "說真的", "坦白說", "說穿了", "說白了", "簡單來說", "換句話說",
    "我覺得", "我認為", "我自己", "蠻", "超級", "離譜", "幹", "爽", "猛", "屌", "笑死", "大家", "我們",
)
DRIFT_PUNCTUATION = ("！", "!", "？", "?", "…", "......")


def thread_part_count(post: Dict[str, Any]) -> int:
    parts = post.get("thread_parts")
    if isinstance(parts, list) and parts:
        return len(parts)
    match = THREAD_PARTS_RE.search(str(post.get("content_type") or ""))
    return int(match.group(1)) if match else 1


def text_is_complete(post: Dict[str, Any]) -> bool:
    """False when the stored text is visibly only a headline of a longer thread.

    Scrapers often keep just the first line of a multi-part thread. Such rows
    still carry topic and metrics, but they distort rhythm, layout and
    exemplar selection, so voice statistics must skip them.
    """
    explicit = post.get("text_complete")
    if isinstance(explicit, bool):
        return explicit
    parts = thread_part_count(post)
    if parts < 2:
        return True
    return len(post_text(post)) >= MIN_CHARS_PER_THREAD_PART * parts


def load_authorship(tracker_path: Path) -> Dict[str, Any]:
    """Optional sidecar marking posts that were AI-drafted or ghostwritten.

    Format: {"assisted_ids": [...], "self_ids": [...],
             "assisted_ranges": [["YYYY-MM-DD", "YYYY-MM-DD"], ...]}
    Learning voice from assisted posts feeds the model its own style back, so
    they stay out of the voice corpus (they still count for topics/metrics).
    """
    path = tracker_path.parent / AUTHORSHIP_SIDECAR
    empty = {"assisted_ids": set(), "self_ids": set(), "assisted_ranges": [], "source": None}
    if not path.exists():
        return empty
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    ranges = []
    for row in raw.get("assisted_ranges") or []:
        if isinstance(row, (list, tuple)) and len(row) == 2:
            ranges.append((str(row[0])[:10], str(row[1])[:10]))
    return {
        "assisted_ids": {str(item) for item in raw.get("assisted_ids") or []},
        "self_ids": {str(item) for item in raw.get("self_ids") or []},
        "assisted_ranges": ranges,
        "source": path.name,
    }


def post_authorship(post: Dict[str, Any], authorship: Optional[Dict[str, Any]] = None) -> str:
    field = str(post.get("authorship") or "").strip().lower()
    if field in {"self", "assisted", "ghost"}:
        return "assisted" if field == "ghost" else field
    authorship = authorship or {}
    pid = str(post.get("id") or "")
    if pid in authorship.get("self_ids", set()):
        return "self"
    if pid in authorship.get("assisted_ids", set()):
        return "assisted"
    day = str(post.get("created_at") or "")[:10]
    for start, end in authorship.get("assisted_ranges", []):
        if day and start <= day <= end:
            return "assisted"
    return "unknown"


def voice_corpus(posts: List[Dict[str, Any]], authorship: Optional[Dict[str, Any]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    complete = [post for post in posts if post_text(post) and text_is_complete(post)]
    own = [post for post in complete if post_authorship(post, authorship) != "assisted"]
    if len(own) >= MIN_VOICE_CORPUS:
        corpus, mode = own, "complete_self_or_unknown"
    elif len(complete) >= MIN_VOICE_CORPUS:
        corpus, mode = complete, "complete_only_authorship_ignored"
    else:
        corpus, mode = posts, "all_posts_fallback"
    incomplete_ids = [post.get("id") for post in posts if post_text(post) and not text_is_complete(post)]
    assisted_ids = [post.get("id") for post in complete if post_authorship(post, authorship) == "assisted"]
    return corpus, {
        "mode": mode,
        "total_posts": len(posts),
        "voice_corpus_posts": len(corpus),
        "excluded_incomplete_count": len(incomplete_ids),
        "excluded_incomplete_ids": incomplete_ids[:40],
        "excluded_assisted_count": len(assisted_ids) if mode == "complete_self_or_unknown" else 0,
        "excluded_assisted_ids": assisted_ids[:40] if mode == "complete_self_or_unknown" else [],
        "authorship_source": (authorship or {}).get("source"),
        "instruction": (
            "Voice statistics use only complete, non-assisted posts. Truncated headline-only rows and "
            "AI-assisted posts still count for topics and metrics, never for rhythm, layout or exemplars."
        ),
    }


def layout_stats(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """How the author uses line breaks, independent of blank-line paragraphs.

    A post written as one paragraph per line with no blank lines looks like a
    single paragraph to `split_paragraphs`; this block measures it directly.
    """
    gap_rates = []
    sentences_per_line = Counter()
    line_lengths = []
    styles = Counter()
    multi_line_posts = 0
    for post in posts:
        text = post_text(post)
        if not text:
            continue
        raw_lines = text.strip().splitlines()
        nonempty = [line.strip() for line in raw_lines if line.strip()]
        for line in nonempty:
            line_lengths.append(word_count(line))
            count = len([s for s in re.split(r"[。！？!?]+", line) if s.strip()])
            sentences_per_line[min(count, 4)] += 1
        if len(nonempty) < 3:
            styles["short_or_wall"] += 1
            continue
        multi_line_posts += 1
        breaks = len(nonempty) - 1
        blank_gaps = len(re.findall(r"\n\s*\n", text.strip()))
        rate = blank_gaps / max(breaks, 1)
        gap_rates.append(rate)
        if rate >= 0.6:
            styles["blank_line_paragraphs"] += 1
        elif rate <= 0.2:
            styles["line_is_paragraph"] += 1
        else:
            styles["mixed"] += 1
    total_lines = sum(sentences_per_line.values())
    dominant = None
    ranked = [(key, value) for key, value in styles.most_common() if key != "short_or_wall"]
    if ranked and ranked[0][1] >= max(2, multi_line_posts * 0.5):
        dominant = ranked[0][0]
    return {
        "multi_line_posts": multi_line_posts,
        "dominant_style": dominant,
        "style_counts": dict(styles),
        "blank_gap_rate_median": round(statistics.median(gap_rates), 3) if gap_rates else None,
        "sentences_per_line_share": {
            ("4+" if key == 4 else str(key)): round(value / max(total_lines, 1), 3)
            for key, value in sorted(sentences_per_line.items())
        },
        "line_length": {
            "p25": percentile(line_lengths, 0.25),
            "p50": percentile(line_lengths, 0.5),
            "p75": percentile(line_lengths, 0.75),
        },
    }


def marker_drift(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compare marker rates in the recent third against the earlier two thirds.

    Catchphrases fade. A profile built on the whole history freezes old habits
    into drafting rules; this table lets `/voice` demote them explicitly.
    """
    ordered = [post for post in sorted(posts, key=sort_key) if post_text(post)]
    if len(ordered) < 6:
        return {"status": "insufficient_posts", "markers": []}
    cut = len(ordered) - max(2, len(ordered) // 3)
    earlier, recent = ordered[:cut], ordered[cut:]
    earlier_text = "\n".join(post_text(post) for post in earlier)
    recent_text = "\n".join(post_text(post) for post in recent)
    earlier_units = max(word_count(earlier_text), 1)
    recent_units = max(word_count(recent_text), 1)
    emoji = Counter(ch for chunk in EMOJI_RE.findall(earlier_text + recent_text) for ch in chunk if not ch.isspace())
    candidates = list(DRIFT_MARKERS) + list(MULTI_CHAR_ENDINGS) + list(DRIFT_PUNCTUATION)
    candidates += [ch for ch, count in emoji.most_common(12) if count >= 3 and ch not in candidates]
    rows = []
    for marker in candidates:
        early_count = earlier_text.count(marker)
        recent_count = recent_text.count(marker)
        if early_count + recent_count < 4:
            continue
        early_rate = early_count * 1000 / earlier_units
        recent_rate = recent_count * 1000 / recent_units
        if early_count >= 3 and recent_rate <= early_rate * 0.35:
            status = "fading"
        elif recent_count >= 3 and recent_rate >= max(early_rate, 0.01) * 2:
            status = "rising"
        else:
            status = "stable"
        rows.append({
            "marker": marker,
            "status": status,
            "earlier_per_1k": round(early_rate, 3),
            "recent_per_1k": round(recent_rate, 3),
            "earlier_count": early_count,
            "recent_count": recent_count,
            "recent_source_ids": [post.get("id") for post in recent if marker in post_text(post)][:3],
        })
    order = {"fading": 0, "rising": 1, "stable": 2}
    rows.sort(key=lambda row: (order[row["status"]], -abs(row["recent_per_1k"] - row["earlier_per_1k"])))
    return {
        "status": "ok",
        "earlier_posts": len(earlier),
        "recent_posts": len(recent),
        "recent_since": str(recent[0].get("created_at") or "")[:10],
        "markers": rows,
        "instruction": (
            "Fading markers are Historical-only: keep them out of /draft checklists and signature lists. "
            "Rising markers describe the current voice. Rates are per 1k content units (CJK chars + tokens)."
        ),
    }


def extract_user_replies(post: Dict[str, Any]) -> List[str]:
    replies = []
    own = post.get("my_replies")
    if isinstance(own, list):
        # `my_replies` is written by the refresh flow for the account owner, so
        # bare strings here are the user's own voice, unlike audience comments.
        for item in own:
            if isinstance(item, str) and item.strip():
                replies.append(item.strip())
            elif isinstance(item, dict):
                for field in TEXT_FIELDS:
                    value = item.get(field)
                    if isinstance(value, str) and value.strip():
                        replies.append(value.strip())
                        break
    raw_comments = []
    for field in ("comments", "comment_list", "replies", "comment_replies"):
        value = post.get(field)
        if isinstance(value, list):
            raw_comments.extend(value)
    for comment in raw_comments:
        if isinstance(comment, str):
            # Bare tracker comments are audience text. Without an explicit
            # author flag they must not teach the user's reply voice.
            continue
        if not isinstance(comment, dict):
            continue
        is_author = any(
            bool(comment.get(flag))
            for flag in ("is_author", "is_user", "author_reply", "from_owner", "from_self")
        )
        text = ""
        for field in TEXT_FIELDS:
            value = comment.get(field)
            if isinstance(value, str) and value.strip():
                text = value.strip()
                break
        if is_author and text:
            replies.append(text)
    return replies


def comment_reply_stats(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    replies = []
    for post in posts:
        replies.extend(extract_user_replies(post))
    return {
        "reply_count": len(replies),
        "avg_reply_word_count": stable_mean(word_count(reply) for reply in replies),
        "sample_replies": [summarize_text(reply, 120) for reply in replies[:10]],
    }


def belief_candidates(posts: List[Dict[str, Any]], limit: int = 80) -> List[Dict[str, Any]]:
    candidates = []
    for post in posts:
        text = post_text(post)
        if not text:
            continue
        for sentence in split_sentences(text):
            lowered = sentence.lower()
            markers = [marker for marker in JUDGMENT_MARKERS if marker.lower() in lowered]
            if not markers:
                continue
            if len(sentence) < 8:
                continue
            candidates.append({
                "id": post.get("id"),
                "created_at": post.get("created_at"),
                "score": engagement_score(post),
                "markers": markers[:5],
                "sentence": sentence[:240],
                "post_excerpt": summarize_text(text, 120),
            })
    return sorted(candidates, key=lambda row: row["score"], reverse=True)[:limit]


def anti_voice_candidates(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    text = "\n".join(post_text(post) for post in posts)
    total = len(posts)
    rows = []
    for pattern in AI_TEMPLATE_PATTERNS:
        count = text.lower().count(pattern.lower())
        if count <= max(1, math.floor(total * 0.02)):
            rows.append({
                "pattern": pattern,
                "observed_count": count,
                "candidate_rule": "Treat as possible not-me phrasing; verify in Manual Refinements before making it a hard rule.",
            })
    return rows


def temporal_shift(posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    phases = phase_posts(posts)
    result = {}
    for name, bucket in phases.items():
        openings = pattern_inventory(bucket, classify_opening, "opening")
        endings = pattern_inventory(bucket, classify_ending, "ending")
        result[name] = {
            "post_count": len(bucket),
            "top_opening": openings[0]["pattern"] if openings else None,
            "top_ending": endings[0]["pattern"] if endings else None,
            "rhythm": rhythm_stats(bucket),
            "engagement_median": percentile([engagement_score(post) for post in bucket], 0.5),
        }
    stable = []
    for key in ("top_opening", "top_ending"):
        values = [result[name].get(key) for name in ("early", "middle", "recent") if result[name].get(key)]
        if values and len(set(values)) == 1:
            stable.append({"feature": key, "value": values[0]})
    return {"phases": result, "stable_signals": stable}


def calibration_pairs(posts: List[Dict[str, Any]], limit: int = 3) -> List[Dict[str, Any]]:
    pairs = []
    for post in top_engagement_posts(posts)[:limit]:
        text = post_text(post)
        if not text:
            continue
        pairs.append({
            "id": post.get("id"),
            "score": engagement_score(post),
            "good_version_anchor": summarize_text(text, 280),
            "bad_version_prompt": (
                "Generate a deliberately generic AI-ish version of this same idea, then explain why the original "
                "sounds closer to the user. Do not use the bad version for drafting."
            ),
        })
    return pairs


def load_posts(tracker_path: Path) -> List[Dict[str, Any]]:
    tracker = json.loads(tracker_path.read_text(encoding="utf-8"))
    if isinstance(tracker, list):
        posts = tracker
    else:
        posts = tracker_posts(tracker)
    return [post for post in posts if isinstance(post, dict)]


def correction_feature_terms(text: str) -> set:
    terms = {term.casefold() for term in LATIN_TERM_RE.findall(text)}
    terms.update(cjk_ngrams_in_text(text, sizes=(2, 3)))
    return terms


def load_voice_corrections(path: Path, limit: int = 50) -> Dict[str, Any]:
    if not path.exists():
        return {"entries": [], "valid_count": 0, "invalid_count": 0, "coverage_notes": "No correction log found."}
    raw_entries = []
    invalid = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            invalid += 1
            continue
        rejected = str(row.get("rejected_text") or row.get("rejected") or "").strip()
        preferred = str(row.get("preferred_text") or row.get("preferred") or "").strip()
        signal = str(row.get("user_signal") or "").strip()
        if not rejected or not preferred or not signal:
            invalid += 1
            continue
        removed = sorted(correction_feature_terms(rejected) - correction_feature_terms(preferred))[:20]
        added = sorted(correction_feature_terms(preferred) - correction_feature_terms(rejected))[:20]
        signature = "|".join(removed[:5]) + "->" + "|".join(added[:5])
        raw_entries.append({
            "timestamp": row.get("timestamp") or row.get("ts"),
            "topic": row.get("topic"),
            "format": row.get("format"),
            "rejected_text": rejected,
            "preferred_text": preferred,
            "user_signal": signal,
            "feature_deltas": {"removed": removed, "added": added},
            "signature": signature,
            "explicit_confirmed": bool(row.get("confirmed")) or str(row.get("status") or "").lower() == "confirmed",
        })
    recurrence = Counter(entry["signature"] for entry in raw_entries if entry["signature"] != "->")
    entries = []
    for entry in raw_entries[-limit:]:
        repeat_count = recurrence.get(entry["signature"], 1)
        status = "confirmed" if entry.pop("explicit_confirmed") else ("candidate" if repeat_count >= 2 else "pair")
        entry["recurrence_count"] = repeat_count
        entry["status"] = status
        entries.append(entry)
    return {
        "entries": entries,
        "valid_count": len(raw_entries),
        "invalid_count": invalid,
        "coverage_notes": "Corrections are contrast pairs. Only explicit confirmation becomes a hard rule.",
    }


def load_generation_feedback(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {"exemplars": [], "valid_count": 0, "invalid_count": 0, "coverage_notes": "No generation feedback log found."}
    stats: Dict[str, Counter] = defaultdict(Counter)
    invalid = 0
    valid = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            invalid += 1
            continue
        exemplar_ids = row.get("exemplar_ids")
        outcome = str(row.get("outcome") or "").lower()
        if not isinstance(exemplar_ids, list) or not exemplar_ids or outcome not in {"accepted", "revised", "rejected"}:
            invalid += 1
            continue
        valid += 1
        for exemplar_id in {str(item) for item in exemplar_ids if str(item).strip()}:
            stats[exemplar_id][outcome] += 1
    exemplars = []
    for exemplar_id, counts in stats.items():
        n = sum(counts.values())
        acceptance_rate = counts["accepted"] / n
        status = "insufficient"
        if n >= 3 and acceptance_rate >= 0.67:
            status = "useful"
        elif n >= 3 and acceptance_rate <= 0.33:
            status = "avoid"
        exemplars.append({
            "id": exemplar_id,
            "n": n,
            "accepted": counts["accepted"],
            "revised": counts["revised"],
            "rejected": counts["rejected"],
            "acceptance_rate": round(acceptance_rate, 3),
            "status": status,
        })
    exemplars.sort(key=lambda row: (row["status"] != "useful", -row["n"], -row["acceptance_rate"], row["id"]))
    return {
        "exemplars": exemplars,
        "valid_count": valid,
        "invalid_count": invalid,
        "coverage_notes": "Rule-based generation-utility proxy; not a learned retriever.",
    }


def shared_meta(tracker_path: Path, posts: List[Dict[str, Any]]) -> Dict[str, Any]:
    text_count = sum(1 for post in posts if post_text(post))
    metric_count = sum(1 for post in posts if engagement_score(post) > 0)
    return {
        "schema_version": "2.5.0",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source_tracker": tracker_path.name,
        "source_tracker_hash": tracker_hash(tracker_path),
        "posts_count": len(posts),
        "posts_with_text": text_count,
        "posts_with_engagement": metric_count,
        "coverage_notes": "Derived voice fingerprint. Tracker remains source of truth; `/voice` must verify important claims against original posts.",
    }


def build_voice_fingerprint(tracker_path: Path) -> Dict[str, Any]:
    all_posts = load_posts(tracker_path)
    authorship = load_authorship(tracker_path)
    posts, hygiene = voice_corpus(all_posts, authorship)
    high_posts = top_engagement_posts(posts)
    high_ids = {post.get("id") for post in high_posts}
    corrections = load_voice_corrections(tracker_path.parent / "voice_corrections.jsonl")
    generation_feedback = load_generation_feedback(tracker_path.parent / "voice_generation_feedback.jsonl")
    return {
        "_meta": shared_meta(tracker_path, all_posts),
        "corpus_hygiene": hygiene,
        "reason_strip_when": {
            "reason": "Moves deterministic voice-pattern extraction out of `/voice` so the model spends judgment on interpretation, not counting.",
            "strip_when": "Tracker storage supports cheap, reliable queries for engagement-weighted style features with source provenance.",
        },
        "engagement_model": {
            "formula": "views + likes*5 + replies*30 + shares/reposts*50",
            "top_corpus_rule": "top 20 percent by score, min 3 and max 25 posts",
            "top_post_ids": [post.get("id") for post in high_posts if post.get("id")],
        },
        "voice_fingerprint": {
            "all_posts": {
                "rhythm": rhythm_stats(posts),
                "layout": layout_stats(posts),
                "opening_inventory": pattern_inventory(posts, classify_opening, "opening"),
                "ending_inventory": pattern_inventory(posts, classify_ending, "ending"),
                "phrases": phrase_inventory(posts),
                "comment_replies": comment_reply_stats(all_posts),
            },
            "high_engagement_posts": {
                "rhythm": rhythm_stats(high_posts),
                "layout": layout_stats(high_posts),
                "opening_inventory": pattern_inventory(high_posts, classify_opening, "opening"),
                "ending_inventory": pattern_inventory(high_posts, classify_ending, "ending"),
                "phrases": phrase_inventory(high_posts),
            },
        },
        "lexicon": lexicon(posts),
        "lexical_profile": {
            "phrases": lexical_phrase_profiles(posts),
            "form_preferences": lexical_form_preferences(posts),
            "instruction": "Use cross-topic functional phrases as voice evidence. Domain terms describe subject matter and must not become voice rules.",
        },
        "voice_registers": register_profiles(posts),
        "correction_memory": corrections,
        "generation_feedback": generation_feedback,
        "temporal_shift": temporal_shift(posts),
        "recent_layout": layout_stats(recent_scope(posts)),
        "marker_drift": marker_drift(posts),
        "cognitive_layer_seed": {
            "belief_candidate_sentences": belief_candidates(posts),
            "high_engagement_belief_candidate_sentences": belief_candidates(high_posts, limit=40),
            "instruction": "Use these as candidates only. `/voice` must group them into core beliefs, tensions, and judgment frames with original evidence.",
        },
        "anti_voice_seed": {
            "candidate_not_me_phrases": anti_voice_candidates(posts),
            "instruction": "These are absence or low-frequency signals, not hard taboos until the user confirms or evidence is strong.",
        },
        "draft_quick_reference_seed": {
            "top_opening_formulas": pattern_inventory(high_posts, classify_opening, "opening")[:5],
            "top_ending_formulas": pattern_inventory(high_posts, classify_ending, "ending")[:5],
            "calibration_pairs": calibration_pairs(posts),
            "high_engagement_anchor_ids": [post.get("id") for post in high_posts if post.get("id")],
        },
        "source_excerpt_index": [
            {
                "id": post.get("id"),
                "created_at": post.get("created_at"),
                "score": engagement_score(post),
                "is_high_engagement": post.get("id") in high_ids,
                "excerpt": summarize_text(post_text(post), 220),
            }
            for post in sorted(posts, key=engagement_score, reverse=True)[:50]
            if post_text(post)
        ],
    }


def build_runtime_pack(data: Dict[str, Any]) -> Dict[str, Any]:
    phrases = [
        row for row in data.get("lexical_profile", {}).get("phrases", [])
        if row.get("kind") not in {"domain_term", "unverified_phrase"}
        and row.get("confidence") in {"Strong", "Usable"}
    ]
    corrections = data.get("correction_memory", {}).get("entries", [])
    feedback = data.get("generation_feedback", {}).get("exemplars", [])
    useful_ids = [row["id"] for row in feedback if row.get("status") == "useful"]
    avoid_ids = {row["id"] for row in feedback if row.get("status") == "avoid"}
    base_ids = data.get("draft_quick_reference_seed", {}).get("high_engagement_anchor_ids", [])
    exemplar_ids = []
    for exemplar_id in useful_ids + base_ids:
        if exemplar_id not in avoid_ids and exemplar_id not in exemplar_ids:
            exemplar_ids.append(exemplar_id)
    return {
        "_meta": {
            "schema_version": "1.0.0",
            "generated_at": data["_meta"]["generated_at"],
            "source_tracker_hash": data["_meta"]["source_tracker_hash"],
            "purpose": "Bounded low-token voice packet for /draft.",
        },
        "voice_core": {
            "top_cross_topic_phrases": [
                {key: row.get(key) for key in ("surface", "kind", "df", "post_rate", "positions", "confidence", "source_ids")}
                for row in phrases[:8]
            ],
            "form_preferences": [
                row for row in data.get("lexical_profile", {}).get("form_preferences", [])
                if row.get("status") == "preferred"
            ][:6],
            "top_endings": [
                row for row in data.get("lexicon", {}).get("sentence_final_particles", {}).get("particles", [])
                if row.get("particle") not in {
                    m["marker"] for m in data.get("marker_drift", {}).get("markers", []) if m["status"] == "fading"
                }
            ][:5],
        },
        "registers": [
            {
                "register": row["register"],
                "post_count": row["post_count"],
                "source_ids": row["source_ids"][:5],
                "top_phrases": [phrase.get("surface") for phrase in row["top_phrases"][:5]],
            }
            for row in data.get("voice_registers", [])[:6]
        ],
        "layout": {
            key: (data.get("recent_layout") or {}).get(key)
            for key in ("dominant_style", "blank_gap_rate_median", "line_length", "sentences_per_line_share")
        },
        "fading_markers": [
            row["marker"] for row in data.get("marker_drift", {}).get("markers", []) if row["status"] == "fading"
        ][:10],
        "rising_markers": [
            row["marker"] for row in data.get("marker_drift", {}).get("markers", []) if row["status"] == "rising"
        ][:10],
        "correction_pairs": [row for row in corrections if row.get("status") in {"confirmed", "candidate"}][-5:],
        "exemplar_ids": exemplar_ids[:5],
        "exemplar_feedback": feedback[:8],
        "runtime_rule": "Select one matching register, then 3 exemplars with style/format diversity. Topic similarity alone never decides retrieval. Feedback changes rank only at n>=3.",
    }


def fmt_value(value: Any) -> str:
    if value is None:
        return "unknown"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def render_inventory_table(items: List[Dict[str, Any]]) -> List[str]:
    lines = ["| Pattern | Count | High-engagement count | Top evidence |", "|---|---:|---:|---|"]
    for item in items[:8]:
        example = item.get("examples", [{}])[0] if item.get("examples") else {}
        lines.append(
            f"| `{item['pattern']}` | {item['count']} | {item['high_engagement_count']} | "
            f"`{example.get('id', 'unknown')}`: {example.get('excerpt', '')} |"
        )
    return lines


def render_lexicon(lex: Dict[str, Any]) -> List[str]:
    lines: List[str] = ["", "## Lexicon (Signature Words, Particles, Code-Switching)"]
    ngrams = lex.get("distinctive_ngrams", [])
    if ngrams:
        lines.extend([
            "",
            "### Repeated CJK n-gram candidates (topic leakage not yet ruled out)",
            "| N-gram | Frequency | Posts |",
            "|---|---:|---:|",
        ])
        for row in ngrams[:20]:
            lines.append(f"| `{row['gram']}` | {row['tf']} | {row['df']} |")
    else:
        lines.extend(["", "### Repeated CJK n-gram candidates", "- No n-gram cleared the document-frequency threshold. Corpus may be too small or too varied."])
    particles = lex.get("sentence_final_particles", {})
    plist = particles.get("particles", [])
    if plist:
        lines.extend([
            "",
            f"### Clause-final particles (over {particles.get('total_clauses', 0)} clauses)",
            "| Ending | Count | Per 100 clauses | Post rate |",
            "|---|---:|---:|---:|",
        ])
        for row in plist[:15]:
            lines.append(f"| `{row['particle']}` | {row['count']} | {fmt_value(row['per_100_clauses'])} | {fmt_value(row['post_rate'])} |")
    else:
        lines.extend(["", "### Sentence-final particles", "- No sentence-final particles detected in this corpus."])
    terms = lex.get("embedded_english_terms", [])
    if terms:
        lines.extend(["", "### Embedded English / Latin terms"])
        lines.append("- " + ", ".join(f"`{term['term']}` ({term['count']})" for term in terms[:20]))
    openers = lex.get("verbatim_openers", [])
    if openers:
        lines.extend(["", "### Verbatim opener examples (highest engagement)"])
        for row in openers[:8]:
            lines.append(f"- `{row.get('id') or 'unknown'}` (score {row.get('score')}): {row.get('sentence')}")
    closers = lex.get("verbatim_closers", [])
    if closers:
        lines.extend(["", "### Verbatim closer examples (highest engagement)"])
        for row in closers[:8]:
            lines.append(f"- `{row.get('id') or 'unknown'}` (score {row.get('score')}): {row.get('sentence')}")
    return lines


def render_hygiene_layout_drift(data: Dict[str, Any]) -> List[str]:
    hygiene = data.get("corpus_hygiene", {})
    lines = [
        "## Corpus Hygiene",
        f"- mode: `{hygiene.get('mode')}`; voice corpus {hygiene.get('voice_corpus_posts')}/{hygiene.get('total_posts')} posts",
        f"- excluded truncated (headline-only) rows: {hygiene.get('excluded_incomplete_count', 0)}",
        f"- excluded AI-assisted rows: {hygiene.get('excluded_assisted_count', 0)} (source: {hygiene.get('authorship_source') or 'none'})",
        "",
        "## Layout (line-break habits)",
        "| Scope | Dominant style | Blank-gap rate (median) | Line p25/p50/p75 | Sentences per line |",
        "|---|---|---:|---|---|",
    ]
    scopes = (
        ("All voice corpus", data["voice_fingerprint"]["all_posts"].get("layout", {})),
        ("High-engagement", data["voice_fingerprint"]["high_engagement_posts"].get("layout", {})),
        ("Recent 90 days", data.get("recent_layout", {})),
    )
    for name, layout in scopes:
        if not layout:
            continue
        ll = layout.get("line_length", {})
        spl = ", ".join(f"{k}:{v}" for k, v in layout.get("sentences_per_line_share", {}).items())
        lines.append(
            f"| {name} | {layout.get('dominant_style') or 'unclear'} | {fmt_value(layout.get('blank_gap_rate_median'))} | "
            f"{fmt_value(ll.get('p25'))}/{fmt_value(ll.get('p50'))}/{fmt_value(ll.get('p75'))} | {spl} |"
        )
    drift = data.get("marker_drift", {})
    lines.extend(["", "## Marker Drift (recent third vs earlier)"])
    if drift.get("status") != "ok":
        lines.append("- Not enough posts for drift analysis.")
        return lines
    lines.append(f"- earlier={drift['earlier_posts']} posts, recent={drift['recent_posts']} posts (since {drift['recent_since']})")
    lines.extend(["| Marker | Status | Earlier /1k | Recent /1k | Recent sources |", "|---|---|---:|---:|---|"])
    for row in [r for r in drift["markers"] if r["status"] != "stable"][:24]:
        lines.append(
            f"| `{row['marker']}` | {row['status']} | {row['earlier_per_1k']} | {row['recent_per_1k']} | {row['recent_source_ids']} |"
        )
    lines.append(f"- {drift['instruction']}")
    return lines


def render_markdown(data: Dict[str, Any]) -> str:
    meta = data["_meta"]
    all_voice = data["voice_fingerprint"]["all_posts"]
    high_voice = data["voice_fingerprint"]["high_engagement_posts"]
    rhythm = all_voice["rhythm"]
    high_rhythm = high_voice["rhythm"]
    lines = [
        "# Voice Fingerprint",
        "",
        "> Deterministic runtime cache for `/voice` and `/draft`. Tracker remains the source of truth.",
        "",
        "```yaml",
        f"generated_at: {meta['generated_at']}",
        f"source_tracker_hash: {meta['source_tracker_hash']}",
        f"posts_count: {meta['posts_count']}",
        f"posts_with_text: {meta['posts_with_text']}",
        f"posts_with_engagement: {meta['posts_with_engagement']}",
        "```",
        "",
        "## Engagement-Weighted Corpus",
        f"- Formula: `{data['engagement_model']['formula']}`",
        f"- Top corpus rule: {data['engagement_model']['top_corpus_rule']}",
        f"- Top post IDs: {', '.join(f'`{pid}`' for pid in data['engagement_model']['top_post_ids']) or 'none'}",
        "",
        "## Rhythm Baseline",
        "| Scope | Avg words | P50 words | Avg paragraphs | Avg first sentence words | Single-line paragraph ratio |",
        "|---|---:|---:|---:|---:|---:|",
        (
            f"| All posts | {fmt_value(rhythm['word_count']['avg'])} | {fmt_value(rhythm['word_count']['p50'])} | "
            f"{fmt_value(rhythm['paragraph_count_avg'])} | {fmt_value(rhythm['first_sentence_word_count_avg'])} | "
            f"{fmt_value(rhythm['single_line_paragraph_ratio'])} |"
        ),
        (
            f"| High-engagement | {fmt_value(high_rhythm['word_count']['avg'])} | {fmt_value(high_rhythm['word_count']['p50'])} | "
            f"{fmt_value(high_rhythm['paragraph_count_avg'])} | {fmt_value(high_rhythm['first_sentence_word_count_avg'])} | "
            f"{fmt_value(high_rhythm['single_line_paragraph_ratio'])} |"
        ),
        "",
    ]
    lines.extend(render_hygiene_layout_drift(data))
    lines.extend(["", "## Opening Inventory"])
    lines.extend(render_inventory_table(all_voice["opening_inventory"]))
    lines.extend(["", "## Ending Inventory"])
    lines.extend(render_inventory_table(all_voice["ending_inventory"]))
    lines.extend(["", "## High-Engagement Opening Inventory"])
    lines.extend(render_inventory_table(high_voice["opening_inventory"]))
    lines.extend(render_lexicon(data.get("lexicon", {})))
    lines.extend(["", "## Lexical Profile — Cross-topic habits vs domain terms"])
    lines.extend(["| Phrase | Kind | Posts | Recent | High | Topic dispersion | Confidence |", "|---|---|---:|---:|---:|---:|---|"])
    for row in data.get("lexical_profile", {}).get("phrases", [])[:25]:
        scopes = row.get("scopes", {})
        lines.append(
            f"| `{row['surface']}` | {row['kind']} | {row['df']} | {scopes.get('recent_df', 0)} | "
            f"{scopes.get('high_engagement_df', 0)} | {row['topic_dispersion']} | {row['confidence']} |"
        )
    lines.extend(["", "### Form preferences"])
    for row in data.get("lexical_profile", {}).get("form_preferences", []):
        variants = ", ".join(f"{v['surface']}={v['count']}" for v in row["variants"])
        lines.append(f"- `{row['choice_id']}` → **{row['preferred_surface']}** ({row['status']}, share={row['share']}): {variants}")
    lines.extend(["", "## Voice Registers"])
    for row in data.get("voice_registers", []):
        phrases = ", ".join(f"`{p['surface']}`" for p in row.get("top_phrases", [])[:6]) or "none"
        lines.append(f"- **{row['register']}** (n={row['post_count']}): {phrases}; sources={row['source_ids'][:5]}")
    corrections = data.get("correction_memory", {})
    lines.extend(["", "## Correction Memory", f"- valid={corrections.get('valid_count', 0)}, invalid={corrections.get('invalid_count', 0)}"])
    for row in corrections.get("entries", [])[-8:]:
        lines.append(f"- [{row['status']}] `{summarize_text(row['rejected_text'], 60)}` → `{summarize_text(row['preferred_text'], 60)}`")
    lines.extend(["", "## Cognitive Layer Seed"])
    candidates = data["cognitive_layer_seed"]["high_engagement_belief_candidate_sentences"][:20]
    if candidates:
        lines.extend(["| Post | Score | Markers | Candidate sentence |", "|---|---:|---|---|"])
        for candidate in candidates:
            markers = ", ".join(candidate["markers"])
            lines.append(f"| `{candidate['id']}` | {candidate['score']} | {markers} | {candidate['sentence']} |")
    else:
        lines.append("- No belief candidates found by marker scan. `/voice` should extract manually from high-engagement source posts.")
    lines.extend(["", "## Temporal Shift"])
    phases = data["temporal_shift"]["phases"]
    lines.extend(["| Phase | Posts | Top opening | Top ending | Median score |", "|---|---:|---|---|---:|"])
    for name in ("early", "middle", "recent"):
        phase = phases[name]
        lines.append(
            f"| {name} | {phase['post_count']} | {phase.get('top_opening') or 'unknown'} | "
            f"{phase.get('top_ending') or 'unknown'} | {fmt_value(phase.get('engagement_median'))} |"
        )
    stable = data["temporal_shift"]["stable_signals"]
    if stable:
        lines.extend(["", "Stable signals:"])
        lines.extend(f"- `{item['feature']}` stayed `{item['value']}` across phases." for item in stable)
    lines.extend(["", "## Anti-Voice Seed"])
    for row in data["anti_voice_seed"]["candidate_not_me_phrases"][:12]:
        lines.append(f"- `{row['pattern']}` observed {row['observed_count']} times. {row['candidate_rule']}")
    lines.extend(["", "## /draft Quick-Reference Seed"])
    for pair in data["draft_quick_reference_seed"]["calibration_pairs"]:
        lines.extend([
            f"### Calibration Anchor `{pair['id']}`",
            f"- score: {pair['score']}",
            f"- good-version anchor: {pair['good_version_anchor']}",
            f"- bad-version task: {pair['bad_version_prompt']}",
            "",
        ])
    lines.extend([
        "## Runtime Notes",
        "- `/voice` should use this file as the first pass, then verify important claims against `threads_daily_tracker.json`.",
        "- High-engagement patterns are evidence anchors, not rules. If recent posts contradict them, mark the conflict.",
        "- Manual Refinements in `brand_voice.md` outrank every generated or compiled signal.",
    ])
    return "\n".join(lines).rstrip() + "\n"


def render_runtime_pack(pack: Dict[str, Any]) -> str:
    lines = [
        "# Voice Runtime Pack",
        "",
        "> Bounded low-token packet. Full evidence stays in voice_fingerprint.json.",
        "",
        "## Voice Core",
    ]
    for row in pack["voice_core"]["top_cross_topic_phrases"]:
        lines.append(f"- `{row['surface']}` ({row['kind']}, df={row['df']}, {row['confidence']})")
    for row in pack["voice_core"]["form_preferences"]:
        lines.append(f"- form `{row['choice_id']}`: prefer `{row['preferred_surface']}` ({row['status']})")
    endings = pack["voice_core"]["top_endings"]
    if endings:
        lines.append("- endings: " + ", ".join(f"`{row['particle']}`" for row in endings))
    layout = pack.get("layout") or {}
    if layout.get("dominant_style") or layout.get("line_length"):
        ll = layout.get("line_length") or {}
        lines.extend([
            "",
            "## Layout (recent 90 days)",
            f"- style: `{layout.get('dominant_style') or 'unclear'}`; blank-gap rate median {fmt_value(layout.get('blank_gap_rate_median'))}",
            f"- line length p25/p50/p75: {fmt_value(ll.get('p25'))}/{fmt_value(ll.get('p50'))}/{fmt_value(ll.get('p75'))}",
            f"- sentences per line: {layout.get('sentences_per_line_share')}",
        ])
    if pack.get("rising_markers") or pack.get("fading_markers"):
        lines.extend([
            "",
            "## Marker Drift",
            f"- rising (current voice): {pack.get('rising_markers')}",
            f"- fading (do not use as habits): {pack.get('fading_markers')}",
        ])
    lines.extend(["", "## Registers"])
    for row in pack["registers"]:
        lines.append(f"- `{row['register']}` n={row['post_count']}; phrases={row['top_phrases']}; sources={row['source_ids']}")
    lines.extend(["", "## Corrections"])
    for row in pack["correction_pairs"]:
        lines.append(f"- [{row['status']}] `{summarize_text(row['rejected_text'], 50)}` → `{summarize_text(row['preferred_text'], 50)}`")
    lines.extend(["", "## Retrieval", f"- exemplar candidates: {pack['exemplar_ids']}", f"- {pack['runtime_rule']}"])
    for row in pack.get("exemplar_feedback", []):
        lines.append(f"- `{row['id']}` feedback: {row['status']} (n={row['n']}, accepted={row['accepted']})")
    return "\n".join(lines).rstrip() + "\n"


def write_outputs(tracker_path: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    data = build_voice_fingerprint(tracker_path)
    (output_dir / "voice_fingerprint.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (output_dir / "voice_fingerprint.md").write_text(
        render_markdown(data),
        encoding="utf-8",
        newline="\n",
    )
    pack = build_runtime_pack(data)
    (output_dir / "voice_runtime_pack.json").write_text(
        json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    runtime_markdown = render_runtime_pack(pack)
    if len(runtime_markdown.encode("utf-8")) > 8192:
        raise ValueError("voice_runtime_pack.md exceeds 8192-byte runtime budget")
    (output_dir / "voice_runtime_pack.md").write_text(runtime_markdown, encoding="utf-8", newline="\n")


def main() -> int:
    configure_utf8_stdout()
    parser = argparse.ArgumentParser(description="Build deterministic voice fingerprint from a Threads tracker.")
    parser.add_argument("--tracker", required=True, help="Path to threads_daily_tracker.json")
    parser.add_argument("--output-dir", default=None, help="Output directory. Defaults to ./compiled beside tracker.")
    args = parser.parse_args()

    tracker_path = Path(args.tracker).resolve()
    if not tracker_path.exists():
        raise SystemExit(f"Tracker not found: {tracker_path}")
    output_dir = Path(args.output_dir).resolve() if args.output_dir else tracker_path.parent / "compiled"
    write_outputs(tracker_path, output_dir)
    print(f"Voice fingerprint written to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
