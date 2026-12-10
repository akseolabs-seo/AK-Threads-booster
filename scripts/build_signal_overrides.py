#!/usr/bin/env python3
"""
AK-Threads-Booster: Account-specific S-signal weight overrides (falsification layer).

`knowledge/algorithm.md` lists platform/context signal claims. They select candidate
features but are not universal numeric multipliers. This script checks them against
THIS account's tracker: for each measurable S-signal proxy it splits posts into
signal-present vs signal-absent (or above/below median) and compares median views.

The output says, per signal: the universal claim, the account-observed direction and
magnitude, whether the account data supports / contradicts / is insufficient, and n.

This is correlation, not causation, and it is honest about small samples:

- total posts < 30  -> global "insufficient data, no numeric adjustment"
- per-signal group  -> < 10 posts on either side -> that signal "insufficient"

Outputs (derived runtime caches; tracker remains the source of truth):

    compiled/signal_weight_overrides.json
    compiled/signal_weight_overrides.md

Usage:
    python scripts/build_signal_overrides.py --tracker threads_daily_tracker.json
    python scripts/build_signal_overrides.py --tracker threads_daily_tracker.json --output-dir compiled
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# Make sibling scripts importable regardless of cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from _atomic import configure_utf8_stdout
except ModuleNotFoundError:  # pragma: no cover - imported as scripts.build_signal_overrides
    from scripts._atomic import configure_utf8_stdout
try:
    from _post_features import tracker_posts
except ModuleNotFoundError:  # pragma: no cover - imported as scripts.build_signal_overrides
    from scripts._post_features import tracker_posts


SCHEMA_VERSION = "1.1.0"

# Honesty guards.
TOTAL_POSTS_MIN = 30      # below this, no account-specific adjustment is allowed
PER_SIDE_MIN = 10         # below this on either side, the signal is "insufficient"
SUPPORT_RATIO = 1.15      # present group median must be >=15% higher to "support" amplification
# Anything at or below SUPPORT_RATIO (once n is sufficient) means the account does not
# reproduce the universal amplification -> "contradicts".


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def today_iso_date() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def tracker_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metric(post: Dict[str, Any], name: str) -> Optional[int]:
    value = (post.get("metrics") or {}).get(name)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def views(post: Dict[str, Any]) -> Optional[int]:
    return metric(post, "views")


def replies(post: Dict[str, Any]) -> Optional[int]:
    return metric(post, "replies")


def shares_reposts(post: Dict[str, Any]) -> int:
    return (metric(post, "shares") or 0) + (metric(post, "reposts") or 0)


def truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return value > 0
    return str(value).strip().lower() in {"true", "yes", "high", "medium", "1", "used"}


def nested(post: Dict[str, Any], *path: str) -> Any:
    current: Any = post
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def has_media(post: Dict[str, Any]) -> Optional[bool]:
    """True/False if media presence is recorded, None if the field is absent."""
    media_type = post.get("media_type")
    if media_type is None:
        return None
    return str(media_type).strip().upper() not in {"", "TEXT", "NONE", "TEXT_POST"}


def median_or_none(values: List[int]) -> Optional[float]:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return float(statistics.median(clean))


# ---------------------------------------------------------------------------
# Signal split helpers. Each returns (present_views, absent_views): the view
# values of posts where the signal is present vs absent. A post is skipped for a
# signal when the signal is not measurable on it (returns None from the predicate).
# ---------------------------------------------------------------------------


def split_presence(
    posts: List[Dict[str, Any]],
    predicate: Callable[[Dict[str, Any]], Optional[bool]],
) -> Tuple[List[int], List[int]]:
    present: List[int] = []
    absent: List[int] = []
    for post in posts:
        v = views(post)
        if v is None:
            continue
        flag = predicate(post)
        if flag is None:
            continue
        (present if flag else absent).append(v)
    return present, absent


def split_median(
    posts: List[Dict[str, Any]],
    value_fn: Callable[[Dict[str, Any]], Optional[int]],
) -> Tuple[List[int], List[int]]:
    pairs: List[Tuple[int, int]] = []
    for post in posts:
        v = views(post)
        signal = value_fn(post)
        if v is None or signal is None:
            continue
        pairs.append((signal, v))
    if not pairs:
        return [], []
    med = statistics.median([s for s, _ in pairs])
    present = [v for s, v in pairs if s > med]  # above the account median
    absent = [v for s, v in pairs if s <= med]  # at or below the account median
    return present, absent


# Signal registry. Each entry declares the universal claim it is falsifying and
# how to split the account's posts. `split` is called with the post list.
SIGNAL_SPECS: List[Dict[str, Any]] = [
    {
        "signal_id": "S1",
        "signal_name": "私訊分享潛力 (shares + reposts present)",
        "universal_claim": "私訊分享 / 轉發是值得比較的 Threads 互動特徵；不設通用倍率 (algorithm.md S1/S5)。",
        "metric_tested": "median views",
        "split_method": "shares+reposts > 0 vs == 0",
        "split": lambda posts: split_presence(posts, lambda p: shares_reposts(p) > 0),
    },
    {
        "signal_id": "S2",
        "signal_name": "深留言觸發 (replies above/below account median)",
        "universal_claim": "有內容的深留言是 Threads 排序的重要正信號 (Mosseri；algorithm.md S2)。",
        "metric_tested": "median views",
        "split_method": "replies > account median vs <= median",
        "split": lambda posts: split_median(posts, replies),
    },
    {
        "signal_id": "S6",
        "signal_name": "圖文組合 (media present)",
        "universal_claim": "圖片貼文中位互動率比純文字高約 60% (Buffer 2026；algorithm.md S6)。",
        "metric_tested": "median views",
        "split_method": "media_type is an image/video vs TEXT",
        "split": lambda posts: split_presence(posts, has_media),
    },
    {
        "signal_id": "S12",
        "signal_name": "主題標記 (topic tag used)",
        "universal_claim": "帶 topic 的貼文通常拿到更多 views (Threads 官方 2025；algorithm.md S12)。",
        "metric_tested": "median views",
        "split_method": "algorithm_signals.topic_graph.topic_tag_used truthy vs not",
        "split": lambda posts: split_presence(
            posts,
            lambda p: (
                None
                if nested(p, "algorithm_signals", "topic_graph", "topic_tag_used") is None
                else truthy(nested(p, "algorithm_signals", "topic_graph", "topic_tag_used"))
            ),
        ),
    },
    {
        "signal_id": "S12b",
        "signal_name": "單一主題清晰度 (single_topic_clarity)",
        "universal_claim": "主題辨識清楚 (只打一個主題中心) 的貼文分發較不吃虧 (algorithm.md S12)。",
        "metric_tested": "median views",
        "split_method": "algorithm_signals.topic_graph.single_topic_clarity truthy vs not",
        "split": lambda posts: split_presence(
            posts,
            lambda p: (
                None
                if nested(p, "algorithm_signals", "topic_graph", "single_topic_clarity") is None
                else truthy(nested(p, "algorithm_signals", "topic_graph", "single_topic_clarity"))
            ),
        ),
    },
    {
        "signal_id": "A3",
        "signal_name": "海巡 (outbound reply activity vs subsequent reach)",
        "universal_claim": "stranger-first 分發下，海巡 (主動回覆別人) 是最便宜的曝光槓桿 (operator-observed 2026-07；algorithm.md A3)。",
        "metric_tested": "median views on posts published on days with logged outbound replies vs without",
        "split_method": "post created on a date bucketed in account.outbound_reply_activity with reply_count > 0",
        "split": None,  # account-level; computed in build_signals with tracker context
    },
]


def outbound_active_dates(tracker: Dict[str, Any]) -> Optional[set]:
    """Return the set of dates (YYYY-MM-DD) with logged outbound replies, or None if the
    account never records outbound_reply_activity (so the A3 signal is unmeasurable)."""
    activity = nested(tracker, "account", "outbound_reply_activity")
    if not isinstance(activity, list) or not activity:
        return None
    dates = set()
    saw_count = False
    for row in activity:
        if not isinstance(row, dict):
            continue
        count = row.get("reply_count")
        date = row.get("date")
        if count is None or not date:
            continue
        saw_count = True
        try:
            if int(count) > 0:
                dates.add(str(date)[:10])
        except (TypeError, ValueError):
            continue
    return dates if saw_count else None


def split_outbound(posts: List[Dict[str, Any]], active_dates: Optional[set]) -> Tuple[List[int], List[int]]:
    if active_dates is None:
        return [], []
    present: List[int] = []
    absent: List[int] = []
    for post in posts:
        v = views(post)
        created = post.get("created_at")
        if v is None or not created:
            continue
        day = str(created)[:10]
        (present if day in active_dates else absent).append(v)
    return present, absent


def assess(present: List[int], absent: List[int], total_posts: int) -> Dict[str, Any]:
    n_present, n_absent = len(present), len(absent)
    base = {
        "n": n_present + n_absent,
        "n_present": n_present,
        "n_absent": n_absent,
        "present_median_views": median_or_none(present),
        "absent_median_views": median_or_none(absent),
        "magnitude": None,
        "direction": "unknown",
        "adjustment_allowed": False,
    }
    if total_posts < TOTAL_POSTS_MIN:
        base["strength"] = "insufficient"
        base["note"] = f"總貼文數 {total_posts} < {TOTAL_POSTS_MIN}，不做數值調整。"
        return base
    if n_present < PER_SIDE_MIN or n_absent < PER_SIDE_MIN:
        base["strength"] = "insufficient"
        base["note"] = (
            f"訊號兩側樣本不足 (present={n_present}, absent={n_absent}；各需 >= {PER_SIDE_MIN})，不做數值調整。"
        )
        return base
    mp = base["present_median_views"]
    ma = base["absent_median_views"]
    if not ma or ma <= 0:
        base["strength"] = "insufficient"
        base["note"] = "無訊號組中位 views 為 0 或缺值，無法計算比值。"
        return base
    magnitude = round(mp / ma, 2)
    base["magnitude"] = magnitude
    if magnitude >= SUPPORT_RATIO:
        base["strength"] = "supports"
        base["direction"] = "present-higher"
        base["note"] = f"在你的帳號上，此訊號組中位 views 高出 {magnitude}x，與 universal 放大方向一致。"
    else:
        base["strength"] = "contradicts"
        base["direction"] = "present-lower-or-flat" if magnitude < 1.0 else "present-flat"
        base["note"] = (
            f"在你的帳號上，此訊號未顯示 universal 預測的放大效果 (中位 views 比值僅 {magnitude}x, n={base['n']})。"
        )
    return base


def build_signals(tracker: Dict[str, Any], posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    total_posts = len(posts)
    active_dates = outbound_active_dates(tracker)
    results: List[Dict[str, Any]] = []
    for spec in SIGNAL_SPECS:
        if spec["signal_id"] == "A3":
            present, absent = split_outbound(posts, active_dates)
        else:
            present, absent = spec["split"](posts)
        row = {
            "signal_id": spec["signal_id"],
            "signal_name": spec["signal_name"],
            "universal_claim": spec["universal_claim"],
            "metric_tested": spec["metric_tested"],
            "split_method": spec["split_method"],
            "as_of": today_iso_date(),
        }
        row.update(assess(present, absent, total_posts))
        results.append(row)
    return results


def build_report(tracker_path: Path) -> Dict[str, Any]:
    tracker = json.loads(tracker_path.read_text(encoding="utf-8"))
    posts = tracker_posts(tracker)
    signals = build_signals(tracker, posts)
    total_posts = len(posts)
    global_status = "active" if total_posts >= TOTAL_POSTS_MIN else "insufficient"
    return {
        "_meta": {
            "schema_version": SCHEMA_VERSION,
            "generated_at": now_iso(),
            "source_tracker": tracker_path.name,
            "source_tracker_hash": tracker_hash(tracker_path),
            "posts_count": total_posts,
            "as_of": today_iso_date(),
            "global_status": global_status,
            "generator": "scripts/build_signal_overrides.py",
            "purpose": (
                "Per-account falsification of algorithm.md universal S-signal weights. "
                "Correlation over the user's own posts, not causation. When a signal "
                "'contradicts' with sufficient n, trust the account data over the universal weight."
            ),
            "guards": {
                "total_posts_min": TOTAL_POSTS_MIN,
                "per_side_min": PER_SIDE_MIN,
                "support_ratio": SUPPORT_RATIO,
            },
        },
        "signals": signals,
    }


def render_markdown(payload: Dict[str, Any]) -> str:
    meta = payload.get("_meta") or {}
    signals = payload.get("signals") or []
    lines = [
        "# Signal Weight Overrides",
        "",
        "> Per-account falsification of `knowledge/algorithm.md` universal S-signal weights.",
        "> Correlation over the user's own posts, not causation. Tracker remains the source of truth.",
        "",
        "```yaml",
        f"schema_version: {meta.get('schema_version')}",
        f"generated_at: {meta.get('generated_at')}",
        f"source_tracker_hash: {meta.get('source_tracker_hash')}",
        f"posts_count: {meta.get('posts_count')}",
        f"as_of: {meta.get('as_of')}",
        f"global_status: {meta.get('global_status')}",
        "```",
        "",
    ]
    if meta.get("global_status") != "active":
        lines.extend(
            [
                "## Insufficient data — no numeric adjustment",
                "",
                f"- Only {meta.get('posts_count')} posts in the tracker (need >= {TOTAL_POSTS_MIN} to override).",
                "- Every signal below stays qualitative until account evidence and prediction backtests justify an adjustment.",
                "",
            ]
        )
    lines.append("## Per-signal falsification")
    lines.append("")
    lines.append("| Signal | Universal claim (default) | Account direction | Strength | n |")
    lines.append("|---|---|---|---|---:|")
    for s in signals:
        mag = s.get("magnitude")
        direction = (
            f"{mag}x median views" if mag is not None else "not measurable"
        )
        lines.append(
            f"| `{s['signal_id']}` {s['signal_name']} "
            f"| {s['universal_claim']} "
            f"| {direction} "
            f"| {s['strength']} "
            f"| {s.get('n', 0)} |"
        )
    lines.append("")
    lines.append("### Notes")
    for s in signals:
        lines.append(
            f"- `{s['signal_id']}` ({s['strength']}, as-of {s['as_of']}): {s.get('note', '')}"
        )
    lines.extend(
        [
            "",
            "## How the runtime should read this",
            "- `supports` (n sufficient): account data agrees with the universal weight — no change.",
            "- `contradicts` (n sufficient): trust the account data over `algorithm.md`, and say so to the user "
            "(e.g. 「在你的帳號上，X 信號未顯示放大效果 (n=14)」).",
            "- `insufficient`: make no numeric adjustment; do not claim an account-specific effect.",
            "- These are median-view associations, not causal proof. One strong post can move a small sample.",
        ]
    )
    return "\n".join(lines) + "\n"


def write_outputs(tracker_path: Path, output_dir: Path) -> None:
    payload = build_report(tracker_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "signal_weight_overrides.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (output_dir / "signal_weight_overrides.md").write_text(
        render_markdown(payload),
        encoding="utf-8",
        newline="\n",
    )


def main() -> int:
    configure_utf8_stdout()
    parser = argparse.ArgumentParser(
        description="Build account-specific S-signal weight overrides from a Threads tracker."
    )
    parser.add_argument("--tracker", required=True, help="Path to threads_daily_tracker.json")
    parser.add_argument("--output-dir", default=None, help="Output directory. Defaults to ./compiled beside tracker.")
    args = parser.parse_args()

    tracker_path = Path(args.tracker).resolve()
    if not tracker_path.exists():
        raise SystemExit(f"Tracker not found: {tracker_path}")
    output_dir = Path(args.output_dir).resolve() if args.output_dir else tracker_path.parent / "compiled"
    write_outputs(tracker_path, output_dir)
    print(f"Signal weight overrides written to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
