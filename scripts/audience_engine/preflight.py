"""Pre-publish packet (``brief``) and result validation (``record``).

``build_brief`` is deterministic.  ``record`` is the anti-sycophancy gate: it
re-derives the brief and rejects any audience result the evidence does not allow.
Simulated reactions are always stored with ``simulation: true``.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from . import _util as U
from . import agents as A
from . import readers as R
from . import segments as S

N_NEIGHBORS = 5
N_ANALOGS = 5
N_RECENT = 10
FATIGUE_COSINE = 0.5
YES3 = ("yes", "maybe", "no")
DISCOURSE_TYPES = ("求教", "抬槓", "共鳴", "冷場", "質疑")
VERDICTS = ("真爆文候選", "中高機率", "安全文", "暫時不要發")
TOP_VERDICT = VERDICTS[0]
TIER_DIMS = ("stop", "depth", "discourse", "spread")
RISK_DIMS = ("fatigue_risk", "ai_slop_risk")
VERDICT_TIER = {"真爆文候選": "high", "中高機率": "high", "安全文": "mid", "暫時不要發": "low"}
VERDICT_LEVEL = {"真爆文候選": 3, "中高機率": 2, "安全文": 1, "暫時不要發": 0}
NO_NEGATIVE = {"none", "n/a", "na", "nil", "no", "nothing", "無", "沒有", "無缺點", "沒缺點", "-", "無。", "沒有。"}
LINK_RE = re.compile(r"https?://|www\.", re.I)
MEDIA_RE = re.compile(r"\[(?:圖|img|image|video|影片)|[（(](?:圖|附圖|截圖|影片)|截圖|附圖|screenshot|\.(?:jpg|jpeg|png|gif|mp4)\b|影片|video", re.I)
LIST_LINE_RE = re.compile(r"(?m)^\s*(?:[-•*·▪✅✔🔹🔸📌👉]|\d{1,2}\s*[.、)）:：]|[一二三四五六七八九十]\s*[、.）)])")
SENT_SPLIT = re.compile(r"(?<=[。！？!?])|\n+")
QUOTE_RES = (re.compile(r"「([^」]{4,})」"), re.compile(r"“([^”]{4,})”"), re.compile(r'"([^"]{4,})"'))


def rank(tier: str) -> int:
    return U.TIERS.index(tier)


def crank(c: str) -> int:
    return U.CONFIDENCE.index(c)


# ---------------------------------------------------------------- features ---

def hook_extract(text: str) -> Dict[str, Any]:
    parts = [s.strip() for s in SENT_SPLIT.split(text.strip()) if s and s.strip()]
    sentences = parts[:3]
    flat = re.sub(r"\s+", " ", text.strip())
    return {"sentences": sentences, "first_60": flat[:60], "hook_text": " ".join(sentences)}


def draft_features(text: str) -> Dict[str, Any]:
    t = text.strip()
    lines = [l for l in t.split("\n") if l.strip()]
    return {
        "chars": len(t), "lines": len(lines),
        "paragraphs": len([p for p in re.split(r"\n\s*\n", t) if p.strip()]),
        "format_guess": U.draft_format(t),
        "has_link": bool(LINK_RE.search(t)),
        "numbers": count_numbers(t),
        "has_list": len(LIST_LINE_RE.findall(t)) >= 2,
        "media_hint": bool(MEDIA_RE.search(t)),
        "has_question": bool(re.search(r"[？?]", t)),
        "question_ending": bool(re.search(r"[？?][\s」』\"”)）]*$", t)),
    }


# A quantity written in digits or in CJK numerals followed by a measure word ("三件事", "八成",
# "兩小時").  A bare 一 is skipped: it is usually an article, not a count.
NUMBER_RE = re.compile(
    r"\d+(?:[.,]\d+)?"
    r"|[二兩三四五六七八九十百千萬億幾半][一二兩三四五六七八九十百千萬億]*"
    r"(?:個|件|種|次|年|月|天|週|周|小時|分鐘|秒|成|倍|％|%|萬|億|篇|步|招|點|名|人|位|塊|元|組|項|類|層|張|支|本|家|間)"
)


def count_numbers(text: str) -> int:
    return len(NUMBER_RE.findall(text or ""))


def _hook_concrete(text: str) -> bool:
    hook = hook_extract(text)["hook_text"]
    return bool(NUMBER_RE.search(hook) or re.search(r"[？?]|[「『“\"]", hook))


def _depth_ok(text: str) -> bool:
    f = draft_features(text)
    return f["chars"] >= 120 or f["has_list"]


def _open_ask(text: str) -> bool:
    f = draft_features(text)
    return f["has_question"] or f["numbers"] > 0 or f["has_list"]


def _artifact(text: str) -> bool:
    f = draft_features(text)
    return f["media_hint"] or f["has_link"] or f["numbers"] > 0 or f["has_list"]


CAP_RULES = (
    ("C_STOP_NO_CONCRETE_HOOK", "stop", _hook_concrete,
     "the first three sentences have no number, question or quoted term, so a stranger has no concrete reason to stop"),
    ("C_DEPTH_THIN", "depth", _depth_ok,
     "short draft with no list or steps: nothing to read through"),
    ("C_DISCOURSE_NO_HANDLE", "discourse", _open_ask,
     "no question, number or list: readers get nothing specific to answer, add to or challenge"),
    ("C_SPREAD_NO_ARTIFACT", "spread", _artifact,
     "no media, link, number or list: nothing concrete to save or forward"),
)


# -------------------------------------------------------------------- brief ---

def similarity(draft_text: str, draft_len: int, draft_fmt: str, draft_topics: Sequence[str], post: Dict[str, Any]) -> Dict[str, float]:
    ptext = U.post_text(post)
    cos = U.text_similarity(draft_text, ptext)
    ln = U.length_closeness(draft_len, len(ptext))
    fm = 1.0 if draft_fmt == U.post_format(post) else 0.0
    if draft_topics:
        a, b = set(draft_topics), set(U.post_topics(post))
        top = len(a & b) / len(a | b) if (a | b) else 0.0
        score = 0.55 * cos + 0.2 * ln + 0.1 * fm + 0.15 * top
    else:
        score = 0.65 * cos + 0.2 * ln + 0.15 * fm
    return {"similarity": round(score, 4), "text_cosine": round(cos, 4)}


def _entry(post, idx, info, sims, cutoffs, shapes):
    pid = U.post_id(post, idx)
    i = info.get(pid, {})
    m = i.get("metrics") or {}
    return {
        "id": pid, "date": str(post.get("created_at") or "")[:10], "excerpt": U.excerpt(U.post_text(post), 60),
        "format": U.post_format(post), "chars": len(U.post_text(post)), **sims,
        "has_metrics": bool(i.get("has_metrics")), "views": i.get("views"),
        "likes": m.get("likes"), "replies": m.get("replies"), "reposts": m.get("reposts"),
        "shares": m.get("shares"), "quotes": m.get("quotes"),
        "rel_views": i.get("rel_views"), "rel_tier": U.tier_for(i.get("rel_views"), cutoffs),
        "shape": (shapes.get(pid) or {}).get("shape"),
    }


def _agent_weights(mix_share: Dict[str, float], shape: Optional[Dict[str, Any]], roster: List[Dict[str, Any]]) -> Dict[str, Any]:
    k = Counter(l for a in roster if a.get("basis") == "data" for l in set(a["evidence"]["labels"]))
    out = {}
    for a in roster:
        aid = a["id"]
        if aid == A.SAVER_ID:
            if shape and shape.get("shape") not in (None, "unknown"):
                out[aid] = {"weight": 1.0 if shape.get("silent_save") else 0.0, "source": "shape"}
            else:
                out[aid] = {"weight": a.get("weight"), "source": "prior"}
        elif a.get("basis") in ("data", "user") and a["evidence"]["labels"] and mix_share:
            w = sum(mix_share.get(l, 0.0) / max(1, k[l]) for l in a["evidence"]["labels"])
            out[aid] = {"weight": round(w, 3), "source": "label_mix"}
        else:
            out[aid] = {"weight": a.get("weight"), "source": "prior"}
    return out


def build_brief(tracker: Dict[str, Any], draft_text: str, root=None, *, as_of: Optional[str] = None,
                exclude_id: Optional[str] = None, topics: Optional[Sequence[str]] = None,
                collected: Optional[Dict[str, Any]] = None, label_rows: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    text = (draft_text or "").strip()
    posts = U.visible_posts(tracker, as_of, exclude_id)
    info = U.annotate(posts)
    ids = [U.post_id(p, i) for i, p in enumerate(posts)]
    shape_all = S.shapes(posts)["per_post"]
    rels = [info[pid]["rel_views"] for pid in ids if info[pid]["rel_views"] is not None]
    cutoffs = U.tercile_cutoffs(rels)
    window = [info[pid]["views"] for pid in ids if info[pid]["has_metrics"] and (info[pid]["views"] or 0) > 0][-U.BASELINE_WINDOW:]
    baseline = {"median_views": statistics.median(window) if len(window) >= U.BASELINE_MIN_PRIOR else None,
                "n": len(window), "window": U.BASELINE_WINDOW,
                "posts_with_metrics": sum(1 for pid in ids if info[pid]["has_metrics"]),
                "posts_with_relative_views": len(rels)}
    feats = draft_features(text)
    dtopics = [t for t in (topics or []) if t]
    sims = {}
    for i, p in enumerate(posts):
        sims[ids[i]] = similarity(text, feats["chars"], feats["format_guess"], dtopics, p)

    def ent(i):
        return _entry(posts[i], i, info, sims[ids[i]], cutoffs, shape_all)

    scored = [i for i in range(len(posts)) if info[ids[i]]["rel_views"] is not None]
    nn_idx = sorted(scored, key=lambda i: -sims[ids[i]]["similarity"])[:N_NEIGHBORS]
    nn_set = set(nn_idx)
    unscored = [i for i in sorted((i for i in range(len(posts)) if i not in set(scored)),
                                  key=lambda i: -sims[ids[i]]["similarity"])][:3]
    q75 = U.percentile(rels, 0.75) if len(rels) >= 8 else None
    top_idx = []
    if q75 is not None:
        top_pool = [i for i in scored if info[ids[i]]["rel_views"] >= q75]
        top_idx = sorted(top_pool, key=lambda i: -sims[ids[i]]["similarity"])[:N_ANALOGS]
    recent_idx = list(range(len(posts)))[-N_RECENT:]
    recent = [ent(i) for i in recent_idx]
    max_cos = max([r["text_cosine"] for r in recent], default=0.0)
    n_similar = sum(1 for r in recent if r["text_cosine"] >= FATIGUE_COSINE)

    # baseline call
    nn_rels = [info[ids[i]]["rel_views"] for i in nn_idx]
    med_rel = round(statistics.median(nn_rels), 3) if nn_rels else None
    tier = U.tier_for(med_rel, cutoffs) if len(nn_rels) >= 3 else None
    base_call = {
        "tier": tier, "n": len(nn_rels), "median_rel_views": med_rel,
        "cutoffs": ({"low_below": round(cutoffs[0], 3), "high_above": round(cutoffs[1], 3)} if cutoffs else None),
        "basis": "median relative views of the nearest neighbours vs the account's tercile cutoffs",
        "why_null": (None if tier else (
            "fewer than 3 nearest neighbours with relative views" if len(nn_rels) < 3
            else "fewer than 6 posts with relative views, no tercile cutoffs")),
    }

    # reader comments on the analogs
    collected = collected or R.collect(tracker)
    rows = label_rows if label_rows is not None else (S.load_label_rows(root) if root else [])
    eff = S.effective(rows, collected["utterances"])
    analog_ids = {ids[i] for i in list(nn_set) + top_idx}
    analog_utts = [u for u in collected["utterances"] if u["post_id"] in analog_ids]
    pooled = S.mix(analog_utts, eff)
    per_post_mix = {pid: S.mix([u for u in analog_utts if u["post_id"] == pid], eff) for pid in sorted(analog_ids)}
    roster = (A.load(root).get("agents") if root else None) or []
    weights = {"pooled": _agent_weights(pooled["share"], None, roster) if roster else {},
               "per_post": {pid: _agent_weights(per_post_mix[pid]["share"], shape_all.get(pid), roster)
                            for pid in per_post_mix} if roster else {},
               "roster_missing": not roster}

    # caps
    top_texts = [U.post_text(posts[i]) for i in top_idx]
    caps, lifted = [], []
    for rid, dim, feat, reason in CAP_RULES:
        if feat(text):
            continue
        lacking = sum(1 for t in top_texts if not feat(t))
        if len(top_texts) >= 3 and lacking * 2 >= len(top_texts):
            lifted.append({"rule": rid, "dimension": dim,
                           "why": f"{lacking}/{len(top_texts)} of the account's own top-quartile analogs also lack it"})
            continue
        caps.append({"rule": rid, "dimension": dim, "max": "mid", "reason": reason})
    floors = {}
    if max_cos >= FATIGUE_COSINE:
        floors["fatigue_risk"] = {"min": "mid", "rule": "F_RECENT_SIMILAR",
                                  "reason": f"{n_similar} of the last {len(recent)} posts have text cosine >= {FATIGUE_COSINE} with this draft"}

    # confidence
    nr, bn = len(nn_rels), baseline["n"]
    labelled_analog = pooled["n_labelled"]
    reasons = []
    if bn < 5 or nr < 2:
        conf = "Weak"
        reasons.append(f"baseline posts={bn}, scored neighbours={nr}")
    elif nr < 3 or bn < 10:
        conf = "Directional"
        reasons.append(f"scored neighbours={nr} (<3 caps at Directional)" if nr < 3 else f"baseline posts={bn} (<10)")
    elif nr >= 4 and bn >= 30 and labelled_analog >= 10:
        conf = "Strong"
    else:
        conf = "Usable"
    if cutoffs is None and conf in ("Usable", "Strong"):
        conf = "Directional"
        reasons.append("no tercile cutoffs (fewer than 6 posts with relative views)")
    reasons.append(f"neighbours={nr}, baseline n={bn}, labelled analog comments={labelled_analog}")

    notes = []
    if not rels:
        notes.append("No visible post has usable metrics: only the draft's own features are available.")
    if not roster:
        notes.append("No audience_agents.json: run `agents todo` and `agents set` before a run.")
    notes.append("Zero metrics on legacy imports are treated as unknown; such posts have no relative views.")

    return {
        "draft": {"hash": U.text_hash(text), "hook": hook_extract(text), "features": feats, "topics": dtopics},
        "as_of": as_of, "exclude_id": exclude_id, "visible_posts": len(posts),
        "baseline": baseline,
        "nearest_neighbors": [ent(i) for i in nn_idx],
        "nearest_without_metrics": [ent(i) for i in unscored],
        "top_quartile_analogs": [ent(i) for i in top_idx],
        "top_quartile_cutoff_rel_views": (round(q75, 3) if q75 is not None else None),
        "recent_fatigue_set": {"posts": recent, "max_text_cosine": max_cos, "n_similar": n_similar,
                               "threshold": FATIGUE_COSINE},
        "reader_comment_mix": {"pooled": pooled, "per_post": per_post_mix},
        "agent_weights": weights,
        "baseline_call": base_call,
        "caps": caps, "caps_lifted_by_data": lifted, "risk_floors": floors,
        "confidence": {"tier": conf, "reasons": reasons},
        "coverage": collected["coverage"],
        "notes": notes,
    }


# ------------------------------------------------------------------- record ---

def _err(rule, msg):
    return {"rule": rule, "message": msg}


def _s(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def _norm(t: str) -> str:
    return re.sub(r"\s+", "", t or "")


def validate_result(result: Any, brief: Dict[str, Any], draft_text: str, roster_ids: Sequence[str],
                    utterances: Sequence[Dict[str, Any]]) -> List[Dict[str, str]]:
    errs: List[Dict[str, str]] = []
    if not isinstance(result, dict):
        return [_err("SHAPE", "result must be a JSON object")]
    ids = set(roster_ids) | set(A.MANDATORY)
    by_utt = {u["id"]: u["text"] for u in utterances}

    # hook gate
    gate = result.get("hook_gate")
    stranger_no = False
    if not isinstance(gate, list) or not gate:
        errs.append(_err("SHAPE", "hook_gate must be a non-empty list of {agent_id, stop: yes|no, reason, friction}, decided before the body"))
    else:
        seen = set()
        for i, g in enumerate(gate):
            if not isinstance(g, dict) or g.get("stop") not in ("yes", "no") or not _s(g.get("reason")):
                errs.append(_err("SHAPE", f"hook_gate[{i}]: needs agent_id, stop (yes|no) and a non-empty reason"))
                continue
            if g.get("agent_id") not in ids:
                errs.append(_err("UNKNOWN_AGENT", f"hook_gate[{i}]: agent_id {g.get('agent_id')!r} is not in the roster"))
            seen.add(g.get("agent_id"))
            if g.get("agent_id") == A.STRANGER_ID and g["stop"] == "no":
                stranger_no = True
        if A.STRANGER_ID not in seen:
            errs.append(_err("HOOK_GATE_NO_STRANGER", f"hook_gate must include the {A.STRANGER_ID} agent reading the hook alone"))

    # agents
    ag = result.get("agents")
    active = 0
    all_yes = True
    if not isinstance(ag, list) or not ag:
        errs.append(_err("SHAPE", "agents must be a non-empty list"))
    else:
        seen = set()
        for i, a in enumerate(ag):
            if not isinstance(a, dict):
                errs.append(_err("SHAPE", f"agents[{i}] must be an object"))
                continue
            aid = a.get("agent_id")
            if aid not in ids:
                errs.append(_err("UNKNOWN_AGENT", f"agents[{i}]: agent_id {aid!r} is not in the roster"))
            if aid in seen:
                errs.append(_err("SHAPE", f"agents[{i}]: duplicate agent_id {aid!r}"))
            seen.add(aid)
            if a.get("abstain") is True:
                if not _s(a.get("abstain_reason")):
                    errs.append(_err("SHAPE", f"agent {aid}: abstain needs `abstain_reason`"))
                continue
            active += 1
            bad = [d for d in ("stop", "read_through", "comment", "save_forward") if a.get(d) not in YES3]
            if bad:
                errs.append(_err("SHAPE", f"agent {aid}: {bad} must each be yes|maybe|no"))
            miss = [f for f in ("first_reaction", "positive", "change") if not _s(a.get(f))]
            if miss:
                errs.append(_err("SHAPE", f"agent {aid}: missing {miss}"))
            neg = _s(a.get("negative"))
            if not neg or neg.lower() in NO_NEGATIVE or len(neg) < 4:
                errs.append(_err("NO_NEGATIVE", f"agent {aid}: every non-abstaining agent must name one concrete negative "
                                 f"(got {neg!r}); if this agent has nothing against the post it should abstain with a reason"))
            if any(a.get(d) != "yes" for d in ("stop", "read_through", "comment", "save_forward")):
                all_yes = False
        if active == 0:
            errs.append(_err("ALL_ABSTAIN", "every agent abstained; at least one agent must read the draft"))
        elif all_yes:
            errs.append(_err("ALL_POSITIVE", "every non-abstaining agent answered yes to stop, read_through, comment and "
                             "save_forward with no `no` or `maybe` anywhere; a real audience is split. Re-run each agent "
                             "against its own scroll_triggers and evidence_bar"))

    # discourse
    d = result.get("discourse")
    if not isinstance(d, dict) or d.get("type") not in DISCOURSE_TYPES or not _s(d.get("why")):
        errs.append(_err("SHAPE", f"discourse must be {{type: one of {'/'.join(DISCOURSE_TYPES)}, why}}"))

    # tiers
    tiers = result.get("tiers")
    if not isinstance(tiers, dict) or any(tiers.get(k) not in U.TIERS for k in TIER_DIMS + RISK_DIMS):
        errs.append(_err("SHAPE", f"tiers must set {list(TIER_DIMS + RISK_DIMS)} each to low|mid|high"))
        tiers = None
    verdict = result.get("verdict")
    if verdict not in VERDICTS:
        errs.append(_err("SHAPE", f"verdict must be one of {list(VERDICTS)}"))
    if tiers:
        for cap in brief.get("caps", []):
            if rank(tiers[cap["dimension"]]) > rank(cap["max"]):
                errs.append(_err("TIER_CAP", f"tiers.{cap['dimension']}={tiers[cap['dimension']]} exceeds the evidence cap "
                                 f"{cap['max']} ({cap['rule']}: {cap['reason']}). Lower it or change the draft"))
        for dim, fl in brief.get("risk_floors", {}).items():
            if rank(tiers[dim]) < rank(fl["min"]):
                errs.append(_err("RISK_FLOOR", f"tiers.{dim}={tiers[dim]} is below the floor {fl['min']} ({fl['rule']}: {fl['reason']})"))
        if stranger_no and tiers["stop"] == "high":
            errs.append(_err("STOP_TIER_STRANGER_NO", "tiers.stop=high although the cold-start stranger said `no` on the hook alone"))
    if verdict == TOP_VERDICT and stranger_no:
        errs.append(_err("TOP_VERDICT_STRANGER_NO", f"verdict {TOP_VERDICT} is not allowed when the hook-reading stranger said `no`; "
                         "fix the hook or choose a lower verdict"))

    # counterfactuals / edits
    cfs = result.get("counterfactuals")
    if not isinstance(cfs, list) or len(cfs) < 3:
        errs.append(_err("COUNTERFACTUALS", "counterfactuals needs at least 3 interventions {intervention, moves_tiers:{dim: tier}, wins_agents:[ids]}"))
    else:
        for i, c in enumerate(cfs):
            mt = c.get("moves_tiers") if isinstance(c, dict) else None
            if (not isinstance(c, dict) or not _s(c.get("intervention")) or not isinstance(mt, dict) or not mt
                    or any(k not in TIER_DIMS + RISK_DIMS or v not in U.TIERS for k, v in mt.items())
                    or not isinstance(c.get("wins_agents"), list)
                    or any(w not in ids for w in c.get("wins_agents", []))):
                errs.append(_err("COUNTERFACTUALS", f"counterfactuals[{i}] must be {{intervention, moves_tiers:{{dim: low|mid|high}}, wins_agents:[known agent ids]}}"))
    if not _s(result.get("best_fix")):
        errs.append(_err("SHAPE", "best_fix is required"))
    te = result.get("three_edits")
    if not isinstance(te, list) or len(te) != 3 or not all(_s(x) for x in te):
        errs.append(_err("SHAPE", "three_edits must be a list of exactly 3 non-empty strings"))
    notes = result.get("inference_notes")
    if not (_s(notes) or (isinstance(notes, list) and notes)):
        errs.append(_err("SHAPE", "inference_notes is required (what was inferred rather than observed)"))

    # confidence
    conf = result.get("confidence")
    allowed = brief["confidence"]["tier"]
    if conf not in U.CONFIDENCE:
        errs.append(_err("SHAPE", f"confidence must be one of {list(U.CONFIDENCE)}"))
    elif crank(conf) > crank(allowed):
        errs.append(_err("CONFIDENCE_CAP", f"confidence {conf} is above what the evidence allows ({allowed}: "
                         f"{'; '.join(brief['confidence']['reasons'])})"))

    # fabricated reader comments
    def check_quote(where, obj):
        uid = obj.get("utterance_id") if isinstance(obj, dict) else None
        txt = _s(obj.get("text")) if isinstance(obj, dict) else ""
        if uid not in by_utt or not txt or txt not in by_utt[uid]:
            errs.append(_err("FABRICATED_COMMENT", f"{where}: {uid!r} is not a real reader comment with that verbatim text; "
                             "only real past comments may be quoted, never invented ones"))
    if isinstance(d, dict) and d.get("typical_comment") not in (None, ""):
        check_quote("discourse.typical_comment", d["typical_comment"])
    for j, q in enumerate(result.get("quotes") or []):
        check_quote(f"quotes[{j}]", q)
    allowed_text = _norm(draft_text) + "".join(_norm(t) for t in by_utt.values())
    free = []
    if isinstance(ag, list):
        for a in ag:
            if isinstance(a, dict):
                free += [(f"agent {a.get('agent_id')}.{f}", a.get(f)) for f in ("first_reaction", "positive", "negative", "change")]
    if isinstance(d, dict):
        free.append(("discourse.why", d.get("why")))
    for where, val in free:
        for qre in QUOTE_RES:
            for m in qre.finditer(val if isinstance(val, str) else ""):
                if _norm(m.group(1)) not in allowed_text:
                    errs.append(_err("FABRICATED_COMMENT", f"{where}: quoted text {m.group(1)[:30]!r} is neither in the draft nor in a "
                                     "real reader comment; do not present invented comments as quotes (paraphrase without quotation marks)"))
    return errs


def record(tracker: Dict[str, Any], root, draft_text: str, result: Any, *, as_of: Optional[str] = None,
           exclude_id: Optional[str] = None, topics: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    root = Path(root)
    collected = R.collect(tracker)
    brief = build_brief(tracker, draft_text, root, as_of=as_of, exclude_id=exclude_id, topics=topics, collected=collected)
    roster = [a["id"] for a in (A.load(root).get("agents") or [])]
    errors = validate_result(result, brief, draft_text, roster, collected["utterances"])
    if errors:
        return {"ok": False, "errors": errors, "allowed_confidence": brief["confidence"]["tier"],
                "caps": brief["caps"], "baseline_call": brief["baseline_call"]}
    ts = U.now_iso()
    row = {
        "run_id": "r" + "".join(c for c in ts if c.isdigit())[:14] + "-" + U.text_hash(draft_text)[:6],
        "ts": ts, "simulation": True, "draft_hash": brief["draft"]["hash"], "draft_text": draft_text.strip(),
        "as_of": as_of, "baseline_call": brief["baseline_call"],
        "brief_summary": {
            "confidence": brief["confidence"]["tier"], "caps": brief["caps"],
            "neighbor_ids": [n["id"] for n in brief["nearest_neighbors"]],
            "fatigue_max_text_cosine": brief["recent_fatigue_set"]["max_text_cosine"],
            "baseline_n": brief["baseline"]["n"],
        },
        "result": result,
    }
    U.append_jsonl(root / U.RUNS_FILE, [row])
    return {"ok": True, "run_id": row["run_id"], "errors": [], "baseline_call": brief["baseline_call"],
            "simulation": True, "stored_in": U.RUNS_FILE}
