"""Public functions of the audience engine; each returns a plain dict and never raises on thin data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from . import _util as U
from . import agents as A
from . import backtest as B
from . import preflight as P
from . import readers as R
from . import segments as S


def _ctx(tracker_path, data_root=None):
    tracker = U.load_tracker(tracker_path) if tracker_path and Path(tracker_path).exists() else {}
    root = U.data_root_for(tracker_path or ".", data_root)
    collected = R.collect(tracker)
    rows = S.load_label_rows(root)
    eff = S.effective(rows, collected["utterances"])
    return tracker, root, collected, rows, eff


def _posts_by_id(tracker):
    return {U.post_id(p, i): p for i, p in enumerate(U.tracker_posts(tracker))}


# ---------------------------------------------------------------- readers ---

def coverage(tracker_path, data_root=None) -> Dict[str, Any]:
    _, _, collected, _, eff = _ctx(tracker_path, data_root)
    return {**collected["coverage"], "labelled": len(eff)}


def readers(tracker_path, data_root=None) -> Dict[str, Any]:
    _, _, collected, _, _ = _ctx(tracker_path, data_root)
    return collected


# ----------------------------------------------------------------- labels ---

def labels_todo(tracker_path, limit: Optional[int] = None, data_root=None) -> Dict[str, Any]:
    tracker, root, collected, rows, _ = _ctx(tracker_path, data_root)
    return S.todo(collected["utterances"], rows, _posts_by_id(tracker), limit)


def labels_add(tracker_path, entries: Any, data_root=None) -> Dict[str, Any]:
    _, root, collected, _, _ = _ctx(tracker_path, data_root)
    return S.add(root, entries, collected["utterances"])


def labels_status(tracker_path, data_root=None) -> Dict[str, Any]:
    _, root, collected, _, _ = _ctx(tracker_path, data_root)
    return {**S.status(root, collected["utterances"]), "coverage": collected["coverage"]}


def mix(tracker_path, data_root=None) -> Dict[str, Any]:
    tracker, _, collected, _, eff = _ctx(tracker_path, data_root)
    rep = S.mix_report(tracker, collected["utterances"], eff)
    sh = S.shapes(U.usable_posts(tracker))
    return {**rep, "shapes": sh, "coverage": collected["coverage"]}


def summary(tracker_path, data_root=None) -> Dict[str, Any]:
    """Small derived summary (used by compiled memory and the panel header)."""
    tracker, root, collected, _, eff = _ctx(tracker_path, data_root)
    posts = U.usable_posts(tracker)
    sh = S.shapes(posts)
    stored = A.load(root)
    return {
        "coverage": collected["coverage"], "labelled": len(eff),
        "overall_mix": S.mix(collected["utterances"], eff),
        "shape_distribution": sh["distribution"], "silent_save_posts": sh["silent_save_posts"],
        "posts_with_metrics": sum(1 for p in posts if U.has_metrics(p)),
        "agents": len(stored.get("agents") or []), "confidence": collected["coverage"]["confidence"],
    }


# ----------------------------------------------------------------- agents ---

def agents_todo(tracker_path, data_root=None) -> Dict[str, Any]:
    tracker, root, collected, rows, eff = _ctx(tracker_path, data_root)
    return A.todo_packet(tracker, root, collected["utterances"], collected["coverage"], eff, rows)


def agents_set(tracker_path, raw: Any, data_root=None) -> Dict[str, Any]:
    tracker, root, collected, rows, eff = _ctx(tracker_path, data_root)
    res = A.build_store(raw, tracker, root, collected["utterances"], eff, S.taxonomy(rows))
    if res["ok"]:
        A.write_store(root, res["store"])
    return {"ok": res["ok"], "errors": res["errors"], "warnings": res["warnings"],
            "agents": [{"id": a["id"], "basis": a["basis"], "weight": a["weight"], "weight_basis": a["weight_basis"]}
                       for a in (res["store"] or {}).get("agents", [])],
            "stored_in": U.AGENTS_FILE if res["ok"] else None}


def agents_show(tracker_path, data_root=None) -> Dict[str, Any]:
    _, root, _, _, _ = _ctx(tracker_path, data_root)
    data = A.load(root)
    return data or {"agents": [], "note": "no audience_agents.json yet: run `agents todo` then `agents set`"}


# ------------------------------------------------------------ brief/record ---

def brief(tracker_path, draft_text: str, as_of: Optional[str] = None, exclude_id: Optional[str] = None,
          topics: Optional[Sequence[str]] = None, data_root=None) -> Dict[str, Any]:
    tracker, root, collected, rows, _ = _ctx(tracker_path, data_root)
    try:
        return P.build_brief(tracker, draft_text, root, as_of=as_of, exclude_id=exclude_id, topics=topics,
                             collected=collected, label_rows=rows)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}


def record(tracker_path, draft_text: str, result: Any, as_of: Optional[str] = None, exclude_id: Optional[str] = None,
           topics: Optional[Sequence[str]] = None, data_root=None) -> Dict[str, Any]:
    tracker, root, _, _, _ = _ctx(tracker_path, data_root)
    try:
        return P.record(tracker, root, draft_text, result, as_of=as_of, exclude_id=exclude_id, topics=topics)
    except ValueError as exc:
        return {"ok": False, "errors": [{"rule": "ARGS", "message": str(exc)}]}


def runs(tracker_path, limit: int = 20, data_root=None) -> Dict[str, Any]:
    _, root, _, _, _ = _ctx(tracker_path, data_root)
    rows = U.read_jsonl(root / U.RUNS_FILE)
    return {"total": len(rows), "runs": rows[-limit:]}


# --------------------------------------------------------------- backtests ---

def review(tracker_path, data_root=None) -> Dict[str, Any]:
    tracker, root, _, _, _ = _ctx(tracker_path, data_root)
    return B.review(tracker, root)


def loo_make(tracker_path, n: int, out_dir, seed: int = 0, min_history: int = 8, key_out=None, data_root=None) -> Dict[str, Any]:
    tracker, root, _, _, _ = _ctx(tracker_path, data_root)
    return B.loo_make(tracker, root, n, out_dir, seed=seed, min_history=min_history, key_out=key_out)


def loo_eligible(tracker_path, min_history: int = 8, data_root=None) -> Dict[str, Any]:
    tracker, _, _, _, _ = _ctx(tracker_path, data_root)
    ctx = B.loo_eligible(tracker, min_history)
    return {"eligible": len(ctx["eligible"]), "posts_with_metrics": ctx["posts_with_metrics"],
            "total_usable_posts": ctx["total_usable"], "min_history": min_history}


def loo_score(key: Any, answers: Any) -> Dict[str, Any]:
    if not isinstance(key, dict):
        key = json.loads(Path(key).read_text(encoding="utf-8"))
    if not isinstance(answers, dict):
        answers = json.loads(Path(answers).read_text(encoding="utf-8"))
    return B.loo_score(key, answers)
