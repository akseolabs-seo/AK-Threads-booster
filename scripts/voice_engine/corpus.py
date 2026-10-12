"""Corpus loading: verbatim text, hygiene accounting, register tags."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import _io
from ._io import tracker_posts

try:
    from _post_features import engagement_score, post_text  # type: ignore
    from _atomic import parse_iso_or_min  # type: ignore
except ModuleNotFoundError:
    from scripts._post_features import engagement_score, post_text  # type: ignore
    from scripts._atomic import parse_iso_or_min  # type: ignore

AUTHORSHIP_SIDECAR = "voice_authorship.json"
MIN_CHARS_PER_THREAD_PART = 60
MIN_POST_CHARS = 6
PARTS_RE = re.compile(r"(\d+)\s*則")
FRAGMENT_RE = re.compile(r"第\s*\d+\s*則|跟帖|回覆|reply", re.I)
LIST_LINE_RE = re.compile(r"^\s*(?:[-•*·▪▫◦►▶✅✔☑🔹🔸📌👉⭐🎯🔥🚀💡]|\d{1,2}\s*[.、)）]|[一二三四五六七八九十]\s*[、.）)])")


def load_tracker(path) -> Dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def tracker_hash(path) -> str:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]
    except OSError:
        return ""


def load_authorship(data_root) -> Dict[str, Any]:
    empty = {"assisted_ids": set(), "self_ids": set(), "assisted_ranges": [], "source": None}
    if data_root is None:
        return empty
    path = Path(data_root) / AUTHORSHIP_SIDECAR
    if not path.exists():
        return empty
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    if not isinstance(raw, dict):
        return empty
    ranges = []
    for row in raw.get("assisted_ranges") or []:
        if isinstance(row, (list, tuple)) and len(row) == 2:
            ranges.append((str(row[0])[:10], str(row[1])[:10]))
    return {
        "assisted_ids": {str(i) for i in raw.get("assisted_ids") or []},
        "self_ids": {str(i) for i in raw.get("self_ids") or []},
        "assisted_ranges": ranges,
        "source": path.name,
    }


def post_authorship(post: Dict[str, Any], authorship: Optional[Dict[str, Any]]) -> str:
    field = str(post.get("authorship") or "").strip().lower()
    if field in {"self", "assisted", "ghost"}:
        return "assisted" if field == "ghost" else field
    authorship = authorship or {}
    pid = str(post.get("id") or "")
    if pid in authorship.get("self_ids", ()):
        return "self"
    if pid in authorship.get("assisted_ids", ()):
        return "assisted"
    day = str(post.get("created_at") or "")[:10]
    for start, end in authorship.get("assisted_ranges", ()):
        if day and start <= day <= end:
            return "assisted"
    return "unknown"


def _parts(post: Dict[str, Any]) -> Tuple[int, bool]:
    """(part count, whether the count is known)."""
    n = 0
    tp = post.get("thread_parts")
    if isinstance(tp, list):
        n = len(tp)
    m = PARTS_RE.search(str(post.get("content_type") or ""))
    if m:
        n = max(n, int(m.group(1)))
    if n:
        return n, True
    ct = str(post.get("content_type") or "").lower()
    if "串文" in ct or ct.startswith("thread"):
        return 2, False
    return 1, True


def length_bucket(chars: int) -> str:
    return "short" if chars < 100 else ("medium" if chars < 300 else "long")


def layout_style(text: str) -> str:
    lines = [l for l in text.split("\n") if l.strip()]
    if len(lines) < 3:
        return "dense"
    if sum(1 for l in lines if LIST_LINE_RE.match(l)) >= 3:
        return "list"
    gaps = len(re.findall(r"\n[ \t]*\n", text))
    return "airy" if gaps / max(1, len(lines) - 1) >= 0.35 else "dense"


def opener_type(text: str) -> str:
    stripped = text.strip()
    first = re.split(r"[。！？!?\n]", stripped, maxsplit=1)[0].strip()
    if re.match(r"\d", stripped[:1] or " "):
        return "number"
    if stripped[:1] in "「『\"“":
        return "quote"
    if re.search(r"[？?]", stripped[: len(first) + 1]):
        return "question"
    return "short" if len(first) <= 14 else "statement"


def register_key(fmt: str, length: str, layout: str) -> str:
    return f"{fmt}|{length}|{layout}"


def build_corpus(tracker: Dict[str, Any], authorship: Optional[Dict[str, Any]] = None,
                 now: Optional[datetime] = None, holdout_ids: Optional[Any] = None
                 ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Return (usable posts, corpus_hygiene).  Posts listed in ``holdout_ids`` are withheld."""
    holdout_ids = {str(i) for i in (holdout_ids or ())}
    now = now or datetime.now(timezone.utc)
    raw = tracker_posts(tracker)
    usable: List[Dict[str, Any]] = []
    excl: Dict[str, List[str]] = {"empty": [], "reply_only": [], "truncated": [], "assisted": [], "holdout": []}
    auth_counts = {"self": 0, "unknown": 0, "assisted": 0}
    seen_ids = set()
    for index, post in enumerate(raw):
        pid = str(post.get("id") or f"idx{index}")
        text = post_text(post).replace("\r\n", "\n").replace("\r", "\n")
        auth = post_authorship(post, authorship)
        auth_counts[auth] += 1
        ctype = str(post.get("content_type") or "")
        if len(text.strip()) < MIN_POST_CHARS:
            excl["empty"].append(pid)
            continue
        if post.get("is_reply_post") or FRAGMENT_RE.search(ctype):
            excl["reply_only"].append(pid)
            continue
        parts, known = _parts(post)
        explicit = post.get("text_complete")
        if isinstance(explicit, bool):
            complete = explicit
        else:
            complete = parts < 2 or len(text) >= MIN_CHARS_PER_THREAD_PART * (parts if known else 1)
        if not complete:
            excl["truncated"].append(pid)
            continue
        if auth == "assisted":
            excl["assisted"].append(pid)
            continue
        if pid in seen_ids:
            continue
        seen_ids.add(pid)
        if pid in holdout_ids:
            excl["holdout"].append(pid)
            continue
        created = post.get("created_at")
        age = max(0.0, (now - parse_iso_or_min(created)).total_seconds() / 86400.0) if created else 9999.0
        topics = [str(t) for t in (post.get("topics") or []) if str(t).strip()]
        fmt = "thread" if parts >= 2 else "single"
        usable.append({
            "id": pid,
            "text": text,
            "created_at": created,
            "format": fmt,
            "parts": parts,
            "length": length_bucket(len(text)),
            "layout": layout_style(text),
            "opener": opener_type(text),
            "content_type": ctype,
            "topics": topics,
            "cluster": topics[0] if topics else "",
            "age_days": round(age, 1),
            "engagement": engagement_score(post),
            "authorship": auth,
        })
    usable.sort(key=lambda p: parse_iso_or_min(p["created_at"]))
    hygiene = {
        "total_posts": len(raw),
        "usable_posts": len(usable),
        "excluded": {k: len(v) for k, v in excl.items()},
        "excluded_ids": {k: v[:40] for k, v in excl.items()},
        "authorship": auth_counts,
        "authorship_source": (authorship or {}).get("source"),
        "holdout_excluded": len(excl["holdout"]),
        "unknown_authorship_used": sum(1 for p in usable if p["authorship"] == "unknown"),
        "note": ("Posts of unknown authorship are used; only posts the sidecar or an "
                 "`authorship` field marks as assisted are excluded."),
    }
    return usable, hygiene


def confidence_tier(n: int) -> str:
    if n < 5:
        return "none"
    if n < 20:
        return "low"
    if n >= 60:
        return "good"
    return "ok"


def write_corpus(path, posts: List[Dict[str, Any]]) -> None:
    _io.write_jsonl(path, posts)


def read_corpus(path) -> List[Dict[str, Any]]:
    return _io.read_jsonl(path)
