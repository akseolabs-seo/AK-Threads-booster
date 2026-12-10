"""Patrol material: is a target post inside the owner's circle, and what real material backs a reply?

Deterministic only.  ``level``: "in" | "edge" | "out" | "unknown" (corpus too thin).  The score is the
mean of the three closest tf-idf cosines to the owner's posts, judged against the same score each of
the owner's own posts gets against the rest (so the thresholds follow the account, not a constant).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Sequence

from . import mind as MI, retrieve as R

MIN_POSTS = 10
IN_SHARE, EDGE_SHARE = 0.6, 0.4
IN_CAP, EDGE_CAP = 0.10, 0.05  # absolute caps: a very repetitive corpus must not raise the bar out of reach
LOO_SAMPLE = 120


def _top3(vec, vecs: Sequence[Dict[str, float]], skip: int = -1) -> List[tuple]:
    scored = sorted(((R.cosine(vec, v), i) for i, v in enumerate(vecs) if i != skip), reverse=True)
    return scored[:3]


def _score(top) -> float:
    return sum(s for s, _ in top) / len(top) if top else 0.0


def assess(model, text: str, data_root) -> Dict[str, Any]:
    posts = model.posts
    if len(posts) < MIN_POSTS:
        return {"level": "unknown", "score": 0.0, "evidence": [], "mind": [], "topics": [],
                "advice": f"可用貼文不到 {MIN_POSTS} 篇，無法判斷是不是同一個圈；請自己判斷。"}
    vecs = R._Vectors([p["text"] for p in posts])
    step = max(1, len(posts) // LOO_SAMPLE)
    own = sorted(_score(_top3(vecs.vecs[i], vecs.vecs, skip=i)) for i in range(0, len(posts), step))
    typical = own[len(own) // 2]
    top = _top3(vecs.query(text), vecs.vecs)
    score = _score(top)
    text_low = text.lower()
    topics = sorted({t for p in posts for t in (p.get("topics") or []) if t and t.lower() in text_low})
    in_bar, edge_bar = min(typical * IN_SHARE, IN_CAP), min(typical * EDGE_SHARE, EDGE_CAP)
    if score >= in_bar or (topics and (score > 0 or len(topics) >= 2)):
        level = "in"
    elif score >= edge_bar or topics:
        level = "edge"
    else:
        level = "out"
    evidence = [{"id": posts[i]["id"], "similarity": round(s, 3), "excerpt": posts[i]["text"][:200]}
                for s, i in top if s > 0 and level != "out"]
    mind = MI.for_brief(data_root, text, vecs, {p["id"]: i for i, p in enumerate(posts)}, R.cosine) if level != "out" else []
    advice = {"in": "在你的領域內，可以留一則有觀點、有第一手案例的長回覆。",
              "edge": "沾到邊：只有你真的有第一手經驗時才回，否則跳過。",
              "out": "不在你的領域，建議跳過；跨領域硬回會拉高 Scroll Past。"}[level]
    return {"level": level, "score": round(score, 3), "typical": round(typical, 3), "evidence": evidence,
            "mind": mind, "topics": topics, "advice": advice}
