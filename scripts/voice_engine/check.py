"""Deterministic voice check: author-likeness score, flags with spans, copy-leak."""

from __future__ import annotations

import difflib
import re
from typing import Any, Dict, List, Optional, Sequence

from . import features as F, moves as M
from .evaluate import combine_text_values, percentile_of, to_score
from .profile import FAMILIES, VoiceModel

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
LIKE_PCT, MIXED_PCT = 25.0, 5.0
COPY_FLAG_RATIO = 0.5


def verdict_for(percentile: Optional[float]) -> str:
    if percentile is None:
        return "unknown"
    if percentile >= LIKE_PCT:
        return "like"
    if percentile >= MIXED_PCT:
        return "mixed"
    return "unlike"


def _phrase_regex(item: str) -> Optional["re.Pattern"]:
    item = item.strip()
    if not item:
        return None
    parts = re.split(r"…+|\.{3,}|⋯+", item)
    parts = [re.escape(p.strip()) for p in parts if p.strip()]
    if not parts:
        return None
    return re.compile(".{0,40}?".join(parts))


def find_phrase_hits(text: str, items: Sequence[str], kind: str, message: str, severity: str,
                     limit: int = 6) -> List[Dict[str, Any]]:
    flags: List[Dict[str, Any]] = []
    for item in items:
        rx = _phrase_regex(item)
        if rx is None:
            continue
        for m in list(rx.finditer(text))[:limit]:
            flags.append({"kind": kind, "message": message.format(item=item), "span": [m.start(), m.end()],
                          "severity": severity})
    return flags


