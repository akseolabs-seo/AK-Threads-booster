"""Structural moves: deterministic, language-general detectors for how a post is put together.

A *move* is a structural habit (opens with a question, puts a punchline on its own line, uses a
numbered list...).  Detectors use punctuation, layout and a few closed classes of function words
(pronouns, time deictics, call-to-action verbs) in Traditional/Simplified Chinese and English.
They contain no author-specific or topic vocabulary.  Where a threshold is needed (what counts
as a "short" line or sentence) it is fitted from the author's own line/sentence length
distributions, within absolute bounds.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import features as F
from .corpus import layout_style

Span = List[int]

# (id, plain Traditional-Chinese name, group)
MOVES: List[Tuple[str, str, str]] = [
    ("open_question", "開頭用問句", "opener"),
    ("open_claim", "開頭直接下判斷", "opener"),
    ("open_scene", "開頭先交代時間或場景", "opener"),
    ("open_number", "開頭用數字", "opener"),
    ("open_quote", "開頭引用一句話", "opener"),
    ("open_address", "開頭直接對讀者說話", "opener"),
    ("question_answer", "先問再答", "body"),
    ("mid_question", "句中反問", "body"),
    ("short_line", "獨立成行的短句", "body"),
    ("length_contrast", "長短句對比", "body"),
    ("numbered_list", "編號清單", "body"),
    ("bullet_list", "項目符號清單", "body"),
    ("ellipsis", "刪節號", "body"),
    ("colon_lead", "冒號引出下文", "body"),
    ("aside", "括號補充", "body"),
    ("quoted_term", "引號標出的詞", "body"),
    ("emoji", "表情符號", "body"),
    ("hashtag", "話題標籤", "body"),
    ("link_line", "連結獨立一行", "body"),
    ("address_reader", "直接稱呼讀者", "body"),
    ("stance_early", "一開頭就表態（第一人稱）", "stance"),
    ("stance_late", "後段才出現第一人稱", "stance"),
    ("close_question", "以問句收尾", "closer"),
    ("close_cta", "以邀請或呼籲收尾", "closer"),
    ("close_link", "以連結收尾", "closer"),
    ("close_verdict", "一句話下結論收尾", "closer"),
    ("close_open", "留白式收尾", "closer"),
    ("layout_spaced", "空行分段", "layout"),
    ("layout_dense", "緊湊成段", "layout"),
]
NAMES: Dict[str, str] = {m[0]: m[1] for m in MOVES}
GROUPS: Dict[str, str] = {m[0]: m[2] for m in MOVES}
# whole-post moves have no natural position; they sort after positioned moves in a plan
GLOBAL_MOVES = {"layout_spaced", "layout_dense", "stance_early", "stance_late"}
MIN_REGISTER_N = 8
EXAMPLES_PER_MOVE = 3
EXAMPLE_CHARS = 60
UNUSUAL_RATE = 0.05
UNUSUAL_MIN_POSTS = 20

DEFAULT_THRESHOLDS = {"short_line": 12, "short_sentence": 6, "long_sentence": 20, "scale": 1.0}

QUESTION_MARKS = "?？"
SENT_RE = re.compile(r"([。！？!?…⋯]+|\.{2,}|\.(?=\s|$)|\n+)")
NUM_ITEM_RE = re.compile(
    r"^\s*(?:\d{1,2}\s*[.、)）:：](?!\d)|[（(]\d{1,2}[)）]|[①-⑩]|[一二三四五六七八九十]{1,2}\s*[、.）)]"
    r"|\d️?⃣)")
BULLET_ITEM_RE = re.compile(r"^\s*(?:[-–—•·▪▫◦►▶*]\s+|[✅✔☑🔹🔸📌👉⭐🎯🔥🚀💡▪️])")
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.I)
URL_LINE_RE = re.compile(r"^\s*(?:https?://|www\.)\S+\s*$", re.I)
HASHTAG_RE = re.compile(r"(?<![\w/&#])#(?!\d+(?:\s|$))[^\s#，。！？!?,.、:：;；]{1,40}")
HASHTAG_LINE_RE = re.compile(r"^\s*(?:#[^\s#]+\s*)+$")
ELLIPSIS_RE = re.compile(r"…+|⋯+|\.{3,}|。{2,}|·{3,}")
ASIDE_RE = re.compile(r"[（(]([^（）()\n]{2,40})[）)]")
QUOTE_RE = re.compile(r"「[^「」\n]{1,20}」|『[^『』\n]{1,20}』|“[^“”\n]{1,20}”|\"[^\"\n]{1,20}\"|‘[^‘’\n]{2,20}’")
COLON_RE = re.compile(r"(?<![\d/:])[:：](?![\d/:])")
ADDRESS_RE = re.compile(r"你們|你们|妳們|妳们|你|妳|您|\b(?:you|your|yours|you're|you've|you'll|y'all)\b", re.I)
FIRST_PERSON_RE = re.compile(r"我們|我们|我|咱們|咱们|咱|\b(?:i|i'm|i've|i'd|i'll|me|my|mine|we|our|us)\b", re.I)
TIME_RE = re.compile(
    r"昨天|昨日|昨晚|今天|今日|今早|今晚|前天|前幾天|前几天|上週|上周|上個月|上个月|上星期|上次|最近|剛剛|刚刚|剛才|刚才"
    r"|早上|晚上|凌晨|那天|有一次|去年|前陣子|前阵子|最近|\d{1,4}\s*[/年\-.月]\s*\d{1,2}"
    r"|\b(?:yesterday|today|tonight|recently|earlier|last\s+(?:week|night|month|year|time)|this\s+(?:morning|week)"
    r"|the\s+other\s+day|just\s+now|a\s+(?:few|couple)\s+(?:days|weeks)\s+ago|one\s+(?:day|time))\b", re.I)
CTA_RE = re.compile(
    r"留言|留個言|分享|轉發|转发|追蹤|追踪|關注|关注|按讚|按赞|收藏|私訊|私信|歡迎|欢迎|告訴我|告诉我|說說|说说|聊聊|一起來|一起来"
    r"|\b(?:follow|comment|share|reply|subscribe|dm|message\s+me|let\s+me\s+know|tell\s+me|join|check\s+out|try|save\s+this|repost|drop\s+a)\b", re.I)
CJK_FRAC_SCALE = 2.5


# ------------------------------------------------------------------ helpers ---

def _lines(text: str) -> List[Tuple[int, int, str]]:
    """(start, end, stripped) for every non-empty line."""
    out = []
    pos = 0
    for raw in text.split("\n"):
        stripped = raw.strip()
        if stripped:
            lead = len(raw) - len(raw.lstrip())
            out.append((pos + lead, pos + lead + len(stripped), stripped))
        pos += len(raw) + 1
    return out


def sentences(text: str) -> List[Tuple[int, int, str]]:
    """(start, end_of_content, terminator) per sentence; handles CJK and Latin punctuation."""
    out = []
    pos = 0
    for m in SENT_RE.finditer(text):
        seg = text[pos:m.start()]
        if seg.strip():
            lead = len(seg) - len(seg.lstrip())
            out.append((pos + lead, m.start() - (len(seg) - len(seg.rstrip())), m.group().strip()))
        pos = m.end()
    seg = text[pos:]
    if seg.strip():
        lead = len(seg) - len(seg.lstrip())
        out.append((pos + lead, len(text) - (len(seg) - len(seg.rstrip())), ""))
    return out


def _is_question(term: str) -> bool:
    return any(c in term for c in QUESTION_MARKS)


def _clen(s: str) -> int:
    return len(re.sub(r"\s+", "", s))


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _pct(sorted_vals: Sequence[float], q: float) -> float:
    return F._pct(sorted_vals, q)


def fit_thresholds(texts: Sequence[str]) -> Dict[str, Any]:
    """Thresholds from the author's own distributions, within sane absolute bounds."""
    if not texts:
        return dict(DEFAULT_THRESHOLDS)
    cjk = sum(1 for t in texts for ch in t if F.is_cjk(ch))
    total = sum(len(re.sub(r"\s+", "", t)) for t in texts) or 1
    scale = 1.0 if cjk / total >= 0.3 else CJK_FRAC_SCALE
    line_lens: List[int] = []
    sent_lens: List[int] = []
    for t in texts:
        for _a, _b, s in _lines(t):
            if not (NUM_ITEM_RE.match(s) or BULLET_ITEM_RE.match(s) or URL_LINE_RE.match(s) or HASHTAG_LINE_RE.match(s)):
                line_lens.append(len(s))
        sent_lens.extend(_clen(t[a:b]) for a, b, _ in sentences(t))
    line_lens.sort()
    sent_lens.sort()
    short_line = _clamp(round(_pct(line_lens, 0.20)) if line_lens else 12 * scale, 4 * scale, 16 * scale)
    short_sent = _clamp(round(_pct(sent_lens, 0.20)) if sent_lens else 6 * scale, 2 * scale, 10 * scale)
    long_sent = max(8 * scale, round(_pct(sent_lens, 0.80))) if sent_lens else 20 * scale
    return {"short_line": int(short_line), "short_sentence": int(short_sent), "long_sentence": int(long_sent),
            "scale": scale}


