#!/usr/bin/env python3
"""
Build a comment-type distribution report from a Threads tracker.

The output is a derived compiled-memory cache. It is not a source of truth.

This replaces the earlier "reader personas" simulation. There are no invented
behavior traits, triggers, or dropoffs. Every number is counted from the user's
own non-author comments, and every representative quote is a real comment.

Output files keep their historical names so `build_compiled_memory.py` keeps
working:

- compiled/reader_personas.json
- compiled/reader_personas.md

Usage:
    python scripts/build_reader_personas.py --tracker threads_daily_tracker.json
    python scripts/build_reader_personas.py --tracker threads_daily_tracker.json --output-dir compiled
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Make sibling scripts importable regardless of cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _post_features import tracker_posts

WORD_RE = re.compile(r"[A-Za-z0-9_\-一-鿿぀-ヿ가-힯฀-๿]+")


# Comment-type buckets. These are keyword-grounded pattern matches over the
# user's real comments, not audience personas. Each bucket carries a short
# human label and the keyword signals that route a comment into it.
#
# `silent_save` is deliberately NOT keyword-based: it is inferred from
# share/repost metrics and is reported separately.
COMMENT_TYPES: dict[str, dict[str, Any]] = {
    "teach_me": {
        "label": "教我怎麼做 / 問實作",
        "keywords": [
            "怎麼", "如何", "請問", "工具", "步驟", "操作", "設定",
            "流程", "做法", "教學", "how", "setup", "tool",
        ],
    },
    "agreement": {
        "label": "共鳴 / 認同",
        "keywords": [
            "共鳴", "有感", "我也是", "太真實", "說中", "哈哈", "同意",
            "認同", "推", "觀點很新", "same", "relatable",
        ],
    },
    "skepticism": {
        "label": "質疑 / 要證據",
        "keywords": [
            "可是", "證據", "證明", "真的嗎", "有沒有", "不同意",
            "不一定", "為什麼", "why", "evidence", "proof",
        ],
    },
    "case_addition": {
        "label": "補充 / 加案例",
        "keywords": [
            "補充", "另外", "也可以", "我們", "經驗", "案例", "分享",
            "for example", "also",
        ],
    },
}

# Fallback bucket for comments that match no keyword and have no clear shape.
OTHER_TYPE = "other"
OTHER_LABEL = "其他 / 未分類"

# Metric-derived signal (not a comment bucket).
SILENT_SAVE_LABEL = "沉默收藏 / 分享（由分享+轉發指標推斷）"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def tracker_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def post_text(post: dict[str, Any]) -> str:
    return str(post.get("text") or "").strip()


def post_topics(post: dict[str, Any]) -> list[str]:
    raw = post.get("topics") or post.get("topic") or post.get("tags")
    if isinstance(raw, str):
        return [raw.strip()] if raw.strip() else []
    if isinstance(raw, list):
        return [str(t).strip() for t in raw if str(t).strip()]
    return []


def summarize(text: str, limit: int = 120) -> str:
    compact = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "..."


def word_count(text: str) -> int:
    return len(WORD_RE.findall(text or ""))


def metric(post: dict[str, Any], name: str) -> int:
    try:
        return int((post.get("metrics") or {}).get(name) or 0)
    except (TypeError, ValueError):
        return 0


def iter_raw_comments(tracker: dict[str, Any]) -> list[dict[str, Any]]:
    raw_records: list[dict[str, Any]] = []
    for post in tracker_posts(tracker):
        post_id = str(post.get("id") or "")
        topics = post_topics(post)
        for field in ("comments", "comment_list", "replies", "comment_replies"):
            raw_comments = post.get(field)
            if not isinstance(raw_comments, list):
                continue
            for index, comment in enumerate(raw_comments):
                if isinstance(comment, str):
                    text = comment.strip()
                    user = ""
                    comment_id = f"{post_id}:{field}:{index}"
                    is_author = False
                    likes = 0
                    created_at = None
                elif isinstance(comment, dict):
                    text = str(
                        comment.get("text")
                        or comment.get("comment")
                        or comment.get("body")
                        or comment.get("message")
                        or ""
                    ).strip()
                    user = str(comment.get("user") or comment.get("username") or "").strip()
                    comment_id = str(comment.get("id") or f"{post_id}:{field}:{index}")
                    is_author = any(
                        bool(comment.get(flag))
                        for flag in ("is_author", "is_user", "author_reply", "from_owner", "from_self")
                    )
                    try:
                        likes = int(comment.get("likes") or 0)
                    except (TypeError, ValueError):
                        likes = 0
                    created_at = comment.get("created_at")
                else:
                    continue
                if not text:
                    continue
                raw_records.append(
                    {
                        "comment_id": comment_id,
                        "post_id": post_id,
                        "post_topics": topics,
                        "text": text,
                        "user": user,
                        "likes": likes,
                        "created_at": created_at,
                        "is_author": is_author,
                    }
                )
    return raw_records


def infer_author_handles(tracker: dict[str, Any], raw_records: list[dict[str, Any]]) -> set[str]:
    handles = {str((tracker.get("account") or {}).get("handle") or "").strip().lower()}
    # A recurring commenter may be a loyal reader. Only explicit account
    # identity or per-comment author flags are safe exclusion evidence.
    return {h for h in handles if h}


def all_comment_records(tracker: dict[str, Any]) -> list[dict[str, Any]]:
    raw_records = iter_raw_comments(tracker)
    author_handles = infer_author_handles(tracker, raw_records)
    records = []
    for record in raw_records:
        user = str(record.get("user") or "").strip().lower()
        if record.get("is_author") or (user and user in author_handles):
            continue
        records.append(record)
    return records


def classify_comment(text: str) -> str:
    """Route a comment into a comment-type bucket by keyword signal.

    Returns one of the COMMENT_TYPES keys or OTHER_TYPE. This is a coarse,
    deterministic bucketing of observable wording — not a claim about the
    commenter's identity.
    """
    lowered = text.lower()
    scores: Counter[str] = Counter()
    for type_id, spec in COMMENT_TYPES.items():
        for keyword in spec.get("keywords") or []:
            if keyword.lower() in lowered:
                scores[type_id] += 1
    if scores:
        return scores.most_common(1)[0][0]
    return OTHER_TYPE


def confidence_for_evidence(count: int, source_post_count: int) -> str:
    if count >= 20 and source_post_count >= 5:
        return "Strong"
    if count >= 8 and source_post_count >= 3:
        return "Usable"
    if count >= 4 and source_post_count >= 2:
        return "Weak"
    return "Directional"


def type_label(type_id: str) -> str:
    if type_id == OTHER_TYPE:
        return OTHER_LABEL
    return COMMENT_TYPES.get(type_id, {}).get("label", type_id)


def build_distribution(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Objective comment-type distribution over a set of comment records."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[classify_comment(record["text"])].append(record)

    total = len(records)
    distribution = []
    ordering = list(COMMENT_TYPES.keys()) + [OTHER_TYPE]
    for type_id in sorted(
        grouped.keys(),
        key=lambda t: (len(grouped[t]), -ordering.index(t) if t in ordering else 0),
        reverse=True,
    ):
        comments = grouped[type_id]
        representative = sorted(
            comments,
            key=lambda c: (int(c.get("likes") or 0), word_count(c.get("text") or "")),
            reverse=True,
        )[:5]
        source_posts: list[str] = []
        for comment in comments:
            pid = comment.get("post_id")
            if pid and pid not in source_posts:
                source_posts.append(pid)
        distribution.append(
            {
                "comment_type": type_id,
                "label": type_label(type_id),
                "count": len(comments),
                "share_pct": round(100.0 * len(comments) / total, 1) if total else 0.0,
                "confidence": confidence_for_evidence(len(comments), len(source_posts)),
                "representative_comment_ids": [c["comment_id"] for c in representative],
                "representative_comments": [summarize(c["text"], 90) for c in representative],
                "source_post_ids": source_posts[:8],
            }
        )
    return distribution


def build_by_topic(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-topic-cluster comment-type distribution, only where data allows.

    A topic is reported only when it carries at least 4 comments (Weak or
    better), so we never present a one-off comment as a topic pattern.
    """
    by_topic: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        for topic in record.get("post_topics") or []:
            by_topic[topic].append(record)

    reports = []
    for topic, topic_records in sorted(by_topic.items(), key=lambda item: len(item[1]), reverse=True):
        source_post_count = len({str(record.get("post_id") or "") for record in topic_records})
        if len(topic_records) < 4 or source_post_count < 2:
            continue
        reports.append(
            {
                "topic": topic,
                "comments_count": len(topic_records),
                "confidence": confidence_for_evidence(len(topic_records), source_post_count),
                "distribution": [
                    {
                        "comment_type": row["comment_type"],
                        "label": row["label"],
                        "count": row["count"],
                        "share_pct": row["share_pct"],
                    }
                    for row in build_distribution(topic_records)
                ],
            }
        )
    return reports


