"""Discrimination evaluation: held-out author posts vs impostor texts."""

from __future__ import annotations

import bisect
import math
from typing import Any, Dict, List, Optional, Sequence

from . import features as F
from .profile import FAMILIES, VoiceModel, _robust
from ._bundled import IMPOSTORS

Z_LOW, Z_HIGH = -6.0, 3.0
DEFAULT_FOLDS = 10
LOO_BELOW = 30  # exact leave-one-out when the corpus has fewer posts than this


def auc(pos: Sequence[float], neg: Sequence[float]) -> Optional[float]:
    """P(author value > impostor value); ties count half (Mann-Whitney U)."""
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for q in neg:
            wins += 1.0 if p > q else (0.5 if p == q else 0.0)
    return wins / (len(pos) * len(neg))


def fold_assignments(n: int, folds: Optional[int]) -> List[int]:
    if folds is None:
        folds = DEFAULT_FOLDS
    if folds <= 0 or n < LOO_BELOW or folds >= n:
        return list(range(n))  # leave-one-out
    return [i % folds for i in range(n)]


def author_table(posts: Sequence[Dict[str, Any]], folds: Optional[int] = None) -> List[Dict[str, Optional[float]]]:
    """Family values for every author post, scored by a model built without it
    (leave-one-out for small corpora, otherwise leave-fold-out)."""
    assign = fold_assignments(len(posts), folds)
    table: List[Optional[Dict[str, Optional[float]]]] = [None] * len(posts)
    for fold in sorted(set(assign)):
        train = [p for p, a in zip(posts, assign) if a != fold]
        model = VoiceModel(train)
        for i, (p, a) in enumerate(zip(posts, assign)):
            if a == fold:
                table[i] = model.family_values(p["text"], p.get("format"))
    return [t or {} for t in table]


def impostor_table(model: VoiceModel, impostors: Sequence[str]) -> List[Dict[str, Optional[float]]]:
    return [model.family_values(t) for t in impostors]


def _z(value: Optional[float], norm: Dict[str, float]) -> float:
    if value is None:
        return 0.0
    return max(Z_LOW, min(Z_HIGH, (value - norm["median"]) / norm["scale"]))


def _combine(zs: Dict[str, float], weights: Dict[str, float]) -> float:
    tot = sum(weights.values())
    if tot <= 0:
        return sum(zs.values()) / max(1, len(zs))
    return sum(weights[f] * zs.get(f, 0.0) for f in weights) / tot


def _weights_from_auc(fam_auc: Dict[str, Optional[float]], exclude: Sequence[str] = ()) -> Dict[str, float]:
    w = {f: max(0.0, (a or 0.5) - 0.5) for f, a in fam_auc.items() if f not in exclude}
    if sum(w.values()) <= 0:
        w = {f: 1.0 for f in w}
    return w


def calibrate(a_tab: Sequence[Dict[str, Optional[float]]], i_tab: Sequence[Dict[str, Optional[float]]]) -> Dict[str, Any]:
    fams = [f for f in FAMILIES if any(row.get(f) is not None for row in a_tab)]
    norm: Dict[str, Dict[str, float]] = {}
    for f in fams:
        med, scale = _robust([row[f] for row in a_tab if row.get(f) is not None])
        norm[f] = {"median": med, "scale": scale}

    def zrows(tab):
        return [{f: _z(row.get(f), norm[f]) for f in fams} for row in tab]

    az, iz = zrows(a_tab), zrows(i_tab)
    fam_auc = {f: auc([r[f] for r in az], [r[f] for r in iz]) for f in fams}
    weights = _weights_from_auc(fam_auc)
    a_comb = [_combine(r, weights) for r in az]
    i_comb = [_combine(r, weights) for r in iz]
    w_noai = _weights_from_auc(fam_auc, exclude=("ai_tells",))
    # honest check: weights fitted on half the impostors, AUC on the other half
    held: List[float] = []
    for parity in (0, 1):
        fit = [r for k, r in enumerate(iz) if k % 2 == parity]
        test = [r for k, r in enumerate(iz) if k % 2 != parity]
        if not fit or not test:
            continue
        fa = {f: auc([r[f] for r in az], [r[f] for r in fit]) for f in fams}
        w = _weights_from_auc(fa)
        v = auc([_combine(r, w) for r in az], [_combine(r, w) for r in test])
        if v is not None:
            held.append(v)
    w_struct = _weights_from_auc(fam_auc, exclude=("ai_tells", "habits", "lexical"))
    return {
        "norm": norm,
        "weights": {f: round(w, 4) for f, w in weights.items()},
        "family_auc": {f: (None if a is None else round(a, 4)) for f, a in fam_auc.items()},
        "auc": _r(auc(a_comb, i_comb)),
        "auc_without_ai_tells": _r(auc([_combine(r, w_noai) for r in az], [_combine(r, w_noai) for r in iz])),
        "auc_structure_only": _r(auc([_combine(r, w_struct) for r in az], [_combine(r, w_struct) for r in iz])),
        "auc_holdout_weights": _r(sum(held) / len(held)) if held else None,
        "author_combined": sorted(round(c, 4) for c in a_comb),
        "impostor_combined_median": _r(sorted(i_comb)[len(i_comb) // 2]) if i_comb else None,
        "n_author": len(a_comb),
        "n_impostor": len(i_comb),
    }


def _r(v: Optional[float]) -> Optional[float]:
    return None if v is None else round(v, 4)


def combine_text_values(values: Dict[str, Optional[float]], cal: Dict[str, Any]) -> float:
    zs = {f: _z(values.get(f), cal["norm"][f]) for f in cal["norm"]}
    return _combine(zs, cal["weights"])


def to_score(combined: float) -> float:
    return round(1.0 / (1.0 + math.exp(-(combined + 1.2))), 4)


def percentile_of(combined: float, author_combined: Sequence[float]) -> float:
    if not author_combined:
        return 50.0
    return round(100.0 * bisect.bisect_right(author_combined, combined) / len(author_combined), 1)


def calibration_for(posts: Sequence[Dict[str, Any]], model: VoiceModel, impostors: Optional[Sequence[str]] = None,
                    folds: Optional[int] = None) -> Dict[str, Any]:
    imps = list(impostors) if impostors else list(IMPOSTORS)
    a_tab = author_table(posts, folds)
    cal = calibrate(a_tab, impostor_table(model, imps))
    cal["folds"] = "leave-one-out" if len(set(fold_assignments(len(posts), folds))) == len(posts) else (folds or DEFAULT_FOLDS)
    return cal


def summarize(cal: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "auc": {"overall": cal["auc"], "without_ai_tells": cal["auc_without_ai_tells"],
                "structure_only": cal["auc_structure_only"],
                "holdout_weights": cal["auc_holdout_weights"], "by_family": cal["family_auc"]},
        "weights": cal["weights"], "n_author": cal["n_author"], "n_impostor": cal["n_impostor"],
        "scheme": cal.get("folds"),
    }
