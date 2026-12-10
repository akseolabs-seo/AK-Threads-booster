"""Neutral pairs: the author's post next to a style-free paraphrase of the same content.

``voice_pairs.jsonl`` (data root, user data) holds ``{post_id, neutral, text_hash, ts}`` rows.
It is append-only; on read the last row per post wins, and a pair is *current* only while its
``text_hash`` matches the post's present text.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from . import _io
from . import features as F

PAIRS_FILE = "voice_pairs.jsonl"
MIN_RATIO, MAX_RATIO = 0.5, 1.6
COPY_RATIO = 0.8
MIN_PAIRS_FOR_DISTINCTIVE = 15
ALPHA = 0.5
VOCAB_TOP = 60


def path(data_root) -> Path:
    return Path(data_root) / PAIRS_FILE


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _flat(s: str) -> str:
    return re.sub(r"\s+", "", s)


def read_rows(data_root) -> Dict[str, Dict[str, Any]]:
    """Last row per post id wins."""
    out: Dict[str, Dict[str, Any]] = {}
    for row in _io.read_jsonl(path(data_root)):
        pid = str(row.get("post_id") or "")
        if pid and str(row.get("neutral") or "").strip():
            out[pid] = row
    return out


def current(data_root, posts: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """{post_id: row} for corpus posts whose stored pair still matches the post text."""
    rows = read_rows(data_root)
    return {p["id"]: rows[p["id"]] for p in posts
            if p["id"] in rows and rows[p["id"]].get("text_hash") == text_hash(p["text"])}


def check_neutral(original: str, neutral: str) -> Optional[Tuple[str, str]]:
    """None when acceptable, else (code, detail)."""
    n = _flat(neutral or "")
    o = _flat(original)
    if not n:
        return ("empty_neutral", "neutral text is empty")
    ratio = len(n) / max(1, len(o))
    if ratio < MIN_RATIO:
        return ("too_short", f"{ratio:.2f}x the original length (minimum {MIN_RATIO}x)")
    if ratio > MAX_RATIO:
        return ("too_long", f"{ratio:.2f}x the original length (maximum {MAX_RATIO}x)")
    sim = difflib.SequenceMatcher(None, o, n, autojunk=False).ratio()
    if sim >= COPY_RATIO:
        return ("copy_of_original", f"{sim:.0%} similar to the original (limit {COPY_RATIO:.0%}); the style was not removed")
    return None


def todo(posts: Sequence[Dict[str, Any]], data_root, limit: Optional[int] = None) -> Dict[str, Any]:
    have = current(data_root, posts)
    pending = [p for p in posts if p["id"] not in have]
    # round-robin over registers so a small batch covers the author's range
    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for p in pending:
        buckets[f"{p['format']}|{p['length']}"].append(p)
    ordered: List[Dict[str, Any]] = []
    keys = sorted(buckets, key=lambda k: (-len(buckets[k]), k))
    while any(buckets[k] for k in keys):
        for k in keys:
            if buckets[k]:
                ordered.append(buckets[k].pop(0))
    shown = ordered[:limit] if limit else ordered
    return {"remaining": len(pending), "shown": len(shown),
            "items": [{"post_id": p["id"], "text": p["text"], "text_hash": text_hash(p["text"]),
                       "target_chars": len(_flat(p["text"]))} for p in shown]}


def add(items: Any, posts: Sequence[Dict[str, Any]], data_root, holdout_ids: Set[str] = frozenset()) -> Dict[str, Any]:
    """Validate and append pairs.  ``items``: list of {post_id, neutral[, text_hash]}."""
    if isinstance(items, dict):
        items = items.get("pairs") or items.get("items") or []
    by_id = {p["id"]: p for p in posts}
    accepted: List[str] = []
    rejected: List[Dict[str, str]] = []
    rows: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            rejected.append({"post_id": "", "reason": "bad_item", "detail": "item is not an object"})
            continue
        pid = str(it.get("post_id") or "")
        neutral = it.get("neutral")
        if not pid or not isinstance(neutral, str):
            rejected.append({"post_id": pid, "reason": "bad_item", "detail": "needs post_id and neutral (string)"})
            continue
        if pid in holdout_ids:
            rejected.append({"post_id": pid, "reason": "holdout_post", "detail": "holdout posts never get pairs"})
            continue
        post = by_id.get(pid)
        if post is None:
            rejected.append({"post_id": pid, "reason": "unknown_post", "detail": "not a usable corpus post"})
            continue
        if it.get("text_hash") and it["text_hash"] != text_hash(post["text"]):
            rejected.append({"post_id": pid, "reason": "hash_mismatch", "detail": "the post text changed since the todo list was made"})
            continue
        bad = check_neutral(post["text"], neutral)
        if bad:
            rejected.append({"post_id": pid, "reason": bad[0], "detail": bad[1]})
            continue
        if pid in seen:
            rejected.append({"post_id": pid, "reason": "duplicate_in_batch", "detail": "post listed twice; the first one was used"})
            continue
        seen.add(pid)
        rows.append({"post_id": pid, "neutral": neutral.strip(), "text_hash": text_hash(post["text"]), "ts": ts})
        accepted.append(pid)
    if rows:
        existing = _io.read_text(path(data_root))
        if existing and not existing.endswith("\n"):
            existing += "\n"
        _io.atomic_write_text(path(data_root), existing + "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                              backup=True)
    return {"accepted": accepted, "rejected": rejected, "accepted_count": len(accepted), "rejected_count": len(rejected)}


def status(posts: Sequence[Dict[str, Any]], data_root) -> Dict[str, Any]:
    rows = read_rows(data_root)
    have = current(data_root, posts)
    ids = {p["id"] for p in posts}
    by_reg: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
    for p in posts:
        k = f"{p['format']}|{p['length']}"
        by_reg[k][1] += 1
        by_reg[k][0] += 1 if p["id"] in have else 0
    n = len(have)
    return {"corpus_posts": len(posts), "current": n, "stale": sum(1 for pid, r in rows.items() if pid in ids and pid not in have),
            "orphaned": sum(1 for pid in rows if pid not in ids),
            "coverage": round(n / len(posts), 3) if posts else 0.0,
            "by_register": {k: {"paired": v[0], "posts": v[1]} for k, v in sorted(by_reg.items())},
            "distinctiveness": "pairs" if n >= MIN_PAIRS_FOR_DISTINCTIVE else "generic",
            "min_pairs_for_distinctiveness": MIN_PAIRS_FOR_DISTINCTIVE}


# ------------------------------------------------- distinctiveness from pairs ---

def log_odds(a: int, b: int, n: int) -> Tuple[float, float]:
    """Smoothed log-odds of a term in ``a`` of n real posts vs ``b`` of n neutral versions, and its z."""
    lo = math.log((a + ALPHA) / (n - a + ALPHA)) - math.log((b + ALPHA) / (n - b + ALPHA))
    var = 1 / (a + ALPHA) + 1 / (n - a + ALPHA) + 1 / (b + ALPHA) + 1 / (n - b + ALPHA)
    return lo, lo / math.sqrt(var)


def _support_floor(n: int) -> int:
    return max(3, math.ceil(0.05 * n))


_WORD_RE = re.compile(r"[A-Za-z][A-Za-z']+")


def _grams(text: str) -> Set[str]:
    out: Set[str] = set()
    for m in F.CJK_RUN_RE.finditer(text):
        run = m.group()
        for n in (2, 3, 4):
            out.update(run[i:i + n] for i in range(len(run) - n + 1))
    out.update(w.lower() for w in _WORD_RE.findall(text) if len(w) >= 2)
    return out


def distinctiveness(pair_texts: Sequence[Tuple[str, str]], habits: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Rank habit phrases and vocabulary by log-odds of the author's posts against the author's own
    neutral versions.  ``pair_texts``: [(real, neutral)].  Display only; never feeds the score."""
    n = len(pair_texts)
    floor = _support_floor(n)
    real_low = [r.lower() for r, _ in pair_texts]
    neut_low = [t.lower() for _, t in pair_texts]
    rows = []
    for h in habits:
        ph = h.get("phrase") or ""
        if not ph:
            continue
        a = sum(1 for t in real_low if ph.lower() in t)
        b = sum(1 for t in neut_low if ph.lower() in t)
        lo, z = log_odds(a, b, n)
        rows.append(dict(h, basis="pairs", real_df=a, neutral_df=b, z=round(z, 2), distinct=round(math.exp(lo), 2),
                         supported=a >= floor))
    rows.sort(key=lambda r: (not r["supported"], -r["z"], -(r.get("df") or 0), r["phrase"]))
    # vocabulary: any short n-gram or word the author's posts carry far more often than their neutral versions
    real_df: Counter = Counter()
    neut_df: Counter = Counter()
    for r, t in pair_texts:
        real_df.update(_grams(r))
        neut_df.update(_grams(t))
    cands = []
    # Terms the author uses that no neutral version uses at all are the clearest wording signal, even
    # when rare (slang, intensifiers, attitude words), so they need less support and are listed first.
    author_only_floor = min(floor, 3)
    for g, a in real_df.items():
        b = neut_df.get(g, 0)
        if b == 0 and a >= author_only_floor:
            lo, z = log_odds(a, b, n)
            cands.append((z, a, b, lo, g))
            continue
        if a < floor:
            continue
        lo, z = log_odds(a, b, n)
        if z > 1.64 and a > b:
            cands.append((z, a, b, lo, g))
    cands.sort(key=lambda c: (c[2] > 0, -c[1] if c[2] == 0 else -c[0], -c[1], c[4]))
    vocab: List[Dict[str, Any]] = []
    for z, a, b, lo, g in cands:
        near = [v for v in vocab if (g in v["term"] or v["term"] in g) and abs(v["real_df"] - a) <= max(1, 0.25 * a)]
        if near:
            # Same phrase seen at two lengths: keep the longer, which reads as a word rather than a fragment.
            for v in near:
                if len(g) > len(v["term"]) and v["term"] in g:
                    v.update({"term": g, "real_df": a, "neutral_df": b, "z": round(z, 2),
                              "distinct": round(math.exp(lo), 2), "author_only": b == 0})
                    break
            continue
        vocab.append({"term": g, "real_df": a, "neutral_df": b, "z": round(z, 2), "distinct": round(math.exp(lo), 2),
                      "author_only": b == 0})
        if len(vocab) >= VOCAB_TOP:
            break
    return {"basis": "pairs", "n_pairs": n, "support_floor": floor, "habit_display": rows, "distinct_vocab": vocab}
