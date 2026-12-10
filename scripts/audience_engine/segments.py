"""Comment functions (agent-labelled, script-validated), segment mixes, engagement shape.

Labels are written by the LLM agent, one function per reader comment, with a
verbatim ``quote`` from that comment.  Scripts never classify by keyword.  They
validate, store (append-only, last write wins) and count.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from . import _util as U

SEED_TAXONOMY: Dict[str, str] = {
    "teach_me": "Asks how to do it, asks for steps, tools, a method or an explanation.",
    "agreement": "Agrees or resonates; 'this is me', 'exactly'.",
    "skepticism": "Doubts the claim, asks for proof, pushes back on the logic.",
    "counterexample": "Offers a case that contradicts or limits the claim.",
    "joke_affinity": "Banter, humour or playful affinity with the author or the post.",
    "case_addition": "Adds own experience, example or extra information in support.",
    "dm_intent": "Wants to talk privately, asks to be contacted, asks for a resource offsite.",
    "status_signal": "Signals expertise or standing, name-drops, positions self next to the author.",
    "thanks": "Thanks the author or praises the content without adding substance.",
    "other": "Fits none of the above.",
}
LABEL_RE = re.compile(r"^[\w\-]{1,40}$")

# Engagement-shape constants (ratios against the account's own median rates).
SHAPE_MIN_POSTS = 5
HEAVY_RATIO = 1.5
LOW_RATIO = 0.75


# ------------------------------------------------------------------ labels ---

def load_label_rows(root) -> List[Dict[str, Any]]:
    return U.read_jsonl(Path(root) / U.LABELS_FILE)


def taxonomy(rows: Sequence[Dict[str, Any]]) -> Dict[str, str]:
    tax = dict(SEED_TAXONOMY)
    for r in rows:
        d = str(r.get("definition") or "").strip()
        lab = str(r.get("label") or "")
        if lab and d:
            tax[lab] = d
    return tax


def effective(rows: Sequence[Dict[str, Any]], utterances: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Latest label per utterance id, dropping labels whose text changed since."""
    current = {u["id"]: U.text_hash(u["text"]) for u in utterances}
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        uid = r.get("utterance_id")
        if uid in current and r.get("text_hash") == current[uid] and r.get("label"):
            out[uid] = r
    return out


def todo(utterances: Sequence[Dict[str, Any]], rows: Sequence[Dict[str, Any]], posts_by_id: Dict[str, Dict[str, Any]],
         limit: Optional[int] = None) -> Dict[str, Any]:
    eff = effective(rows, utterances)
    pending = [u for u in utterances if u["id"] not in eff]
    items = []
    for u in pending[: limit if limit else None]:
        post = posts_by_id.get(u["post_id"]) or {}
        items.append({
            "utterance_id": u["id"], "post_id": u["post_id"], "handle": u["handle"], "text": u["text"],
            "post_excerpt": U.excerpt(U.post_text(post), 80), "post_topics": U.post_topics(post),
        })
    return {
        "pending": len(pending), "labelled": len(eff), "total": len(utterances), "items": items,
        "taxonomy": taxonomy(rows),
        "instructions": ("Label each comment with ONE function from the taxonomy (or a new label with a "
                         "`definition`). `quote` must be a verbatim span copied from the comment text. "
                         "Submit a JSON list of {utterance_id, label, quote, definition?} to `labels add`."),
    }


