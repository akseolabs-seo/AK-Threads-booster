"""Panel side of the virtual audience and Voice 2 views.

Everything the engines compute is reached through ``audience_engine.api`` and
``voice_engine.api`` only.  This module shapes their output for the panel, builds the
prompts of the audience / build tasks, extracts the agent's JSON answer and sends it
to the engine's ``record`` validator.  It never edits an audience result itself.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import REPO_ROOT
from .data import ApiError, DataStore, read_json

RUNS_SHOWN = 20
MAX_DRAFT_CHARS = 30000
STORED_VOICE_JUDGE = ("voice_judge.json", "compiled/voice/judge.json")
STORED_LOO = ("audience_loo.json", "compiled/audience/loo.json")
RUN_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MANDATORY_IDS = ("cold_start_stranger", "silent_saver")
FENCE_RE = re.compile(r"```[ \t]*(?:json|JSON)?[ \t]*\r?\n(.*?)```", re.S)


def skill_file() -> Path:
    return REPO_ROOT / "skills" / "audience" / "SKILL.md"


# --------------------------------------------------------------- JSON extraction --

def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """The agent's answer as a dict, or None.  Tolerates code fences and prose around the object.

    Preference: the whole text, then fenced blocks (last valid first), then the largest
    balanced object found anywhere in the text."""
    if not isinstance(text, str) or not text.strip():
        return None
    body = text.strip().lstrip("﻿")
    try:
        whole = json.loads(body)
        if isinstance(whole, dict):
            return whole
    except ValueError:
        pass
    for block in reversed(FENCE_RE.findall(body)):
        try:
            obj = json.loads(block.strip())
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    dec = json.JSONDecoder()
    best: Optional[Dict[str, Any]] = None
    best_len = 0
    i = body.find("{")
    while i != -1:
        try:
            obj, end = dec.raw_decode(body, i)
        except ValueError:
            i = body.find("{", i + 1)
            continue
        if isinstance(obj, dict) and end - i > best_len:
            best, best_len = obj, end - i
        i = body.find("{", end if isinstance(obj, dict) else i + 1)
    return best


# --------------------------------------------------------------------- prompts --

def result_skeleton(roster_ids: List[str], allowed_confidence: str) -> Dict[str, Any]:
    ids = list(dict.fromkeys(list(roster_ids) + [m for m in MANDATORY_IDS if m not in roster_ids]))
    yn3 = "yes|maybe|no"
    return {
        "hook_gate": [{"agent_id": i, "stop": "yes|no", "reason": "why, from the first lines only", "friction": "what slows them down, or empty"} for i in ids[:2]]
                     + [{"agent_id": "...one entry per agent that would read the hook...", "stop": "yes|no", "reason": "", "friction": ""}],
        "agents": [{"agent_id": i, "abstain": False, "stop": yn3, "read_through": yn3, "comment": yn3, "save_forward": yn3,
                    "first_reaction": "one sentence in this reader's voice (paraphrase, no invented quotes)",
                    "positive": "one concrete thing that works for them",
                    "negative": "one concrete thing that does not (required)",
                    "change": "the one change that would win them"} for i in ids[:1]]
                  + [{"agent_id": "...one entry per agent in the roster; to skip: {agent_id, abstain: true, abstain_reason}...", "...": "..."}],
        "discourse": {"type": "求教|抬槓|共鳴|冷場|質疑", "why": "what the comment section turns into",
                      "typical_comment": {"utterance_id": "optional: id of a REAL past comment", "text": "optional: its verbatim text"}},
        "tiers": {"stop": "low|mid|high", "depth": "low|mid|high", "discourse": "low|mid|high", "spread": "low|mid|high",
                  "fatigue_risk": "low|mid|high", "ai_slop_risk": "low|mid|high"},
        "verdict": "真爆文候選|中高機率|安全文|暫時不要發",
        "counterfactuals": [{"intervention": "a concrete change to the draft", "moves_tiers": {"stop": "mid|high (dimensions that move)"},
                             "wins_agents": ["agent ids it wins"]}, "... at least 3 entries ..."],
        "best_fix": "the single change worth making first",
        "three_edits": ["edit 1", "edit 2", "edit 3"],
        "confidence": f"Weak|Directional|Usable|Strong (not above {allowed_confidence})",
        "inference_notes": "what you inferred rather than observed",
    }


def _roster_for_prompt(agents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    keep = ("id", "name", "who", "weight", "basis", "stop_triggers", "comment_triggers", "save_forward_triggers", "scroll_triggers",
            "evidence_bar", "typical_comments")
    return [{k: a.get(k) for k in keep if k in a} for a in agents]


def _reject_lines(rejections: List[Dict[str, Any]]) -> str:
    return "\n".join(f"- [{r.get('rule', '?')}] {r.get('message', '')}" for r in rejections)


def audience_prompt(store: DataStore, draft_text: str, extra: Dict[str, Any]) -> str:
    """Self-contained prompt: the draft, the deterministic brief, the roster and the result skeleton.
    Nothing from the drafting conversation can be in here: the task input is the draft text only."""
    from audience_engine import api as aud
    tracker = store.tracker_path()
    home = store.home()
    if not tracker:
        raise ApiError(404, "no_tracker", "No threads_daily_tracker.json found", "請先在「設定」同步或匯入你的貼文資料。")
    brief = aud.brief(tracker, draft_text, data_root=home)
    if brief.get("ok") is False:
        raise ApiError(400, "bad_brief", str(brief.get("error") or "brief failed"), "請檢查草稿內容。")
    roster = aud.agents_show(tracker, data_root=home).get("agents") or []
    ids = [a["id"] for a in roster if a.get("id")]
    skeleton = result_skeleton(ids, brief["confidence"]["tier"])
    sp = skill_file()
    lines = [
        "You are the Virtual Audience reader for AK-Threads-Booster. This is a SIMULATION grounded in the account's real reader comments. "
        "You are a separate reviewer: you did not write this draft and you have not seen any drafting conversation.",
        (f"Read this skill file first and follow its `run` mode: {sp}" if sp.exists()
         else f"The skill file {sp} does not exist yet; follow the contract below."),
        f"Data root: {home}",
        "Rules that the validator enforces (a result that breaks one is rejected):",
        "- Decide hook_gate for every hook-reading agent from the first lines ONLY, before you consider the body. The cold_start_stranger must be in it.",
        "- Every non-abstaining agent needs one concrete negative. An agent who has nothing against the post abstains with a reason (\"這篇跟我無關\" style).",
        "- A real audience is split: not every agent says yes to everything.",
        "- Respect the evidence caps and the confidence ceiling in the brief. The baseline call is shown to the user next to your verdict; do not copy it, judge the draft.",
        "- Never invent reader comments. Quotation marks are allowed only around text that appears in the draft or in a real comment below; otherwise paraphrase without quotes.",
        "- At least 3 counterfactuals, exactly 3 three_edits, and inference_notes.",
        "", "=== DRAFT ===", draft_text.strip(), "=== END DRAFT ===",
        "", "=== BRIEF (deterministic, precomputed by scripts from the account's own posts) ===",
        json.dumps(brief, ensure_ascii=False, separators=(",", ":")), "=== END BRIEF ===",
        "", "=== ROSTER (agents built from real reader comments; weights computed by scripts) ===",
        json.dumps(_roster_for_prompt(roster), ensure_ascii=False, separators=(",", ":")), "=== END ROSTER ===",
        "", "=== RESULT JSON SKELETON (shape the validator accepts; replace every placeholder) ===",
        json.dumps(skeleton, ensure_ascii=False, indent=1), "=== END SKELETON ===",
    ]
    retry = extra.get("rejections")
    if retry:
        lines += ["", "=== YOUR PREVIOUS ANSWER WAS REJECTED BY THE VALIDATOR ===", _reject_lines(retry),
                  "Previous answer (trimmed):", str(extra.get("previous_output") or "")[:6000], "=== END REJECTED ANSWER ===",
                  "Re-judge the draft and return a corrected, complete JSON object. Fix the cause of each rejection honestly; "
                  "do not just flip values to pass. This is the last attempt."]
    lines += ["", "Output ONLY the JSON object: no preamble, no explanation, no code fence. Write the text fields in Traditional Chinese."]
    return "\n".join(lines)


def build_notes(action: str, store: DataStore) -> str:
    scripts = REPO_ROOT / "scripts"
    tracker = store.tracker_path()
    home = store.home()
    common = (f"Tracker: {tracker}\nUser files folder (data root): {home}\n"
              "Write nothing except through the scripts below: they validate every quote against the source text. "
              "When you cannot write a file, pass JSON on stdin with `--file -` (heredoc). Work in batches; after each batch print one short progress line.")
    if action == "audience_build":
        sp = skill_file()
        return ("=== BUILD INSTRUCTIONS ===\n"
                + (f"Follow the `build` mode of {sp}." if sp.exists() else f"{sp} does not exist yet: follow this contract.") + "\n"
                f"1. Label the reader comments one by one: `python {scripts / 'audience.py'} --tracker \"{tracker}\" labels todo --json`, then `labels add --file -`. "
                "Each label needs a verbatim `quote` from the comment.\n"
                f"2. Then `agents todo --json`, write 6-12 agents from the evidence (quotes must be real; traits without comment evidence are `inferred`), `agents set --file -`.\n"
                "3. Never write weights; the script computes them. Do not invent comments.\n" + common + "\n=== END BUILD INSTRUCTIONS ===")
    sp = REPO_ROOT / "skills" / "voice" / "SKILL.md"
    py = scripts / "voice.py"
    return ("=== BUILD INSTRUCTIONS ===\n"
            + (f"Follow the Voice 2 pipeline in {sp}." if sp.exists() else f"{sp} does not exist yet: follow this contract.") + "\n"
            f"Pipeline: (a) `python {py} --tracker \"{tracker}\" holdout status`; if no holdout exists run `holdout init`. "
            "(b) `build`. (c) neutral pairs: `pairs todo --json` in batches, write a plain neutral paraphrase for each post, `pairs add --file -`, repeat until "
            "`pairs status` shows full coverage. (d) `rules set` (up to 12 rewrite rules with verbatim `neutral -> real` fragments). "
            "(e) `mind set` (beliefs, frames, tensions, boundaries, recurring targets with verbatim quotes). (f) `build` again.\n"
            + common + "\n=== END BUILD INSTRUCTIONS ===")


# ------------------------------------------------------------ run lifecycle hooks --

def post_audience(store: DataStore, task: Dict[str, Any], extra: Dict[str, Any], create_retry) -> Dict[str, Any]:
    """Validate a finished ``audience`` task.  Returns the patch to apply to the task.

    A rejected first answer re-queues exactly one follow-up (``create_retry(rejections, previous_output)`` returns
    the new task); a rejected second answer ends the chain as ``failed`` with the rejections kept.
    The result is never edited here: it is stored as the validator accepted it, or not at all."""
    from audience_engine import api as aud
    tracker, home = store.tracker_path(), store.home()
    text = (task.get("input") or "").strip()
    parsed = extract_json(task.get("output") or "")
    attempt = int(extra.get("audience_attempt") or 1)
    baseline = None
    if parsed is None:
        rejections: List[Dict[str, Any]] = [{"rule": "NO_JSON", "message": "No JSON object found in the answer. Output ONLY the JSON object."}]
        b = aud.brief(tracker, text, data_root=home)
        baseline = b.get("baseline_call")
    else:
        res = aud.record(tracker, text, parsed, data_root=home)
        baseline = res.get("baseline_call")
        if res.get("ok"):
            return {"status": "done", "result": parsed, "run_id": res.get("run_id"), "rejections": [], "baseline_call": baseline,
                    "attempt": attempt, "simulation": True}
        rejections = [e for e in (res.get("errors") or []) if isinstance(e, dict)] or [{"rule": "REJECTED", "message": "The validator rejected the result."}]
    if attempt < 2:
        retry = create_retry(rejections, task.get("output") or "")
        return {"status": "done", "result": None, "run_id": None, "rejections": rejections, "baseline_call": baseline,
                "attempt": attempt, "retry_task_id": retry["id"], "simulation": True}
    return {"status": "failed", "result": None, "run_id": None, "rejections": rejections, "baseline_call": baseline, "attempt": attempt,
            "error": "The audience result was rejected twice by the validator, so nothing was stored.",
            "hint": "下方列出被拒絕的原因。可以改一下草稿或換一個代理，再讓觀眾讀一次。", "simulation": True}


# ------------------------------------------------------------------- GET /api/audience --

def _excerpt(text: str, n: int = 80) -> str:
    flat = re.sub(r"\s+", " ", text or "").strip()
    return flat[:n] + ("…" if len(flat) > n else "")


def _run_summary(row: Dict[str, Any], review: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    res = row.get("result") or {}
    out = {"run_id": row.get("run_id"), "ts": row.get("ts"), "excerpt": _excerpt(row.get("draft_text", "")),
           "verdict": res.get("verdict"), "tiers": res.get("tiers"), "discourse": (res.get("discourse") or {}).get("type"),
           "confidence": res.get("confidence"), "baseline_call": row.get("baseline_call"), "simulation": True,
           "review": None}
    r = review.get(row.get("run_id") or "")
    if r:
        out["review"] = {k: r.get(k) for k in ("status", "post_id", "predicted_tier", "actual_tier", "baseline_tier", "rel_views",
                                               "error_type", "discourse")}
    return out


def _stored(store: DataStore, names) -> Any:
    for rel in names:
        data = read_json(store.home() / rel, None)
        if isinstance(data, dict) and data:
            return data
    return None


def audience_get(store: DataStore) -> Dict[str, Any]:
    from audience_engine import api as aud
    tracker = store.tracker_path()
    if not tracker:
        return {"has_tracker": False, "coverage": None, "labels": None, "agents": [], "shapes": {}, "runs": [], "runs_total": 0,
                "review": None, "loo": None, "skill_file": str(skill_file())}
    home = store.home()
    mix = aud.mix(tracker, data_root=home)
    st = aud.labels_status(tracker, data_root=home)
    cov = {**(st.get("coverage") or mix.get("coverage") or {}), "labelled": st.get("labelled", 0)}
    topics = [{"topic": k, **v} for k, v in list((mix.get("per_topic") or {}).items())[:12]]
    shapes = mix.get("shapes") or {}
    stored = aud.agents_show(tracker, data_root=home)
    runs = aud.runs(tracker, limit=RUNS_SHOWN, data_root=home)
    review = None
    review_by_run: Dict[str, Dict[str, Any]] = {}
    if runs.get("total"):
        review = aud.review(tracker, data_root=home)
        review_by_run = {p["run_id"]: p for p in review.get("pairs") or [] if p.get("run_id")}
        review = {k: v for k, v in review.items() if k != "pairs"}
    return {
        "has_tracker": True,
        "coverage": cov,
        "labels": {"labelled": st.get("labelled", 0), "total": st.get("total", 0), "pending": st.get("pending", 0),
                   "stale": st.get("stale_or_orphaned", 0), "counts": st.get("counts") or {},
                   "mix_overall": mix.get("overall"), "mix_by_topic": topics, "custom_labels": st.get("custom_labels") or []},
        "agents": stored.get("agents") or [], "agents_updated_at": stored.get("updated_at"),
        "labelled_at_build": stored.get("labelled_comments"),
        "shapes": {"distribution": shapes.get("distribution") or {}, "measurable_posts": shapes.get("measurable_posts", 0),
                   "silent_save_posts": shapes.get("silent_save_posts", 0)},
        "runs": [_run_summary(r, review_by_run) for r in reversed(runs.get("runs") or [])],
        "runs_total": runs.get("total", 0), "review": review, "loo": _stored(store, STORED_LOO),
        "skill_file": str(skill_file()),
    }


def put_agents(store: DataStore, body: Dict[str, Any]) -> Dict[str, Any]:
    from audience_engine import api as aud
    tracker = store.tracker_path()
    if not tracker:
        raise ApiError(404, "no_tracker", "No threads_daily_tracker.json found", "請先在「設定」同步或匯入你的貼文資料。")
    raw = body.get("agents")
    if not isinstance(raw, list) or not raw:
        raise ApiError(400, "bad_agents", "'agents' must be a non-empty list", "請重新整理頁面後再試。")
    res = aud.agents_set(tracker, raw, data_root=store.home())
    if not res.get("ok"):
        errs = res.get("errors") or ["rejected"]
        raise ApiError(422, "agents_rejected", str(errs[0]), "下面列出每一條被拒絕的原因，修改後再存。",
                       {"errors": errs, "warnings": res.get("warnings") or []})
    stored = aud.agents_show(tracker, data_root=store.home())
    return {"ok": True, "errors": [], "warnings": res.get("warnings") or [], "agents": stored.get("agents") or []}


def brief_for(store: DataStore, text: Any) -> Dict[str, Any]:
    from audience_engine import api as aud
    if not isinstance(text, str) or not text.strip():
        raise ApiError(400, "empty_draft", "'text' is empty", "請先貼上或寫一段草稿。")
    if len(text) > MAX_DRAFT_CHARS:
        raise ApiError(413, "text_too_long", "Text is too long", "請分段檢查。")
    tracker = store.tracker_path()
    if not tracker:
        raise ApiError(404, "no_tracker", "No threads_daily_tracker.json found", "請先在「設定」同步或匯入你的貼文資料。")
    out = aud.brief(tracker, text, data_root=store.home())
    if out.get("ok") is False:
        raise ApiError(400, "bad_brief", str(out.get("error") or "brief failed"), "請檢查草稿內容。")
    return out


def run_get(store: DataStore, run_id: str) -> Dict[str, Any]:
    from audience_engine import api as aud
    tracker = store.tracker_path()
    if not tracker or not RUN_ID_RE.match(run_id or ""):
        raise ApiError(404, "no_run", "Run not found", "這筆紀錄已不存在。")
    rows = aud.runs(tracker, limit=1_000_000, data_root=store.home()).get("runs") or []
    row = next((r for r in rows if r.get("run_id") == run_id), None)
    if not row:
        raise ApiError(404, "no_run", "Run not found", "這筆紀錄已不存在。")
    return row


def precheck_audience_task(store: DataStore) -> None:
    """Refuse an audience task up front when there is nothing to simulate with."""
    from audience_engine import api as aud
    tracker = store.tracker_path()
    if not tracker:
        raise ApiError(404, "no_tracker", "No threads_daily_tracker.json found", "請先在「設定」同步或匯入你的貼文資料。")
    roster = aud.agents_show(tracker, data_root=store.home()).get("agents") or []
    if not roster:
        raise ApiError(409, "no_roster", "No audience agents yet", "請先到「群眾」按「建立觀眾」，用你的真實留言建立觀眾。")


# ------------------------------------------------------------------- voice additions --

def _register_label(name: str) -> str:
    fmt = {"single": "單則", "thread": "串文"}
    ln = {"short": "短", "medium": "中", "long": "長"}
    styles = {"dense": "密集", "airy": "留白", "list": "清單"}
    if name == "*|*|*":
        return "全部貼文"
    f, l, y = (name.split("|") + ["*", "*", "*"])[:3]
    return " · ".join(x for x in (fmt.get(f), ln.get(l), styles.get(y)) if x) or name


def shape_moves(moves: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """profile.json ``moves`` -> rows the Voice view renders: per register, rates with one real example each."""
    if not isinstance(moves, dict) or not moves.get("registers"):
        return None
    names = moves.get("names") or {}
    groups = moves.get("groups") or {}

    def block(key: str, b: Dict[str, Any]) -> Dict[str, Any]:
        items = []
        for mid, rate in (b.get("rates") or {}).items():
            if not rate:
                continue
            ex = ((b.get("examples") or {}).get(mid) or [])
            items.append({"id": mid, "name": names.get(mid, mid), "group": groups.get(mid, ""), "rate": rate,
                          "count": (b.get("counts") or {}).get(mid), "example": (ex[0].get("text") if ex else None),
                          "example_post": (ex[0].get("post_id") if ex else None)})
        items.sort(key=lambda r: (-r["rate"], r["id"]))
        return {"key": key, "label": _register_label(key), "n": b.get("n", 0), "items": items}

    regs = moves["registers"]
    overall = block("*|*|*", regs.get("*|*|*") or {})
    others = [block(k, v) for k, v in regs.items() if k != "*|*|*"]
    others.sort(key=lambda r: -(r["n"] or 0))
    return {"n_posts": moves.get("n_posts", overall["n"]), "overall": overall, "registers": others}


def _count_lines(path: Path) -> int:
    try:
        with path.open("rb") as fh:
            return sum(1 for line in fh if line.strip())
    except OSError:
        return 0


def voice_v2(store: DataStore, built: bool, stale: bool, prof: Dict[str, Any]) -> Dict[str, Any]:
    """The Voice 2 blocks of GET /api/voice.  Cheap reads only; nothing here rebuilds."""
    from voice_engine import api as vapi
    home, tracker = store.home(), store.tracker_path()
    out: Dict[str, Any] = {"moves": None, "rules": [], "rules_struck": 0, "mind": {}, "mind_struck": 0, "pairs_status": None,
                           "holdout": {"exists": False, "count": 0}, "judge": None, "habit_basis": "generic", "distinct_vocab": []}
    rules = vapi.rules_show(home)
    out["rules"] = rules.get("rules") or []
    out["rules_struck"] = rules.get("struck", 0)
    mind = vapi.mind_show(home)
    out["mind"] = mind.get("mind") or {}
    out["mind_struck"] = mind.get("struck", 0)
    out["judge"] = _stored(store, STORED_VOICE_JUDGE)
    if not (built and tracker):
        out["pairs_status"] = {"current": _count_lines(home / "voice_pairs.jsonl"), "corpus_posts": 0, "coverage": 0.0, "approx": True}
        return out
    out["habit_basis"] = prof.get("habit_display_basis") or "generic"
    out["distinct_vocab"] = [{"term": v.get("term"), "real_df": v.get("real_df"), "neutral_df": v.get("neutral_df")}
                             for v in (prof.get("distinct_vocab") or [])[:20] if v.get("term")]
    out["moves"] = shape_moves(prof.get("moves") or {})
    if not stale:
        out["pairs_status"] = vapi.pairs_status(tracker, out_dir=store.compiled_dir(), data_root=home)
        out["holdout"] = vapi.holdout_status(tracker, data_root=home)
    else:  # a stale build would be rebuilt by the engine on read; report from the files instead
        n = _count_lines(home / "voice_pairs.jsonl")
        corpus = prof.get("posts_count") or 0
        out["pairs_status"] = {"current": n, "corpus_posts": corpus, "coverage": round(n / corpus, 3) if corpus else 0.0, "approx": True}
    return out
