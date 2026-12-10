---
name: voice
description: "Build and inspect the author's voice model: holdout, neutral pairs, rewrite rules, mind (beliefs and judgment frames), voice card, never-list, blind judge test. 建立聲音模型、中性改寫、改寫規則、我怎麼想、語感檢查、不會這樣寫清單. Triggers: voice, brand voice, voice check, 品牌聲音, 語感, 語感分析."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /voice — voice model

Division of labour: the agent does the language work (neutral paraphrases, rewrite rules, mind), scripts count, store, validate and score (they never call a model), the author's edits teach. The key idea is contrast: each post is paired with a style-free paraphrase of the same content, and the engine learns the difference. `/draft` does the writing.

Read `knowledge/_shared/runtime.md` first. Load `knowledge/data-confidence.md` only to name the confidence tier.

## Inputs

- `threads_daily_tracker.json` (required; else `/setup`).
- `voice_authorship.json` (optional): `{"assisted_ids": [], "assisted_ranges": [["YYYY-MM-DD", "YYYY-MM-DD"]], "self_ids": []}`. Assisted posts and ranges are excluded; unknown authorship is used.
- `brand_voice.md`: user sections `## 我的補充`, `## 我不會這樣寫`; machine blocks `## 學到的偏好`, `## 改寫規則`, `## 我怎麼想` between `<!-- akb:...:start -->` / `<!-- akb:...:end -->` markers. Never edit a machine block by hand; text outside the markers is never overwritten.
- Written by this skill (user data): `voice_holdout.json`, `voice_pairs.jsonl`, `voice_rules.json`, `voice_mind.json`.

`--tracker`, `--out-dir`, `--data-root` go before the subcommand.

## Steps

1. **Holdout, then build.** `python scripts/voice.py holdout status`. If absent, `python scripts/voice.py holdout init` (once): it sets aside about 20% of posts, stratified by format and length, that no learning step ever sees, so later accuracy is measured on posts the engine did not learn from. Never `--force` without the user's consent (it invalidates every earlier number). Then `python scripts/voice.py build`; report usable / total, exclusions, confidence tier.
2. **Authorship (ask once).** If `voice_authorship.json` is missing, ask which posts or periods AI wrote or heavily rewrote; write the answer (or the empty form) under `templates/FAILSAFE.md`; rebuild.
3. **Neutral pairs.** Follow `references/pairs.md` section 1: loop `pairs todo` then `pairs add` until none remain. One LLM pass over the corpus, incremental afterwards.
4. **Rewrite rules.** `references/pairs.md` section 2: up to 12 rules with verbatim `neutral → real` fragments, stored by `python scripts/voice.py rules set --file <file>`.
5. **Mind.** Follow `references/mind.md`: beliefs, frames, tensions, boundaries, recurring targets, stored by `python scripts/voice.py mind set --file <file>`; show the result and ask what is wrong or missing.
6. **Show the voice card.** `python scripts/voice.py profile`, `rules show`, `mind show`, `pairs status`. Present in plain lines: structural moves with their base rates; distinctive wording (say whether its basis is `pairs` or the generic fallback; under 15 pairs it is generic); the rewrite rules; the mind; corpus hygiene (excluded, holdout); pair coverage. These describe the author's own posts; they are measurements, not a personality.
7. **Own the lists.** `python scripts/voice.py never` lists the never-list; save the full list with `python scripts/voice.py never --set "<item>" "<item>"`. Free text goes to `## 我的補充` with Edit under FAILSAFE. A user correction there wins over any machine block: striking a rule or mind item means quoting its name or statement in `## 我的補充`.
8. **Evaluate.** `references/evaluation.md`: `python scripts/voice.py eval` (obvious-mismatch detector only) and the blind judge test on holdout posts.

## Seed, agent bundle, patrol

Proactive use is described in `knowledge/_shared/proactive-playbook.md`.

- Under 10 usable posts: take 3 to 5 everyday messages plus answers to the five questions (`opener`, `ending`, `never_words`, `tone`, `emoji`) as `{"samples": [], "answers": {}}`, save with `python scripts/voice.py seed set --file <file>`, review with `python scripts/voice.py seed show`. It writes `voice_seed.json`; checks based on it are low confidence and the real corpus replaces it at 10 posts.
- For a personal AI agent: `python scripts/voice.py agent-pack --out voice-bundle.md` (`--format json` for programs).
- For replies to other people, `/patrol` uses `python scripts/voice.py patrol --text-file <file>`.

## Output shape

Short, user's language: corpus and holdout line, card, what the user corrected, evaluation with sample sizes and intervals, next step ("run `/draft`; paste final posts back through `/review` or `/refresh`").

## Degradations

- Fewer than 10 usable posts: `holdout init` refuses; build still runs; no corpus verdict; use the voice seed above, or `/draft` falls back to style guide and safety rules.
- Under 15 pairs: wording display is generic. 5 to 19 posts: rough card, no reliable like/unlike verdict.
- Neutral pairs skipped by the user: `/draft` works with exemplars and moves only; say rules and pair-based wording are unavailable.
- Python unavailable: say so; do not hand-write a voice description as a substitute.

## Boundaries

- Never infer "not me" from absence; only the never-list and measured data count.
- Never infer biography or private facts into rules or mind. Never copy audience data (`audience_agents.json`, `audience_labels.jsonl`) into `brand_voice.md`.
- `voice.py learn` pairs are examples, not rules; patterns need repetition.
- Everywhere except `/draft`, `brand_voice.md` is observation-only.
