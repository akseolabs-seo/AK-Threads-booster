"""Synthetic author corpus for voice-engine tests (no real user text)."""

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOPICS = {
    "搜尋": ["排名", "關鍵字", "索引", "外連", "爬蟲", "流量"],
    "模型": ["提示詞", "代理", "上下文", "微調", "推理", "模型"],
    "日常": ["咖啡", "通勤", "早餐", "週末", "雨天", "耳機"],
}
SINGLE = [
    "說真的{a}這件事我不想再解釋了啦。\n\n昨天又試了一次{b}，結果還是一樣。\n\n反正我就直接{c}，不囉嗦。",
    "說真的，{a}沒有你想的那麼玄。\n\n我自己的做法很簡單：先看{b}，再決定要不要碰{c}。\n\n就這樣啦。",
    "反正我就是覺得{a}被講得太複雜了。\n\n{b}跟{c}擺在一起看，答案其實很明顯。",
]
THREAD_PART = "這段我拆開講啦。說真的，{a}先放一邊，{b}也先不管，{c}才是重點，反正我就是這樣做的，你們自己看著辦，別問我為什麼啦。"
BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_posts(n=45, seed=7, with_threads=True):
    rnd = random.Random(seed)
    names = list(TOPICS)
    posts = []
    for i in range(n):
        topic = names[i % len(names)]
        a, b, c = rnd.sample(TOPICS[topic], 3)
        if with_threads and i % 5 == 4:
            parts = [THREAD_PART.format(a=a, b=b, c=c) for _ in range(3)]
            text = "\n\n".join(parts)
            ctype = "串文（3則）"
        else:
            text = rnd.choice(SINGLE).format(a=a, b=b, c=c)
            ctype = "single"
        posts.append({
            "id": f"syn{i:03d}", "text": text, "content_type": ctype, "topics": [topic],
            "created_at": (BASE + timedelta(days=i * 3)).isoformat(),
            "metrics": {"views": 100 + (i * 37) % 500, "likes": i % 7},
        })
    return posts


def write_tracker(directory, posts=None, shape="dict", **kw):
    posts = make_posts(**kw) if posts is None else posts
    body = {str(i): p for i, p in enumerate(posts)} if shape == "dict" else list(posts)
    path = Path(directory) / "threads_daily_tracker.json"
    path.write_text(json.dumps({"account": {"handle": "@syn"}, "posts": body}, ensure_ascii=False), encoding="utf-8")
    return path
