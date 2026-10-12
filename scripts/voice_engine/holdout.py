"""Fixed holdout of the author's posts, kept out of every learning step.

``voice_holdout.json`` (data root, user-owned) lists post ids chosen once, stratified by
register.  The corpus builder drops them, so pairs, moves, rules, mind, calibration and
retrieval never see them.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

from . import _io
from .corpus import register_key

HOLDOUT_FILE = "voice_holdout.json"
DEFAULT_FRACTION = 0.2
DEFAULT_SEED = 13


def path(data_root) -> Path:
    return Path(data_root) / HOLDOUT_FILE


def load(data_root) -> Optional[Dict[str, Any]]:
    p = path(data_root)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def ids(data_root) -> Set[str]:
    data = load(data_root) or {}
    return {str(i) for i in data.get("ids") or []}


def file_hash(data_root) -> str:
    p = path(data_root)
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()[:12] if p.exists() else ""
    except OSError:
        return ""


def _rank(seed: int, post_id: str) -> str:
    return hashlib.sha1(f"{seed}:{post_id}".encode("utf-8")).hexdigest()


def choose(posts: Sequence[Dict[str, Any]], fraction: float, seed: int) -> Dict[str, List[str]]:
    """Stratified pick by register (largest-remainder allocation).  Ranking each stratum by a hash of
    (seed, id) keeps the choice stable when posts are added later."""
    strata: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for p in posts:
        strata[register_key(p["format"], p["length"], p["layout"])].append(p)
    total = int(round(fraction * len(posts)))
    quotas = {k: fraction * len(v) for k, v in strata.items()}
    alloc = {k: int(math.floor(q)) for k, q in quotas.items()}
    left = total - sum(alloc.values())
    for k in sorted(strata, key=lambda k: (-(quotas[k] - alloc[k]), k)):
        if left <= 0:
            break
        if alloc[k] < len(strata[k]):
            alloc[k] += 1
            left -= 1
    return {k: [p["id"] for p in sorted(strata[k], key=lambda p: _rank(seed, p["id"]))[:alloc[k]]]
            for k in sorted(strata) if alloc[k] > 0}


def init(posts: Sequence[Dict[str, Any]], data_root, fraction: float = DEFAULT_FRACTION,
         seed: int = DEFAULT_SEED, force: bool = False) -> Dict[str, Any]:
    """Write the holdout file.  ``posts`` is the usable corpus built WITHOUT any holdout."""
    if not 0 < fraction < 0.5:
        return {"ok": False, "error": "fraction must be between 0 and 0.5"}
    existing = load(data_root)
    if existing and not force:
        return {"ok": False, "error": "voice_holdout.json already exists; pass --force to replace it "
                "(this changes every number measured against the old holdout)",
                "existing_count": len(existing.get("ids") or [])}
    if len(posts) < 10:
        return {"ok": False, "error": f"only {len(posts)} usable posts; need at least 10 to hold any out"}
    by_reg = choose(posts, fraction, seed)
    chosen = sorted(i for v in by_reg.values() for i in v)
    body = {"version": 1, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "fraction": fraction, "seed": seed, "corpus_posts_at_init": len(posts),
            "ids": chosen, "by_register": {k: len(v) for k, v in by_reg.items()}}
    _io.atomic_write_json(path(data_root), body, backup=True)
    return {"ok": True, "path": str(path(data_root)), "count": len(chosen), "fraction": fraction, "seed": seed,
            "by_register": body["by_register"], "replaced": bool(existing)}


def status(data_root, usable_ids: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    data = load(data_root)
    if not data:
        return {"exists": False, "count": 0}
    held = [str(i) for i in data.get("ids") or []]
    out = {"exists": True, "count": len(held), "fraction": data.get("fraction"), "seed": data.get("seed"),
           "created": data.get("created"), "by_register": data.get("by_register") or {},
           "corpus_posts_at_init": data.get("corpus_posts_at_init")}
    if usable_ids is not None:
        usable = set(usable_ids)
        out["still_usable"] = sum(1 for i in held if i in usable)
        out["missing_from_tracker"] = len(held) - out["still_usable"]
    return out
