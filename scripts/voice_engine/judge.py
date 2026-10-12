"""Blind A/B judge test: build anonymised items, score the answers.  No LLM calls here.

``make`` input (``--pairs P``): JSON list of ``{"id", "original", "candidates": {name: text}}``.
Validate mode input (``--validate --pairs P``): JSON list of ``{"id", "neutral"}`` where ``id`` is a
holdout post id (its real text comes from the tracker).

Outputs ``items.json`` (what the judge sees) and ``key.json`` (kept apart from the judge).
Answers file: JSON list of ``{"item_id", "choice": "A"|"B"}`` (a ``{item_id: choice}`` map also works).
"""

from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import _io, blocks, pairs as P

QUESTION = ("The reference posts below were written by one author.  Which of the two texts, A or B, "
            "was written by that same author?  Answer with A or B only.")
T_ORIG = "original_vs_candidate"
T_CAND = "candidate_vs_candidate"
T_VALID = "real_vs_neutral"


def wilson(k: int, n: int, z: float = 1.96) -> Optional[List[float]]:
    if n <= 0:
        return None
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def _refs(corpus: Sequence[Dict[str, Any]], exclude_id: str, exclude_texts: Sequence[str], k: int, rnd: random.Random) -> List[Dict[str, str]]:
    banned = {blocks.normalize(t) for t in exclude_texts}
    pool = [p for p in corpus if p["id"] != exclude_id and blocks.normalize(p["text"]) not in banned]
    pick = rnd.sample(pool, min(k, len(pool)))
    return [{"id": p["id"], "text": p["text"]} for p in pick]


def _item(item_id: str, refs, x: Tuple[str, str], y: Tuple[str, str], rnd: random.Random, typ: str, src: str):
    """x, y = (label, text); returns (item, key entry) with A/B in random order."""
    first, second = (x, y) if rnd.random() < 0.5 else (y, x)
    item = {"item_id": item_id, "references": refs, "A": first[1], "B": second[1]}
    key = {"id": src, "type": typ, "A": first[0], "B": second[0]}
    if typ in (T_ORIG, T_VALID):
        real_label = "original" if typ == T_ORIG else "real"
        key["correct"] = "A" if first[0] == real_label else "B"
    return item, key


def make(data: Any, corpus: Sequence[Dict[str, Any]], out_dir, k: int = 5, seed: int = 13) -> Dict[str, Any]:
    rnd = random.Random(seed)
    items: List[Dict[str, Any]] = []
    key: Dict[str, Dict[str, Any]] = {}
    skipped: List[Dict[str, str]] = []
    n = 0
    for entry in data if isinstance(data, list) else []:
        sid = str(entry.get("id") or "") if isinstance(entry, dict) else ""
        orig = str(entry.get("original") or "") if isinstance(entry, dict) else ""
        cands = entry.get("candidates") if isinstance(entry, dict) else None
        if not sid or not orig.strip() or not isinstance(cands, dict) or not cands:
            skipped.append({"id": sid, "reason": "needs id, original and a non-empty candidates object"})
            continue
        cands = {str(nm): str(tx) for nm, tx in cands.items() if str(tx).strip()}
        refs = _refs(corpus, sid, [orig], k, rnd)
        if len(refs) < min(k, 2):
            skipped.append({"id": sid, "reason": f"only {len(refs)} reference posts available"})
            continue
        pairs: List[Tuple[str, Tuple[str, str], Tuple[str, str]]] = []
        for nm, tx in cands.items():
            pairs.append((T_ORIG, ("original", orig), (nm, tx)))
        names = list(cands)
        for a in names:
            for b in names:
                if a != b:
                    pairs.append((T_CAND, (a, cands[a]), (b, cands[b])))
        for typ, x, y in pairs:
            n += 1
            item_id = f"j{n:04d}"
            it, ky = _item(item_id, refs, x, y, rnd, typ, sid)
            items.append(it)
            key[item_id] = ky
    return _write(out_dir, items, key, seed, k, skipped)