# ---------------------------------------------------------------- detectors ---

def _openers(text: str, sents, th) -> Dict[str, List[Span]]:
    stripped = text.lstrip()
    if not stripped or not sents:
        return {}
    first = sents[0]
    seg = text[first[0]:first[1]]
    span = [first[0], first[1]]
    if _is_question(first[2]):
        mid = "open_question"
    elif stripped[0] in "「『\"“‘":
        mid = "open_quote"
    elif stripped[0].isdigit() and not NUM_ITEM_RE.match(stripped.split("\n", 1)[0]):
        mid = "open_number"
    elif TIME_RE.search(seg):
        mid = "open_scene"
    elif ADDRESS_RE.search(seg):
        mid = "open_address"
    else:
        mid = "open_claim"
    return {mid: [span]}


def _run_lists(text: str, item_re: "re.Pattern", min_items: int = 2) -> List[Span]:
    spans: List[Span] = []
    run: List[Tuple[int, int, str]] = []

    def flush():
        if len(run) >= min_items:
            spans.append([run[0][0], run[-1][1]])
        run.clear()

    for a, b, s in _lines(text):
        if item_re.match(s):
            run.append((a, b, s))
        else:
            flush()
    flush()
    return spans


def _short_lines(text: str, th) -> List[Span]:
    lines = _lines(text)
    if len(lines) < 2:
        return []
    body = [(a, b, s) for a, b, s in lines
            if not (NUM_ITEM_RE.match(s) or BULLET_ITEM_RE.match(s) or URL_LINE_RE.match(s) or HASHTAG_LINE_RE.match(s))]
    if not body or max(len(s) for _, _, s in body) < 2 * th["short_line"]:
        return []
    return [[a, b] for a, b, s in body
            if 2 <= len(s) <= th["short_line"] and any(F.is_cjk(c) or c.isalpha() for c in s)]