def add(root, entries: Any, utterances: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate and append label entries.  Valid entries are stored; invalid ones are
    returned with a precise reason.  Never raises on bad content."""
    if isinstance(entries, dict) and isinstance(entries.get("labels"), list):
        entries = entries["labels"]
    if not isinstance(entries, list):
        return {"accepted": 0, "rejected": [{"index": None, "error": "input must be a JSON list of {utterance_id, label, quote, definition?}"}],
                "stored": 0}
    by_id = {u["id"]: u for u in utterances}
    rows = load_label_rows(root)
    tax = taxonomy(rows)
    new_rows: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    for i, e in enumerate(entries):
        def rej(msg, uid=None):
            rejected.append({"index": i, "utterance_id": uid, "error": msg})
        if not isinstance(e, dict):
            rej("entry must be an object")
            continue
        uid = e.get("utterance_id")
        label = str(e.get("label") or "").strip().lower()
        quote = str(e.get("quote") or "").strip()
        definition = str(e.get("definition") or "").strip()
        if uid not in by_id:
            rej(f"utterance_id {uid!r} is not in the reader corpus", uid)
            continue
        if not LABEL_RE.match(label):
            rej("label must be 1-40 word characters (letters, digits, _ or -)", uid)
            continue
        if not quote:
            rej("quote is required: copy a verbatim span of the comment", uid)
            continue
        if quote not in by_id[uid]["text"]:
            rej(f"quote is not a verbatim span of comment {uid}", uid)
            continue
        if label not in tax and not definition:
            rej(f"new label {label!r} needs a `definition`", uid)
            continue
        if label not in tax:
            tax[label] = definition
        row = {"utterance_id": uid, "label": label, "quote": quote,
               "text_hash": U.text_hash(by_id[uid]["text"]), "ts": U.now_iso()}
        if definition and label not in SEED_TAXONOMY:
            row["definition"] = definition
        new_rows.append(row)
    stored = U.append_jsonl(Path(root) / U.LABELS_FILE, new_rows)
    return {"accepted": len(new_rows), "rejected": rejected, "stored": stored}


def status(root, utterances: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    rows = load_label_rows(root)
    eff = effective(rows, utterances)
    counts = Counter(r["label"] for r in eff.values())
    n = len(utterances)
    stale = len({r.get("utterance_id") for r in rows}) - len(eff)
    return {
        "total": n, "labelled": len(eff), "pending": n - len(eff), "stale_or_orphaned": max(0, stale),
        "share_labelled": round(len(eff) / n, 3) if n else 0.0,
        "counts": dict(counts.most_common()), "taxonomy": taxonomy(rows),
        "custom_labels": sorted(set(taxonomy(rows)) - set(SEED_TAXONOMY)),
    }


# --------------------------------------------------------------------- mix ---

def mix(utterances: Sequence[Dict[str, Any]], eff: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Label mix over a set of utterances, with sample sizes."""
    counts = Counter(eff[u["id"]]["label"] for u in utterances if u["id"] in eff)
    labelled = sum(counts.values())
    return {
        "n_comments": len(utterances), "n_labelled": labelled,
        "counts": dict(counts.most_common()),
        "share": {k: round(v / labelled, 3) for k, v in counts.most_common()} if labelled else {},
    }


def mix_report(tracker: Dict[str, Any], utterances: Sequence[Dict[str, Any]], eff: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    posts = {U.post_id(p, i): p for i, p in enumerate(U.tracker_posts(tracker))}
    by_post: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_topic: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for u in utterances:
        by_post[u["post_id"]].append(u)
        for t in U.post_topics(posts.get(u["post_id"]) or {}):
            by_topic[t].append(u)
    per_topic = {}
    for t, us in sorted(by_topic.items(), key=lambda kv: -len(kv[1])):
        m = mix(us, eff)
        m["posts"] = len({u["post_id"] for u in us})
        per_topic[t] = m
    per_post = {pid: mix(us, eff) for pid, us in by_post.items()}
    return {"overall": mix(utterances, eff), "per_topic": per_topic, "per_post": per_post}


# ------------------------------------------------------------------- shape ---

def _rates(m: Dict[str, Optional[int]]) -> Optional[Dict[str, float]]:
    views = m.get("views") or 0
    if views <= 0:
        return None
    spread = (m.get("reposts") or 0) + (m.get("shares") or 0) + (m.get("quotes") or 0)
    return {"reply": (m.get("replies") or 0) / views, "share": spread / views, "like": (m.get("likes") or 0) / views}


def shapes(posts: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Engagement shape per post, relative to this account's own median rates.

    shape: ``reply_heavy`` | ``share_heavy`` | ``fan_only`` | ``view_only`` | ``balanced``
    | ``unknown`` (no metrics, no views, or fewer than SHAPE_MIN_POSTS measurable posts).
    ``silent_save`` is true only for share_heavy posts whose reply ratio is below the
    median: derived from shape alone, never from labels.
    """
    rated = {}
    for index, post in enumerate(posts):
        if not U.has_metrics(post):
            continue
        r = _rates(U.post_metrics(post))
        if r:
            rated[U.post_id(post, index)] = r
    out: Dict[str, Dict[str, Any]] = {}
    medians = None
    if len(rated) >= SHAPE_MIN_POSTS:
        medians = {}
        for k in ("reply", "share", "like"):
            vals = [r[k] for r in rated.values()]
            pos = [v for v in vals if v > 0]
            med = statistics.median(vals)
            medians[k] = med if med > 0 else (min(pos) if pos else 0.0)
    for index, post in enumerate(posts):
        pid = U.post_id(post, index)
        if medians is None or pid not in rated:
            out[pid] = {"shape": "unknown", "silent_save": False}
            continue
        r = rated[pid]
        ratio = {k: (r[k] / medians[k] if medians[k] > 0 else (0.0 if r[k] == 0 else float("inf"))) for k in r}
        if max(ratio["reply"], ratio["share"]) >= HEAVY_RATIO:
            shape = "reply_heavy" if ratio["reply"] >= ratio["share"] else "share_heavy"
        elif ratio["like"] >= HEAVY_RATIO and ratio["reply"] < 1.0 and ratio["share"] < 1.0:
            shape = "fan_only"
        elif max(ratio.values()) < LOW_RATIO:
            shape = "view_only"
        else:
            shape = "balanced"
        out[pid] = {"shape": shape,
                    "ratios": {k: (round(v, 2) if v != float("inf") else None) for k, v in ratio.items()},
                    "silent_save": shape == "share_heavy" and ratio["reply"] < 1.0}
    dist = Counter(v["shape"] for v in out.values())
    return {"per_post": out, "distribution": dict(dist), "measurable_posts": len(rated),
            "silent_save_posts": sum(1 for v in out.values() if v["silent_save"]),
            "medians": medians}
