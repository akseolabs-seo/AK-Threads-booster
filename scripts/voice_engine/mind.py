"""Cognitive layer ("mind"): beliefs, judgment frames, tensions, boundaries, recurring targets.

The agent extracts items with post-id evidence and verbatim quotes.  This module checks every
quote against the cited post, computes ``support`` and ``recency`` itself, and stores the
accepted items in ``voice_mind.json`` plus a machine block under ``## 我怎麼想``.

Input (``mind set --file F``): ``{"beliefs": [...], "frames": [...], "tensions": [...],
"boundaries": [...], "recurring_targets": [...]}`` where each item is
``{"statement": str, "evidence": [{"post_id", "quote"}, ...], "tentative": bool?}``.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from . import _io, blocks, learn as L

MIND_FILE = "voice_mind.json"
HEADING = "我怎麼想"
START, END = "<!-- akb:mind:start -->", "<!-- akb:mind:end -->"
KINDS = {"beliefs": "信念", "frames": "判斷框架", "tensions": "同時持有的兩種立場",
         "boundaries": "不會說的話", "recurring_targets": "常反駁的對象"}
BELIEF_RANGE = (3, 9)
MAX_PER_KIND = {"beliefs": 9, "frames": 8, "tensions": 6, "boundaries": 8, "recurring_targets": 6}
MAX_FOR_BRIEF = 5


def path(data_root) -> Path:
    return Path(data_root) / MIND_FILE


def load(data_root) -> Dict[str, Any]:
    try:
        data = json.loads(path(data_root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def validate(data: Any, posts_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    items_by_kind: Dict[str, List[Any]] = {}
    unknown: List[str] = []
    if isinstance(data, dict):
        for k, v in data.items():
            if k in KINDS and isinstance(v, list):
                items_by_kind[k] = v
            elif k not in ("version", "ts"):
                unknown.append(k)
    accepted: Dict[str, List[Dict[str, Any]]] = {k: [] for k in KINDS}
    rejected: List[Dict[str, Any]] = []
    for kind in KINDS:
        for idx, it in enumerate(items_by_kind.get(kind, [])):
            label = f"{kind}[{idx}]"
            stmt = str(it.get("statement") or "").strip() if isinstance(it, dict) else ""
            if not stmt:
                rejected.append({"kind": kind, "item": label, "reason": "missing_statement", "detail": "statement is required"})
                continue
            ev = it.get("evidence")
            if not isinstance(ev, list) or not ev:
                rejected.append({"kind": kind, "item": stmt[:40], "reason": "no_evidence", "detail": "evidence list is required"})
                continue
            problems: List[str] = []
            good: List[Dict[str, str]] = []
            dates: List[str] = []
            for e in ev:
                pid = str(e.get("post_id") or "") if isinstance(e, dict) else ""
                quote = str(e.get("quote") or "") if isinstance(e, dict) else ""
                post = posts_by_id.get(pid)
                if not pid or not quote.strip():
                    problems.append("evidence needs post_id and quote")
                elif post is None:
                    problems.append(f"{pid}: not a usable (non-holdout) corpus post")
                elif not blocks.quote_in(quote, post["text"]):
                    problems.append(f"{pid}: quote not found verbatim in the post")
                else:
                    good.append({"post_id": pid, "quote": blocks.normalize(quote)})
                    dates.append(str(post.get("created_at") or "")[:10])
            if problems:
                rejected.append({"kind": kind, "item": stmt[:40], "reason": "quote_not_found", "detail": "; ".join(problems)})
                continue
            support = len({g["post_id"] for g in good})
            tentative = bool(it.get("tentative"))
            if support < 2 and not tentative:
                rejected.append({"kind": kind, "item": stmt[:40], "reason": "single_post_needs_tentative",
                                 "detail": "evidence comes from one post; cite another post or set tentative: true"})
                continue
            if len(accepted[kind]) >= MAX_PER_KIND[kind]:
                rejected.append({"kind": kind, "item": stmt[:40], "reason": "over_limit", "detail": f"at most {MAX_PER_KIND[kind]} {kind}"})
                continue
            accepted[kind].append({"statement": stmt, "evidence": good, "support": support,
                                   "recency": max((d for d in dates if d), default=None), "tentative": tentative})
    warnings = []
    nb = len(accepted["beliefs"])
    if nb < BELIEF_RANGE[0]:
        warnings.append(f"{nb} beliefs accepted; {BELIEF_RANGE[0]}-{BELIEF_RANGE[1]} expected")
    if unknown:
        warnings.append("ignored unknown keys: " + ", ".join(unknown))
    return {"accepted": accepted, "rejected": rejected, "warnings": warnings}


def render_block(items: Dict[str, Sequence[Dict[str, Any]]]) -> List[str]:
    lines: List[str] = []
    for kind, label in KINDS.items():
        rows = items.get(kind) or []
        if not rows:
            continue
        lines.append(f"### {label}")
        for r in rows:
            flag = "（暫定）" if r.get("tentative") else ""
            lines.append(f"- {r['statement']}{flag}（{r['support']} 篇佐證）")
        lines.append("")
    return lines[:-1] if lines else lines


def set_mind(data_root, data: Any, posts_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    res = validate(data, posts_by_id)
    acc = res["accepted"]
    n = sum(len(v) for v in acc.values())
    out = {"accepted": {k: len(v) for k, v in acc.items()}, "accepted_count": n, "rejected": res["rejected"],
           "rejected_count": len(res["rejected"]), "warnings": res["warnings"], "written": False}
    if n == 0:
        out["note"] = "nothing valid to store; existing mind was left untouched"
        return out
    body = {"version": 1, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **acc}
    _io.atomic_write_json(path(data_root), body, backup=True)
    out["brand_voice"] = blocks.write_block(data_root, HEADING, START, END, render_block(acc))
    out["written"] = True
    return out


def active(data_root) -> Dict[str, List[Dict[str, Any]]]:
    """Stored items minus any the user struck by quoting the statement under 我的補充."""
    notes = L.read_voice_file(data_root).get("notes", "")
    data = load(data_root)
    out: Dict[str, List[Dict[str, Any]]] = {}
    for kind in KINDS:
        out[kind] = [it for it in data.get(kind) or []
                     if not (it.get("statement") and it["statement"].strip() in notes)]
    return out


def for_brief(data_root, brief: str, vecs: Any, post_index: Dict[str, int], cosine, limit: int = MAX_FOR_BRIEF) -> List[Dict[str, Any]]:
    """Mind items most relevant to the brief: topic similarity of the brief to each item's evidence posts
    (and to its statement).  ``vecs`` is a retrieve._Vectors over the corpus."""
    act = active(data_root)
    if not any(act.values()) or not (brief or "").strip():
        return []
    q = vecs.query(brief)
    scored = []
    for kind, rows in act.items():
        for it in rows:
            sims = [cosine(q, vecs.vecs[post_index[e["post_id"]]]) for e in it.get("evidence") or [] if e.get("post_id") in post_index]
            sims.append(cosine(q, vecs.query(it["statement"])))
            s = max(sims)
            if s > 0.02:
                scored.append((s, it.get("support", 0), kind, it))
    scored.sort(key=lambda t: (-t[0], -t[1], t[3]["statement"]))
    return [{"kind": k, "kind_name": KINDS[k], "statement": it["statement"], "support": it.get("support"),
             "tentative": bool(it.get("tentative")), "recency": it.get("recency"), "relevance": round(s, 3),
             "evidence": it.get("evidence", [])[:2]} for s, _sup, k, it in scored[:limit]]
