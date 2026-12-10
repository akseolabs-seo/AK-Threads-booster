"""Rewrite rules: how this author turns neutral prose into their own.

The agent induces rules from the neutral pairs; this module validates every quoted fragment
against the cited pair, computes ``support`` itself, and stores the accepted rules in
``voice_rules.json`` plus a machine block in ``brand_voice.md``.

Input (``rules set --file F``): a JSON list, or ``{"rules": [...]}``, of
``{"name": str, "description": str, "examples": [{"post_id", "neutral", "real"}, ...],
   "tentative": bool?}``.
``neutral`` must occur verbatim in the pair's neutral text, ``real`` verbatim in the post.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

from . import _io, blocks, learn as L

RULES_FILE = "voice_rules.json"
HEADING = "改寫規則"
START, END = "<!-- akb:rules:start -->", "<!-- akb:rules:end -->"
MAX_RULES = 12
MIN_EXAMPLES, MAX_EXAMPLES = 2, 3


def path(data_root) -> Path:
    return Path(data_root) / RULES_FILE


def load(data_root) -> Dict[str, Any]:
    try:
        data = json.loads(path(data_root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"rules": []}
    return data if isinstance(data, dict) else {"rules": []}


def validate(items: Any, posts_by_id: Dict[str, Dict[str, Any]], pairs: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    if isinstance(items, dict):
        items = items.get("rules") or []
    accepted: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    for idx, it in enumerate(items if isinstance(items, list) else []):
        label = str((it or {}).get("name") or f"#{idx + 1}") if isinstance(it, dict) else f"#{idx + 1}"
        if not isinstance(it, dict):
            rejected.append({"rule": label, "reason": "bad_item", "detail": "item is not an object"})
            continue
        name = str(it.get("name") or "").strip()
        desc = str(it.get("description") or "").strip()
        if not name or not desc:
            rejected.append({"rule": label, "reason": "missing_field", "detail": "name and description are required"})
            continue
        exs = it.get("examples")
        if not isinstance(exs, list) or len(exs) < MIN_EXAMPLES:
            rejected.append({"rule": name, "reason": "too_few_examples", "detail": f"need {MIN_EXAMPLES}-{MAX_EXAMPLES} quoted examples"})
            continue
        if len(exs) > MAX_EXAMPLES:
            rejected.append({"rule": name, "reason": "too_many_examples", "detail": f"at most {MAX_EXAMPLES} examples per rule"})
            continue
        problems: List[str] = []
        clean: List[Dict[str, str]] = []
        for ex in exs:
            if not isinstance(ex, dict) or not ex.get("post_id") or not str(ex.get("neutral") or "").strip() \
                    or not str(ex.get("real") or "").strip():
                problems.append("example needs post_id, neutral and real")
                continue
            pid = str(ex["post_id"])
            pair = pairs.get(pid)
            post = posts_by_id.get(pid)
            if pair is None or post is None:
                problems.append(f"{pid}: no current pair for this post")
                continue
            if not blocks.quote_in(ex["neutral"], pair["neutral"]):
                problems.append(f"{pid}: neutral fragment not found verbatim in the neutral text")
                continue
            if not blocks.quote_in(ex["real"], post["text"]):
                problems.append(f"{pid}: real fragment not found verbatim in the post")
                continue
            clean.append({"post_id": pid, "neutral": blocks.normalize(ex["neutral"]), "real": blocks.normalize(ex["real"])})
        if problems:
            rejected.append({"rule": name, "reason": "quote_not_found", "detail": "; ".join(problems)})
            continue
        support = len({c["post_id"] for c in clean})
        tentative = bool(it.get("tentative"))
        if support < 2 and not tentative:
            rejected.append({"rule": name, "reason": "single_post_needs_tentative",
                             "detail": "all examples come from one post; add examples from other posts or set tentative: true"})
            continue
        if len(accepted) >= MAX_RULES:
            rejected.append({"rule": name, "reason": "over_limit", "detail": f"at most {MAX_RULES} rules"})
            continue
        accepted.append({"name": name, "description": desc, "examples": clean, "support": support,
                         "tentative": tentative})
    return {"accepted": accepted, "rejected": rejected}


def render_block(rules: Sequence[Dict[str, Any]]) -> List[str]:
    lines: List[str] = []
    for r in rules:
        flag = "（暫定）" if r.get("tentative") else ""
        lines.append(f"- **{r['name']}**{flag}：{r['description']}（{r['support']} 篇佐證）")
        for ex in r["examples"]:
            lines.append(f"  - 平淡：{ex['neutral'].replace(chr(10), ' ⏎ ')} → 你的：{ex['real'].replace(chr(10), ' ⏎ ')}")
    return lines


def set_rules(data_root, items: Any, posts_by_id: Dict[str, Dict[str, Any]], pairs: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    res = validate(items, posts_by_id, pairs)
    acc = res["accepted"]
    out = {"accepted": [r["name"] for r in acc], "rejected": res["rejected"], "accepted_count": len(acc),
           "rejected_count": len(res["rejected"]), "written": False}
    if not acc:
        out["note"] = "nothing valid to store; existing rules were left untouched"
        return out
    body = {"version": 1, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "rules": acc}
    _io.atomic_write_json(path(data_root), body, backup=True)
    out["brand_voice"] = blocks.write_block(data_root, HEADING, START, END, render_block(acc))
    out["written"] = True
    return out


def struck(statement: str, notes: str) -> bool:
    return bool(statement) and statement.strip() in (notes or "")


def active(data_root) -> List[Dict[str, Any]]:
    """Stored rules minus any the user struck by quoting the name under 我的補充."""
    notes = L.read_voice_file(data_root).get("notes", "")
    return [r for r in load(data_root).get("rules") or [] if not struck(r.get("name", ""), notes)]
