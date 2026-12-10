"""Owner Voice Bundle: one compact file a personal AI agent can read to write like the owner.

Content comes only from the owner's own files (pairs, rules, mind, never-list, notes, profile,
seed); nothing is invented.  Rendered as Markdown or JSON.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from . import mind as MI, moves as MV, pairs as P, retrieve as R, rules as RU, seed as SD

MAX_PAIRS = 12
MAX_EXEMPLARS = 8
MAX_REPLIES = 6
DEFAULT_MAX_CHARS = 12000

LAYOUT_LABELS = {
    "dense": "一段一行、不空行（dense）",
    "airy": "空行分段（airy）",
    "list": "清單條列型（list）",
    "line_is_paragraph": "一段一行、不空行（line_is_paragraph）",
    "blank_line_paragraphs": "空行分段（blank_line_paragraphs）",
    "mixed": "混合換行（mixed）",
    "single_line": "單行短文（single_line）",
}

GUARDRAILS = [
    "寫作時模仿下面的口氣、改寫規則逐字範例與排版契約，不要搬字照抄任何一篇原文。",
    "海巡或回覆留言時，優先模仿「我的真實回覆範例」的短促口吻，不要用長文腔寫回覆。",
    "不要捏造事實：沒有出現在使用者訊息或本檔的經歷、數據、客戶案例，一律不寫；缺素材就留 [請補：……] 槽位或反問。",
    "只產出草稿，預設不代發、不按讚、不留言、不改任何資料檔；要發由本人自己發。",
    "長度守 500 字（串文每段 500 字）；正文不放外部連結，改放第一則留言或最後一串；最多一個 Topic Tag。",
    "海巡回覆（/patrol）：先確認目標貼文在本人領域內；寫有觀點＋第一手案例的長回覆，禁止「推／同意／學習了」。",
    "能執行指令時，交付前跑 `python scripts/post_checks.py --draft-file <檔> --json`（回覆加 `--reply`）。",
]


def extract_reply_samples(raw_tracker: Any, limit: int = MAX_REPLIES) -> List[Dict[str, str]]:
    """Collect recent substantive owner replies from ``my_replies[]`` for reply/patrol voice imitation."""
    raw_posts = raw_tracker.get("posts", []) if isinstance(raw_tracker, dict) else raw_tracker
    if isinstance(raw_posts, dict):
        posts = list(raw_posts.values())
    elif isinstance(raw_posts, list):
        posts = raw_posts
    else:
        posts = []
    collected: List[Dict[str, str]] = []
    seen = set()
    ordered = sorted((p for p in posts if isinstance(p, dict)), key=lambda p: str(p.get("created_at") or ""), reverse=True)
    for p in ordered:
        replies = p.get("my_replies")
        if not isinstance(replies, list):
            continue
        for r in replies:
            if isinstance(r, str):
                text, ctx = r.strip(), ""
            elif isinstance(r, dict):
                text = str(r.get("my_reply") or r.get("text") or r.get("reply") or "").strip()
                ctx = str(r.get("context") or r.get("reply_to") or "").strip()[:80]
            else:
                continue
            if len(text) < 20 or len(text) > 350 or text in seen:
                continue
            seen.add(text)
            collected.append({"text": text, "context": ctx})
            if len(collected) >= limit:
                return collected
    return collected


def top_moves(profile: Dict[str, Any], limit: int = 6) -> List[str]:
    mprof = profile.get("moves") or {}
    overall = (mprof.get("registers") or {}).get("*|*|*") or {}
    rates = overall.get("rates") or {}
    names = {mid: name for mid, name, _ in MV.MOVES}
    ranked = sorted(((float(r), mid) for mid, r in rates.items() if float(r) >= 0.25 and mid in names), reverse=True)
    return [f"{names[mid]}（約 {int(round(r * 100))}% 貼文）" for r, mid in ranked[:limit]]


def pick_pairs(model, data_root, limit: int = MAX_PAIRS) -> List[Dict[str, str]]:
    have = P.current(data_root, model.posts)
    posts = sorted((p for p in model.posts if p["id"] in have), key=lambda p: str(p.get("created_at") or ""), reverse=True)
    buckets: Dict[tuple, List[Dict[str, Any]]] = {}
    for p in posts:
        buckets.setdefault((p.get("format"), p.get("length")), []).append(p)
    queues, out = list(buckets.values()), []
    while queues and len(out) < limit:
        for q in list(queues):
            if not q:
                queues.remove(q)
                continue
            p = q.pop(0)
            out.append({"id": p["id"], "neutral": have[p["id"]]["neutral"], "real": p["text"]})
            if len(out) >= limit:
                break
    return out


def collect(model, profile: Dict[str, Any], voice: Dict[str, Any], seed: Optional[Dict[str, Any]], data_root,
            handle: str = "", raw_tracker: Any = None) -> Dict[str, Any]:
    n = len(model.posts) if model else 0
    pairs = pick_pairs(model, data_root) if model else []
    exemplars = []
    if model and n and not pairs:
        exemplars = [e["text"] for e in R.rank_exemplars(model.posts, "", None, None, k=MAX_EXEMPLARS, max_chars=6000)]
    card = (profile.get("summary") or {}).get("overall") or {}
    disp = profile.get("habit_display") or []
    if profile.get("habit_display_basis") == "pairs":
        disp = [h for h in disp if h.get("supported") and h.get("z", 0) > 0] or disp
    habits = [h["phrase"] for h in disp[:15]]
    vocab = [v["term"] for v in (profile.get("distinct_vocab") or [])[:15]]
    never = list(voice.get("never") or [])
    never += [x for x in ((seed or {}).get("never") or []) if x not in never]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "handle": handle, "basis": "corpus" if n >= SD.MIN_CORPUS else "seed" if seed else "corpus",
        "posts_count": n, "confidence": profile.get("confidence", "none"),
        "fingerprint": fingerprint(card, habits, vocab),
        "moves": top_moves(profile),
        "reply_samples": extract_reply_samples(raw_tracker),
        "never": never, "learned": voice.get("learned") or [], "notes": voice.get("notes") or "",
        "rules": RU.active(data_root), "mind": MI.active(data_root), "pairs": pairs, "exemplars": exemplars,
        "seed": seed if (seed and n < SD.MIN_CORPUS) else None, "guardrails": GUARDRAILS,
    }


def fingerprint(card: Dict[str, Any], habits: Sequence[str], vocab: Sequence[str] = ()) -> List[str]:
    out: List[str] = []
    length, layout, sentence = card.get("length_chars") or {}, card.get("layout") or {}, card.get("sentence") or {}
    if length:
        out.append(f"貼文長度中位 {int(length.get('p50', 0))} 字（中間一半 {int(length.get('p25', 0))}–{int(length.get('p75', 0))}）")
    styles = layout.get("styles") or {}
    if styles:
        dominant = max(styles.items(), key=lambda kv: kv[1])[0]
        gap = layout.get("blank_gap_rate")
        gap_note = f"，空行率中位 {gap}" if gap is not None else ""
        out.append(f"排版契約：{LAYOUT_LABELS.get(dominant, dominant)}{gap_note}")
    if layout.get("median_lines") is not None:
        out.append(f"版面中位 {layout['median_lines']} 行，每行約 {int(layout.get('median_line_chars') or 0)} 字")
    if sentence:
        out.append(f"句子中位 {int(sentence.get('median_chars', 0))} 字，九成不超過 {int(sentence.get('p90_chars', 0))} 字")
    if card.get("punctuation"):
        out.append("每百字標點：" + "　".join(f"{x['char']}{x['per_100']}" for x in card["punctuation"][:6]))
    if card.get("emoji_per_100") is not None:
        out.append(f"每百字表情符號 {card['emoji_per_100']} 個")
    if habits:
        out.append("常用語：" + "、".join(habits))
    if vocab:
        out.append("高辨識詞彙：" + "、".join(vocab))
    return out


def render_markdown(b: Dict[str, Any], max_chars: int = DEFAULT_MAX_CHARS) -> str:
    handle = f" @{b['handle'].lstrip('@')}" if b["handle"] else ""
    head = [f"# Owner Voice Bundle{handle}", "",
            f"產生時間 {b['generated_at']}；依據：{b['basis']}（可用貼文 {b['posts_count']} 篇，信心 {b['confidence']}）。", "",
            "## 使用規則"] + [f"- {g}" for g in b["guardrails"]]
    sections: List[List[str]] = []

    def add(title: str, lines: Sequence[str]) -> None:
        if lines:
            sections.append(["", f"## {title}"] + list(lines))

    add("版面與用語指紋", [f"- {x}" for x in b["fingerprint"]])
    add("常用結構動作（文章骨架）", [f"- {x}" for x in (b.get("moves") or [])])
    add("不會這樣寫（出現即重寫）", [f"- {x}" for x in b["never"]] + [x for x in b["learned"]])
    add("我的補充", b["notes"].splitlines())
    rule_lines: List[str] = []
    for r in b["rules"]:
        rule_lines.append(f"- **{r.get('name', '')}**：{r.get('description', '')}")
        for ex in (r.get("examples") or [])[:2]:
            n_txt = str(ex.get("neutral") or "").replace("\n", " ⏎ ")
            r_txt = str(ex.get("real") or "").replace("\n", " ⏎ ")
            if n_txt and r_txt:
                rule_lines.append(f"  - 平淡：{n_txt} → 原文：{r_txt}")
    add("改寫規則（從平淡版到我的版本）", rule_lines)
    mind_lines: List[str] = []
    for kind, title in MI.KINDS.items():
        items = (b["mind"] or {}).get(kind) or []
        if items:
            mind_lines.append(f"### {title}")
            mind_lines += [f"- {i.get('statement', '')}" for i in items]
    add("我怎麼想", mind_lines)
    reply_lines: List[str] = []
    for rs in (b.get("reply_samples") or []):
        prefix = f"（回覆：{rs['context']}）" if rs.get("context") else ""
        reply_lines.append(f"- {prefix}{rs['text']}")
    add("我的真實回覆範例（海巡／留言請模仿這種口氣）", reply_lines)
    if b["seed"]:
        add("聲音種子（貼文太少時的替身，低信心）", [f"- {r}" for r in b["seed"]["rules"]]
            + [f"> {s}" for s in b["seed"]["samples"]])
    body = head + [line for s in sections for line in s]
    used = sum(len(x) + 1 for x in body)
    tail: List[str] = []
    blocks = [(f"平淡版 → 原文", [f"平淡版：{x['neutral']}", "原文：", x["real"], "---"]) for x in b["pairs"]]
    if not blocks:
        blocks = [("代表貼文（模仿口氣，別照抄）", [t, "---"]) for t in b["exemplars"]]
    for i, (title, lines) in enumerate(blocks):
        chunk = (["", f"## {title}"] if i == 0 else []) + lines
        size = sum(len(x) + 1 for x in chunk)
        if i and used + size > max_chars:
            break
        tail += chunk
        used += size
    return "\n".join(body + tail) + "\n"
