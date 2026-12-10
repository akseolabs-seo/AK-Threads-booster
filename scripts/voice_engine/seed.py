"""Voice seed: a voice check for people who have fewer than ``MIN_CORPUS`` usable posts.

The owner pastes 3-5 everyday messages and answers five questions; the rules are derived
deterministically (no LLM).  Stored as ``voice_seed.json`` in the data root.  A seed is a thin
stand-in, never a substitute for the corpus: results carry ``basis: "seed"`` and low confidence,
and once the corpus has ``MIN_CORPUS`` usable posts it takes over.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from . import _io
from ._bundled import AI_TELL_PATTERNS, AI_TELL_PHRASES
from .check import find_phrase_hits

SEED_FILE = "voice_seed.json"
MIN_CORPUS = 10
MIN_SAMPLES, MAX_SAMPLES = 3, 5
MAX_SAMPLE_CHARS = 600
QUESTIONS = [
    {"id": "opener", "q": "你講事情通常怎麼開頭？（例如：直接講結論、先丟問題、先講故事）"},
    {"id": "ending", "q": "句尾常用什麼語助詞或收尾？（例如：啦、喔、欸、就這樣）"},
    {"id": "never_words", "q": "你絕對不會講的詞或句型？用頓號或逗號分開"},
    {"id": "tone", "q": "你的語氣像什麼？（例如：直接、愛吐槽、溫和、很口語）"},
    {"id": "emoji", "q": "你會用表情符號嗎？（會／偶爾／不用）"},
]
ENDING_PARTICLES = "啦喔吧欸耶嘛囉哦呢啊唷齁"
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿]")
_SPLIT_RE = re.compile(r"[、,，/／;；\n]+")


def path(data_root) -> Path:
    return Path(data_root) / SEED_FILE


def load(data_root) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path(data_root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("samples") else None


def derive(samples: Sequence[str], answers: Dict[str, str]) -> Dict[str, Any]:
    sentences = [s.strip() for t in samples for s in re.split(r"[。！？!?\n]+", t) if s.strip()]
    joined = "\n".join(samples)
    finals = [s[-1] for s in sentences]
    endings = sorted({c for c in finals if c in ENDING_PARTICLES} | {c for c in (answers.get("ending") or "") if c in ENDING_PARTICLES})
    never = [w.strip() for w in _SPLIT_RE.split(answers.get("never_words") or "") if w.strip()]
    emoji_answer = (answers.get("emoji") or "").strip()
    if any(k in emoji_answer for k in ("不", "沒", "少用", "無")):
        uses_emoji = False
    elif any(k in emoji_answer for k in ("會", "偶爾", "常", "有")):
        uses_emoji = True
    else:
        uses_emoji = bool(EMOJI_RE.search(joined))
    has_multiline = any("\n" in s for s in samples)
    has_blank_gap = any("\n\n" in s for s in samples)
    rules = []
    if sentences:
        med = sorted(len(s) for s in sentences)[len(sentences) // 2]
        pace = "偏短" if med < 18 else "中等" if med <= 35 else "偏長"
        rules.append(f"句子長度{pace}，中位約 {med} 字")
    if has_multiline:
        rules.append("習慣空行分段" if has_blank_gap else "習慣一段一行、不空行")
    if endings:
        rules.append("句尾常用：" + "、".join(endings))
    if "！" not in joined and "!" not in joined:
        rules.append("不用驚嘆號")
    if not uses_emoji:
        rules.append("不用表情符號")
    if (answers.get("opener") or "").strip():
        rules.append("開頭習慣：" + answers["opener"].strip())
    if (answers.get("tone") or "").strip():
        rules.append("語氣：" + answers["tone"].strip())
    return {"never": never, "endings": endings, "uses_emoji": uses_emoji,
            "uses_exclaim": "！" in joined or "!" in joined, "rules": rules}


def validate(data: Any) -> List[str]:
    if not isinstance(data, dict):
        return ["seed must be a JSON object with 'samples' and 'answers'"]
    samples = data.get("samples")
    if not isinstance(samples, list) or not all(isinstance(s, str) for s in samples):
        return ["'samples' must be a list of strings"]
    clean = [s.strip() for s in samples if s.strip()]
    errors = []
    if not MIN_SAMPLES <= len(clean) <= MAX_SAMPLES:
        errors.append(f"請給 {MIN_SAMPLES}-{MAX_SAMPLES} 段日常訊息（目前 {len(clean)} 段）")
    if any(len(s) > MAX_SAMPLE_CHARS for s in clean):
        errors.append(f"每段最多 {MAX_SAMPLE_CHARS} 字")
    answers = data.get("answers", {})
    if not isinstance(answers, dict) or not all(isinstance(v, str) and len(v) <= 300 for v in answers.values()):
        errors.append("'answers' must map question ids to short strings")
    return errors


def save(data_root, data: Any) -> Dict[str, Any]:
    errors = validate(data)
    if errors:
        return {"ok": False, "errors": errors}
    samples = [s.strip() for s in data["samples"] if s.strip()]
    answers = {q["id"]: str(data.get("answers", {}).get(q["id"], "")).strip() for q in QUESTIONS}
    seed = {"samples": samples, "answers": answers, **derive(samples, answers),
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    Path(data_root).mkdir(parents=True, exist_ok=True)
    _io.atomic_write_json(path(data_root), seed, backup=True)
    return {"ok": True, "seed": seed}


def check(seed: Dict[str, Any], text: str, never_extra: Sequence[str] = ()) -> Dict[str, Any]:
    """Same result shape as the corpus checker, so every consumer can read it."""
    flags: List[Dict[str, Any]] = []
    never = list(seed.get("never") or []) + [x for x in never_extra if x not in (seed.get("never") or [])]
    flags += find_phrase_hits(text, never, "never", "「{item}」在你說過不會講的清單", "high")
    joined_samples = "\n".join(seed.get("samples") or [])
    for pid, pattern, message, severity in AI_TELL_PATTERNS:
        if re.search(pattern, joined_samples):
            continue
        for m in list(re.finditer(pattern, text))[:2]:
            flags.append({"kind": "ai_tell", "message": message, "span": [m.start(), m.end()], "severity": severity})
    flags += find_phrase_hits(text, [p for p in AI_TELL_PHRASES if p not in joined_samples],
                              "ai_tell", "AI 味常見用語「{item}」", "medium", limit=1)
    if not seed.get("uses_exclaim"):
        m = re.search("[！!]", text)
        if m:
            flags.append({"kind": "punctuation", "message": "你的日常訊息裡沒有驚嘆號", "span": [m.start(), m.end()], "severity": "low"})
    if not seed.get("uses_emoji"):
        m = EMOJI_RE.search(text)
        if m:
            flags.append({"kind": "emoji", "message": "你說你不太用表情符號", "span": [m.start(), m.end()], "severity": "low"})
    weight = {"high": 0.3, "medium": 0.15, "low": 0.07}
    score = max(0.0, 0.8 - sum(weight.get(f["severity"], 0.07) for f in flags))
    verdict = "like" if score >= 0.7 and not any(f["severity"] == "high" for f in flags) else "mixed" if score >= 0.4 else "unlike"
    return {"basis": "seed", "verdict": verdict, "score": round(score, 2), "percentile": None, "confidence": "low",
            "flags": flags, "copy_leak": {"max_ratio": 0.0, "post_id": None}, "metrics": {}, "moves": {}}
