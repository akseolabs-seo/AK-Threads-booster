# AI-Tone Quick Card

Version: 1.0.0

Use this for `standard` runtime. Load `knowledge/ai-detection.md` only in `deep` mode or when the user asks for a sentence-level AI-tone audit.

---

## Definite AI-Tone Patterns

- Fixed phrase clusters: "not just X, but Y", "in today's world", "the key is".
- Over-balanced contrast pairs repeated across paragraphs.
- Consecutive quote-like lines with identical rhythm.
- Formal connectors stacked in casual writing: moreover, furthermore, ultimately.
- Philosophical ending that does not grow from the body.
- Abstract judgment without a concrete example.

## Possible AI-Tone Patterns

- Too many complete, polished sentences in a row.
- Repeated rhetorical questions that replace argument.
- Even paragraph lengths across the whole post.
- Emotion labels instead of felt details.
- One-sided explanation that never shows friction or constraint.
- Generic "valuable lesson" closure.

## Density Rule

- Low: 0-2 possible items, no definite pattern.
- Medium: 1 definite or 3-5 possible items.
- High: 2+ definite patterns, or the whole structure reads templated.

## Voice Whitelist (check before flagging)

A pattern is exempt only when it is a supported cross-topic voice-core habit, matching-register feature, or an explicit user note/correction in `brand_voice.md`. Raw repeated n-grams, domain vocabulary, and one high-engagement post do not create a whitelist. Source: `python scripts/voice.py profile` (habit phrases, registers) and `voice.py check`.

This especially exempts the "Possible AI-Tone Patterns" above when they are engagement-validated:

- Repeated rhetorical questions → not a flag if the user's high-engagement posts use them.
- Even paragraph lengths → not a flag if that is the user's measured rhythm.
- Philosophical ending → not a flag if the user's high-engagement closers do this.

Flag these only when they do **not** match the voice profile. When no voice profile is available, treat them as "possible" and say the whitelist could not be checked. In `/draft`, this whitelist protects the user's quirks through the AI-tone pass and the final script voice check.

## Report Discipline

Flag only materially noticeable patterns. Do not rewrite unless the user explicitly asks. Name the sentence or phrase that triggered the flag.

## Load Full AI Detection When

- The user asks to humanize/de-AI deeply.
- Output mode is `full`.
- The post is high-stakes or unusually polished.
- Quick card produces a Medium/High density call and needs sentence-level support.

## reason + strip_when

Reason: Most AI-tone checks only need a compact trigger list; the full file is too expensive for default runs.

Strip when: AI-tone detection moves to a separate evaluator or retrieval can fetch exact trigger sections cheaply.