def _closer(text: str, sents, th) -> Dict[str, List[Span]]:
    lines = _lines(text)
    # trailing hashtag-only lines are decoration, not the closing move
    while lines and HASHTAG_LINE_RE.match(lines[-1][2]) and len(lines) > 1:
        lines = lines[:-1]
    if not lines:
        return {}
    la, lb, ls = lines[-1]
    body_sents = [s for s in sents if s[1] <= lb] or list(sents)
    last = body_sents[-1] if body_sents else None
    if URL_LINE_RE.match(ls) or URL_RE.search(ls) and ls.rstrip().endswith(URL_RE.findall(ls)[-1]):
        return {"close_link": [[la, lb]]}
    if last and _is_question(last[2]):
        return {"close_question": [[last[0], last[1]]]}
    tail = body_sents[-2:] if len(body_sents) >= 2 else body_sents
    for s in reversed(tail):
        if CTA_RE.search(text[s[0]:s[1]]):
            return {"close_cta": [[s[0], s[1]]]}
    if ELLIPSIS_RE.search(ls[-3:]) or ls.endswith(("——", "—", "－－")):
        return {"close_open": [[la, lb]]}
    if len(lines) >= 2 and 2 <= len(ls) <= th["short_line"] and lb > 0:
        return {"close_verdict": [[la, lb]]}
    return {}


