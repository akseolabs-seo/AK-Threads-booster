"""Audience agents: validation, weight computation and storage (``audience_agents.json``).

The LLM drafts agents from segment evidence; this module validates them and the
script (not the model) computes ``weight``.

Weight formula
--------------
Let ``N`` be the number of currently labelled reader comments and ``c_L`` the
count of label ``L``.  ``k_L`` is the number of ``basis: data`` agents that list
``L`` in ``evidence.labels`` (a label shared by several agents is split evenly).

* ``basis: data``     weight = min(1, S * N / (N + 10)),  S = sum_L (c_L / k_L) / N
  (the evidenced share, shrunk toward 0 while ``N`` is small; K = 10).
* ``basis: inferred`` weight = a capped prior, never above ``INFERRED_CAP`` (0.15):
  ``cold_start_stranger`` 0.10; ``silent_saver`` = share of measurable posts whose
  engagement shape is silent_save, capped (0.05 when fewer than 5 measurable posts);
  any other inferred agent 0.05.
* ``basis: user``     the user's own ``weight`` (clamped to 0..1) is kept; if the user
  gave none the data formula is used when labels exist, else 0.10.

One post never changes a weight; weights move only when ``agents set`` is rerun.
A stored ``basis: user`` agent survives rebuilds: an incoming agent with the same id
and a non-user basis does not overwrite it.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from . import _util as U
from . import segments as S

SCHEMA_VERSION = 1
MAX_AGENTS, MIN_AGENTS = 12, 6
INFERRED_CAP = 0.15
SHRINK_K = 10
BASES = ("data", "inferred", "user")
STRANGER_ID, SAVER_ID = "cold_start_stranger", "silent_saver"
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{1,39}$")
LIST_FIELDS = ("stop_triggers", "comment_triggers", "save_forward_triggers", "scroll_triggers")
REQUIRED_TEXT = ("name", "who", "evidence_bar")
MAX_TYPICAL = 5

MANDATORY = {
    STRANGER_ID: {
        "id": STRANGER_ID, "name": "Cold-start stranger",
        "who": "Someone who has never seen this account and meets the post in a feed.",
        "stop_triggers": ["a concrete result, tension or surprise in the first line that needs no background"],
        "comment_triggers": [], "save_forward_triggers": [],
        "scroll_triggers": ["needs knowing the author or an earlier post to make sense", "setup before the point"],
        "evidence_bar": "Judges the hook alone and owes the author no goodwill.",
        "typical_comments": [], "evidence": {"labels": []}, "basis": "inferred",
    },
    SAVER_ID: {
        "id": SAVER_ID, "name": "Silent saver",
        "who": "Reads to the end, saves or forwards, and does not comment.",
        "stop_triggers": ["a usable method, list or reference worth keeping"],
        "comment_triggers": [], "save_forward_triggers": ["reusable steps, checklist or a result worth passing to a colleague"],
        "scroll_triggers": ["pure opinion with nothing to keep"],
        "evidence_bar": "Needs something concrete enough to reuse later.",
        "typical_comments": [], "evidence": {"labels": []}, "basis": "inferred",
    },
}


def load(root) -> Dict[str, Any]:
    data = U.read_json(Path(root) / U.AGENTS_FILE, default=None)
    return data if isinstance(data, dict) else {}


def _str_list(v) -> Optional[List[str]]:
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        return None
    return [x.strip() for x in v if x.strip()]


def _clamp01(v) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return max(0.0, min(1.0, f))


def compute_weights(agents: List[Dict[str, Any]], eff: Dict[str, Dict[str, Any]],
                    silent_share: Optional[float]) -> None:
    """Fill ``weight``/``weight_basis`` and ``evidence.n_comments/posts`` in place."""
    counts = Counter(r["label"] for r in eff.values())
    n_total = sum(counts.values())
    k: Counter = Counter()
    for a in agents:
        if a["basis"] == "data":
            for lab in set(a["evidence"]["labels"]):
                k[lab] += 1
    for a in agents:
        labs = set(a["evidence"]["labels"])
        a["evidence"]["n_comments"] = sum(counts[l] for l in labs)
        share = sum(counts[l] / max(1, k[l]) for l in labs) / n_total if n_total else 0.0
        a["evidence"]["share"] = round(sum(counts[l] for l in labs) / n_total, 3) if n_total else 0.0
        formula = min(1.0, share * n_total / (n_total + SHRINK_K)) if n_total else 0.0
        if a["basis"] == "data":
            a["weight"], a["weight_basis"] = round(formula, 3), "evidence_share"
        elif a["basis"] == "user":
            mine = _clamp01(a.get("weight"))
            if mine is not None:
                a["weight"], a["weight_basis"] = round(mine, 3), "user"
            elif labs and n_total:
                a["weight"], a["weight_basis"] = round(formula, 3), "evidence_share"
            else:
                a["weight"], a["weight_basis"] = 0.10, "user_default"
        else:
            if a["id"] == STRANGER_ID:
                prior = 0.10
            elif a["id"] == SAVER_ID:
                prior = silent_share if silent_share is not None else 0.05
            else:
                prior = 0.05
            a["weight"], a["weight_basis"] = round(min(INFERRED_CAP, prior), 3), "inferred_prior"


def _fill_posts(agents, eff, utterances):
    post_of = {u["id"]: u["post_id"] for u in utterances}
    by_label = defaultdict(set)
    for uid, r in eff.items():
        by_label[r["label"]].add(post_of.get(uid))
    for a in agents:
        posts = set()
        for lab in a["evidence"]["labels"]:
            posts |= by_label.get(lab, set())
        a["evidence"]["posts"] = sorted(p for p in posts if p)[:50]


def silent_share_of(tracker) -> Optional[float]:
    sh = S.shapes(U.usable_posts(tracker))
    if sh["measurable_posts"] < S.SHAPE_MIN_POSTS:
        return None
    return sh["silent_save_posts"] / sh["measurable_posts"]


def validate(raw: Any, utterances: Sequence[Dict[str, Any]], eff: Dict[str, Dict[str, Any]],
             taxonomy: Dict[str, str]) -> Dict[str, Any]:
    """Validate an incoming agents document.  Returns ``{errors, warnings, agents}``."""
    errors: List[str] = []
    warnings: List[str] = []
    if isinstance(raw, dict) and isinstance(raw.get("agents"), list):
        raw = raw["agents"]
    if not isinstance(raw, list) or not raw:
        return {"errors": ["input must be a non-empty JSON list of agents (or {\"agents\": [...]})"],
                "warnings": [], "agents": []}
    by_id = {u["id"]: u for u in utterances}
    out: List[Dict[str, Any]] = []
    seen = set()
    for i, a in enumerate(raw):
        where = f"agents[{i}]"
        if not isinstance(a, dict):
            errors.append(f"{where}: must be an object")
            continue
        aid = str(a.get("id") or "").strip()
        where = f"agent {aid or i}"
        if not ID_RE.match(aid):
            errors.append(f"{where}: id must be lowercase letters, digits, _ or - (2-40 chars)")
            continue
        if aid in seen:
            errors.append(f"{where}: duplicate id")
            continue
        seen.add(aid)
        ok = True
        for f in REQUIRED_TEXT:
            if not isinstance(a.get(f), str) or not a[f].strip():
                errors.append(f"{where}: `{f}` is required (non-empty string)")
                ok = False
        lists = {}
        for f in LIST_FIELDS:
            v = _str_list(a.get(f))
            if v is None:
                errors.append(f"{where}: `{f}` is required (list of strings, may be empty)")
                ok = False
            else:
                lists[f] = v
        if ok and not any(lists.values()):
            errors.append(f"{where}: at least one trigger list must be non-empty")
            ok = False
        basis = a.get("basis")
        if basis not in BASES:
            errors.append(f"{where}: basis must be one of data|inferred|user")
            continue
        ev = a.get("evidence")
        labels = _str_list(ev.get("labels")) if isinstance(ev, dict) else None
        if labels is None:
            errors.append(f"{where}: evidence.labels is required (list of label names, may be empty)")
            ok = False
            labels = []
        unknown = [l for l in labels if l not in taxonomy]
        if unknown:
            errors.append(f"{where}: unknown labels {unknown}; define them via `labels add` first")
            ok = False
        counts = Counter(r["label"] for r in eff.values())
        if basis == "data" and not any(counts[l] for l in labels):
            errors.append(f"{where}: basis `data` needs evidence.labels with labelled comments "
                          f"(none found); use basis `inferred` if there is no comment evidence")
            ok = False
        typical = a.get("typical_comments", [])
        if not isinstance(typical, list):
            errors.append(f"{where}: typical_comments must be a list of {{utterance_id, text}}")
            typical, ok = [], False
        if len(typical) > MAX_TYPICAL:
            errors.append(f"{where}: at most {MAX_TYPICAL} typical_comments")
            ok = False
        tc_out = []
        for j, t in enumerate(typical):
            uid = t.get("utterance_id") if isinstance(t, dict) else None
            text = str(t.get("text") or "").strip() if isinstance(t, dict) else ""
            if uid not in by_id:
                errors.append(f"{where}: typical_comments[{j}] utterance_id {uid!r} is not a real reader comment")
                ok = False
                continue
            if not text or text not in by_id[uid]["text"]:
                errors.append(f"{where}: typical_comments[{j}] text is not verbatim from comment {uid}")
                ok = False
                continue
            if basis == "data" and eff.get(uid, {}).get("label") not in labels:
                errors.append(f"{where}: typical_comments[{j}] ({uid}) is labelled "
                              f"{eff.get(uid, {}).get('label')!r}, not one of the agent's labels {labels}")
                ok = False
                continue
            tc_out.append({"utterance_id": uid, "text": text})
        if basis == "data" and not tc_out and ok:
            errors.append(f"{where}: basis `data` needs at least one real typical_comments entry")
            ok = False
        if not ok:
            continue
        agent = {
            "id": aid, "name": a["name"].strip(), "who": a["who"].strip(), **lists,
            "evidence_bar": a["evidence_bar"].strip(), "typical_comments": tc_out,
            "evidence": {"labels": labels}, "basis": basis,
        }
        if basis == "user":
            agent["weight"] = a.get("weight")
        out.append(agent)
    if len(out) + len([m for m in MANDATORY if m not in {x["id"] for x in out}]) > MAX_AGENTS:
        errors.append(f"too many agents: at most {MAX_AGENTS} including the two mandatory inferred agents")
    return {"errors": errors, "warnings": warnings, "agents": out}


def build_store(raw: Any, tracker: Dict[str, Any], root, utterances, eff, taxonomy) -> Dict[str, Any]:
    """Validate, merge preserved user agents, add mandatory agents, compute weights.

    Returns ``{ok, errors, warnings, store}``; ``store`` is what gets written."""
    res = validate(raw, utterances, eff, taxonomy)
    errors, warnings, agents = res["errors"], res["warnings"], res["agents"]
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "store": None}
    stored = load(root).get("agents") or []
    incoming = {a["id"]: a for a in agents}
    for old in stored:
        if not isinstance(old, dict) or old.get("basis") != "user" or not old.get("id"):
            continue
        inc = incoming.get(old["id"])
        if inc is not None and inc["basis"] == "user":
            continue  # an explicit user edit replaces the stored one
        if inc is not None:
            warnings.append(f"kept your edited agent {old['id']!r}; the incoming non-user version was ignored")
            agents = [a for a in agents if a["id"] != old["id"]]
        agents.append({k: v for k, v in old.items() if k != "weight_basis"})
    have = {a["id"] for a in agents}
    for mid, default in MANDATORY.items():
        if mid not in have:
            agents.append(dict(default, evidence={"labels": []}))
            warnings.append(f"auto-added mandatory inferred agent {mid!r}")
    for a in agents:
        if a["id"] in MANDATORY and a["basis"] == "data":
            a["basis"] = "inferred"
            warnings.append(f"{a['id']}: basis `data` is not possible for a mandatory inferred agent; set to inferred")
    if len(agents) > MAX_AGENTS:
        return {"ok": False, "errors": [f"too many agents ({len(agents)}): at most {MAX_AGENTS}"], "warnings": warnings, "store": None}
    if len(agents) < MIN_AGENTS:
        warnings.append(f"only {len(agents)} agents; the design target is {MIN_AGENTS}-{MAX_AGENTS}")
    compute_weights(agents, eff, silent_share_of(tracker))
    _fill_posts(agents, eff, utterances)
    agents.sort(key=lambda a: (-a["weight"], a["id"]))
    store = {"schema_version": SCHEMA_VERSION, "updated_at": U.now_iso(), "labelled_comments": len(eff),
             "weight_formula": "data: min(1, share*N/(N+10)); inferred: capped prior <= 0.15; user: kept",
             "agents": agents}
    return {"ok": True, "errors": [], "warnings": warnings, "store": store}


def write_store(root, store: Dict[str, Any]) -> None:
    U.atomic_write_json(Path(root) / U.AGENTS_FILE, store)


def todo_packet(tracker: Dict[str, Any], root, utterances, coverage, eff, rows) -> Dict[str, Any]:
    from . import segments as seg  # local alias, avoids cycles on reload
    mixes = seg.mix_report(tracker, utterances, eff)
    by_label: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    u_by_id = {u["id"]: u for u in utterances}
    for uid, r in eff.items():
        u = u_by_id.get(uid)
        if u:
            by_label[r["label"]].append(u)
    examples = {}
    for lab, us in by_label.items():
        picks = sorted(us, key=lambda u: (-min(len(u["text"]), 200), u["id"]))[:5]
        examples[lab] = {"count": len(us), "posts": len({u["post_id"] for u in us}),
                         "examples": [{"utterance_id": u["id"], "text": u["text"]} for u in picks]}
    top_topics = dict(list(mixes["per_topic"].items())[:8])
    sh = seg.shapes(U.usable_posts(tracker))
    blockers = []
    if not utterances:
        blockers.append("no reader comments in the tracker: draft only inferred agents (stranger, silent saver)")
    elif not eff:
        blockers.append("no labelled comments yet: run `labels todo` / `labels add` first")
    stored = load(root)
    return {
        "coverage": coverage, "labels_status": {"labelled": len(eff), "total": len(utterances)},
        "segment_mix": mixes["overall"], "label_examples": examples,
        "per_topic_mix": top_topics, "shape_distribution": sh["distribution"],
        "silent_save_posts": sh["silent_save_posts"], "measurable_posts": sh["measurable_posts"],
        "taxonomy": seg.taxonomy(rows), "existing_agents": stored.get("agents", []),
        "blockers": blockers,
        "input_schema": {
            "agents": [{
                "id": "lowercase_slug", "name": "short name", "who": "one line",
                "stop_triggers": ["..."], "comment_triggers": ["..."], "save_forward_triggers": ["..."],
                "scroll_triggers": ["..."], "evidence_bar": "what this reader needs to believe it",
                "typical_comments": [{"utterance_id": "id from label_examples", "text": "verbatim span"}],
                "evidence": {"labels": ["label names this agent stands for"]},
                "basis": "data | inferred | user",
            }]},
        "rules": [
            f"{MIN_AGENTS}-{MAX_AGENTS} agents. Do not write weights: the script computes them.",
            "Every `data` agent cites labels that have comments and quotes only real comments (id + verbatim text).",
            "Traits without comment evidence must be basis `inferred`.",
            f"`{STRANGER_ID}` and `{SAVER_ID}` are always present as inferred agents (auto-added if missing).",
            "Never edit or replace agents with basis `user`; they are preserved.",
        ],
    }