def make_validate(data: Any, holdout_posts: Sequence[Dict[str, Any]], corpus: Sequence[Dict[str, Any]], out_dir,
                  k: int = 5, seed: int = 13) -> Dict[str, Any]:
    rnd = random.Random(seed)
    held = {p["id"]: p for p in holdout_posts}
    items, key, skipped = [], {}, []
    n = 0
    for entry in data if isinstance(data, list) else []:
        pid = str(entry.get("id") or entry.get("post_id") or "") if isinstance(entry, dict) else ""
        neutral = str(entry.get("neutral") or "") if isinstance(entry, dict) else ""
        post = held.get(pid)
        if post is None:
            skipped.append({"id": pid, "reason": "not a holdout post"})
            continue
        if not neutral.strip():
            skipped.append({"id": pid, "reason": "empty neutral"})
            continue
        bad = P.check_neutral(post["text"], neutral)
        if bad:
            skipped.append({"id": pid, "reason": f"{bad[0]}: {bad[1]}"})
            continue
        refs = _refs(corpus, pid, [post["text"]], k, rnd)
        if len(refs) < min(k, 2):
            skipped.append({"id": pid, "reason": "too few reference posts"})
            continue
        n += 1
        item_id = f"v{n:04d}"
        it, ky = _item(item_id, refs, ("real", post["text"]), ("neutral", neutral), rnd, T_VALID, pid)
        items.append(it)
        key[item_id] = ky
    return _write(out_dir, items, key, seed, k, skipped)


def _write(out_dir, items, key, seed, k, skipped) -> Dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    _io.atomic_write_json(out / "items.json", {"version": 1, "question": QUESTION, "items": items}, backup=False)
    _io.atomic_write_json(out / "key.json", {"version": 1, "seed": seed, "k": k, "items": key}, backup=False)
    return {"items": len(items), "items_file": str(out / "items.json"), "key_file": str(out / "key.json"),
            "skipped": skipped, "seed": seed, "k": k}


def _answers(raw: Any) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if isinstance(raw, dict):
        raw = raw.get("answers", raw)
        if isinstance(raw, dict):
            raw = [{"item_id": k, "choice": v} for k, v in raw.items()]
    for row in raw if isinstance(raw, list) else []:
        if isinstance(row, dict):
            c = str(row.get("choice") or row.get("answer") or "").strip().upper()
            if row.get("item_id") and c in ("A", "B"):
                out[str(row["item_id"])] = c
    return out


def score(key: Dict[str, Any], answers: Any) -> Dict[str, Any]:
    ky = key.get("items") or {}
    ans = _answers(answers)
    by_type: Dict[str, Dict[str, Any]] = {}
    acc: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
    per_cand: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
    wins: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
    for item_id, meta in ky.items():
        choice = ans.get(item_id)
        if choice is None:
            continue
        typ = meta["type"]
        if typ in (T_ORIG, T_VALID):
            ok = choice == meta["correct"]
            acc[typ][0] += int(ok)
            acc[typ][1] += 1
            if typ == T_ORIG:
                other = meta["B"] if meta["A"] == "original" else meta["A"]
                per_cand[other][0] += int(ok)
                per_cand[other][1] += 1
        else:
            chosen, other = (meta["A"], meta["B"]) if choice == "A" else (meta["B"], meta["A"])
            wins[chosen][0] += 1
            wins[chosen][1] += 1
            wins[other][1] += 1
    for typ, (kk, nn) in acc.items():
        by_type[typ] = {"n": nn, "correct": kk, "accuracy": round(kk / nn, 3), "wilson95": wilson(kk, nn),
                        "meaning": ("judge picked the real post over a paraphrase" if typ == T_VALID
                                    else "judge picked the original over a candidate; lower is better for the candidate")}
    if per_cand:
        by_type.setdefault(T_ORIG, {"n": 0})["by_candidate"] = {
            nm: {"n": nn, "judge_picked_original": kk, "accuracy": round(kk / nn, 3), "wilson95": wilson(kk, nn)}
            for nm, (kk, nn) in sorted(per_cand.items())}
    if wins:
        by_type[T_CAND] = {"n": sum(v[0] for v in wins.values()),
                           "meaning": "share of its comparisons each candidate was picked as more author-like",
                           "by_candidate": {nm: {"n": nn, "picked": kk, "rate": round(kk / nn, 3), "wilson95": wilson(kk, nn)}
                                            for nm, (kk, nn) in sorted(wins.items())}}
    unanswered = [i for i in ky if i not in ans]
    return {"by_type": by_type, "answered": len(ans), "unanswered": len(unanswered),
            "unknown_ids": [i for i in ans if i not in ky],
            "validation_ok": (by_type.get(T_VALID, {}).get("wilson95") or [0, 0])[0] > 0.5 if T_VALID in by_type else None,
            "note": "chance is 0.5; the judge's verdicts on candidates are only meaningful when validation_ok is true"}