def detect_all(text: str, th: Optional[Dict[str, Any]] = None) -> Dict[str, List[Span]]:
    """Moves present in ``text`` as {move_id: [[start, end], ...]}.  Absent moves are not keys."""
    th = th or DEFAULT_THRESHOLDS
    out: Dict[str, List[Span]] = {}
    if not text or not text.strip():
        return out
    sents = sentences(text)

    def add(mid: str, spans: Sequence[Span]) -> None:
        if spans:
            out.setdefault(mid, []).extend([list(s) for s in spans])

    for mid, spans in _openers(text, sents, th).items():
        add(mid, spans)
    # question then answer / mid-text question
    qa: List[Span] = []
    mid_q: List[Span] = []
    for i, s in enumerate(sents):
        if not _is_question(s[2]):
            continue
        nxt = sents[i + 1] if i + 1 < len(sents) else None
        if nxt and not _is_question(nxt[2]) and _clen(text[nxt[0]:nxt[1]]) >= 2:
            qa.append([s[0], nxt[1]])
        if 0 < i < len(sents) - 1:
            mid_q.append([s[0], s[1]])
    add("question_answer", qa)
    add("mid_question", mid_q)
    add("short_line", _short_lines(text, th))
    # sentence length contrast: a very short sentence right next to a long one
    contrast: List[Span] = []
    lens = [_clen(text[a:b]) for a, b, _ in sents]
    for i in range(len(sents) - 1):
        lo, hi = sorted((lens[i], lens[i + 1]))
        if 2 <= lo <= th["short_sentence"] and hi >= max(th["long_sentence"], 3 * lo):
            contrast.append([sents[i][0], sents[i + 1][1]])
    add("length_contrast", contrast)
    add("numbered_list", _run_lists(text, NUM_ITEM_RE))
    add("bullet_list", _run_lists(text, BULLET_ITEM_RE))
    add("ellipsis", [[m.start(), m.end()] for m in ELLIPSIS_RE.finditer(text)])
    add("colon_lead", [[max(0, m.start() - 12), m.end()] for m in COLON_RE.finditer(text)])
    add("aside", [[m.start(), m.end()] for m in ASIDE_RE.finditer(text)
                  if not re.fullmatch(r"[\d\s.,]+", m.group(1)) and not URL_RE.search(m.group(1))])
    add("quoted_term", [[m.start(), m.end()] for m in QUOTE_RE.finditer(text)])
    emo: List[Span] = []
    for i, ch in enumerate(text):
        if F.is_emoji(ch):
            if emo and emo[-1][1] == i:
                emo[-1][1] = i + 1
            else:
                emo.append([i, i + 1])
    add("emoji", emo)
    add("hashtag", [[m.start(), m.end()] for m in HASHTAG_RE.finditer(text)])
    add("link_line", [[a, b] for a, b, s in _lines(text) if URL_LINE_RE.match(s)])
    add("address_reader", [[m.start(), m.end()] for m in ADDRESS_RE.finditer(text)][:6])
    fp = FIRST_PERSON_RE.search(text)
    if fp:
        lead = len(text) - len(text.lstrip())
        frac = (fp.start() - lead) / max(1, len(text.strip()))
        in_first = bool(sents) and fp.start() < sents[0][1]
        if in_first or frac <= 0.2:
            add("stance_early", [[fp.start(), fp.end()]])
        elif frac >= 0.5:
            add("stance_late", [[fp.start(), fp.end()]])
    for mid, spans in _closer(text, sents, th).items():
        add(mid, spans)
    lay = layout_style(text)
    if lay == "airy":
        add("layout_spaced", [[0, len(text)]])
    elif lay == "dense":
        add("layout_dense", [[0, len(text)]])
    return out


