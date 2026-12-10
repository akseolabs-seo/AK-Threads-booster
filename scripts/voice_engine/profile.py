"""Voice model: per-register distributions, family scoring, voice card."""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import features as F
from .corpus import layout_style, length_bucket, register_key
from ._bundled import AI_TELL_PATTERNS, AI_TELL_PHRASES

FAMILIES = ("layout", "rhythm", "punct", "mix", "endings", "habits", "lexical", "ai_tells")
NUMERIC = {
    "layout": ["mean_line", "p90_line", "blank_gap_rate", "line_density", "list_frac"],
    "rhythm": ["mean_sent", "sd_sent", "p90_sent", "short_frac", "long_frac", "sent_density"],
    "mix": ["emoji_rate", "latin_ratio", "digit_rate", "punct_rate"],
}
LOG_FEATURES = {"mean_line", "p90_line", "mean_sent", "sd_sent", "p90_sent"}
MIN_REGISTER_POSTS = 8
Z_CAP = 4.0
SEVERITY_WEIGHT = {"high": 3.0, "medium": 2.0, "low": 1.0}
THREAD_MARK_RE = re.compile(r"(?m)^\s*(?:\(?\d+\s*/\s*\d+\)?|[-—–=＝]{3,}|【\s*\d+\s*/\s*\d+\s*】)\s*$")


def _fval(stats: Dict[str, Any], name: str) -> float:
    v = float(stats.get(name, 0.0))
    return math.log1p(v) if name in LOG_FEATURES else v


def _robust(values: Sequence[float]) -> Tuple[float, float]:
    """(median, scale) with a floor so rare features do not explode."""
    if not values:
        return 0.0, 1.0
    med = statistics.median(values)
    mad = statistics.median(abs(v - med) for v in values)
    sd = statistics.pstdev(values) if len(values) > 1 else 0.0
    scale = max(1.4826 * mad, 0.6 * sd, 0.1 * abs(med), 1e-3)
    return med, scale


def infer_format(text: str, fmt: Optional[str] = None) -> str:
    if fmt in ("single", "thread"):
        return fmt
    return "thread" if THREAD_MARK_RE.search(text) else "single"


def register_chain(fmt: str, length: str, layout: str) -> List[str]:
    return [register_key(fmt, length, layout), f"{fmt}|{length}|*", f"{fmt}|*|*", "*|*|*"]


def _keys_for(post: Dict[str, Any]) -> List[str]:
    return register_chain(post["format"], post["length"], post["layout"])


