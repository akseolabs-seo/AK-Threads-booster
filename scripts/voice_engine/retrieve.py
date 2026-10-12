"""Exemplar retrieval: rank the author's own posts by usefulness for THIS brief."""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from . import features as F
from .corpus import length_bucket
from .profile import MIN_REGISTER_POSTS, VoiceModel

try:
    from _atomic import parse_iso_or_min  # type: ignore
except ModuleNotFoundError:
    from scripts._atomic import parse_iso_or_min  # type: ignore

W_TOPIC, W_REGISTER, W_RECENCY, W_ENGAGEMENT = 0.55, 0.25, 0.15, 0.03
MMR_LAMBDA = 0.75
RECENCY_HALF_LIFE_DAYS = 240.0
THREAD_BRIEF_RE = re.compile(r"串文|thread|多則|多篇", re.I)
SINGLE_BRIEF_RE = re.compile(r"單篇|單則|single|短文", re.I)


def normalize_length(length: Any) -> Optional[str]:
    if length is None or length == "":
        return None
    if isinstance(length, (int, float)):
        return length_bucket(int(length))
    s = str(length).strip().lower()
    if s in ("short", "medium", "long"):
        return s
    if s.isdigit():
        return length_bucket(int(s))
    return {"短": "short", "中": "medium", "長": "long"}.get(s)


def infer_brief_format(brief: str, fmt: Optional[str]) -> Optional[str]:
    if fmt in ("single", "thread"):
        return fmt
    if fmt in ("單篇",):
        return "single"
    if fmt in ("串文",):
        return "thread"
    if THREAD_BRIEF_RE.search(brief or ""):
        return "thread"
    if SINGLE_BRIEF_RE.search(brief or ""):
        return "single"
    return None