def present_ids(text: str, th: Optional[Dict[str, Any]] = None) -> List[str]:
    found = detect_all(text, th)
    return [m[0] for m in MOVES if m[0] in found]


# ----------------------------------------------------------- base rates -----

def _snippet(text: str, span: Span) -> str:
    seg = text[span[0]:span[1]].replace("\n", " ⏎ ")
    return seg if len(seg) <= EXAMPLE_CHARS else seg[:EXAMPLE_CHARS - 1] + "…"


def _spread(items: List[Any], k: int) -> List[Any]:
    if len(items) <= k:
        return list(items)
    step = (len(items) - 1) / (k - 1) if k > 1 else 0
    return [items[int(round(i * step))] for i in range(k)]


def _register_block(posts: Sequence[Dict[str, Any]], detected: Sequence[Dict[str, List[Span]]]) -> Dict[str, Any]:
    n = len(posts)
    rates: Dict[str, float] = {}
    examples: Dict[str, List[Dict[str, Any]]] = {}
    counts: Dict[str, int] = {}
    for mid, _name, _g in MOVES:
        idx = [i for i, d in enumerate(detected) if mid in d]
        counts[mid] = len(idx)
        rates[mid] = round(len(idx) / n, 3) if n else 0.0
        if idx:
            examples[mid] = [{"post_id": posts[i]["id"], "span": detected[i][mid][0],
                              "text": _snippet(posts[i]["text"], detected[i][mid][0])}
                             for i in _spread(idx, EXAMPLES_PER_MOVE)]
    return {"n": n, "rates": rates, "counts": counts, "examples": examples}


def compute_profile(posts: Sequence[Dict[str, Any]], register_index: Dict[str, List[int]]) -> Dict[str, Any]:
    """The ``moves`` block of profile.json: thresholds, per-register base rates, real examples."""
    th = fit_thresholds([p["text"] for p in posts])
    detected = [detect_all(p["text"], th) for p in posts]
    registers: Dict[str, Any] = {"*|*|*": _register_block(posts, detected)}
    for key, idx in sorted(register_index.items()):
        if key == "*|*|*" or len(idx) < MIN_REGISTER_N:
            continue
        registers[key] = _register_block([posts[i] for i in idx], [detected[i] for i in idx])
    return {"thresholds": th, "names": dict(NAMES), "groups": dict(GROUPS), "registers": registers,
            "n_posts": len(posts)}


def _chain(register: Optional[str]) -> List[str]:
    keys = []
    if register and register != "*|*|*":
        parts = register.split("|")
        if len(parts) == 3:
            keys += [register, f"{parts[0]}|{parts[1]}|*", f"{parts[0]}|*|*"]
    keys.append("*|*|*")
    return keys


def register_block(profile: Dict[str, Any], register: Optional[str]) -> Tuple[str, Dict[str, Any]]:
    regs = (profile or {}).get("registers") or {}
    for key in _chain(register):
        if key in regs and regs[key].get("n", 0) >= (MIN_REGISTER_N if key != "*|*|*" else 1):
            return key, regs[key]
    return "*|*|*", regs.get("*|*|*") or {"n": 0, "rates": {}, "examples": {}}


def _scope_label(key: str) -> str:
    fmt = key.split("|")[0]
    return {"single": "單篇", "thread": "串文"}.get(fmt, "全部貼文")


def profile_for(model: Any) -> Dict[str, Any]:
    """Moves profile of a VoiceModel, computed once and cached on the model."""
    cached = getattr(model, "_moves_profile", None)
    if cached is None:
        cached = compute_profile(model.posts, model._register_index)
        model._moves_profile = cached
    return cached


def _as_profile(model_or_profile: Any) -> Dict[str, Any]:
    if isinstance(model_or_profile, dict):
        return model_or_profile
    return profile_for(model_or_profile)


