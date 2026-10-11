"""Shared tracker text and engagement helpers."""

from typing import Any, Dict, List, Optional


TEXT_FIELDS = ("text", "caption", "content", "body", "desc", "message")


def tracker_posts(tracker: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return tracker posts from either canonical arrays or legacy index maps."""
    raw = tracker.get("posts") or tracker.get("items") or []
    if isinstance(raw, list):
        return [post for post in raw if isinstance(post, dict)]
    if isinstance(raw, dict):
        return [post for post in raw.values() if isinstance(post, dict)]
    return []


def post_text(post: Dict[str, Any]) -> str:
    for field in TEXT_FIELDS:
        value = post.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def metric(post: Dict[str, Any], name: str) -> Optional[int]:
    metrics = post.get("metrics") if isinstance(post.get("metrics"), dict) else {}
    candidates = [metrics.get(name), post.get(name), post.get(f"{name}_count")]
    if name == "replies":
        candidates.extend([metrics.get("comments"), post.get("comments_count"), post.get("comment_count")])
    for value in candidates:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def engagement_score(post: Dict[str, Any]) -> int:
    shares = (metric(post, "shares") or 0) + (metric(post, "reposts") or 0)
    return (
        (metric(post, "views") or 0)
        + (metric(post, "likes") or 0) * 5
        + (metric(post, "replies") or 0) * 30
        + shares * 50
    )
