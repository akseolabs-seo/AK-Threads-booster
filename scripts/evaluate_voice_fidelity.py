#!/usr/bin/env python3
"""Deterministic multi-family voice diagnostic.

This is not an authorship oracle. It checks whether a candidate is closer to a
target profile across several style families while reporting copy leakage.
"""

import argparse
import json
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from statistics import median
from typing import Any, Dict, Iterable, List

from build_voice_distillation import (
    CLAUSE_SPLIT_RE,
    EMOJI_RE,
    LATIN_TERM_RE,
    MULTI_CHAR_ENDINGS,
    STYLE_PHRASE_GROUPS,
    split_sentences,
    word_count,
)


PUNCTUATION = ("，", "。", "？", "！", "…", "：", "（", "）", ",", ".", "?", "!", ":", "(", ")")


def per_k(count: int, text: str) -> float:
    return round(count * 1000 / max(word_count(text), 1), 4)


def text_features(text: str) -> Dict[str, Dict[str, float]]:
    lowered = text.lower()
    marker_family = {
        kind: per_k(sum(lowered.count(phrase.lower()) for phrase in phrases), text)
        for kind, phrases in STYLE_PHRASE_GROUPS.items()
    }
    punctuation = {mark: per_k(text.count(mark), text) for mark in PUNCTUATION}
    clauses = [clause.strip() for clause in CLAUSE_SPLIT_RE.split(text) if clause.strip()]
    endings = {
        ending: round(sum(1 for clause in clauses if clause.endswith(ending)) / max(len(clauses), 1), 4)
        for ending in MULTI_CHAR_ENDINGS
    }
    sentences = split_sentences(text)
    sentence_lengths = [word_count(sentence) for sentence in sentences] or [0]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    line_lengths = [word_count(line) for line in lines] or [0]
    rhythm = {
        "sentence_median": float(median(sentence_lengths)),
        "line_median": float(median(line_lengths)),
        "nonempty_lines": float(len(lines)),
        "short_line_rate": round(sum(1 for length in line_lengths if length <= 18) / max(len(line_lengths), 1), 4),
        # Blank lines between paragraphs vs one-paragraph-per-line is a strong
        # visual fingerprint that sentence/line lengths alone do not capture.
        "blank_gap_rate": round(len(re.findall(r"\n\s*\n", text.strip())) / max(len(lines) - 1, 1), 4),
    }
    latin = list(LATIN_TERM_RE.finditer(text))
    code_switch = {
        "latin_rate": per_k(len(latin), text),
        "uppercase_rate": round(sum(1 for match in latin if match.group(0).isupper()) / max(len(latin), 1), 4),
        "mean_position": round(sum(match.start() / max(len(text), 1) for match in latin) / max(len(latin), 1), 4),
    }
    surface = {
        "emoji_rate": per_k(sum(len(chunk) for chunk in EMOJI_RE.findall(text)), text),
        "question_rate": per_k(text.count("?") + text.count("？"), text),
        "first_person_rate": per_k(sum(text.count(item) for item in ("我", "我們")), text),
        "second_person_rate": per_k(sum(text.count(item) for item in ("你", "你們", "大家")), text),
    }
    return {
        "discourse": marker_family,
        "punctuation": punctuation,
        "endings": endings,
        "rhythm": rhythm,
        "code_switch": code_switch,
        "surface": surface,
    }


def average_profiles(features: Iterable[Dict[str, Dict[str, float]]]) -> Dict[str, Dict[str, float]]:
    items = list(features)
    output: Dict[str, Dict[str, float]] = {}
    for family in items[0] if items else {}:
        keys = {key for item in items for key in item.get(family, {})}
        output[family] = {
            key: round(sum(item.get(family, {}).get(key, 0.0) for item in items) / len(items), 4)
            for key in keys
        }
    return output


def family_similarity(left: Dict[str, float], right: Dict[str, float]) -> float:
    keys = set(left) | set(right)
    if not keys:
        return 1.0
    distances = []
    for key in keys:
        a, b = left.get(key, 0.0), right.get(key, 0.0)
        distances.append(abs(a - b) / max(abs(a) + abs(b), 1.0))
    return round(max(0.0, 1.0 - sum(distances) / len(distances)), 4)


def copy_leakage(profile_texts: List[str], candidate: str) -> float:
    normalized = re.sub(r"\s+", "", candidate)
    return round(max((SequenceMatcher(None, re.sub(r"\s+", "", text), normalized).ratio() for text in profile_texts), default=0.0), 4)


def evaluate(profile_texts: List[str], candidate: str) -> Dict[str, Any]:
    profile = average_profiles(text_features(text) for text in profile_texts)
    candidate_features = text_features(candidate)
    family_scores = {
        family: family_similarity(profile.get(family, {}), candidate_features.get(family, {}))
        for family in profile
    }
    return {
        "family_scores": family_scores,
        "balanced_similarity": round(sum(family_scores.values()) / max(len(family_scores), 1), 4),
        "families_supporting": sum(1 for score in family_scores.values() if score >= 0.55),
        "copy_leakage": copy_leakage(profile_texts, candidate),
        "copy_leak_warning": copy_leakage(profile_texts, candidate) >= 0.6,
        "boundary": "Diagnostic only. Calibrate thresholds on consented author holdouts; do not call this proof of authorship.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="JSON with profile_texts and candidates[{id,text}]")
    parser.add_argument("--output")
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    profile = payload.get("profile_texts") or []
    results = [
        {"id": row.get("id"), **evaluate(profile, str(row.get("text") or ""))}
        for row in payload.get("candidates") or []
    ]
    report = {"results": results, "profile_count": len(profile)}
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
