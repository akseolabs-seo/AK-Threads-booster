#!/usr/bin/env python3
"""Deterministic pre-publish checks for a Threads post (zero tokens).

API:  run_checks(text, tracker_path=None, data_root=None) -> {"counts", "flags", "voice", ...}
CLI:  python scripts/post_checks.py --draft-file F [--tracker T] [--json]

What it measures
- Characters as Threads counts them: 500 for a text post; emoji count as their UTF-8 byte length
  (Meta Threads API docs, "Text posts are limited to 500 characters ... emojis are counted as
  the number of UTF-8 bytes").  A text attachment allows 10,000 (figure supplied by the project
  owner; not confirmed in the public API page -- treated as a soft number).
- Links: more than 5 unique links fails at the API (THREADS_API__LINK_LIMIT_EXCEEDED).
- Topic tag validity: 1-50 characters, no "." and no "&" (Meta docs), no whitespace/@/!/?/,/;/: in-text.
- Fold ("see more") position: an estimate (5 visual lines, 68 half-width columns; CJK = 2 columns).
- Red-line CANDIDATES: lexical patterns taken from knowledge/_shared/red-lines.md.  Every one is
  labelled ``needs_judgment`` and ``severity: "judgment"`` -- a candidate is never a verdict.
- Voice: deterministic author-likeness check (voice_engine) when the voice profile is built and
  current for this tracker; otherwise ``voice`` is null and the rest still works.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

TEXT_LIMIT = 500
ATTACHMENT_LIMIT = 10000
LINK_LIMIT = 5
TAG_MIN, TAG_MAX = 1, 50
FOLD_LINES = 5
FOLD_COLUMNS = 68
TRACKER_NAME = "threads_daily_tracker.json"

# ---------------------------------------------------------------- characters --

_WIDE = (
    (0x1100, 0x115F), (0x2E80, 0xA4CF), (0xAC00, 0xD7A3), (0xF900, 0xFAFF), (0xFE30, 0xFE6F),
    (0xFF00, 0xFF60), (0xFFE0, 0xFFE6), (0x1F300, 0x1FAFF), (0x20000, 0x3FFFD),
)
_EMOJI = ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2300, 0x23FF), (0x2B00, 0x2BFF), (0x2190, 0x21FF),
          (0xFE0F, 0xFE0F), (0x200D, 0x200D), (0x20E3, 0x20E3), (0xE0020, 0xE007F), (0x3030, 0x3030), (0x303D, 0x303D))


def normalize(text: str) -> str:
    return str(text or "").replace("\r\n", "\n").replace("\r", "\n")


def _in(cp: int, ranges) -> bool:
    return any(a <= cp <= b for a, b in ranges)


def threads_length(text: str) -> int:
    """Length as the Threads API counts it: one per character, UTF-8 bytes for emoji."""
    total = 0
    for ch in normalize(text):
        cp = ord(ch)
        total += len(ch.encode("utf-8")) if _in(cp, _EMOJI) else 1
    return total


def fold_index(text: str, lines: int = FOLD_LINES, columns: int = FOLD_COLUMNS) -> int:
    """Port of engine.js foldIndex: code-point index of the 'see more' cut, or -1 when it fits."""
    chars = list(normalize(text))
    line, col = 1, 0
    for i, ch in enumerate(chars):
        if ch == "\n":
            line += 1
            col = 0
            if line > lines:
                return i if any(c.strip() for c in chars[i + 1:]) else -1
            continue
        w = 2 if _in(ord(ch), _WIDE) else 1
        if col + w > columns:
            line += 1
            col = 0
            if line > lines:
                return i
        col += w
    return -1


# --------------------------------------------------------------------- links --

URL_RE = re.compile(
    r"https?://[^\s<>\"'`]+|www\.[^\s<>\"'`]+|\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\."
    r"(?:com|net|org|io|tw|co|dev|app|ai|me|info|tv|cc|xyz)\b(?:/[^\s<>\"'`]*)?", re.I)
TRAIL_RE = re.compile(r"[.,;:!?)\]}\"'」』）】》。，、；：！？]+$")
SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "reurl.cc", "lihi", "pse.is", "is.gd", "cutt.ly")


def find_links(text: str) -> List[Dict[str, Any]]:
    out = []
    for m in URL_RE.finditer(normalize(text)):
        raw = TRAIL_RE.sub("", m.group(0))
        if raw:
            out.append({"url": raw, "span": [m.start(), m.start() + len(raw)]})
    return out


def _link_key(url: str) -> str:
    return re.sub(r"^(?:https?://)?(?:www\.)?", "", url.lower()).rstrip("/")


# ---------------------------------------------------------------- topic tags --

TAG_RE = re.compile(r"(?<![\w&])#([^\s#]+)")
TAG_BAD_RE = re.compile(r"[.&@!?,;:]")


def check_tags(text: str) -> List[Dict[str, Any]]:
    flags = []
    for m in TAG_RE.finditer(normalize(text)):
        tag = m.group(1)
        bad = sorted(set(TAG_BAD_RE.findall(tag)))
        problem = None
        if len(tag) < TAG_MIN or len(tag) > TAG_MAX:
            problem = f"主題標籤長度需在 {TAG_MIN}-{TAG_MAX} 字（目前 {len(tag)}）"
        elif bad:
            problem = "主題標籤不能含 " + " ".join(f"「{c}」" for c in bad) + "（Threads 規則：不可有句點與 &）"
        if problem:
            flags.append({"kind": "topic_tag", "message": problem, "span": [m.start(), m.end()], "severity": "error"})
    return flags


# ------------------------------------------------------------ thread splitting --

_PIECE_RE = re.compile(r"[^。！？!?；.\n]*(?:[。！？!?；]+|\.(?=\s|$))[\"'」』”）)]*\s*|[^。！？!?；.\n]+|\.|\n")


def split_thread(text: str, limit: int = TEXT_LIMIT) -> List[str]:
    """Port of engine.js splitThread (paragraphs, then sentences, then a hard cut)."""
    limit = max(20, int(limit))
    src = normalize(text).strip()
    if not src:
        return []
    if len(src) <= limit:
        return [src]
    parts: List[str] = []
    cur, cur_len = "", 0

    def flush():
        nonlocal cur, cur_len
        if cur.strip():
            parts.append(cur.strip())
        cur, cur_len = "", 0

    def add(piece: str, sep: str):
        nonlocal cur, cur_len
        ln = len(piece)
        sep_len = len(sep) if cur else 0
        if cur and cur_len + sep_len + ln > limit:
            flush()
        if cur:
            cur += sep + piece
            cur_len += sep_len + ln
        else:
            cur, cur_len = piece, ln

    for para in re.split(r"\n{2,}", src):
        p = para.strip()
        if not p:
            continue
        if len(p) <= limit:
            add(p, "\n\n")
            continue
        flush()
        for piece in _PIECE_RE.findall(p) or [p]:
            if len(piece) <= limit:
                add(piece, "")
                continue
            flush()
            for i in range(0, len(piece), limit):
                parts.append(piece[i:i + limit].strip())
        flush()
    flush()
    return [p for p in parts if p]


# ------------------------------------------------------- red-line candidates --
# Lexical candidates only.  Source of the rules: knowledge/_shared/red-lines.md (R1, R2, R6, R7).
# Matching text can be innocent ("留言" in a story); the message always says a human must judge.

REDLINE_PATTERNS = [
    ("R1", "互動誘餌", [r"留言\s*\+\s*1", r"在下方留言", r"留言告訴我", r"留言[說講]", r"底下留言", r"幫我(?:點|按)讚", r"按讚追蹤",
                       r"(?:tag|標記)\s*(?:一個|一位|你的)?\s*朋友", r"分享給(?:你的)?朋友", r"點(?:個)?讚", r"轉發(?:給|讓)",
                       r"tell me in the comments", r"comment below", r"like (?:and|&) (?:share|follow)", r"tag a friend", r"drop a comment"]),
    ("R2", "標題黨", [r"你絕對想不到", r"震驚", r"驚人(?:的)?(?:真相|內幕|秘密)", r"不看(?:會)?後悔", r"99\s*%\s*的人", r"看完你就懂",
                    r"內幕曝光", r"你不知道的(?:真相|秘密)", r"you won'?t believe", r"shocking truth"]),
    ("R7", "敏感主題", [r"自殺", r"輕生", r"自殘", r"割腕", r"暴力", r"血腥"]),
]
REDLINE_NOTES = {
    "R1": "像是在要求按讚、留言或分享",
    "R2": "標題用語可能誇大，要看內文有沒有兌現",
    "R7": "敏感主題要看是不是為了吸睛而寫",
    "R6": "短網址看不出目的地；R6 在意的是連結目的地的品質",
}


def redline_candidates(text: str) -> List[Dict[str, Any]]:
    src = normalize(text)
    flags: List[Dict[str, Any]] = []
    seen = set()
    for rule, name, patterns in REDLINE_PATTERNS:
        for pat in patterns:
            for m in re.finditer(pat, src, re.I):
                key = (rule, m.start(), m.end())
                if key in seen or any(k[0] == rule and k[1] <= m.start() < k[2] for k in seen):
                    continue
                seen.add(key)
                flags.append({
                    "kind": "redline_candidate", "rule": rule, "needs_judgment": True, "severity": "judgment",
                    "message": f"可能涉及 {rule} {name}：{REDLINE_NOTES[rule]}（只是字面比對，需要你判斷，不是定論）",
                    "span": [m.start(), m.end()], "text": m.group(0),
                })
    for link in find_links(src):
        host = _link_key(link["url"]).split("/")[0]
        if any(host == s or host.endswith("." + s) or host.startswith(s) for s in SHORTENERS):
            flags.append({"kind": "redline_candidate", "rule": "R6", "needs_judgment": True, "severity": "judgment",
                          "message": f"可能涉及 R6 連結目的地：{REDLINE_NOTES['R6']}（需要你判斷）",
                          "span": link["span"], "text": link["url"]})
    flags.sort(key=lambda f: f["span"][0])
    return flags


# ------------------------------------------------------------- 3.0 advisories --
# External links, extra hashtags and an unfocused opening are advice, not red lines
# (knowledge/_shared/red-lines.md R6/R9).  Reply mode guards the patrol routine.

INTERNAL_HOSTS = ("threads.net", "threads.com")
OPENING_LIMIT = 90
REPLY_MIN_CHARS = 30
LOW_EFFORT_RE = re.compile(r"^[\s\W_]*(?:推|\+1|同意|讚|太讚了?|學習了?|受教了?|感謝分享|支持|收藏了?|受益良多|說得好|真的|認同)+[\s\W_]*(?:受益良多)?[\s\W_]*$")


def external_links(links: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for l in links:
        host = _link_key(l["url"]).split("/")[0]
        if not any(host == h or host.endswith("." + h) for h in INTERNAL_HOSTS):
            out.append(l)
    return out


def split_links(text: str, links: List[Dict[str, Any]]):
    """(body without those links, the links as a first-comment draft)."""
    src = normalize(text)
    body = src
    for l in sorted(links, key=lambda x: -x["span"][0]):
        body = body[:l["span"][0]] + body[l["span"][1]:]
    body = re.sub(r"[ \t]+(?=\n)", "", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return body, "\n".join(l["url"] for l in links)


def opening_sentences(text: str, count: int = 2) -> str:
    pieces = [p for p in re.split(r"(?<=[。！？!?\n])", normalize(text).strip()) if p.strip()]
    return "".join(pieces[:count]).strip()


def advisory_flags(src: str, links: List[Dict[str, Any]], reply: bool) -> List[Dict[str, Any]]:
    flags: List[Dict[str, Any]] = []
    ext = external_links(links)
    if ext:
        flags.append({"kind": "external_link", "severity": "warn", "span": ext[0]["span"],
                      "message": "正文放外部連結容易被降權、拉低停留；建議移到第一則留言或串文最後一則（R6）"})
    tags = list(TAG_RE.finditer(src))
    if len(tags) > 1:
        flags.append({"kind": "tag_count", "severity": "warn", "span": [tags[1].start(), tags[-1].end()],
                      "message": f"有 {len(tags)} 個 hashtag；Threads 一篇只掛 1 個精準 Topic Tag，整排標籤像 IG 灌水"})
    if reply:
        stripped = re.sub(r"\s", "", src)
        if stripped and (LOW_EFFORT_RE.match(src) or len(stripped) < REPLY_MIN_CHARS):
            flags.append({"kind": "low_effort_reply", "severity": "error", "span": None,
                          "message": f"海巡回覆太短或只是捧場（至少 {REPLY_MIN_CHARS} 字、要有觀點或第一手案例）"})
    else:
        opening = opening_sentences(src)
        if len(opening) > OPENING_LIMIT:
            flags.append({"kind": "opening_focus", "severity": "warn", "span": [0, len(opening)],
                          "message": f"前兩句有 {len(opening)} 字；前兩句要鎖定單一命題，AI 召回與讀者才抓得到主題（R9）"})
    return flags


# --------------------------------------------------------------------- voice --

def find_tracker(data_root=None) -> Optional[Path]:
    env = os.environ.get("AKB_TRACKER")
    if env and Path(env).exists():
        return Path(env)
    base = Path(data_root) if data_root else Path.cwd()
    direct = base / TRACKER_NAME
    if direct.exists():
        return direct
    for found in sorted(base.glob(f"*/{TRACKER_NAME}")):
        return found
    return None


def voice_state(tracker_path, data_root=None, out_dir=None) -> Dict[str, Any]:
    """{'built': bool, 'stale': bool, 'posts_used': int} without ever building."""
    try:
        from voice_engine import ENGINE_VERSION, api, corpus as C
    except Exception:  # pragma: no cover - engine missing
        return {"built": False, "stale": False, "posts_used": 0}
    if not tracker_path or not Path(tracker_path).exists():
        return {"built": False, "stale": False, "posts_used": 0}
    tracker, root, vdir = api._resolve(tracker_path, out_dir, data_root)
    mp = vdir / "manifest.json"
    try:
        manifest = json.loads(mp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"built": False, "stale": False, "posts_used": 0}
    stale = (manifest.get("engine_version") != ENGINE_VERSION
             or manifest.get("source_tracker_hash") != C.tracker_hash(tracker)
             or manifest.get("authorship_hash", "") != api._authorship_hash(root))
    return {"built": True, "stale": bool(stale), "posts_used": int(manifest.get("posts_count") or 0),
            "confidence": manifest.get("confidence")}


def voice_result(text: str, tracker_path, data_root=None, out_dir=None) -> Optional[Dict[str, Any]]:
    from voice_engine import api
    root = Path(data_root) if data_root else (Path(tracker_path).parent if tracker_path else Path.cwd())
    seeded = api.seed_check(tracker_path or root / TRACKER_NAME, text, root)
    if seeded is not None:
        return seeded
    state = voice_state(tracker_path, data_root, out_dir)
    if not state["built"] or state["stale"]:
        return None
    from voice_engine import api
    res = api.check(tracker_path, text, out_dir=out_dir, data_root=data_root)
    if res.get("score") is None:  # fewer than 5 usable posts: nothing meaningful to report
        return None
    return res


# ------------------------------------------------------------------- driver --

def run_checks(text: str, tracker_path=None, data_root=None, out_dir=None, reply: bool = False) -> Dict[str, Any]:
    src = normalize(text)
    tracker = Path(tracker_path) if tracker_path else find_tracker(data_root)
    chars = threads_length(src)
    codepoints = len(src)
    links = find_links(src)
    unique = {_link_key(l["url"]) for l in links}
    fold = fold_index(src)
    flags: List[Dict[str, Any]] = []

    if chars > TEXT_LIMIT:
        over = chars - TEXT_LIMIT
        kind_msg = (f"超過 {TEXT_LIMIT} 字 {over} 字；請拆成串文"
                    + ("，或改用文字附件（上限 10,000 字）" if chars <= ATTACHMENT_LIMIT else "（連文字附件上限 10,000 字也超過）"))
        flags.append({"kind": "length", "message": kind_msg, "span": None, "severity": "error"})
    if len(unique) > LINK_LIMIT:
        flags.append({"kind": "links", "message": f"連結 {len(unique)} 個，超過 {LINK_LIMIT} 個會被 Threads API 拒絕（THREADS_API__LINK_LIMIT_EXCEEDED）",
                      "span": links[LINK_LIMIT]["span"], "severity": "error"})
    flags += check_tags(src)
    flags += redline_candidates(src)
    flags += advisory_flags(src, links, reply)

    voice = None
    if src.strip():
        voice = voice_result(src, tracker, data_root, out_dir)
    counts = {
        "chars": chars, "codepoints": codepoints, "limit": TEXT_LIMIT, "attachment_limit": ATTACHMENT_LIMIT,
        "over": chars > TEXT_LIMIT, "remaining": TEXT_LIMIT - chars,
        "links": len(unique), "link_limit": LINK_LIMIT, "fold": fold,
        "lines": len(src.split("\n")),
    }
    out: Dict[str, Any] = {"counts": counts, "flags": flags, "voice": voice,
                           "split": split_thread(src) if chars > TEXT_LIMIT else []}
    ext = external_links(links)
    out["text_without_links"], out["first_comment"] = split_links(src, ext) if ext else (src.strip(), "")
    out["voice_state"] = voice_state(tracker, data_root, out_dir) if tracker else {"built": False, "stale": False, "posts_used": 0}
    return out


def _print_human(res: Dict[str, Any]) -> None:
    c = res["counts"]
    print(f"characters: {c['chars']}/{c['limit']} ({'over' if c['over'] else 'ok'}), links: {c['links']}/{c['link_limit']}, "
          f"fold at: {c['fold'] if c['fold'] >= 0 else 'none'}")
    for f in res["flags"]:
        span = f.get("span")
        print(f"- [{f['severity']}] {f['kind']}: {f['message']}" + (f" @{span[0]}-{span[1]}" if span else ""))
    if res["split"]:
        print(f"suggested split: {len(res['split'])} parts ({', '.join(str(len(p)) for p in res['split'])} chars)")
    v = res["voice"]
    if v:
        print(f"voice{' (seed, low confidence)' if v.get('basis') == 'seed' else ''}: {v['verdict']} score={v['score']} percentile={v['percentile']} copy-leak={v['copy_leak']['max_ratio']}")
        for f in v["flags"]:
            print(f"  - [{f['severity']}] {f['kind']}: {f['message']}")
    else:
        print("voice: not available (profile missing/stale or too few posts)")


def main(argv=None) -> int:
    from _atomic import configure_utf8_stdout
    configure_utf8_stdout()
    p = argparse.ArgumentParser(description="Deterministic pre-publish checks for a Threads post.")
    p.add_argument("--draft-file", default="-", help="draft text file ('-' = stdin)")
    p.add_argument("--tracker", help=f"path to {TRACKER_NAME} (default: search the working directory)")
    p.add_argument("--data-root", help="directory with user files (default: tracker dir)")
    p.add_argument("--reply", action="store_true", help="the text is a reply to someone else's post (patrol)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    text = sys.stdin.read() if a.draft_file == "-" else Path(a.draft_file).read_text(encoding="utf-8")
    res = run_checks(text, a.tracker, a.data_root, reply=a.reply)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        _print_human(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
