---
name: voice
description: "Build and inspect the author's voice model: corpus hygiene, voice card, never-list, checker accuracy, blind reconstruction. 建立聲音模型、語感檢查、不會這樣寫清單、語料清理. Triggers: voice, brand voice, voice check, 品牌聲音, 語感, 語感分析."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /voice — voice model

Model: the author's real posts are the generator, a script is the checker, the author's edits are the teacher. There is no long descriptive profile. `/voice` builds the corpus, shows a short card, and lets the user own two lists. `/draft` does the writing.

Read `knowledge/_shared/runtime.md` first. Load `knowledge/data-confidence.md` only to name the confidence tier.

## Inputs

- `threads_daily_tracker.json` (required; if missing, send the user to `/setup`)
- `voice_authorship.json` (optional): `{"assisted_ids": ["<post id>"], "assisted_ranges": [["YYYY-MM-DD", "YYYY-MM-DD"]], "self_ids": ["<post id>"]}`. Assisted posts and ranges are excluded from the corpus; `self_ids` marks posts confirmed self-written; everything else counts as unknown authorship and is used.
- `brand_voice.md` (optional), three sections: `## 我的補充`, `## 我不會這樣寫`, `## 學到的偏好`. The last is machine-managed between `<!-- akb:learned:start -->` and `<!-- akb:learned:end -->`; never edit it by hand. A legacy file is backed up and reduced to this form on the first build, with `## Manual Refinements (user-edited)` copied verbatim into `## 我的補充`.

CLI note: `--tracker`, `--out-dir` and `--data-root` go before the subcommand; by default the tracker is searched in the working directory.

## Steps

1. **Build.** `python scripts/voice.py build`. Report: usable posts / total, what was excluded (truncated, reply-only, AI-assisted), confidence tier, checker AUC if shown.
2. **Authorship (ask once).** If `voice_authorship.json` does not exist, ask once: "Which posts or periods did AI write or heavily rewrite?" Write the answer to `voice_authorship.json` (FAILSAFE), then rebuild. If the user says none, write `{"assisted_ids": [], "assisted_ranges": [], "self_ids": []}` so the question is not repeated.
3. **Show the card.** `python scripts/voice.py profile`. Present the habit phrases, layout (line breaks, line length), sentence rhythm and clause-final habits in 6 to 10 plain lines. Say these are measurements of the author's own posts, not a personality description. Name the confidence tier; below 20 usable posts say the card is rough.
4. **Own the lists.** Show the current never-list (`python scripts/voice.py never`). Ask which phrases the user never says and what else the checker should know. Save the never-list with `python scripts/voice.py never --set "<item>" "<item>"` (this replaces the list; pass the full list). Put free-text notes in `## 我的補充` with Edit, following `templates/FAILSAFE.md`; touch nothing else in the file.
5. **Evaluate.** `python scripts/voice.py eval`. Explain in plain words: the checker was tested on this account's own posts against texts that are not the author's; AUC 0.5 means no better than chance, 1.0 means perfect separation; read the per-family numbers to say which signals carry it (layout, rhythm, punctuation, endings, foreign-phrase list). State the sample size. Never present the number as proof the drafts will pass as the author.
6. **Offer a blind reconstruction** of 2 held-out posts (needs at least 8 usable posts). Follow `references/blind-reconstruction.md`. If declined or too few posts, say so and stop.

## Output shape

Short, in the user's language: corpus line, card, lists saved, checker result with confidence, next step ("run `/draft`; paste your final posts back through `/review` or `/refresh` and the model learns from your edits").

## Degradations

- Fewer than 5 usable posts: `build` still runs; say the checker gives no verdict and `/draft` falls back to style guide plus safety rules.
- 5 to 19 posts: preliminary card, checker percentile is rough; do not state a "like / unlike" verdict as reliable.
- Script or Python unavailable: say so; do not hand-write a voice description as a substitute.

## Boundaries

- Do not infer "not me" rules from absence. Only the user's never-list and measured data count.
- Do not copy audience data (`compiled/reader_personas.*`) into `brand_voice.md`.
- Edits learned by `voice.py learn` are paired draft-to-final examples, not general rules; one edit takes effect for the next packet, patterns need repetition.
- Everywhere except `/draft`, `brand_voice.md` is observation-only.
