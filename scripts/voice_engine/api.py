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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import ENGINE_VERSION, _io, corpus as C, evaluate as E, learn as L, retrieve as R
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
        row = dict(h, distinct=round((rate + 0.02) / (ref_df / ref_n + 0.02), 2), generic_df=ref_df)
        out.append(row)
    out.sort(key=lambda r: (-r["distinct"], -(r.get("df") or 0), r["phrase"]))
    return out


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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ build ---

def build(tracker_path, out_dir=None, data_root=None, folds: Optional[int] = None) -> dict:
    """Rebuild ``compiled/voice`` (corpus, profile, manifest).  Returns manifest + summary."""
    tracker_p, root, vdir = _resolve(tracker_path, out_dir, data_root)
    tracker = C.load_tracker(tracker_p)
    authorship = C.load_authorship(root)
    posts, hygiene = C.build_corpus(tracker, authorship)
    n = len(posts)
    confidence = C.confidence_tier(n)
    model = VoiceModel(posts)
    cal = None
    if n >= 5:
        cal = E.calibration_for(posts, model, folds=folds)
    summary = model.summary()
    generated = _now()
    profile = {
        "engine_version": ENGINE_VERSION, "generated_at": generated,
        "source_tracker_hash": C.tracker_hash(tracker_p), "authorship_hash": _authorship_hash(root),
        "posts_count": n, "confidence": confidence, "corpus_hygiene": hygiene,
        "habit_phrases": model.habits, "habit_display": _display_habits(model.habits, n), "summary": summary,
        "calibration": cal, "eval": E.summarize(cal) if cal else None,
    }
    manifest = {
        "source_tracker_hash": profile["source_tracker_hash"], "authorship_hash": profile["authorship_hash"],
        "posts_count": n, "generated_at": generated, "engine_version": ENGINE_VERSION, "confidence": confidence,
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
                "habit_phrases": [h["phrase"] for h in profile["habit_display"][:15]]})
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
    lines += ["## Habit phrases (measured; most characteristic first, vs generic assistant-style text)"]
    lines += [f"- {x['phrase']} (posts {x['df']}, dispersion {x['dispersion']}, distinct x{x.get('distinct', '?')})" for x in shown[:20]]
    lines += ["", "## Checklist"] + [f"- {x}" for x in R.voice_checklist(card, [x["phrase"] for x in shown])]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------- loading ---

def _stale(manifest: Dict[str, Any], tracker_p: Path, root: Path) -> bool:
    return (manifest.get("engine_version") != ENGINE_VERSION
            or manifest.get("source_tracker_hash") != C.tracker_hash(tracker_p)
            or manifest.get("authorship_hash", "") != _authorship_hash(root))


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
    _CACHE.clear()
    _CACHE[key] = (model, profile)
    return model, profile, root


# ------------------------------------------------------------------ packet ---

def packet(tracker_path, brief, fmt=None, length=None, k=4, max_chars=6000, out_dir=None, data_root=None) -> dict:
    model, profile, root = _load(tracker_path, out_dir, data_root)
    voice = read_voice_file(root)
    want_fmt = R.infer_brief_format(brief or "", fmt)
    want_len = R.normalize_length(length)
    exemplars = R.rank_exemplars(model.posts, brief or "", want_fmt, want_len, k=int(k), max_chars=int(max_chars))
    card = R.pick_card(model, want_fmt, want_len)
    habits = [h["phrase"] for h in (profile.get("habit_display") or model.habits)]
    card = dict(card, habit_phrases=habits[:15])
    checklist = R.voice_checklist(card, habits)
    confidence = profile.get("confidence", "none")
    return {
        "exemplars": exemplars, "card": card, "checklist": checklist,
        "never": voice["never"], "learned": voice["learned"], "notes": voice["notes"],
        "confidence": confidence,
        "markdown": R.render_markdown(exemplars, checklist, voice["never"], voice["learned"], confidence)
        + (f"\n## 我的補充\n{voice['notes']}\n" if voice["notes"] else ""),
    }


# ------------------------------------------------------------------- check ---

def check(tracker_path, text, fmt=None, out_dir=None, data_root=None) -> dict:
    model, profile, root = _load(tracker_path, out_dir, data_root)
    voice = read_voice_file(root)
    return run_check(model, profile.get("calibration"), text or "", never=voice["never"],
                     learned=voice["learned_struct"], fmt=fmt, confidence=profile.get("confidence", "none"))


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
            rows.append({"original": {"score": o["score"], "percentile": o["percentile"], "copy_leak": o["copy_leak"]},
                         "generated": {"score": g["score"], "percentile": g["percentile"], "verdict": g["verdict"],
                                       "flags": len(g["flags"])},
                         "percentile_gap": None if o["percentile"] is None or g["percentile"] is None
                         else round(o["percentile"] - g["percentile"], 1)})
        result["pairs"] = rows
        gens = [r["generated"]["percentile"] for r in rows if r["generated"]["percentile"] is not None]
        result["pairs_summary"] = {"n": len(rows), "mean_generated_percentile": round(sum(gens) / len(gens), 1) if gens else None}
    if impostors is None:
        _, _, vdir = _resolve(tracker_path, out_dir, data_root)
        _io.atomic_write_json(vdir / "eval.json", {k: v for k, v in result.items() if k != "pairs"}, backup=False)
    return result
