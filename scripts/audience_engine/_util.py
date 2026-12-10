"""Shared helpers for the audience engine: tracker access, metrics, similarity, files.

Everything here is account-agnostic.  Persistent writes go through
``scripts/_atomic.py`` (FAILSAFE contract).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    import _atomic  # type: ignore
    from _post_features import metric as _metric, post_text, tracker_posts  # type: ignore
except ModuleNotFoundError:  # imported as scripts.audience_engine
    from scripts import _atomic  # type: ignore
    from scripts._post_features import metric as _metric, post_text, tracker_posts  # type: ignore

parse_iso_or_min = _atomic.parse_iso_or_min
atomic_write_json = _atomic.atomic_write_json

TRACKER_NAME = "threads_daily_tracker.json"
LABELS_FILE = "audience_labels.jsonl"
AGENTS_FILE = "audience_agents.json"
RUNS_FILE = "audience_runs.jsonl"
VOICE_DRAFTS_FILE = "voice_drafts.jsonl"

METRIC_NAMES = ("views", "likes", "replies", "reposts", "quotes", "shares")
BASELINE_WINDOW = 30      # previous posts used for the rolling baseline
BASELINE_MIN_PRIOR = 3    # fewer prior posts with views -> relative views unknown
TIERS = ("low", "mid", "high")
CONFIDENCE = ("Weak", "Directional", "Usable", "Strong")

__all__ = [
    "tracker_posts", "post_text", "parse_iso_or_min", "atomic_write_json",
]


# ------------------------------------------------------------------ files ---

def load_tracker(path) -> Dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_text(path) -> str:
    p = Path(path)
    try:
        return p.read_text(encoding="utf-8") if p.exists() else ""
    except (OSError, UnicodeDecodeError):
        return ""


def read_jsonl(path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for line in read_text(path).splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def read_json(path, default=None):
    text = read_text(path)
    if not text.strip():
        return default
    try:
        return json.loads(text)
    except ValueError:
        return default


def atomic_write_text(path, text: str, *, backup: bool = True, keep: int = 3) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    stamp = _atomic._iso_stamp()
    tmp = target.with_name(f"{target.name}.tmp-{stamp}")
    if backup and target.exists():
        shutil.copy2(target, target.with_name(f"{target.name}.bak-{stamp}"))
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except (AttributeError, OSError):
                pass
        last: Optional[BaseException] = None
        for attempt in range(5):
            try:
                os.replace(tmp, target)
                last = None
                break
            except OSError as exc:
                last = exc
                time.sleep(0.2 * (2 ** attempt))
        if last is not None:
            raise RuntimeError(f"atomic rename failed for {target}; existing file untouched") from last
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    if backup:
        _atomic.prune_backups(target, keep=keep)


def append_jsonl(path, rows: Iterable[Dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    existing = read_text(path)
    if existing and not existing.endswith("\n"):
        existing += "\n"
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    atomic_write_text(path, existing + body, backup=True)
    return len(rows)


def write_jsonl(path, rows: Iterable[Dict[str, Any]]) -> None:
    atomic_write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), backup=False)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def text_hash(text: str) -> str:
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()[:12]


def data_root_for(tracker_path, data_root=None) -> Path:
    return Path(data_root) if data_root else Path(tracker_path).resolve().parent


# ------------------------------------------------------------------ posts ---

def norm_handle(value: Any) -> str:
    return str(value or "").strip().lstrip("@").strip().lower()


def account_handle(tracker: Dict[str, Any]) -> str:
    acct = tracker.get("account")
    return norm_handle(acct.get("handle")) if isinstance(acct, dict) else ""


def post_id(post: Dict[str, Any], index: int = 0) -> str:
    return str(post.get("id") or f"idx{index}")


def post_topics(post: Dict[str, Any]) -> List[str]:
    raw = post.get("topics") or post.get("topic") or post.get("tags")
    if isinstance(raw, str):
        return [raw.strip()] if raw.strip() else []
    if isinstance(raw, list):
        return [str(t).strip() for t in raw if str(t).strip()]
    return []


def post_format(post: Dict[str, Any]) -> str:
    tp = post.get("thread_parts")
    ct = str(post.get("content_type") or "").lower()
    if (isinstance(tp, list) and len(tp) >= 2) or "串" in ct or ct.startswith("thread"):
        return "thread"
    return "single"


def post_metrics(post: Dict[str, Any]) -> Dict[str, Optional[int]]:
    return {name: _metric(post, name) for name in METRIC_NAMES}


def has_metrics(post: Dict[str, Any]) -> bool:
    """All-zero metrics are legacy 'unknown', not 'zero'."""
    return any((v or 0) > 0 for v in post_metrics(post).values())


def usable_posts(tracker: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Posts with text, not reply-only fragments, sorted oldest first (stable)."""
    out = []
    for index, post in enumerate(tracker_posts(tracker)):
        text = post_text(post)
        if not text or post.get("is_reply_post"):
            continue
        out.append((parse_iso_or_min(post.get("created_at")), index, post))
    out.sort(key=lambda t: (t[0], t[1]))
    return [p for _, _, p in out]