class VoiceModel:
    def __init__(self, posts: Sequence[Dict[str, Any]], habits: Optional[List[Dict[str, Any]]] = None,
                 discover: bool = True) -> None:
        self.posts = list(posts)
        self.n = len(self.posts)
        self.stats = [F.text_stats(p["text"]) for p in self.posts]
        # punctuation set (open): characters used in >= 4% of posts (min 2)
        presence: Counter = Counter()
        totals: Counter = Counter()
        for s in self.stats:
            for ch, c in s["punct"].items():
                presence[ch] += 1
                totals[ch] += c
        need = max(2, math.ceil(0.04 * self.n))
        self.punct_set = sorted(ch for ch, c in presence.items() if c >= need)
        self.punct_seen = set(presence)
        self.emoji_total = sum(s["emoji"] for s in self.stats)
        self.punct_counts: Counter = Counter()
        for s in self.stats:
            self.punct_counts.update(s["punct"])
        self.punct_counts["<emoji>"] += self.emoji_total
        self._register_index: Dict[str, List[int]] = {}
        for i, p in enumerate(self.posts):
            for k in _keys_for(p):
                self._register_index.setdefault(k, []).append(i)
        self._reg_cache: Dict[str, Dict[str, Tuple[float, float]]] = {}
        # clause-final / terminator distributions
        self.finals: Counter = Counter()
        self.terms: Counter = Counter()
        for s in self.stats:
            self.finals.update(s["finals"])
            self.terms.update(s["terms"])
        self.lm = F.CharLM()
        for p in self.posts:
            self.lm.add(p["text"])
        sent_lens: List[int] = []
        for p in self.posts:
            t = p["text"]
            sent_lens.extend(len(re.sub(r"\s+", "", t[a:b])) for a, b in F.sentence_spans(t))
        sent_lens.sort()
        self.sent_p95 = F._pct(sent_lens, 0.95) if sent_lens else 0.0
        twin_rates: List[float] = []
        for p in self.posts:
            twins, pairs = F.twin_pairs(p["text"])
            if pairs >= 3:
                twin_rates.append(len(twins) / pairs)
        twin_rates.sort()
        # author's own rate of same-frame adjacent sentences; None when too few multi-sentence posts
        self.twin_p90 = F._pct(twin_rates, 0.9) if len(twin_rates) >= 5 else None
        self.line_p95 = F._pct(sorted(len(l.strip()) for p in self.posts for l in p["text"].split("\n") if l.strip()), 0.95) if self.posts else 0.0
        if habits is None and discover:
            habits = F.discover_habits(self.posts)
        self.habits = habits or []
        self.habit_phrases = [h["phrase"] for h in self.habits]
        self._joined = [p["text"] for p in self.posts]
        self._df_cache: Dict[str, int] = {}

    # -- registers ---------------------------------------------------------
    def _register_stats(self, key: str) -> Dict[str, Tuple[float, float]]:
        if key in self._reg_cache:
            return self._reg_cache[key]
        idx = self._register_index.get(key) or (list(range(self.n)) if key == "*|*|*" else [])
        out: Dict[str, Tuple[float, float]] = {}
        for fam, feats in NUMERIC.items():
            for f in feats:
                out[f] = _robust([_fval(self.stats[i], f) for i in idx])
        for ch in self.punct_set:
            out["p:" + ch] = _robust([self.stats[i]["punct"].get(ch, 0) * 100.0 / self.stats[i]["chars"] for i in idx])
        out["p:other"] = _robust([
            sum(c for k, c in self.stats[i]["punct"].items() if k not in self.punct_set) * 100.0 / self.stats[i]["chars"]
            for i in idx
        ])
        self._reg_cache[key] = out
        return out

    def pick_register(self, fmt: str, length: str, layout: str) -> Tuple[str, int]:
        for key in register_chain(fmt, length, layout):
            n = len(self._register_index.get(key, [])) if key != "*|*|*" else self.n
            if n >= MIN_REGISTER_POSTS or key == "*|*|*":
                return key, n
        return "*|*|*", self.n

    def register_counts(self) -> Dict[str, int]:
        return {k: len(v) for k, v in sorted(self._register_index.items()) if k != "*|*|*"}

    # -- foreign (AI-tell) hits -------------------------------------------
    def _phrase_df(self, phrase: str) -> int:
        if phrase not in self._df_cache:
            self._df_cache[phrase] = sum(1 for t in self._joined if phrase in t)
        return self._df_cache[phrase]

    def _pattern_df(self, pid: str, rx: "re.Pattern") -> int:
        key = "re:" + pid
        if key not in self._df_cache:
            self._df_cache[key] = sum(1 for t in self._joined if rx.search(t))
        return self._df_cache[key]

    def foreign_threshold(self) -> int:
        return max(1, round(0.02 * self.n))

    def ai_tell_hits(self, text: str) -> List[Dict[str, Any]]:
        """Bundled AI-tell phrases/patterns present in the text but (nearly) absent from the author's corpus."""
        thr = self.foreign_threshold()
        hits: List[Dict[str, Any]] = []
        covered: List[Tuple[int, int]] = []
        for pid, pattern, message, severity in AI_TELL_PATTERNS:
            rx = re.compile(pattern)
            ms = list(rx.finditer(text))
            if not ms or self._pattern_df(pid, rx) >= thr:
                continue
            for m in ms[:3]:
                hits.append({"id": pid, "text": m.group(), "span": [m.start(), m.end()], "message": message,
                             "severity": severity})
                covered.append((m.start(), m.end()))
        for ph in AI_TELL_PHRASES:
            start = 0
            while True:
                i = text.find(ph, start)
                if i < 0:
                    break
                start = i + len(ph)
                if any(a <= i and i + len(ph) <= b for a, b in covered):
                    continue
                if self._phrase_df(ph) >= thr:
                    break
                hits.append({"id": "phrase", "text": ph, "span": [i, i + len(ph)],
                             "message": f"AI 味常見用語「{ph}」，你的歷史貼文幾乎沒用過", "severity": "medium"})
                break
        hits.sort(key=lambda h: h["span"][0])
        return hits

    # -- scoring -------------------------------------------------------------
    def describe_text(self, text: str, fmt: Optional[str] = None) -> Dict[str, Any]:
        stats = F.text_stats(text)
        f = infer_format(text, fmt)
        length = length_bucket(len(text))
        layout = layout_style(text)
        key, n = self.pick_register(f, length, layout)
        return {"stats": stats, "format": f, "length": length, "layout": layout, "register": key, "register_n": n}

    def feature_zscores(self, stats: Dict[str, Any], key: str) -> Dict[str, float]:
        ref = self._register_stats(key)
        z: Dict[str, float] = {}
        for feats in NUMERIC.values():
            for f in feats:
                med, scale = ref[f]
                z[f] = (_fval(stats, f) - med) / scale
        chars = stats["chars"]
        for ch in self.punct_set:
            med, scale = ref["p:" + ch]
            z["p:" + ch] = (stats["punct"].get(ch, 0) * 100.0 / chars - med) / scale
        other = sum(c for k, c in stats["punct"].items() if k not in self.punct_set) * 100.0 / chars
        med, scale = ref["p:other"]
        z["p:other"] = (other - med) / scale
        return z

    def _ll(self, tokens: Sequence[str], dist: Counter) -> Optional[float]:
        if not tokens:
            return None
        total = sum(dist.values())
        v = len(dist) + 30
        return sum(math.log((dist.get(t, 0) + 0.5) / (total + 0.5 * v)) for t in tokens) / len(tokens)

    @staticmethod
    def _l1(tokens: Sequence[str], dist: Counter) -> Optional[float]:
        """Negative L1 distance between the text's token mix and the author's."""
        if not tokens:
            return None
        n, total = len(tokens), max(1, sum(dist.values()))
        mine = Counter(tokens)
        keys = set(mine) | set(dist)
        return -sum(abs(mine.get(k, 0) / n - dist.get(k, 0) / total) for k in keys)

    def family_values(self, text: str, fmt: Optional[str] = None,
                      desc: Optional[Dict[str, Any]] = None) -> Dict[str, Optional[float]]:
        d = desc or self.describe_text(text, fmt)
        stats = d["stats"]
        z = self.feature_zscores(stats, d["register"])

        def mean_abs(names: Sequence[str]) -> float:
            return -sum(min(abs(z[n]), Z_CAP) for n in names) / max(1, len(names))

        out: Dict[str, Optional[float]] = {
            "layout": mean_abs(NUMERIC["layout"]),
            "rhythm": mean_abs(NUMERIC["rhythm"]),
            "mix": mean_abs(NUMERIC["mix"]),
        }
        ptoks = [ch for ch, c in stats["punct"].items() for _ in range(c)] + ["<emoji>"] * stats["emoji"]
        out["punct"] = self._l1(ptoks, self.punct_counts)
        lf, lt = self._ll(stats["finals"], self.finals), self._ll(stats["terms"], self.terms)
        out["endings"] = None if lf is None else 0.5 * lf + 0.5 * (lt if lt is not None else lf)
        if self.habit_phrases:
            cov, _ = F.habit_coverage(text, self.habit_phrases)
            out["habits"] = cov
        else:
            out["habits"] = None
        out["lexical"] = self.lm.logprob(text) if self.n else None
        hits = self.ai_tell_hits(text)
        out["ai_tells"] = -sum(SEVERITY_WEIGHT.get(h["severity"], 1.0) for h in hits) * 100.0 / stats["chars"]
        return out

    # -- card ------------------------------------------------------------------
    def card(self, key: str = "*|*|*") -> Dict[str, Any]:
        idx = self._register_index.get(key) or list(range(self.n))
        if key != "*|*|*" and len(idx) < MIN_REGISTER_POSTS:
            key, idx = "*|*|*", list(range(self.n))
        posts = [self.posts[i] for i in idx]
        stats = [self.stats[i] for i in idx]
        if not posts:
            return {"register": key, "n_posts": 0}
        lens = sorted(len(p["text"]) for p in posts)
        finals: Counter = Counter()
        terms: Counter = Counter()
        punct: Counter = Counter()
        chars = 0
        for s in stats:
            finals.update(s["finals"])
            terms.update(s["terms"])
            punct.update(s["punct"])
            chars += s["chars"]
        tf, tt = max(1, sum(finals.values())), max(1, sum(terms.values()))
        return {
            "register": key,
            "n_posts": len(posts),
            "length_chars": {"p25": F._pct(lens, 0.25), "p50": F._pct(lens, 0.5), "p75": F._pct(lens, 0.75)},
            "layout": {
                "styles": dict(Counter(p["layout"] for p in posts)),
                "median_line_chars": round(statistics.median(s["mean_line"] for s in stats), 1),
                "blank_gap_rate": round(statistics.median(s["blank_gap_rate"] for s in stats), 2),
                "median_lines": statistics.median(s["n_lines"] for s in stats),
            },
            "sentence": {
                "median_chars": round(statistics.median(s["p50_sent"] for s in stats), 1),
                "p90_chars": round(statistics.median(s["p90_sent"] for s in stats), 1),
            },
            "openers": dict(Counter(p["opener"] for p in posts).most_common(4)),
            "punctuation": [{"char": c, "per_100": round(n * 100.0 / chars, 2)} for c, n in punct.most_common(8)],
            "emoji_per_100": round(sum(s["emoji"] for s in stats) * 100.0 / max(1, chars), 2),
            "clause_finals": [{"char": c, "share": round(n / tf, 3)} for c, n in finals.most_common(10)],
            "terminators": [{"mark": c, "share": round(n / tt, 3)} for c, n in terms.most_common(5)],
        }

    def summary(self) -> Dict[str, Any]:
        registers = {}
        for key, idx in sorted(self._register_index.items()):
            if key == "*|*|*" or len(idx) < MIN_REGISTER_POSTS:
                continue
            c = self.card(key)
            registers[key] = {"n": c["n_posts"], "length_p50": c["length_chars"]["p50"], "layout": c["layout"],
                              "sentence": c["sentence"]}
        return {"registers": registers, "register_counts": self.register_counts(), "overall": self.card("*|*|*")}
