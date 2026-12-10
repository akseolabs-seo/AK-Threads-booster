"""Public API of the voice engine.  Other code imports only from this module.

Locations: ``out_dir`` is the compiled directory (default ``<tracker dir>/compiled``);
voice artefacts live in ``<out_dir>/voice/``.  ``data_root`` holds the user-owned files
(``brand_voice.md``, ``voice_authorship.json``, ``voice_drafts.jsonl``, ``voice_edits.jsonl``)
and defaults to the tracker's directory.  Nothing here raises on thin data: results carry
``confidence`` ("none" < 5 usable posts, "low" < 20, "ok", "good" >= 60) and degrade.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import (ENGINE_VERSION, _io, agentpack as AP, corpus as C, evaluate as E, holdout as H, judge as J, learn as L,
               mind as MI, moves as M, pairs as P, patrol as PT, retrieve as R, rules as RU, seed as SD)
from .check import run_check
from .profile import VoiceModel

_CACHE: Dict[Tuple[str, str], Tuple[VoiceModel, Dict[str, Any]]] = {}


def _display_habits(habits: Sequence[Dict[str, Any]], n_docs: int) -> List[Dict[str, Any]]:
    """Order habit phrases for people, most characteristic first.

    The checker uses the full habit set as measured.  For display, a phrase that generic
    assistant-style text uses just as often (所以, 如果…) says little about this author, so
    each phrase gets ``distinct`` = its post rate here / its rate in the bundled generic texts
    (smoothed).  This is a display ranking only; it never feeds the score."""
    from ._bundled import IMPOSTORS
    ref_n = max(1, len(IMPOSTORS))
    out = []
    for h in habits:
        phrase = h.get("phrase") or ""
        if not phrase:
            continue
        ref_df = sum(1 for t in IMPOSTORS if phrase in t)
        rate = (h.get("df") or 0) / max(1, n_docs)
        row = dict(h, distinct=round((rate + 0.02) / (ref_df / ref_n + 0.02), 2), generic_df=ref_df, basis="generic")
        out.append(row)
    out.sort(key=lambda r: (-r["distinct"], -(r.get("df") or 0), r["phrase"]))
    return out


def _display_for(model: VoiceModel, root: Path) -> Tuple[List[Dict[str, Any]], str, List[Dict[str, Any]], int]:
    """(habit_display, basis, distinct_vocab, n_current_pairs).  With enough neutral pairs the ranking is the
    smoothed log-odds of the author's posts against their own neutral versions; otherwise the bundled
    generic-text ranking.  Display and wording hints only; never part of the likeness score."""
    cur = P.current(root, model.posts)
    if len(cur) >= P.MIN_PAIRS_FOR_DISTINCTIVE:
        d = P.distinctiveness([(p["text"], cur[p["id"]]["neutral"]) for p in model.posts if p["id"] in cur], model.habits)
        return d["habit_display"], "pairs", d["distinct_vocab"], len(cur)
    return _display_habits(model.habits, model.n), "generic", [], len(cur)


# ------------------------------------------------------------------ paths ---

def _resolve(tracker_path, out_dir=None, data_root=None) -> Tuple[Path, Path, Path]:
    tracker = Path(tracker_path)
    root = Path(data_root) if data_root else tracker.parent
    compiled = Path(out_dir) if out_dir else tracker.parent / "compiled"
    return tracker, root, compiled / "voice"


def _authorship_hash(root: Path) -> str:
    p = root / C.AUTHORSHIP_SIDECAR
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()[:12] if p.exists() else ""
    except OSError:
        return ""


def _holdout_hash(root: Path) -> str:
    return H.file_hash(root)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ build ---

def build(tracker_path, out_dir=None, data_root=None, folds: Optional[int] = None) -> dict:
    """Rebuild ``compiled/voice`` (corpus, profile, manifest).  Returns manifest + summary."""
    tracker_p, root, vdir = _resolve(tracker_path, out_dir, data_root)
    tracker = C.load_tracker(tracker_p)
    authorship = C.load_authorship(root)
    posts, hygiene = C.build_corpus(tracker, authorship, holdout_ids=H.ids(root))
    n = len(posts)
    confidence = C.confidence_tier(n)
    model = VoiceModel(posts)
    moves_profile = M.profile_for(model)
    display, basis, vocab, n_pairs = _display_for(model, root)
    cal = None
    if n >= 5:
        cal = E.calibration_for(posts, model, folds=folds)
    summary = model.summary()
    generated = _now()
    profile = {
        "engine_version": ENGINE_VERSION, "generated_at": generated,
        "source_tracker_hash": C.tracker_hash(tracker_p), "authorship_hash": _authorship_hash(root),
        "holdout_hash": _holdout_hash(root),
        "posts_count": n, "confidence": confidence, "corpus_hygiene": hygiene,
        "habit_phrases": model.habits, "habit_display": display, "habit_display_basis": basis,
        "distinct_vocab": vocab, "pairs_used": n_pairs, "moves": moves_profile, "summary": summary,
        "calibration": cal, "eval": E.summarize(cal) if cal else None,
    }
    manifest = {
        "source_tracker_hash": profile["source_tracker_hash"], "authorship_hash": profile["authorship_hash"],
        "holdout_hash": profile["holdout_hash"], "posts_count": n, "generated_at": generated, "engine_version": ENGINE_VERSION, "confidence": confidence,
    }
    vdir.mkdir(parents=True, exist_ok=True)
    C.write_corpus(vdir / "corpus.jsonl", posts)
    _io.atomic_write_json(vdir / "profile.json", profile, backup=False)
    _io.atomic_write_text(vdir / "profile.md", render_profile_md(profile, model), backup=False)
    _io.atomic_write_json(vdir / "manifest.json", manifest, backup=False)
    if cal:
        _io.atomic_write_json(vdir / "eval.json", profile["eval"], backup=False)
    if L.voice_path(root).exists():
        L.ensure_voice_file(root)  # one-time migration of a legacy brand_voice.md (backed up first)
    # A rebuild can land in the same timestamp as the previous one, so the cache key
    # (generated_at) is not enough to tell them apart: drop the cached model outright.
    _CACHE.clear()
    out = dict(manifest)
    out.update({"corpus_hygiene": hygiene, "eval": profile["eval"], "voice_dir": str(vdir),
                "habit_phrases": [h["phrase"] for h in profile["habit_display"][:15]],
                "habit_basis": basis, "holdout_excluded": hygiene.get("holdout_excluded", 0)})
    return out


def render_profile_md(profile: Dict[str, Any], model: VoiceModel) -> str:
    card = profile["summary"]["overall"]
    lines = [f"# Voice profile ({profile['confidence']}, {profile['posts_count']} posts)", ""]
    h = profile["corpus_hygiene"]
    lines += [f"- corpus: {h['usable_posts']}/{h['total_posts']} usable; excluded {h['excluded']}",
              f"- authorship: {h['authorship']}", ""]
    if profile.get("eval"):
        ev = profile["eval"]["auc"]
        lines += [f"- checker AUC vs impostors: {ev['overall']} (structure only {ev['structure_only']}, "
                  f"without AI-tell list {ev['without_ai_tells']})", ""]
    shown = profile.get("habit_display") or profile["habit_phrases"]
    basis = profile.get("habit_display_basis", "generic")
    vs = "the author's own neutral versions" if basis == "pairs" else "generic assistant-style text"
    lines += [f"## Habit phrases (measured; most characteristic first, vs {vs})"]
    lines += [f"- {x['phrase']} (posts {x['df']}, dispersion {x['dispersion']}, distinct x{x.get('distinct', '?')})" for x in shown[:20]]
    if profile.get("distinct_vocab"):
        lines += ["", "## Distinctive vocabulary (log-odds vs neutral versions)"]
        lines += [f"- {v['term']} (posts {v['real_df']} vs {v['neutral_df']})" for v in profile["distinct_vocab"][:20]]
    lines += ["", "## Checklist"] + [f"- {x}" for x in R.voice_checklist(card, [x["phrase"] for x in shown])]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------- loading ---

def _stale(manifest: Dict[str, Any], tracker_p: Path, root: Path) -> bool:
    return (manifest.get("engine_version") != ENGINE_VERSION
            or manifest.get("source_tracker_hash") != C.tracker_hash(tracker_p)
            or manifest.get("authorship_hash", "") != _authorship_hash(root)
            or manifest.get("holdout_hash", "") != _holdout_hash(root))


def _load(tracker_path, out_dir=None, data_root=None, auto_build: bool = True) -> Tuple[VoiceModel, Dict[str, Any], Path]:
    tracker_p, root, vdir = _resolve(tracker_path, out_dir, data_root)
    manifest: Dict[str, Any] = {}
    mp = vdir / "manifest.json"
    if mp.exists():
        try:
            manifest = json.loads(mp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            manifest = {}
    if (not manifest or _stale(manifest, tracker_p, root)) and auto_build:
        build(tracker_path, out_dir, data_root)
        manifest = json.loads(mp.read_text(encoding="utf-8"))
    key = (str(vdir), manifest.get("generated_at", ""))
    if key in _CACHE:
        model, profile = _CACHE[key]
        return model, profile, root
    try:
        profile = json.loads((vdir / "profile.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        profile = {"habit_phrases": [], "calibration": None, "confidence": "none", "corpus_hygiene": {}}
    posts = C.read_corpus(vdir / "corpus.jsonl")
    model = VoiceModel(posts, habits=profile.get("habit_phrases") or [], discover=False)
    if profile.get("moves"):
        model._moves_profile = profile["moves"]
    _CACHE.clear()
    _CACHE[key] = (model, profile)
    return model, profile, root


# ------------------------------------------------------------------ packet ---

def _typical_length(model: VoiceModel, fmt: Optional[str]) -> Optional[str]:
    from collections import Counter
    c = Counter(p["length"] for p in model.posts if fmt is None or p["format"] == fmt)
    return c.most_common(1)[0][0] if c else None


def pick_skeleton(model: VoiceModel, mprof: Dict[str, Any], exemplars: Sequence[Dict[str, Any]],
                  want_fmt: Optional[str], want_len: Optional[str]) -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    """The retrieved exemplar whose structure best fits the request.  A brief cannot specify structure, so
    the order is: format match, length match (the requested bucket, else the author's usual one), then the
    largest overlap with the moves the author uses most (>= 30% of posts of that register)."""
    if not exemplars:
        return None
    target_len = want_len or _typical_length(model, want_fmt)
    scored = []
    for rank, ex in enumerate(exemplars):
        bucket = C.length_bucket(len(ex["text"]))
        reg = model.describe_text(ex["text"], ex.get("format"))["register"]
        mine = set(M.present_ids(ex["text"], mprof.get("thresholds")))
        typical = set(M.typical_set(mprof, f"{want_fmt or ex.get('format')}|{target_len or bucket}|*"))
        jac = len(mine & typical) / len(mine | typical) if (mine | typical) else 0.0
        scored.append(((want_fmt is None or ex.get("format") == want_fmt, target_len is None or bucket == target_len, jac, -rank),
                       ex, reg, jac))
    scored.sort(key=lambda t: t[0], reverse=True)
    key, ex, reg, jac = scored[0]
    bits = []
    if want_fmt:
        bits.append("格式符合要求" if key[0] else "沒有格式相符的範例")
    if target_len:
        bits.append(("長度符合要求" if want_len else "長度符合你最常寫的長度") if key[1] else "沒有長度相近的範例")
    bits.append(f"結構與你最常用的做法重疊 {int(round(jac * 100))}%")
    plan = M.skeleton_plan(ex["text"], mprof, register=reg)
    return {"id": ex["id"], "moves": [m["id"] for m in plan],
            "rule": "format match, then length match, then overlap with the author's typical move set",
            "why": "、".join(bits)}, plan


def packet(tracker_path, brief, fmt=None, length=None, k=4, max_chars=6000, out_dir=None, data_root=None) -> dict:
    model, profile, root = _load(tracker_path, out_dir, data_root)
    voice = read_voice_file(root)
    want_fmt = R.infer_brief_format(brief or "", fmt)
    want_len = R.normalize_length(length)
    exemplars = R.rank_exemplars(model.posts, brief or "", want_fmt, want_len, k=int(k), max_chars=int(max_chars))
    card = R.pick_card(model, want_fmt, want_len)
    disp = profile.get("habit_display") or model.habits
    if profile.get("habit_display_basis") == "pairs":
        disp = [h for h in disp if h.get("supported") and h.get("z", 0) > 0] or model.habits
    habits = [h["phrase"] for h in disp]
    card = dict(card, habit_phrases=habits[:15])
    checklist = R.voice_checklist(card, habits)
    confidence = profile.get("confidence", "none")
    # neutral -> real pairs for the exemplars; dropped last-to-first when the budget is tight (a post is never cut)
    have = P.current(root, model.posts)
    pairs = [{"id": e["id"], "neutral": have[e["id"]]["neutral"], "real": e["text"]} for e in exemplars if e["id"] in have]
    used = sum(len(e["text"]) for e in exemplars)
    while pairs and used + sum(len(x["neutral"]) for x in pairs) > int(max_chars):
        pairs.pop()
    mprof = profile.get("moves") or M.profile_for(model)
    picked = pick_skeleton(model, mprof, exemplars, want_fmt, want_len)
    skeleton, plan = picked if picked else (None, [])
    rules = RU.active(root)
    vecs = R._Vectors([p["text"] for p in model.posts]) if model.posts else None
    mind = MI.for_brief(root, brief or "", vecs, {p["id"]: i for i, p in enumerate(model.posts)}, R.cosine) if vecs else []
    vocab = [v["term"] for v in (profile.get("distinct_vocab") or [])[:30]]
    return {
        "exemplars": exemplars, "card": card, "checklist": checklist,
        "never": voice["never"], "learned": voice["learned"], "notes": voice["notes"],
        "confidence": confidence,
        "pairs": pairs, "skeleton": skeleton, "move_plan": plan, "rules": rules, "mind": mind,
        "vocab": vocab, "habit_basis": profile.get("habit_display_basis", "generic"),
        "markdown": R.render_markdown(exemplars, checklist, voice["never"], voice["learned"], confidence,
                                      pairs=pairs, skeleton=skeleton, move_plan=plan, rules=rules, mind=mind, vocab=vocab)
        + (f"\n## 我的補充\n{voice['notes']}\n" if voice["notes"] else ""),
    }


# ------------------------------------------------------------------- check ---

def check(tracker_path, text, fmt=None, out_dir=None, data_root=None, plan=None, exemplar_id=None) -> dict:
    """``plan``: list of move ids the draft is meant to use; ``exemplar_id``: derive the plan from that corpus post."""
    tracker_p, root, _ = _resolve(tracker_path, out_dir, data_root)
    seeded = seed_check(tracker_p, text, root)
    if seeded is not None:
        return seeded
    model, profile, root = _load(tracker_path, out_dir, data_root)
    voice = read_voice_file(root)
    mprof = profile.get("moves") or M.profile_for(model)
    plan_error = None
    if plan is None and exemplar_id:
        ex = next((p for p in model.posts if p["id"] == str(exemplar_id)), None)
        if ex is None:
            plan_error = f"exemplar {exemplar_id} is not a corpus post (unknown or held out)"
        else:
            reg = model.describe_text(ex["text"], ex.get("format"))["register"]
            plan = [m["id"] for m in M.skeleton_plan(ex["text"], mprof, register=reg)]
    res = run_check(model, profile.get("calibration"), text or "", never=voice["never"],
                    learned=voice["learned_struct"], fmt=fmt, confidence=profile.get("confidence", "none"),
                    plan_ids=plan, moves_profile=mprof)
    if plan_error:
        res["moves"]["plan_error"] = plan_error
    return res


# ------------------------------------------------------------- draft & learn ---

def log_draft(data_root, record: dict) -> str:
    return L.log_draft(data_root, record)


def learn(tracker_path, data_root, draft_text=None, final_text=None) -> dict:
    tracker = C.load_tracker(tracker_path) if tracker_path else {}
    return L.learn(data_root, tracker, draft_text, final_text)


# ----------------------------------------------------------- profile & files ---

def profile(tracker_path, out_dir=None, data_root=None) -> dict:
    model, prof, root = _load(tracker_path, out_dir, data_root)
    voice = read_voice_file(root)
    return {
        "confidence": prof.get("confidence", "none"), "posts_count": prof.get("posts_count", 0),
        "card": prof.get("summary", {}).get("overall", {}), "registers": prof.get("summary", {}).get("registers", {}),
        "register_counts": prof.get("summary", {}).get("register_counts", {}),
        "habit_phrases": prof.get("habit_display") or prof.get("habit_phrases", []), "corpus_hygiene": prof.get("corpus_hygiene", {}),
        "eval": prof.get("eval"), "notes": voice["notes"], "never": voice["never"], "learned": voice["learned"],
        "generated_at": prof.get("generated_at"),
        "habit_basis": prof.get("habit_display_basis", "generic"), "distinct_vocab": prof.get("distinct_vocab", []),
        "moves": prof.get("moves"), "pairs_used": prof.get("pairs_used", 0),
        "holdout_excluded": (prof.get("corpus_hygiene") or {}).get("holdout_excluded", 0),
    }


def read_voice_file(data_root) -> dict:
    return L.read_voice_file(data_root)


def write_never(data_root, items) -> dict:
    return L.write_never(data_root, list(items))


# ---------------------------------------------------------------- evaluate ---

def evaluate(tracker_path, impostors=None, pairs=None, out_dir=None, data_root=None, folds: Optional[int] = None) -> dict:
    model, prof, root = _load(tracker_path, out_dir, data_root)
    if model.n < 5:
        return {"confidence": "none", "auc": None, "note": "fewer than 5 usable posts; nothing to evaluate"}
    cal = E.calibration_for(model.posts, model, impostors, folds=folds)
    result = E.summarize(cal)
    result["confidence"] = prof.get("confidence")
    if pairs:
        rows = []
        for pair in pairs:
            o = run_check(model, cal, str(pair.get("original", "")))
            g = run_check(model, cal, str(pair.get("generated", "")))
            mo = {m["id"] for m in o["moves"]["present"]}
            mg = {m["id"] for m in g["moves"]["present"]}
            rows.append({"original": {"score": o["score"], "percentile": o["percentile"], "copy_leak": o["copy_leak"]},
                         "moves": {"original_only": sorted(mo - mg), "generated_only": sorted(mg - mo),
                                   "jaccard_distance": round(1 - len(mo & mg) / len(mo | mg), 3) if (mo | mg) else 0.0},
                         "generated": {"score": g["score"], "percentile": g["percentile"], "verdict": g["verdict"],
                                       "flags": len(g["flags"])},
                         "percentile_gap": None if o["percentile"] is None or g["percentile"] is None
                         else round(o["percentile"] - g["percentile"], 1)})
        result["pairs"] = rows
        gens = [r["generated"]["percentile"] for r in rows if r["generated"]["percentile"] is not None]
        result["pairs_summary"] = {"n": len(rows), "mean_generated_percentile": round(sum(gens) / len(gens), 1) if gens else None}
        mprof = prof.get("moves") or M.profile_for(model)
        fd = M.frequency_distance([str(x.get("original", "")) for x in pairs], [str(x.get("generated", "")) for x in pairs],
                                  mprof.get("thresholds"))
        result["pairs_summary"]["move_frequency_distance"] = fd["distance"]
        result["pairs_summary"]["mean_move_jaccard_distance"] = round(
            sum(r["moves"]["jaccard_distance"] for r in rows) / len(rows), 3)
        result["move_frequency"] = fd["frequency"]
    if impostors is None:
        _, _, vdir = _resolve(tracker_path, out_dir, data_root)
        _io.atomic_write_json(vdir / "eval.json", {k: v for k, v in result.items() if k != "pairs"}, backup=False)
    return result


# ------------------------------------------------------------------ holdout ---

def _all_usable(tracker_path, root: Path) -> List[Dict[str, Any]]:
    """Usable posts with NO holdout applied (only holdout management and the judge may see these)."""
    posts, _ = C.build_corpus(C.load_tracker(tracker_path), C.load_authorship(root))
    return posts


def holdout_init(tracker_path, fraction=H.DEFAULT_FRACTION, seed=H.DEFAULT_SEED, force=False, data_root=None) -> dict:
    tracker_p, root, _ = _resolve(tracker_path, None, data_root)
    return H.init(_all_usable(tracker_p, root), root, float(fraction), int(seed), bool(force))


def holdout_status(tracker_path, data_root=None) -> dict:
    tracker_p, root, _ = _resolve(tracker_path, None, data_root)
    return H.status(root, [p["id"] for p in _all_usable(tracker_p, root)])


def holdout_todo(tracker_path, limit=None, data_root=None) -> dict:
    """Holdout posts, for writing neutral paraphrases used ONLY by `judge make --validate`."""
    tracker_p, root, _ = _resolve(tracker_path, None, data_root)
    held = H.ids(root)
    rows = [p for p in _all_usable(tracker_p, root) if p["id"] in held]
    shown = rows[:int(limit)] if limit else rows
    return {"count": len(rows), "shown": len(shown),
            "items": [{"post_id": p["id"], "text": p["text"], "text_hash": P.text_hash(p["text"]),
                       "target_chars": len(re.sub(r"\s+", "", p["text"]))} for p in shown]}


# -------------------------------------------------------------------- pairs ---

def pairs_todo(tracker_path, limit=None, out_dir=None, data_root=None) -> dict:
    model, _, root = _load(tracker_path, out_dir, data_root)
    return P.todo(model.posts, root, int(limit) if limit else None)


def pairs_add(tracker_path, items, out_dir=None, data_root=None) -> dict:
    model, _, root = _load(tracker_path, out_dir, data_root)
    res = P.add(items, model.posts, root, H.ids(root))
    if res["accepted"]:
        _refresh_display(tracker_path, out_dir, data_root)
    res["status"] = P.status(model.posts, root)
    return res


def pairs_status(tracker_path, out_dir=None, data_root=None) -> dict:
    model, _, root = _load(tracker_path, out_dir, data_root)
    return P.status(model.posts, root)


def _refresh_display(tracker_path, out_dir=None, data_root=None) -> None:
    """New pairs change the display ranking only: rewrite those profile fields without a full rebuild."""
    model, profile, root = _load(tracker_path, out_dir, data_root)
    _, _, vdir = _resolve(tracker_path, out_dir, data_root)
    display, basis, vocab, n_pairs = _display_for(model, root)
    profile.update({"habit_display": display, "habit_display_basis": basis, "distinct_vocab": vocab, "pairs_used": n_pairs})
    _io.atomic_write_json(vdir / "profile.json", profile, backup=False)
    _io.atomic_write_text(vdir / "profile.md", render_profile_md(profile, model), backup=False)


# --------------------------------------------------------------- rules & mind ---

def rules_set(tracker_path, items, out_dir=None, data_root=None) -> dict:
    model, _, root = _load(tracker_path, out_dir, data_root)
    return RU.set_rules(root, items, {p["id"]: p for p in model.posts}, P.current(root, model.posts))


def rules_show(data_root) -> dict:
    stored = RU.load(data_root)
    act = RU.active(data_root)
    return {"rules": act, "stored": len(stored.get("rules") or []), "struck": len(stored.get("rules") or []) - len(act),
            "ts": stored.get("ts")}


def mind_set(tracker_path, data, out_dir=None, data_root=None) -> dict:
    model, _, root = _load(tracker_path, out_dir, data_root)
    return MI.set_mind(root, data, {p["id"]: p for p in model.posts})


def mind_show(data_root) -> dict:
    act = MI.active(data_root)
    stored = MI.load(data_root)
    total = sum(len(stored.get(k) or []) for k in MI.KINDS)
    return {"mind": act, "stored": total, "struck": total - sum(len(v) for v in act.values()), "ts": stored.get("ts")}


# -------------------------------------------------------------------- judge ---

def judge_make(tracker_path, data, dest, k=5, seed=13, validate=False, out_dir=None, data_root=None) -> dict:
    model, _, root = _load(tracker_path, out_dir, data_root)
    if validate:
        tracker_p, root, _ = _resolve(tracker_path, out_dir, data_root)
        held = H.ids(root)
        if not held:
            return {"items": 0, "error": "no holdout; run `holdout init` first"}
        hp = [p for p in _all_usable(tracker_p, root) if p["id"] in held]
        return J.make_validate(data, hp, model.posts, dest, int(k), int(seed))
    return J.make(data, model.posts, dest, int(k), int(seed))


def judge_score(key, answers) -> dict:
    return J.score(key, answers)


# ------------------------------------------------------- seed, pack, patrol ---

def usable_count(tracker_path, data_root=None) -> int:
    tracker_p, root, _ = _resolve(tracker_path, None, data_root)
    if not tracker_p.exists():
        return 0
    return len(_all_usable(tracker_p, root))


def seed_set(data_root, data) -> dict:
    return SD.save(data_root, data)


def seed_show(data_root) -> dict:
    return {"seed": SD.load(data_root), "questions": SD.QUESTIONS, "min_corpus": SD.MIN_CORPUS}


def seed_check(tracker_path, text, data_root=None) -> Optional[dict]:
    """The seed verdict when the corpus is too thin and a seed exists, else None."""
    tracker_p, root, _ = _resolve(tracker_path, None, data_root)
    seed = SD.load(root)
    if not seed or usable_count(tracker_p, root) >= SD.MIN_CORPUS:
        return None
    return SD.check(seed, text or "", never_extra=read_voice_file(root)["never"])


def agent_pack(tracker_path, out_dir=None, data_root=None, max_chars: int = AP.DEFAULT_MAX_CHARS) -> dict:
    tracker_p, root, _ = _resolve(tracker_path, out_dir, data_root)
    handle, raw = "", None
    model, prof = None, {}
    if tracker_p.exists():
        raw = C.load_tracker(tracker_p)
        account = raw.get("account") if isinstance(raw, dict) else None
        handle = str((account or {}).get("handle") or "")
        model, prof, root = _load(tracker_p, out_dir, root)
    seed = SD.load(root)
    if model is None and not seed:
        return {"error": "no tracker and no voice seed; run setup or `voice.py seed set`", "markdown": ""}
    bundle = AP.collect(model, prof, read_voice_file(root), seed, root, handle, raw_tracker=raw)
    bundle["markdown"] = AP.render_markdown(bundle, int(max_chars))
    return bundle


def patrol(tracker_path, text, out_dir=None, data_root=None) -> dict:
    tracker_p, root, _ = _resolve(tracker_path, out_dir, data_root)
    if not tracker_p.exists():
        return PT.assess(VoiceModel([]), text or "", root)
    model, _, root = _load(tracker_p, out_dir, root)
    return PT.assess(model, text or "", root)