def visible_posts(tracker: Dict[str, Any], as_of: Optional[str] = None,
                  exclude_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Usable posts strictly earlier than ``as_of`` (undated posts are hidden when
    ``as_of`` is given) and not ``exclude_id``."""
    posts = usable_posts(tracker)
    if exclude_id:
        posts = [p for p in posts if str(p.get("id") or "") != str(exclude_id)]
    if as_of:
        cutoff = parse_as_of(as_of)
        posts = [p for p in posts if p.get("created_at") and parse_iso_or_min(p.get("created_at")) < cutoff]
    return posts


def parse_as_of(value: str) -> datetime:
    s = str(value).strip()
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"--as-of must be an ISO date or datetime, got {value!r}") from exc
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def annotate(posts: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Per-post performance facts keyed by post id, computed in temporal order.

    ``rel_views`` = views / median views of up to the previous ``BASELINE_WINDOW``
    posts that have views (needs ``BASELINE_MIN_PRIOR``); otherwise ``None``.
    """
    info: Dict[str, Dict[str, Any]] = {}
    prior: List[int] = []
    for index, post in enumerate(posts):
        pid = post_id(post, index)
        m = post_metrics(post)
        views = m["views"] or 0
        hm = has_metrics(post)
        base = None
        rel = None
        window = prior[-BASELINE_WINDOW:]
        if len(window) >= BASELINE_MIN_PRIOR:
            base = statistics.median(window)
        if hm and views > 0 and base:
            rel = round(views / base, 4)
        info[pid] = {
            "has_metrics": hm, "views": views if hm else None, "metrics": m if hm else None,
            "baseline_views": base, "baseline_n": len(window), "rel_views": rel,
        }
        if hm and views > 0:
            prior.append(views)
    return info


def percentile(values: Sequence[float], q: float) -> Optional[float]:
    vals = sorted(values)
    if not vals:
        return None
    pos = (len(vals) - 1) * q
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)


def tercile_cutoffs(rels: Sequence[float], min_n: int = 6) -> Optional[Tuple[float, float]]:
    rels = [r for r in rels if r is not None]
    if len(rels) < min_n:
        return None
    return percentile(rels, 1 / 3), percentile(rels, 2 / 3)


def tier_for(rel: Optional[float], cutoffs: Optional[Tuple[float, float]]) -> Optional[str]:
    if rel is None or cutoffs is None:
        return None
    lo, hi = cutoffs
    return "low" if rel < lo else ("high" if rel > hi else "mid")


def wilson(k: float, n: int, z: float = 1.96) -> Dict[str, Any]:
    if n <= 0:
        return {"k": k, "n": n, "p": None, "lo": None, "hi": None}
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {"k": k, "n": n, "p": round(p, 4), "lo": round(max(0.0, centre - half), 4),
            "hi": round(min(1.0, centre + half), 4)}


# ------------------------------------------------------------- similarity ---

_CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯]+")
_WORD = re.compile(r"[A-Za-z0-9_]+")


def grams(text: str) -> Counter:
    c: Counter = Counter()
    text = text or ""
    for run in _CJK.findall(text):
        if len(run) == 1:
            c[run] += 1
        for i in range(len(run) - 1):
            c[run[i:i + 2]] += 1
    for w in _WORD.findall(text.lower()):
        if len(w) >= 2 or w.isdigit():
            c[w] += 1
    return c


def cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    va = {k: 1 + math.log(v) for k, v in a.items()}
    vb = {k: 1 + math.log(v) for k, v in b.items()}
    dot = sum(x * vb.get(k, 0.0) for k, x in va.items())
    na = math.sqrt(sum(x * x for x in va.values()))
    nb = math.sqrt(sum(x * x for x in vb.values()))
    return dot / (na * nb) if na and nb else 0.0


def text_similarity(a: str, b: str) -> float:
    return cosine(grams(a), grams(b))


def length_closeness(a: int, b: int) -> float:
    if a <= 0 or b <= 0:
        return 0.0
    return max(0.0, 1.0 - min(1.0, abs(math.log(a / b)) / math.log(4)))


def draft_format(text: str) -> str:
    if re.search(r"(?m)^\s*(?:\d+\s*/\s*\d+|---+)\s*$", text or ""):
        return "thread"
    return "single"


def excerpt(text: str, n: int = 60) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    return s if len(s) <= n else s[:n] + "…"
