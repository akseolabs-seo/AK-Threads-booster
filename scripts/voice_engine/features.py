"""CJK-aware, stdlib-only text features.  No closed vocabulary lives here:
habit phrases and clause-final characters are measured from the data."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

CJK_RUN_RE = re.compile(r"[㐀-䶿一-鿿豈-﫿]+")
SENT_SPLIT_RE = re.compile(r"[。！？!?…\n]+")
CLOSERS = set("」』）)]】》〉\"'”’")
LIST_LINE_RE = re.compile(r"^\s*(?:[-•*·▪▫◦►▶✅✔☑🔹🔸📌👉⭐🎯🔥🚀💡]|\d{1,2}\s*[.、)）]|[一二三四五六七八九十]\s*[、.）)])")
TERMINATORS = "。！？!?…"


def is_cjk(ch: str) -> bool:
    return bool(ch) and (
        "㐀" <= ch <= "䶿" or "一" <= ch <= "鿿" or "豈" <= ch <= "﫿"
    )


def is_emoji(ch: str) -> bool:
    o = ord(ch)
    return (
        0x1F300 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or 0x1F000 <= o <= 0x1F2FF
        or 0x2B00 <= o <= 0x2BFF or o in (0x2705, 0x2728, 0x2764, 0x203C, 0x2049)
    )


def is_punct(ch: str) -> bool:
    if ch.isspace() or is_cjk(ch) or ch.isalnum() or ch == "️" or is_emoji(ch):
        return False
    cat = unicodedata.category(ch)
    return cat[0] in ("P", "S")


def _pct(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return float(sorted_vals[idx])


def sentence_spans(text: str) -> List[Tuple[int, int]]:
    """Spans (start, end) of sentences, excluding terminators and blanks."""
    spans: List[Tuple[int, int]] = []
    pos = 0
    for m in SENT_SPLIT_RE.finditer(text):
        if text[pos:m.start()].strip():
            spans.append((pos, m.start()))
        pos = m.end()
    if text[pos:].strip():
        spans.append((pos, len(text)))
    return spans


def clause_final(segment: str) -> Optional[str]:
    """Last meaningful character before a sentence end (open set).

    CJK characters are returned as themselves; Latin/digit tails collapse to
    class tokens; emoji to <emoji>."""
    seg = segment.rstrip()
    while seg and (seg[-1] in CLOSERS or seg[-1] == "️"):
        seg = seg[:-1].rstrip()
    if len(seg) < 2:
        return None
    ch = seg[-1]
    if is_emoji(ch):
        return "<emoji>"
    if is_cjk(ch):
        return ch
    if ch.isdigit():
        return "<digit>"
    if ch.isalpha():
        return "<latin>"
    if is_punct(ch):
        return ch  # e.g. "，" ending a line, "：" - real habits of the author
    return None


def terminator_after(text: str, end: int) -> str:
    """The terminator that follows a sentence: one of the punctuation chars, 'NL' or 'END'."""
    i = end
    while i < len(text) and text[i] in " \t":
        i += 1
    if i >= len(text):
        return "END"
    ch = text[i]
    if ch in TERMINATORS:
        return ch
    if ch == "\n":
        return "NL"
    return "END"


def twin_pairs(text: str) -> Tuple[List[Tuple[int, int]], int]:
    """Adjacent sentence pairs built on the same frame (same comma count, length within 20%,
    same clause-final char).  Returns (spans covering each twin pair, number of adjacent pairs)."""
    spans = [(a, b) for a, b in sentence_spans(text) if len(re.sub(r"\s+", "", text[a:b])) >= 6]
    twins: List[Tuple[int, int]] = []
    for (a1, b1), (a2, b2) in zip(spans, spans[1:]):
        s1, s2 = text[a1:b1], text[a2:b2]
        l1, l2 = len(re.sub(r"\s+", "", s1)), len(re.sub(r"\s+", "", s2))
        commas = lambda s: len(re.findall(r"[，,、；;]", s))
        cf = clause_final(s1)
        if cf and cf == clause_final(s2) and commas(s1) == commas(s2) and min(l1, l2) / max(l1, l2) >= 0.8:
            twins.append((a1, b2))
    return twins, max(0, len(spans) - 1)


def text_stats(text: str) -> Dict[str, Any]:
    """Raw, topic-independent measurements for one text."""
    t = text.replace("\r\n", "\n")
    body = re.sub(r"\s+", "", t)
    nchars = max(1, len(body))
    lines = [l for l in t.split("\n") if l.strip()]
    line_lens = sorted(len(l.strip()) for l in lines) or [0]
    blank_gaps = len(re.findall(r"\n[ \t]*\n", t.strip()))
    breaks = max(1, t.strip().count("\n"))
    spans = sentence_spans(t)
    sent_lens = sorted(len(re.sub(r"\s+", "", t[a:b])) for a, b in spans) or [0]
    finals: List[str] = []
    terms: List[str] = []
    for a, b in spans:
        cf = clause_final(t[a:b])
        if cf:
            finals.append(cf)
            terms.append(terminator_after(t, b))
    punct = Counter(ch for ch in t if is_punct(ch))
    emoji = sum(1 for ch in t if is_emoji(ch))
    cjk = sum(1 for ch in t if is_cjk(ch))
    latin = sum(1 for ch in t if ch.isascii() and ch.isalpha())
    digits = sum(1 for ch in t if ch.isdigit())
    mean_sent = sum(sent_lens) / len(sent_lens)
    sd_sent = math.sqrt(sum((x - mean_sent) ** 2 for x in sent_lens) / len(sent_lens))
    return {
        "chars": nchars,
        "n_lines": len(lines),
        "mean_line": sum(line_lens) / len(line_lens),
        "p90_line": _pct(line_lens, 0.9),
        "blank_gap_rate": blank_gaps / breaks if len(lines) > 1 else 0.0,
        "line_density": 100.0 * len(lines) / nchars,
        "list_frac": sum(1 for l in lines if LIST_LINE_RE.match(l)) / max(1, len(lines)),
        "n_sent": len(sent_lens),
        "mean_sent": mean_sent,
        "sd_sent": sd_sent,
        "p50_sent": _pct(sent_lens, 0.5),
        "p90_sent": _pct(sent_lens, 0.9),
        "short_frac": sum(1 for x in sent_lens if x <= 8) / len(sent_lens),
        "long_frac": sum(1 for x in sent_lens if x >= 40) / len(sent_lens),
        "sent_density": 100.0 * len(spans) / nchars,
        "finals": finals,
        "terms": terms,
        "punct": punct,
        "emoji": emoji,
        "emoji_rate": 100.0 * emoji / nchars,
        "latin_ratio": latin / max(1, latin + cjk),
        "digit_rate": 100.0 * digits / nchars,
        "punct_rate": 100.0 * sum(punct.values()) / nchars,
    }


# --------------------------------------------------------------------------
# Open-vocabulary habit phrases
# --------------------------------------------------------------------------

def _entropy(counter: Counter) -> float:
    total = sum(counter.values())
    if total <= 0:
        return 0.0
    return -sum((c / total) * math.log2(c / total) for c in counter.values() if c)


def pseudo_clusters(posts: Sequence[Dict[str, Any]]) -> List[str]:
    """Cluster label per post: first tracker topic, or chronological chunks when topics are thin."""
    labels = [str(p.get("cluster") or "") for p in posts]
    sizes = Counter(l for l in labels if l)
    real = [l for l, c in sizes.items() if c >= 2]
    if len(real) >= 3:
        return [l if sizes.get(l, 0) >= 2 else "_misc" for l in labels]
    n = len(posts)
    chunk = max(2, n // 6)
    return [f"_t{i // chunk}" for i in range(n)]


def discover_habits(posts: Sequence[Dict[str, Any]], top: int = 60, max_n: int = 6) -> List[Dict[str, Any]]:
    """Habit phrases from the data alone.

    Candidates: CJK character n-grams (2..max_n).  Filters: document frequency,
    internal cohesion (min split PMI), boundary entropy.  Ranking: cross-topic
    dispersion first so topical vocabulary does not pass as voice."""
    n_docs = len(posts)
    if n_docs < 3:
        return []
    min_df = max(2, math.ceil(0.025 * n_docs))
    clusters = pseudo_clusters(posts)
    n_clusters = len(set(clusters))
    runs_per_post: List[List[Tuple[str, int]]] = []
    tf: Dict[int, Counter] = {n: Counter() for n in range(1, max_n + 1)}
    df: Counter = Counter()
    for post in posts:
        text = post["text"]
        runs = [(m.group(), m.start()) for m in CJK_RUN_RE.finditer(text)]
        runs_per_post.append(runs)
        seen = set()
        for run, _ in runs:
            L = len(run)
            for n in range(1, max_n + 1):
                if L < n:
                    break
                c = tf[n]
                for i in range(L - n + 1):
                    g = run[i:i + n]
                    c[g] += 1
                    if n >= 2:
                        seen.add(g)
        for g in seen:
            df[g] += 1
    totals = {n: max(1, sum(tf[n].values())) for n in tf}
    cands = {g for g, d in df.items() if d >= min_df}
    # cohesion
    cohesive: Dict[str, float] = {}
    for g in cands:
        n = len(g)
        pg = tf[n][g] / totals[n]
        best = None
        for k in range(1, n):
            l, r = g[:k], g[k:]
            denom = (tf[k][l] / totals[k]) * (tf[n - k][r] / totals[n - k])
            if denom <= 0:
                continue
            pmi = math.log2(pg / denom)
            best = pmi if best is None else min(best, pmi)
        if best is not None and best >= 3.0:
            cohesive[g] = best
    # boundary entropy + cluster spread
    left: Dict[str, Counter] = defaultdict(Counter)
    right: Dict[str, Counter] = defaultdict(Counter)
    edge_hits: Dict[str, List[int]] = defaultdict(lambda: [0, 0, 0])  # left-edge, right-edge, total
    spread: Dict[str, set] = defaultdict(set)
    time_spread: Dict[str, set] = defaultdict(set)
    chunk = max(1, n_docs // 4)
    lengths = sorted({len(g) for g in cohesive})
    for pi, (post, runs) in enumerate(zip(posts, runs_per_post)):
        text = post["text"]
        for run, start in runs:
            L = len(run)
            for n in lengths:
                if L < n:
                    break
                for i in range(L - n + 1):
                    g = run[i:i + n]
                    if g not in cohesive:
                        continue
                    a = start + i
                    b = a + n
                    lc = text[a - 1] if a > 0 else "^"
                    rc = text[b] if b < len(text) else "$"
                    left[g][lc] += 1
                    right[g][rc] += 1
                    eh = edge_hits[g]
                    eh[0] += 0 if (lc.isalnum() or is_cjk(lc)) else 1
                    eh[1] += 0 if (rc.isalnum() or is_cjk(rc)) else 1
                    eh[2] += 1
                    spread[g].add(clusters[pi])
                    time_spread[g].add(min(3, pi // chunk))
    rows: List[Dict[str, Any]] = []
    for g, pmi in cohesive.items():
        hl, hr = _entropy(left[g]), _entropy(right[g])
        if max(hl, hr) < 1.0 or (hl + hr) / 2 < 0.8:
            continue
        disp = len(spread[g]) / max(1, n_clusters)
        if n_clusters >= 3 and len(spread[g]) < 2:
            continue
        n = len(g)
        eh = edge_hits[g]
        edge = max(eh[0], eh[1]) / max(1, eh[2])  # discourse markers sit at clause edges; content words do not
        score = (disp * math.sqrt(df[g] / n_docs) * (0.5 + min(pmi, 10.0) / 10.0)
                 * (1.0 + 0.15 * (n - 2)) * (0.15 + edge))
        rows.append({
            "phrase": g, "n": n, "df": df[g], "count": tf[n][g], "dispersion": round(disp, 3),
            "pmi": round(pmi, 2), "entropy": [round(hl, 2), round(hr, 2)],
            "periods": len(time_spread[g]), "edge": round(edge, 3), "score": round(score, 4),
        })
    rows.sort(key=lambda r: (-r["score"], -r["df"], r["phrase"]))
    chosen: List[Dict[str, Any]] = []
    for row in rows:
        g = row["phrase"]
        dup = False
        for other in chosen:
            h = other["phrase"]
            if (g in h or h in g) and 0.7 <= row["df"] / max(1, other["df"]) <= 1.43:
                dup = True
                break
        if not dup:
            chosen.append(row)
        if len(chosen) >= top:
            break
    return chosen


def habit_coverage(text: str, phrases: Sequence[str]) -> Tuple[float, List[Tuple[int, int, str]]]:
    """Fraction of CJK characters covered by habit phrases, with hit spans."""
    cjk = sum(1 for ch in text if is_cjk(ch))
    if not cjk or not phrases:
        return 0.0, []
    covered = [False] * len(text)
    hits: List[Tuple[int, int, str]] = []
    for ph in sorted(phrases, key=len, reverse=True):
        start = 0
        while True:
            i = text.find(ph, start)
            if i < 0:
                break
            if not all(covered[i:i + len(ph)]):
                hits.append((i, i + len(ph), ph))
            for j in range(i, i + len(ph)):
                covered[j] = True
            start = i + len(ph)
    cov = sum(1 for j, c in enumerate(covered) if c and is_cjk(text[j]))
    return cov / cjk, hits


# --------------------------------------------------------------------------
# Character language model (lexical family)
# --------------------------------------------------------------------------

def _lm_tokens(text: str) -> str:
    return "^" + re.sub(r"[ \t]+", "", text.replace("\r\n", "\n")).replace("\n", "¶")


class CharLM:
    """Interpolated character 1-3-gram model of the author's text."""

    def __init__(self) -> None:
        self.c1: Counter = Counter()
        self.c2: Counter = Counter()
        self.c3: Counter = Counter()
        self.h1: Counter = Counter()  # bigram history counts
        self.h2: Counter = Counter()  # trigram history counts
        self.total = 0

    def add(self, text: str) -> None:
        s = _lm_tokens(text)
        for i, ch in enumerate(s):
            self.c1[ch] += 1
            self.total += 1
            if i >= 1:
                self.c2[s[i - 1:i + 1]] += 1
                self.h1[s[i - 1]] += 1
            if i >= 2:
                self.c3[s[i - 2:i + 1]] += 1
                self.h2[s[i - 2:i]] += 1

    def logprob(self, text: str) -> float:
        s = _lm_tokens(text)
        if len(s) < 2:
            return -12.0
        v = len(self.c1) + 4000
        tot = 0.0
        for i in range(1, len(s)):
            ch = s[i]
            p1 = (self.c1[ch] + 0.1) / (self.total + 0.1 * v)
            p2 = self.c2[s[i - 1:i + 1]] / self.h1[s[i - 1]] if self.h1[s[i - 1]] else 0.0
            p3 = 0.0
            if i >= 2:
                h = self.h2[s[i - 2:i]]
                p3 = self.c3[s[i - 2:i + 1]] / h if h else 0.0
            if p3 > 0:
                p = 0.15 * p1 + 0.35 * p2 + 0.5 * p3
            elif p2 > 0:
                p = 0.2 * p1 + 0.8 * p2
            else:
                p = p1
            tot += math.log(max(p, 1e-9))
        return tot / (len(s) - 1)


def shingles(text: str, n: int = 12) -> set:
    flat = re.sub(r"\s+", "", text)
    if len(flat) < n:
        return {flat} if flat else set()
    return {flat[i:i + n] for i in range(len(flat) - n + 1)}


def tfidf_grams(text: str) -> Counter:
    flat = re.sub(r"\s+", "", text.lower())
    grams: Counter = Counter()
    for n in (1, 2, 3):
        for i in range(len(flat) - n + 1):
            grams[flat[i:i + n]] += 1
    return grams