def build_silent_save_signal(posts: list[dict[str, Any]]) -> dict[str, Any]:
    """Metric-derived silent-save/share signal. Not a comment bucket."""
    candidates = []
    for post in posts:
        shares = metric(post, "shares") + metric(post, "reposts")
        comments = metric(post, "replies")
        if shares <= 0:
            continue
        if shares >= comments or shares >= 20:
            candidates.append(post)
    if len(candidates) < 2:
        return {
            "present": False,
            "post_count": len(candidates),
            "confidence": "Directional",
            "source_post_ids": [str(p.get("id")) for p in candidates if p.get("id")],
            "basis": "Not enough posts where share+repost outweighs replies.",
            "label": SILENT_SAVE_LABEL,
        }
    candidates = sorted(
        candidates,
        key=lambda p: metric(p, "shares") + metric(p, "reposts"),
        reverse=True,
    )
    return {
        "present": True,
        "post_count": len(candidates),
        "confidence": confidence_for_evidence(len(candidates), len(candidates)),
        "source_post_ids": [str(p.get("id")) for p in candidates[:8] if p.get("id")],
        "basis": "shares + reposts >= replies, or unusually high share/repost count.",
        "label": SILENT_SAVE_LABEL,
    }


def build_report(tracker_path: Path) -> dict[str, Any]:
    tracker = json.loads(tracker_path.read_text(encoding="utf-8"))
    posts = tracker_posts(tracker)
    comments = all_comment_records(tracker)
    overall = build_distribution(comments)
    by_topic = build_by_topic(comments)
    silent = build_silent_save_signal(posts)
    source_post_count = len({str(comment.get("post_id") or "") for comment in comments})
    confidence = confidence_for_evidence(len(comments), source_post_count) if comments else "Directional"
    return {
        "_meta": {
            "schema_version": "2.1.0",
            "generated_at": now_iso(),
            "source_tracker": tracker_path.name,
            "source_tracker_hash": tracker_hash(tracker_path),
            "posts_count": len(posts),
            "comments_count": len(comments),
            "confidence_level": confidence,
            "coverage_notes": (
                "Comment-type distribution is counted from the user's real non-author comments."
                if comments
                else "No usable comments found; /analyze should skip the comment-type distribution and use a short psychology note only."
            ),
            "generator": "scripts/build_reader_personas.py",
            "purpose": "Objective comment-type distribution over the user's real comments. Audience-evidence input for /analyze, not Brand Voice rules.",
        },
        "overall_distribution": overall,
        "by_topic": by_topic,
        "silent_save_signal": silent,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    meta = payload.get("_meta") or {}
    overall = payload.get("overall_distribution") or []
    by_topic = payload.get("by_topic") or []
    silent = payload.get("silent_save_signal") or {}
    lines = [
        "# Comment-Type Distribution",
        "",
        "> Derived runtime cache. Tracker remains the source of truth.",
        "> These are counted comment-type shares, not audience personas or simulated readers.",
        "",
        "```yaml",
        f"schema_version: {meta.get('schema_version')}",
        f"generated_at: {meta.get('generated_at')}",
        f"source_tracker_hash: {meta.get('source_tracker_hash')}",
        f"posts_count: {meta.get('posts_count')}",
        f"comments_count: {meta.get('comments_count')}",
        f"confidence_level: {meta.get('confidence_level')}",
        f"coverage_notes: {meta.get('coverage_notes')}",
        "```",
        "",
    ]

    if not overall:
        lines.extend(
            [
                "## No Comment Evidence",
                "- Not enough usable comments to build a distribution.",
                "- `/analyze` should skip the comment-type distribution and use a short psychology note only.",
                "",
            ]
        )
    else:
        lines.append("## Overall distribution")
        lines.append("")
        lines.append("| Comment type | Share | Count | Confidence |")
        lines.append("|---|---:|---:|---|")
        for row in overall:
            lines.append(
                f"| {row['label']} (`{row['comment_type']}`) "
                f"| {row['share_pct']}% | {row['count']} | {row['confidence']} |"
            )
        lines.append("")
        lines.append("### Representative comments (real, by likes/length)")
        lines.append("")
        for row in overall:
            lines.append(f"- **{row['label']}** (`{row['comment_type']}`, {row['confidence']}):")
            reps = row.get("representative_comments") or []
            if reps:
                lines.extend(f"  - {c}" for c in reps)
            else:
                lines.append("  - none")
        lines.append("")

    if by_topic:
        lines.append("## By topic (only where >=4 comments across >=2 posts)")
        lines.append("")
        for topic in by_topic:
            shares = ", ".join(
                f"{d['label']} {d['share_pct']}%" for d in topic["distribution"]
            )
            lines.append(
                f"- **{topic['topic']}** ({topic['comments_count']} comments, {topic['confidence']}): {shares}"
            )
        lines.append("")

    lines.append("## Silent-save / share signal (metric-derived)")
    if silent.get("present"):
        posts = ", ".join(f"`{p}`" for p in silent.get("source_post_ids") or []) or "none"
        lines.extend(
            [
                f"- Confidence: {silent.get('confidence')}",
                f"- Posts: {silent.get('post_count')} ({silent.get('basis')})",
                f"- Source posts: {posts}",
            ]
        )
    else:
        lines.append(f"- Not present. {silent.get('basis')}")
    lines.append("")

    lines.extend(
        [
            "## How to read this",
            "- Shares/counts describe how the user's existing audience tends to respond, not how a new draft will do.",
            "- Directional buckets are too thin to call a pattern; note them, do not lean on them.",
            "- If this file is stale or contradicts tracker comments, tracker comments win.",
            "- Do not present these as reader personas or invent sample comments.",
        ]
    )
    return "\n".join(lines) + "\n"


def write_outputs(tracker_path: Path, output_dir: Path) -> None:
    payload = build_report(tracker_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "reader_personas.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (output_dir / "reader_personas.md").write_text(
        render_markdown(payload),
        encoding="utf-8",
        newline="\n",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a comment-type distribution report from a Threads tracker."
    )
    parser.add_argument("--tracker", required=True, help="Path to threads_daily_tracker.json")
    parser.add_argument("--output-dir", default=None, help="Output directory. Defaults to ./compiled beside tracker.")
    args = parser.parse_args()

    tracker_path = Path(args.tracker).resolve()
    if not tracker_path.exists():
        raise SystemExit(f"Tracker not found: {tracker_path}")
    output_dir = Path(args.output_dir).resolve() if args.output_dir else tracker_path.parent / "compiled"
    write_outputs(tracker_path, output_dir)
    print(f"Comment-type distribution written to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
