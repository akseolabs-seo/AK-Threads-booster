"""Backtests: pair stored runs with published posts (``review``) and leave-one-out.

Every score is shown next to baselines the script computes itself.  A tercile is
the third of the account's relative-views distribution a post falls into.
"""

from __future__ import annotations

import itertools
import json
import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import _util as U
from . import preflight as P
from . import readers as R
from . import segments as S

PAIR_MIN_COSINE = 0.5
MIN_AGE_DAYS = 2
DISCOURSE_LABELS = {
    "求教": {"teach_me"},
    "抬槓": {"skepticism", "counterexample"},
    "共鳴": {"agreement", "joke_affinity", "case_addition", "thanks"},
    "冷場": set(),
    "質疑": {"skepticism", "counterexample"},
}
LEAKAGE_NOTE = ("The brief only contains posts earlier than the hidden post, but audience_agents.json and "
                "audience_labels.jsonl were built from the whole tracker, so agent drafts may carry some "
                "hindsight. Treat the result as an upper bound for the agents.")


def _tier_acc(pairs: List[tuple]) -> Dict[str, Any]:
    n = len(pairs)
    k = sum(1 for p, a in pairs if p == a)
    return U.wilson(k, n)


def _dominant(mix: Dict[str, Any]) -> Optional[str]:
    c = mix.get("counts") or {}
    return max(c, key=c.get) if c else None


# ------------------------------------------------------------------- review ---

def review(tracker: Dict[str, Any], root, *, now: Optional[datetime] = None, min_age_days: int = MIN_AGE_DAYS) -> Dict[str, Any]:
    root = Path(root)
    now = now or datetime.now(timezone.utc)
    runs = U.read_jsonl(root / U.RUNS_FILE)
    drafts = U.read_jsonl(root / U.VOICE_DRAFTS_FILE)
    posts = U.usable_posts(tracker)
    info = U.annotate(posts)
    cutoffs = U.tercile_cutoffs([i["rel_views"] for i in info.values() if i["rel_views"] is not None])
    collected = R.collect(tracker)
    eff = S.effective(S.load_label_rows(root), collected["utterances"])
    cands = []
    for run in runs:
        rts = U.parse_iso_or_min(run.get("ts"))
        text = str(run.get("draft_text") or "")
        linked = [d for d in drafts if U.text_similarity(str(d.get("text") or ""), text) >= 0.8]
        for i, p in enumerate(posts):
            pid = U.post_id(p, i)
            created = U.parse_iso_or_min(p.get("created_at"))
            if not p.get("created_at") or created < rts - timedelta(days=1):
                continue
            ptext = U.post_text(p)
            direct = U.text_similarity(text, ptext)
            via = max([U.text_similarity(str(d.get("text") or ""), ptext) for d in linked], default=0.0)
            best = max(direct, via)
            if best >= PAIR_MIN_COSINE:
                cands.append((best, "voice_drafts" if via > direct else "text_similarity", run, pid, p))
    cands.sort(key=lambda c: -c[0])
    used_runs, used_posts, rows = set(), set(), []
    for sim, via, run, pid, p in cands:
        if run["run_id"] in used_runs or pid in used_posts:
            continue
        used_runs.add(run["run_id"])
        used_posts.add(pid)
        i = info[pid]
        age_days = (now - U.parse_iso_or_min(p.get("created_at"))).total_seconds() / 86400
        res = run.get("result") or {}
        verdict = res.get("verdict")
        pred = P.VERDICT_TIER.get(verdict)
        actual = U.tier_for(i["rel_views"], cutoffs)
        row = {"run_id": run["run_id"], "post_id": pid, "paired_by": via, "similarity": round(sim, 3),
               "verdict": verdict, "predicted_tier": pred, "actual_tier": actual, "rel_views": i["rel_views"],
               "baseline_tier": (run.get("baseline_call") or {}).get("tier"), "status": "scored", "error_type": None}
        if actual is None or age_days < min_age_days:
            row["status"] = "pending" if age_days < min_age_days else "no_metrics"
        else:
            if pred == actual:
                row["error_type"] = "none"
            elif pred and U.TIERS.index(pred) > U.TIERS.index(actual):
                tiers = res.get("tiers") or {}
                fat = (run.get("brief_summary") or {}).get("fatigue_max_text_cosine", 0) or 0
                if tiers.get("stop") == "high" and actual == "low":
                    row["error_type"] = "hook_gap"
                elif fat >= P.FATIGUE_COSINE and tiers.get("fatigue_risk") == "low":
                    row["error_type"] = "fatigue_miss"
                else:
                    row["error_type"] = "agent_overestimated"
            else:
                row["error_type"] = "agent_underestimated"
        # discourse vs the labelled mix of the post
        pmix = S.mix([u for u in collected["utterances"] if u["post_id"] == pid], eff)
        dom = _dominant(pmix)
        dtype = (res.get("discourse") or {}).get("type")
        row["discourse"] = {"predicted": dtype, "dominant_label": dom, "n_labelled": pmix["n_labelled"],
                            "hit": (dom in DISCOURSE_LABELS.get(dtype, set())) if dom and dtype else None}
        rows.append(row)
    scored = [r for r in rows if r["status"] == "scored"]
    return {
        "runs": len(runs), "paired": len(rows), "scored": len(scored), "pairs": rows,
        "tercile_accuracy": _tier_acc([(r["predicted_tier"], r["actual_tier"]) for r in scored]),
        "baseline_accuracy": _tier_acc([(r["baseline_tier"] or "mid", r["actual_tier"]) for r in scored]),
        "error_types": dict(Counter(r["error_type"] for r in scored)),
        "note": ("Runs with no published match, posts younger than "
                 f"{min_age_days} days and posts without metrics are not scored.") if runs else "No stored runs yet.",
    }