def move_entry(mid: str, profile: Dict[str, Any], register: Optional[str], spans: Optional[List[Span]] = None) -> Dict[str, Any]:
    key, block = register_block(profile, register)
    rate = (block.get("rates") or {}).get(mid)
    label = _scope_label(key)
    entry = {"id": mid, "name": NAMES.get(mid, mid), "rate": rate, "scope": label, "register": key}
    if rate is not None:
        entry["text"] = f"{NAMES.get(mid, mid)}（你的{label}約 {int(round(rate * 100))}% 會這樣）"
    else:
        entry["text"] = NAMES.get(mid, mid)
    if spans is not None:
        entry["spans"] = spans
    return entry


def skeleton_plan(exemplar_text: str, model: Any, register: Optional[str] = None) -> List[Dict[str, Any]]:
    """Ordered moves in an exemplar, each with a plain Traditional-Chinese name and the author's base rate.

    ``model`` is a VoiceModel or the ``moves`` dict of profile.json."""
    prof = _as_profile(model)
    th = prof.get("thresholds") or DEFAULT_THRESHOLDS
    found = detect_all(exemplar_text, th)
    if register is None and not isinstance(model, dict) and hasattr(model, "describe_text"):
        register = model.describe_text(exemplar_text)["register"]

    def order(mid: str):
        spans = found[mid]
        return (mid in GLOBAL_MOVES, min(s[0] for s in spans), [m[0] for m in MOVES].index(mid))

    return [move_entry(mid, prof, register, found[mid]) for mid in sorted(found, key=order)]


def unusual_moves(found: Dict[str, List[Span]], profile: Dict[str, Any], register: Optional[str]) -> List[Dict[str, Any]]:
    key, block = register_block(profile, register)
    if block.get("n", 0) < UNUSUAL_MIN_POSTS:
        return []
    out = []
    for mid, spans in found.items():
        rate = (block.get("rates") or {}).get(mid, 0.0)
        if rate < UNUSUAL_RATE:
            e = move_entry(mid, profile, register, spans)
            e["rate"] = rate
            out.append(e)
    return out


def move_check(text: str, plan_ids: Optional[Sequence[str]], model: Any, register: Optional[str] = None) -> Dict[str, Any]:
    """The ``moves`` block of ``check``: planned / present / missing / unusual."""
    prof = _as_profile(model)
    th = prof.get("thresholds") or DEFAULT_THRESHOLDS
    found = detect_all(text, th)
    present = [move_entry(m[0], prof, register, found[m[0]]) for m in MOVES if m[0] in found]
    planned_ids = [m for m in (plan_ids or []) if m in NAMES]
    planned = [move_entry(m, prof, register) for m in planned_ids]
    missing = [move_entry(m, prof, register) for m in planned_ids if m not in found]
    key, block = register_block(prof, register)
    return {"planned": planned, "present": present, "missing": missing,
            "unusual": unusual_moves(found, prof, register),
            "register": key, "register_posts": block.get("n", 0),
            "unusual_note": None if block.get("n", 0) >= UNUSUAL_MIN_POSTS
            else f"只有 {block.get('n', 0)} 篇同類貼文，不判斷哪些結構罕見"}


def typical_set(profile: Dict[str, Any], register: Optional[str], min_rate: float = 0.3) -> List[str]:
    _, block = register_block(profile, register)
    return [m for m, r in (block.get("rates") or {}).items() if r >= min_rate]


def frequency_distance(originals: Sequence[str], generated: Sequence[str], th: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Move-frequency comparison between supplied texts: per-move share of texts using it, and the
    mean absolute difference over moves either side uses."""
    def shares(texts: Sequence[str]) -> Dict[str, float]:
        det = [detect_all(t, th) for t in texts]
        return {m[0]: sum(1 for d in det if m[0] in d) / max(1, len(det)) for m in MOVES}

    so, sg = shares(originals), shares(generated)
    used = [m for m in so if so[m] > 0 or sg[m] > 0]
    dist = sum(abs(so[m] - sg[m]) for m in used) / len(used) if used else 0.0
    return {"distance": round(dist, 3),
            "frequency": {m: {"name": NAMES[m], "original": round(so[m], 3), "generated": round(sg[m], 3)} for m in used}}
