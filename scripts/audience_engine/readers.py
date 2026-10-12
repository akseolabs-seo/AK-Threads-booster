"""Reader corpus: collect other people's words from a tracker, count what was excluded.

Sources of reader text (everything else is NOT reader text):

* ``post.my_replies[]`` items shaped ``{reply_to, context, my_reply, time}``:
  ``context`` is the reader's comment and ``reply_to`` the reader's handle.
  (On some posts ``my_replies`` is a boolean; that carries no text.)
* ``post.comments[]`` (or ``comment_list``) items, only when they carry a
  non-empty ``user`` handle different from the account handle and no author flag.

Entries without a ``user`` are author-own or unknown: excluded and counted.
"""

from __future__ import annotations

from typing import Any, Dict, List

from . import _util as U

BIAS_NOTE_REPLIED_ONLY = (
    "Reader text comes only from comments the author replied to (my_replies); "
    "silent, negative or ignored comments are missing, so label mixes lean toward "
    "comments the author found worth answering."
)
AUTHOR_FLAGS = ("is_author", "is_user", "author_reply", "from_owner", "from_self")
TEXT_KEYS = ("text", "comment", "body", "message")


def _comment_text(item: Dict[str, Any]) -> str:
    for key in TEXT_KEYS:
        v = item.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def confidence_for(n_comments: int, n_posts: int) -> str:
    if n_comments >= 60 and n_posts >= 12:
        return "Strong"
    if n_comments >= 25 and n_posts >= 6:
        return "Usable"
    if n_comments >= 8 and n_posts >= 3:
        return "Directional"
    return "Weak"


def collect(tracker: Dict[str, Any]) -> Dict[str, Any]:
    """Return ``{utterances:[...], coverage:{...}}`` for a tracker (never raises)."""
    own = U.account_handle(tracker)
    posts = U.tracker_posts(tracker)
    utterances: List[Dict[str, Any]] = []
    seen = set()
    excluded = {"no_user": 0, "account_handle": 0, "author_flag": 0, "no_text": 0, "unparsed": 0}
    by_source = {"my_replies": 0, "comments": 0}
    posts_with_text = set()

    def add(pid, uid, handle, text, created_at, source):
        key = (pid, U.norm_handle(handle), text)
        if key in seen:
            return
        seen.add(key)
        row = {"id": uid, "post_id": pid, "handle": handle or None, "text": text,
               "created_at": created_at, "source_field": source}
        utterances.append(row)
        by_source[source] += 1
        posts_with_text.add(pid)

    for index, post in enumerate(posts):
        pid = U.post_id(post, index)
        mr = post.get("my_replies")
        if isinstance(mr, list):
            for i, item in enumerate(mr):
                if not isinstance(item, dict):
                    excluded["unparsed"] += 1
                    continue
                text = str(item.get("context") or "").strip()
                if not text:
                    excluded["no_text"] += 1
                    continue
                handle = str(item.get("reply_to") or "").strip()
                if handle and U.norm_handle(handle) == own:
                    excluded["account_handle"] += 1
                    continue
                add(pid, f"{pid}:mr{i}", handle, text, item.get("time") or item.get("created_at"), "my_replies")
        for field in ("comments", "comment_list"):
            raw = post.get(field)
            if not isinstance(raw, list):
                continue
            for i, item in enumerate(raw):
                if isinstance(item, str):
                    if item.strip():
                        excluded["no_user"] += 1
                    else:
                        excluded["no_text"] += 1
                    continue
                if not isinstance(item, dict):
                    excluded["unparsed"] += 1
                    continue
                text = _comment_text(item)
                if not text:
                    excluded["no_text"] += 1
                    continue
                user = str(item.get("user") or item.get("username") or "").strip()
                if any(item.get(flag) for flag in AUTHOR_FLAGS):
                    excluded["author_flag"] += 1
                    continue
                if not user:
                    excluded["no_user"] += 1
                    continue
                if U.norm_handle(user) == own:
                    excluded["account_handle"] += 1
                    continue
                cid = item.get("id")
                uid = f"{pid}:c:{cid}" if cid not in (None, "") else f"{pid}:c{i}"
                add(pid, uid, user, text, item.get("created_at"), "comments")

    # ids must be unique even if an API id repeats
    ids = set()
    for u in utterances:
        base, n = u["id"], 1
        while u["id"] in ids:
            n += 1
            u["id"] = f"{base}~{n}"
        ids.add(u["id"])

    handles = {U.norm_handle(u["handle"]) for u in utterances if u["handle"]}
    total_posts = len(posts)
    n = len(utterances)
    replied_only = n > 0 and by_source["comments"] == 0
    coverage = {
        "reader_comments": n,
        "handles": len(handles),
        "posts_total": total_posts,
        "posts_with_reader_text": len(posts_with_text),
        "share_posts_with_reader_text": round(len(posts_with_text) / total_posts, 3) if total_posts else 0.0,
        "by_source": by_source,
        "author_own_excluded": sum(excluded.values()),
        "excluded_by_reason": excluded,
        "account_handle": own or None,
        "bias_note": BIAS_NOTE_REPLIED_ONLY if replied_only else (
            "Mixed sources: my_replies only holds comments the author answered; "
            "comments[] with handles may be more complete." if by_source["my_replies"] else None),
        "confidence": confidence_for(n, len(posts_with_text)),
    }
    return {"utterances": utterances, "coverage": coverage}
