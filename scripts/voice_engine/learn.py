"""Edit learning and the human-owned ``brand_voice.md``.

``brand_voice.md`` has three sections.  Only the text between the learned
markers is ever rewritten by the machine; everything else belongs to the user.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import _io
from . import features as F

try:
    from _atomic import parse_iso_or_min  # type: ignore
    from _post_features import post_text  # type: ignore
except ModuleNotFoundError:
    from scripts._atomic import parse_iso_or_min  # type: ignore
    from scripts._post_features import post_text  # type: ignore

VOICE_FILE = "brand_voice.md"
DRAFTS_FILE = "voice_drafts.jsonl"
EDITS_FILE = "voice_edits.jsonl"
LEGACY_CORRECTIONS_FILE = "voice_corrections.jsonl"
H_NOTES, H_NEVER, H_LEARNED = "我的補充", "我不會這樣寫", "學到的偏好"
H_LEGACY = "Manual Refinements (user-edited)"
START, END = "<!-- akb:learned:start -->", "<!-- akb:learned:end -->"
MATCH_THRESHOLD = 0.35
MERGE_GAP = 2          # equal runs this short between two ops are folded into one op
MIN_OP_CHARS = 2
MAX_PHRASE_CHARS = 24  # longer removed spans are content edits, not phrase preferences
LEARNED_LIMIT = 12
HEADING_RE = re.compile(r"(?m)^##[ \t]+(.+?)[ \t]*$")

TEMPLATE = (
    "# Brand Voice\n\n"
    f"## {H_NOTES}\n\n（寫下你想讓每篇草稿都遵守的事。這一區只有你會改。）\n\n"
    f"## {H_NEVER}\n\n（一行一個，例如：- 不是…而是）\n\n"
    f"## {H_LEARNED}\n\n{START}\n{END}\n"
)


# ---------------------------------------------------------------- diff ------

def _ws_only(s: str) -> bool:
    return not s.strip()


def diff_texts(draft: str, final: str) -> Dict[str, Any]:
    """Phrase-level diff: character opcodes, near-adjacent ops merged, ops under 2 characters dropped."""
    sm = difflib.SequenceMatcher(None, draft, final, autojunk=False)
    ops = sm.get_opcodes()
    groups: List[List[int]] = []  # [i1, i2, j1, j2] spans of changed text
    for idx, (tag, i1, i2, j1, j2) in enumerate(ops):
        if tag != "equal":
            if groups and groups[-1][4] == idx - 1:
                groups[-1][1], groups[-1][3], groups[-1][4] = i2, j2, idx
            else:
                groups.append([i1, i2, j1, j2, idx])
        elif groups and groups[-1][4] == idx - 1 and (i2 - i1) <= MERGE_GAP and idx + 1 < len(ops):
            # a tiny unchanged run between two edits belongs to one phrase-level edit
            groups[-1][1], groups[-1][3], groups[-1][4] = i2, j2, idx
    folded = [("replace", g[0], g[1], g[2], g[3]) for g in groups]
    removed: List[str] = []
    added: List[str] = []
    replaced: List[Dict[str, str]] = []
    for tag, i1, i2, j1, j2 in folded:
        if tag == "equal":
            continue
        a, b = draft[i1:i2], final[j1:j2]
        if _ws_only(a) and _ws_only(b):
            continue
        if len(a.strip()) < MIN_OP_CHARS and len(b.strip()) < MIN_OP_CHARS:
            continue
        a, b = a.strip(), b.strip()
        if a and b:
            replaced.append({"from": a, "to": b})
        elif a:
            removed.append(a)
        elif b:
            added.append(b)
    blank = lambda t: len(re.findall(r"\n[ \t]*\n", t))  # noqa: E731
    return {
        "removed": removed, "added": added, "replaced": replaced,
        "similarity": round(sm.ratio(), 4),
        "layout": {"lines": [len([l for l in draft.split("\n") if l.strip()]), len([l for l in final.split("\n") if l.strip()])],
                   "blank_gaps": [blank(draft), blank(final)]},
    }


# ------------------------------------------------------- brand_voice.md -----

def voice_path(data_root) -> Path:
    return Path(data_root) / VOICE_FILE


def _sections(text: str) -> Dict[str, str]:
    marks = list(HEADING_RE.finditer(text))
    out: Dict[str, str] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.setdefault(m.group(1).strip(), text[m.end():end].strip("\n"))
    return out


def _block_lines(text: str) -> List[str]:
    a, b = text.find(START), text.find(END)
    if a < 0 or b < a:
        return []
    return [l.strip() for l in text[a + len(START):b].splitlines() if l.strip().startswith("- ")]


def _never_items(body: str) -> List[str]:
    items = []
    for line in body.splitlines():
        s = line.strip()
        if s.startswith(("- ", "* ", "• ")):
            item = s[2:].strip()
            if item and not item.startswith("（"):
                items.append(item)
    return items


def read_voice_file(data_root) -> Dict[str, Any]:
    path = voice_path(data_root)
    text = _io.read_text(path)
    secs = _sections(text)
    legacy = H_LEGACY in secs and H_NOTES not in secs
    notes = secs.get(H_NOTES) or (secs.get(H_LEGACY, "") if legacy else "")
    if notes.strip().startswith("（寫下你想讓"):
        notes = ""
    learned_lines = _block_lines(text)
    return {
        "path": str(path), "exists": bool(text), "legacy": legacy,
        "notes": notes.strip(),
        "never": _never_items(secs.get(H_NEVER, "")),
        "learned": learned_lines,
        "learned_struct": _learned_struct(data_root),
    }


def _build_file(notes_body: str, never_body: str, learned_body: str) -> str:
    return (f"# Brand Voice\n\n## {H_NOTES}\n\n{notes_body.strip() or '（寫下你想讓每篇草稿都遵守的事。這一區只有你會改。）'}\n\n"
            f"## {H_NEVER}\n\n{never_body.strip() or '（一行一個，例如：- 不是…而是）'}\n\n"
            f"## {H_LEARNED}\n\n{START}\n{learned_body.strip()}\n{END}\n").replace(f"{START}\n\n{END}", f"{START}\n{END}")


def ensure_voice_file(data_root) -> Dict[str, Any]:
    """Create or migrate ``brand_voice.md`` to the three-section form.  Returns what was done."""
    path = voice_path(data_root)
    text = _io.read_text(path)
    if not text.strip():
        _io.atomic_write_text(path, TEMPLATE, backup=False)
        return {"action": "created"}
    secs = _sections(text)
    new_form = H_NOTES in secs or H_NEVER in secs or H_LEARNED in secs or START in text
    if new_form:
        if START in text and END in text:
            return {"action": "none"}
        # new-form file without markers: add them under the learned heading, touch nothing else
        if H_LEARNED in secs:
            m = re.search(rf"(?m)^##[ \t]+{re.escape(H_LEARNED)}[ \t]*$", text)
            insert_at = m.end()
            text2 = text[:insert_at] + f"\n\n{START}\n{END}\n" + text[insert_at:]
        else:
            text2 = text.rstrip("\n") + f"\n\n## {H_LEARNED}\n\n{START}\n{END}\n"
        _io.atomic_write_text(path, text2, backup=True)
        return {"action": "markers_added"}
    # legacy / free-form file: back up (atomic_write_text does), keep Manual Refinements verbatim
    if H_LEGACY in secs:
        notes = secs[H_LEGACY]
        action = "migrated_legacy"
    else:
        notes = text.strip()
        action = "wrapped_freeform"
    _io.atomic_write_text(path, _build_file(notes, "", ""), backup=True)
    return {"action": action}


def _replace_block(text: str, lines: Sequence[str]) -> str:
    a, b = text.find(START), text.find(END)
    body = "\n".join(lines)
    return text[:a + len(START)] + "\n" + (body + "\n" if body else "") + text[b:]


def write_learned_block(data_root, lines: Sequence[str]) -> Dict[str, Any]:
    info = ensure_voice_file(data_root)
    path = voice_path(data_root)
    text = _io.read_text(path)
    new = _replace_block(text, lines)
    if new != text:
        _io.atomic_write_text(path, new, backup=True)
    info["path"] = str(path)
    return info


def write_never(data_root, items: Sequence[str]) -> Dict[str, Any]:
    ensure_voice_file(data_root)
    path = voice_path(data_root)
    text = _io.read_text(path)
    clean = []
    for it in items:
        it = str(it).strip().lstrip("-*• ").strip()
        if it and it not in clean:
            clean.append(it)
    body = "\n".join(f"- {it}" for it in clean) or "（一行一個，例如：- 不是…而是）"
    m = re.search(rf"(?m)^##[ \t]+{re.escape(H_NEVER)}[ \t]*$", text)
    if m:
        nxt = HEADING_RE.search(text, m.end())
        end = nxt.start() if nxt else len(text)
        new = text[:m.end()] + f"\n\n{body}\n\n" + text[end:]
    else:
        new = text.rstrip("\n") + f"\n\n## {H_NEVER}\n\n{body}\n"
    if new != text:
        _io.atomic_write_text(path, new, backup=True)
    return {"path": str(path), "never": clean}


# ------------------------------------------------------------- logs ---------

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_draft(data_root, record: Dict[str, Any]) -> str:
    text = str(record.get("text") or "")
    ts = str(record.get("ts") or _now_iso())
    did = str(record.get("id") or "d" + re.sub(r"\D", "", ts)[:14] + "-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:6])
    row = {
        "id": did, "ts": ts, "brief": record.get("brief", ""), "format": record.get("format"),
        "text": text, "exemplar_ids": list(record.get("exemplar_ids") or []), "source": record.get("source", "draft"),
    }
    _io.append_jsonl(Path(data_root) / DRAFTS_FILE, row)
    return did


def read_edits(data_root) -> List[Dict[str, Any]]:
    rows = _io.read_jsonl(Path(data_root) / EDITS_FILE)
    for row in _io.read_jsonl(Path(data_root) / LEGACY_CORRECTIONS_FILE):
        a = str(row.get("rejected_text") or row.get("rejected") or "").strip()
        b = str(row.get("preferred_text") or row.get("preferred") or "").strip()
        if a and b:
            d = diff_texts(a, b)
            rows.append({"ts": row.get("timestamp") or row.get("ts"), "draft_id": None, "post_id": None,
                         "removed": d["removed"], "added": d["added"], "replaced": d["replaced"],
                         "similarity": d["similarity"], "origin": "legacy"})
    return rows


def _learned_struct(data_root) -> Dict[str, Any]:
    return aggregate_edits(read_edits(data_root))


def aggregate_edits(edits: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    removed: Counter = Counter()
    replaced: Counter = Counter()
    order: Dict[Any, int] = {}
    for n, e in enumerate(edits):
        for r in e.get("removed") or []:
            if MIN_OP_CHARS <= len(r) <= MAX_PHRASE_CHARS:
                removed[r] += 1
                order[("r", r)] = n
        for pair in e.get("replaced") or []:
            a, b = pair.get("from", ""), pair.get("to", "")
            if MIN_OP_CHARS <= len(a) <= MAX_PHRASE_CHARS and len(b) <= MAX_PHRASE_CHARS * 2:
                replaced[(a, b)] += 1
                order[("p", a, b)] = n
    rem = sorted(removed.items(), key=lambda kv: (-kv[1], -order[("r", kv[0])]))
    rep = sorted(replaced.items(), key=lambda kv: (-kv[1], -order[("p",) + kv[0]]))
    return {
        "removed": [r for r, _ in rem],
        "removed_counts": dict(rem),
        "replaced": [{"from": a, "to": b, "count": c} for (a, b), c in rep],
    }


def learned_lines(agg: Dict[str, Any]) -> List[str]:
    lines: List[str] = []
    for phrase in agg["removed"][:LEARNED_LIMIT]:
        lines.append(f"- 你刪掉過「{phrase}」（{agg['removed_counts'][phrase]} 次）")
    for pair in agg["replaced"][:LEARNED_LIMIT]:
        lines.append(f"- 「{pair['from']}」→「{pair['to']}」（{pair['count']} 次）")
    return lines


# --------------------------------------------------------- pairing ----------

def _flat(t: str) -> str:
    return re.sub(r"\s+", "", t)


def similarity(a: str, b: str) -> float:
    fa, fb = _flat(a), _flat(b)
    if not fa or not fb:
        return 0.0
    ga, gb = F.shingles(a, 3), F.shingles(b, 3)
    if not ga or not gb or len(ga & gb) / min(len(ga), len(gb)) < 0.15:
        return 0.0
    return difflib.SequenceMatcher(None, fa, fb, autojunk=False).ratio()


def match_unpaired(drafts: Sequence[Dict[str, Any]], paired_draft_ids: set, paired_post_ids: set,
                   candidates: Sequence[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], Dict[str, Any], float]]:
    triples = []
    for d in drafts:
        if d.get("id") in paired_draft_ids or not str(d.get("text") or "").strip():
            continue
        dts = parse_iso_or_min(d.get("ts"))
        for c in candidates:
            if c["id"] in paired_post_ids or parse_iso_or_min(c.get("created_at")) <= dts:
                continue
            s = similarity(d["text"], c["text"])
            if s >= MATCH_THRESHOLD:
                triples.append((s, d, c))
    triples.sort(key=lambda t: -t[0])
    used_d, used_p, out = set(), set(), []
    for s, d, c in triples:
        if d["id"] in used_d or c["id"] in used_p:
            continue
        used_d.add(d["id"])
        used_p.add(c["id"])
        out.append((d, c, s))
    return out


def tracker_candidates(tracker: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for i, p in enumerate(_io.tracker_posts(tracker)):
        text = post_text(p)
        if text:
            out.append({"id": str(p.get("id") or f"idx{i}"), "text": text, "created_at": p.get("created_at")})
    return out


def learn(data_root, tracker: Optional[Dict[str, Any]] = None, draft_text: Optional[str] = None,
          final_text: Optional[str] = None) -> Dict[str, Any]:
    root = Path(data_root)
    written: List[Dict[str, Any]] = []
    unmatched = 0
    edits_path = root / EDITS_FILE
    if draft_text is not None and final_text is not None:
        d = diff_texts(draft_text, final_text)
        draft_id = None
        for row in _io.read_jsonl(root / DRAFTS_FILE):
            if _flat(row.get("text", "")) == _flat(draft_text):
                draft_id = row.get("id")
        rec = {"ts": _now_iso(), "draft_id": draft_id, "post_id": None, "removed": d["removed"], "added": d["added"],
               "replaced": d["replaced"], "similarity": d["similarity"], "origin": "explicit", "layout": d["layout"]}
        _io.append_jsonl(edits_path, rec)
        written.append(rec)
    else:
        drafts = _io.read_jsonl(root / DRAFTS_FILE)
        edits = _io.read_jsonl(edits_path)
        paired_d = {e.get("draft_id") for e in edits if e.get("draft_id")}
        paired_p = {e.get("post_id") for e in edits if e.get("post_id")}
        cands = tracker_candidates(tracker or {})
        pairs = match_unpaired(drafts, paired_d, paired_p, cands)
        unmatched = len([d for d in drafts if d.get("id") not in paired_d]) - len(pairs)
        for draft, post, sim in pairs:
            d = diff_texts(draft["text"], post["text"])
            rec = {"ts": _now_iso(), "draft_id": draft["id"], "post_id": post["id"], "removed": d["removed"],
                   "added": d["added"], "replaced": d["replaced"], "similarity": round(sim, 4), "origin": "matched",
                   "layout": d["layout"]}
            _io.append_jsonl(edits_path, rec)
            written.append(rec)
    agg = aggregate_edits(read_edits(root))
    lines = learned_lines(agg)
    info = write_learned_block(root, lines)
    return {"edits": written, "new_edits": len(written), "unmatched_drafts": max(0, unmatched), "learned": lines,
            "brand_voice": info}