# ---------------------------------------------------------------------- loo ---

def loo_eligible(tracker: Dict[str, Any], min_history: int = 8) -> Dict[str, Any]:
    posts = U.usable_posts(tracker)
    info = U.annotate(posts)
    cutoffs = U.tercile_cutoffs([i["rel_views"] for i in info.values() if i["rel_views"] is not None])
    elig = []
    prior_metric = 0
    for index, p in enumerate(posts):
        pid = U.post_id(p, index)
        i = info[pid]
        if (i["rel_views"] is not None and p.get("created_at") and prior_metric >= min_history and cutoffs):
            elig.append((index, pid))
        if i["has_metrics"]:
            prior_metric += 1
    return {"posts": posts, "info": info, "cutoffs": cutoffs, "eligible": elig,
            "posts_with_metrics": sum(1 for i in info.values() if i["has_metrics"]), "total_usable": len(posts)}


def loo_make(tracker: Dict[str, Any], root, n: int, out_dir, *, seed: int = 0, min_history: int = 8,
             key_out=None) -> Dict[str, Any]:
    root, out = Path(root), Path(out_dir)
    ctx = loo_eligible(tracker, min_history)
    elig = ctx["eligible"]
    result = {"eligible": len(elig), "requested": n, "posts_with_metrics": ctx["posts_with_metrics"],
              "total_usable_posts": ctx["total_usable"], "min_history": min_history, "written": 0}
    if not elig:
        result["warning"] = "no eligible posts: need posts with relative views and enough earlier posts with metrics"
        return result
    rng = random.Random(seed)
    pick = sorted(rng.sample(elig, min(n, len(elig))))
    if len(pick) < n:
        result["warning"] = f"only {len(pick)} eligible posts; wrote all of them"
    out.mkdir(parents=True, exist_ok=True)
    collected = R.collect(tracker)
    rows = S.load_label_rows(root)
    eff = S.effective(rows, collected["utterances"])
    manifest, key_items = [], {}
    for k, (index, pid) in enumerate(pick, 1):
        post = ctx["posts"][index]
        lid = f"loo_{k:02d}"
        text = U.post_text(post)
        brief = P.build_brief(tracker, text, root, as_of=post["created_at"], exclude_id=pid,
                              topics=None, collected=collected, label_rows=rows)
        (out / f"{lid}.draft.txt").write_text(text, encoding="utf-8", newline="\n")
        (out / f"{lid}.brief.json").write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        info = ctx["info"][pid]
        pm = S.mix([u for u in collected["utterances"] if u["post_id"] == pid], eff)
        key_items[lid] = {
            "post_id": pid, "actual_tier": U.tier_for(info["rel_views"], ctx["cutoffs"]),
            "rel_views": info["rel_views"], "views": info["views"],
            "comment_mix": pm,
            "nn_tier": brief["baseline_call"]["tier"], "nn_median_rel_views": brief["baseline_call"]["median_rel_views"],
        }
        manifest.append({"id": lid, "draft_file": f"{lid}.draft.txt", "brief_file": f"{lid}.brief.json"})
    (out / "manifest.json").write_text(json.dumps({
        "items": manifest, "leakage_note": LEAKAGE_NOTE,
        "answers_format": {"loo_01": {"tier": "low|mid|high", "verdict": "optional, one of " + "/".join(P.VERDICTS),
                                      "discourse": "optional, one of " + "/".join(P.DISCOURSE_TYPES)}},
        "instructions": ("For each item read ONLY its .draft.txt and .brief.json (no other files, no tracker, no key). "
                         "Predict the relative-views tier. Write one JSON object {id: {tier, verdict?, discourse?}}."),
    }, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    key_path = Path(key_out) if key_out else out.with_name(out.name + ".key.json")
    U.atomic_write_json(key_path, {"cutoffs": {"low_below": ctx["cutoffs"][0], "high_above": ctx["cutoffs"][1]},
                                   "seed": seed, "min_history": min_history, "items": key_items})
    result.update({"written": len(pick), "out_dir": str(out), "key": str(key_path),
                   "tier_counts": dict(Counter(v["actual_tier"] for v in key_items.values()))})
    return result


def _pairwise(scores: Dict[str, float], actual: Dict[str, float]) -> Dict[str, Any]:
    k, n = 0.0, 0
    for a, b in itertools.combinations(sorted(actual), 2):
        if actual[a] == actual[b] or a not in scores or b not in scores:
            continue
        n += 1
        if scores[a] == scores[b]:
            k += 0.5
        elif (scores[a] > scores[b]) == (actual[a] > actual[b]):
            k += 1
    out = U.wilson(k, n)
    out["note"] = "pairs share items, so the interval is optimistic"
    return out


def loo_score(key: Dict[str, Any], answers: Dict[str, Any]) -> Dict[str, Any]:
    items = key.get("items") or {}
    if isinstance(answers, dict) and isinstance(answers.get("answers"), dict):
        answers = answers["answers"]
    problems = []
    ids = []
    for lid in sorted(items):
        a = answers.get(lid) if isinstance(answers, dict) else None
        if not isinstance(a, dict) or a.get("tier") not in U.TIERS:
            problems.append(f"{lid}: missing or invalid tier (low|mid|high)")
            continue
        ids.append(lid)
    if not ids:
        return {"ok": False, "n": 0, "problems": problems or ["no answers"], "conclusion": "Nothing to score."}
    actual_t = {i: items[i]["actual_tier"] for i in ids}
    ag_t = {i: answers[i]["tier"] for i in ids}
    nn_t = {i: items[i].get("nn_tier") or "mid" for i in ids}
    mid_t = {i: "mid" for i in ids}
    tercile = {name: _tier_acc([(t[i], actual_t[i]) for i in ids]) for name, t in
               (("agents", ag_t), ("nearest_neighbour", nn_t), ("account_median", mid_t))}
    actual_r = {i: float(items[i]["rel_views"]) for i in ids}
    ag_s = {}
    for i in ids:
        v = answers[i].get("verdict")
        bonus = 0.1 * P.VERDICT_LEVEL[v] if v in P.VERDICT_LEVEL and P.VERDICT_TIER[v] == ag_t[i] else 0.0
        ag_s[i] = U.TIERS.index(ag_t[i]) + bonus
    nn_s = {i: float(items[i].get("nn_median_rel_views") if items[i].get("nn_median_rel_views") is not None else 1.0) for i in ids}
    pairwise = {"agents": _pairwise(ag_s, actual_r), "nearest_neighbour": _pairwise(nn_s, actual_r),
                "account_median": _pairwise({i: 0.0 for i in ids}, actual_r)}
    tv = []
    for i in ids:
        mix = items[i].get("comment_mix") or {}
        labs = DISCOURSE_LABELS.get(answers[i].get("discourse"))
        if mix.get("n_labelled", 0) >= 3 and labs:
            pred = {l: 1 / len(labs) for l in labs}
            share = mix.get("share") or {}
            keys = set(pred) | set(share)
            tv.append(0.5 * sum(abs(pred.get(k, 0.0) - share.get(k, 0.0)) for k in keys))
    mix_dist = {"n": len(tv), "mean_total_variation": round(sum(tv) / len(tv), 3) if tv else None,
                "note": "0 = predicted discourse type matches the labelled mix, 1 = no overlap"}
    a, b = tercile["agents"], tercile["nearest_neighbour"]
    pct = lambda w: f"{w['p']:.0%} [{w['lo']:.0%}-{w['hi']:.0%}]"  # noqa: E731
    if a["lo"] > b["hi"]:
        concl = f"Agents beat the nearest-neighbour baseline on tercile accuracy: {pct(a)} vs {pct(b)} (non-overlapping 95% intervals, n={len(ids)})."
    elif b["lo"] > a["hi"]:
        concl = f"The nearest-neighbour baseline beats the agents on tercile accuracy: {pct(b)} vs {pct(a)} (non-overlapping 95% intervals, n={len(ids)})."
    else:
        concl = (f"No demonstrated advantage over the nearest-neighbour baseline: agents {pct(a)} vs baseline {pct(b)} "
                 f"(intervals overlap, n={len(ids)}); do not trust the agents' call over the baseline yet.")
    return {"ok": True, "n": len(ids), "problems": problems, "tercile_accuracy": tercile, "pairwise_ranking_accuracy": pairwise,
            "comment_mix_distance": mix_dist, "chance_tercile": round(1 / 3, 3), "conclusion": concl}