def copy_leak(text: str, posts: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    mine = F.shingles(text)
    if not mine or not posts:
        return {"max_ratio": 0.0, "post_id": None}
    scored = []
    for p in posts:
        theirs = F.shingles(p["text"])
        overlap = len(mine & theirs) / len(mine) if theirs else 0.0
        scored.append((overlap, p))
    scored.sort(key=lambda x: -x[0])
    best_ratio, best_id = 0.0, None
    flat = re.sub(r"\s+", "", text)
    for overlap, p in scored[:3]:
        ratio = difflib.SequenceMatcher(None, flat, re.sub(r"\s+", "", p["text"]), autojunk=False).ratio() if overlap > 0 else 0.0
        val = max(overlap, ratio)
        if val > best_ratio:
            best_ratio, best_id = val, p["id"]
    return {"max_ratio": round(best_ratio, 3), "post_id": best_id}


def _structure_flags(model: VoiceModel, text: str, desc: Dict[str, Any]) -> List[Dict[str, Any]]:
    flags: List[Dict[str, Any]] = []
    if model.n < 5:
        return flags
    # sentences far longer than anything the author writes
    if model.sent_p95 > 0:
        long_sents = [(a, b) for a, b in F.sentence_spans(text)
                      if len(re.sub(r"\s+", "", text[a:b])) > max(model.sent_p95 * 1.15, model.sent_p95 + 6)]
        for a, b in long_sents[:3]:
            n_chars = len(re.sub(r"\s+", "", text[a:b]))
            flags.append({"kind": "rhythm", "message": f"這句有 {n_chars} 字，比你 95% 的句子（≤{int(model.sent_p95)} 字）都長",
                          "span": [a, b], "severity": "low"})
    # list layouts the author (almost) never writes
    if desc["layout"] == "list":
        list_posts = sum(1 for p in model.posts if p["layout"] == "list")
        if list_posts < max(3, int(0.05 * model.n)):
            flags.append({"kind": "layout", "message": f"項目符號／編號列表在你的 {model.n} 篇歷史貼文裡只出現 {list_posts} 次",
                          "span": None, "severity": "medium"})
    # punctuation / emoji the author never used
    unseen = 0
    for i, ch in enumerate(text):
        if F.is_punct(ch) and ch not in model.punct_seen and unseen < 5:
            unseen += 1
            flags.append({"kind": "punct", "message": f"你的歷史貼文從沒用過「{ch}」", "span": [i, i + 1], "severity": "medium"})
    if model.emoji_total == 0:
        for i, ch in enumerate(text):
            if F.is_emoji(ch):
                flags.append({"kind": "punct", "message": "你的歷史貼文沒有用過 emoji", "span": [i, i + 1], "severity": "medium"})
                break
    # adjacent sentences on the same frame, well above the author's own rate
    if model.twin_p90 is not None:
        twins, pairs = F.twin_pairs(text)
        if len(twins) >= 2 and pairs >= 3 and len(twins) / pairs > max(model.twin_p90 * 1.5, model.twin_p90 + 0.15):
            for a, b in twins[:3]:
                flags.append({"kind": "rhythm", "message": f"相鄰句子結構幾乎一樣（逗號數、長度、句尾都相同）；這篇有 {len(twins)}/{pairs} 組，你的貼文通常 ≤{model.twin_p90:.0%}",
                              "span": [a, b], "severity": "low"})
    # clause endings never seen
    if model.n >= 20:
        seen_unknown = 0
        for a, b in F.sentence_spans(text):
            cf = F.clause_final(text[a:b])
            if cf and cf not in model.finals and F.is_cjk(cf) and seen_unknown < 3:
                seen_unknown += 1
                end = b
                flags.append({"kind": "ending", "message": f"句尾「{cf}」沒在你的歷史句尾出現過", "span": [end - 1, end], "severity": "low"})
    return flags


def run_check(model: VoiceModel, cal: Optional[Dict[str, Any]], text: str, never: Sequence[str] = (),
              learned: Optional[Dict[str, Any]] = None, fmt: Optional[str] = None,
              confidence: str = "ok", plan_ids: Optional[Sequence[str]] = None,
              moves_profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    learned = learned or {}
    desc = model.describe_text(text, fmt)
    flags: List[Dict[str, Any]] = []
    flags += find_phrase_hits(text, never, "never", "「{item}」在你的「我不會這樣寫」清單", "high")
    flags += find_phrase_hits(text, learned.get("removed", []), "learned_removed", "你之前刪掉過「{item}」", "medium")
    for pair in learned.get("replaced", []):
        flags += find_phrase_hits(text, [pair["from"]], "learned_replace",
                                  "你之前把「{item}」改成「" + pair["to"].replace("{", "{{").replace("}", "}}") + "」", "medium")
    for hit in model.ai_tell_hits(text):
        flags.append({"kind": "ai_tell", "message": hit["message"], "span": hit["span"], "severity": hit["severity"]})
    flags += _structure_flags(model, text, desc)
    leak = copy_leak(text, model.posts)
    if leak["max_ratio"] >= COPY_FLAG_RATIO:
        flags.append({"kind": "copy_leak", "message": f"與你的貼文 {leak['post_id']} 相似度 {leak['max_ratio']:.0%}，像是抄範例而不是寫新的",
                      "span": None, "severity": "high"})
    flags.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 3), f["span"][0] if f["span"] else -1))

    values = model.family_values(text, fmt, desc)
    habit_cov, hab_hits = F.habit_coverage(text, model.habit_phrases)
    metrics: Dict[str, Any] = {
        "chars": desc["stats"]["chars"], "format": desc["format"], "length": desc["length"], "layout": desc["layout"],
        "register": desc["register"], "register_posts": desc["register_n"],
        "habit_coverage": round(habit_cov, 3),
        "habits_used": sorted({h[2] for h in hab_hits})[:12],
        "families": {f: (None if v is None else round(v, 4)) for f, v in values.items()},
    }
    if cal and model.n >= 5:
        combined = combine_text_values(values, cal)
        pct = percentile_of(combined, cal["author_combined"])
        score: Optional[float] = to_score(combined)
        metrics["combined"] = round(combined, 4)
    else:
        pct, score = None, None
    verdict = verdict_for(pct)
    if verdict == "like" and leak["max_ratio"] >= COPY_FLAG_RATIO:
        verdict = "mixed"  # a plagiarised exemplar must not be rewarded
    moves = M.move_check(text, plan_ids, moves_profile if moves_profile else model, desc["register"])
    return {"score": score, "percentile": pct, "verdict": verdict, "flags": flags, "copy_leak": leak,
            "metrics": metrics, "confidence": confidence, "moves": moves}