class _Vectors:
    def __init__(self, texts: Sequence[str]) -> None:
        self.grams = [F.tfidf_grams(t) for t in texts]
        df: Counter = Counter()
        for g in self.grams:
            df.update(g.keys())
        n = len(texts)
        self.idf = {k: math.log((n + 1.0) / (v + 1.0)) + 1.0 for k, v in df.items()}
        self.n = n
        self.vecs = [self._vec(g) for g in self.grams]

    def _vec(self, grams: Counter) -> Dict[str, float]:
        v = {k: (1.0 + math.log(c)) * self.idf.get(k, math.log(self.n + 1.0) + 1.0) for k, c in grams.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {k: x / norm for k, x in v.items()}

    def query(self, text: str) -> Dict[str, float]:
        return self._vec(F.tfidf_grams(text))


def cosine(a: Dict[str, float], b: Dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(k, 0.0) for k, x in a.items())


def rank_exemplars(posts: Sequence[Dict[str, Any]], brief: str, fmt: Optional[str] = None,
                   length: Any = None, k: int = 4, max_chars: int = 6000,
                   now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    if not posts or k <= 0:
        return []
    now = now or datetime.now(timezone.utc)
    want_fmt = infer_brief_format(brief, fmt)
    want_len = normalize_length(length)
    vecs = _Vectors([p["text"] for p in posts])
    q = vecs.query(brief or "")
    topic = [cosine(q, v) for v in vecs.vecs]
    top = max(topic) or 0.0
    topic_n = [t / top if top > 0 else 0.0 for t in topic]
    eng_sorted = sorted(p.get("engagement", 0) for p in posts)

    def eng_rank(x: float) -> float:
        import bisect
        return bisect.bisect_right(eng_sorted, x) / len(eng_sorted)

    # an explicitly requested format matters as much as topic: a thread brief needs thread exemplars
    w_topic, w_reg = (0.40, 0.40) if (want_fmt or want_len) else (W_TOPIC, W_REGISTER)
    rel: List[float] = []
    parts_why: List[List[str]] = []
    for i, p in enumerate(posts):
        reg = 0.0
        why: List[str] = []
        if want_fmt is None:
            reg += 0.3
        elif p["format"] == want_fmt:
            reg += 0.6
            why.append("同為串文" if want_fmt == "thread" else "同為單篇")
        if want_len is None:
            reg += 0.2
        elif p["length"] == want_len:
            reg += 0.4
            why.append("長度相近")
        age = (now - parse_iso_or_min(p.get("created_at"))).total_seconds() / 86400.0 if p.get("created_at") else 9999.0
        rec = math.exp(-math.log(2) * max(0.0, age) / RECENCY_HALF_LIFE_DAYS)
        if topic[i] > 0.02 and topic_n[i] >= 0.5:
            why.insert(0, f"主題相近 ({topic[i]:.2f})")
        if rec >= 0.7:
            why.append(f"近期 ({int(age)} 天前)")
        rel.append(w_topic * topic_n[i] + w_reg * reg + W_RECENCY * rec + W_ENGAGEMENT * eng_rank(p.get("engagement", 0)))
        parts_why.append(why)

    chosen: List[int] = []
    used = 0
    remaining = list(range(len(posts)))
    while remaining and len(chosen) < k:
        best, best_val = None, -1e9
        for i in remaining:
            div = max((cosine(vecs.vecs[i], vecs.vecs[j]) for j in chosen), default=0.0)
            val = MMR_LAMBDA * rel[i] - (1 - MMR_LAMBDA) * div
            if val > best_val:
                best, best_val = i, val
        remaining.remove(best)
        size = len(posts[best]["text"])
        if chosen and used + size > max_chars:
            continue
        chosen.append(best)
        used += size
    out = []
    for i in chosen:
        p = posts[i]
        out.append({
            "id": p["id"],
            "text": p["text"],  # verbatim, line breaks preserved
            "why": "；".join(parts_why[i]) or "整體語感代表",
            "created_at": p.get("created_at"),
            "format": p["format"],
            "score": round(rel[i], 4),
        })
    return out


def voice_checklist(card: Dict[str, Any], habits: Sequence[str]) -> List[str]:
    if not card or not card.get("n_posts"):
        return []
    L, lay, sen = card["length_chars"], card["layout"], card["sentence"]
    lines = [
        f"字數通常 {int(L['p25'])}–{int(L['p75'])} 字（中位數 {int(L['p50'])}）",
        f"版面：{'、'.join(f'{k} {v}' for k, v in lay['styles'].items())}；每行約 {lay['median_line_chars']} 字，空行比例 {lay['blank_gap_rate']}",
        f"句長中位數 {sen['median_chars']} 字，P90 約 {sen['p90_chars']} 字",
    ]
    if card.get("clause_finals"):
        lines.append("句尾常落在：" + "、".join(f"{x['char']}({int(x['share'] * 100)}%)" for x in card["clause_finals"][:6]))
    if card.get("terminators"):
        lines.append("句子收尾：" + "、".join(f"{x['mark']}({int(x['share'] * 100)}%)" for x in card["terminators"][:4]))
    if habits:
        lines.append("慣用語（從資料量出，不是名單）：" + "、".join(habits[:10]))
    return lines


def pick_card(model: VoiceModel, fmt: Optional[str], length: Optional[str]) -> Dict[str, Any]:
    keys = []
    if fmt and length:
        keys.append(f"{fmt}|{length}|*")
    if fmt:
        keys.append(f"{fmt}|*|*")
    keys.append("*|*|*")
    for key in keys:
        n = len(model._register_index.get(key, [])) if key != "*|*|*" else model.n
        if n >= MIN_REGISTER_POSTS or key == "*|*|*":
            return model.card(key)
    return model.card("*|*|*")


def _fence(text: str) -> str:
    longest = max((len(m.group()) for m in re.finditer(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


def render_markdown(exemplars: Sequence[Dict[str, Any]], checklist: Sequence[str], never: Sequence[str],
                    learned: Sequence[str], confidence: str, pairs: Optional[Sequence[Dict[str, Any]]] = None,
                    skeleton: Optional[Dict[str, Any]] = None, move_plan: Optional[Sequence[Dict[str, Any]]] = None,
                    rules: Optional[Sequence[Dict[str, Any]]] = None, mind: Optional[Sequence[Dict[str, Any]]] = None,
                    vocab: Optional[Sequence[str]] = None) -> str:
    out: List[str] = [f"# 聲音封包（confidence: {confidence}）", ""]
    paired = {p["id"]: p for p in pairs or []}
    if exemplars:
        out.append(f"## 範例貼文（{len(exemplars)} 篇，原文逐字、保留換行）")
        for n, ex in enumerate(exemplars, 1):
            out.append(f"### {n}. `{ex['id']}` · {ex['why']}")
            pr = paired.get(ex["id"])
            if pr:
                f1 = _fence(pr["neutral"])
                out += ["平淡版（同樣內容，去掉個人風格）：", f1 + "text", pr["neutral"], f1, "→ 你的原文："]
            fence = _fence(ex["text"])
            out += [fence + "text", ex["text"], fence, ""]
    else:
        out += ["## 範例貼文", "（語料不足，沒有可用範例）", ""]
    if move_plan:
        head = "## 結構計畫（照這篇範例的骨架走，不是照主題）"
        out.append(head)
        if skeleton:
            out.append(f"骨架取自 `{skeleton['id']}`：{skeleton.get('why', '')}")
        out += [f"{i}. {m['text']}" for i, m in enumerate(move_plan, 1)] + [""]
    if rules:
        out.append("## 改寫規則（把平淡的寫法改成你的寫法）")
        for r in rules:
            out.append(f"- **{r['name']}**：{r['description']}")
            for ex in (r.get("examples") or [])[:2]:
                out.append(f"  - 平淡：{ex['neutral']} → 你的：{ex['real']}")
        out.append("")
    if mind:
        out.append("## 我怎麼想（定立場用；不能蓋過事實或使用者指定的角度）")
        for m in mind:
            flag = "（暫定）" if m.get("tentative") else ""
            out.append(f"- [{m['kind_name']}] {m['statement']}{flag}")
        out.append("")
    if vocab:
        out += ["## 你的用字傾向（跟去掉風格的版本相比更常出現）", "、".join(vocab), ""]
    if checklist:
        out += ["## 語感檢查表（核對用，不是生成指令）"] + [f"- {x}" for x in checklist] + [""]
    if never:
        out += ["## 我不會這樣寫"] + [f"- {x}" for x in never] + [""]
    if learned:
        out += ["## 學到的偏好"] + [x if x.startswith("- ") else f"- {x}" for x in learned] + [""]
    return "\n".join(out).rstrip() + "\n"
