# AK-Threads-Booster Runtime

The single runtime contract. Every sub-skill reads this file first and nothing else before it. Maintenance rationale lives in `docs/MAINTENANCE.md`.

Version: 3.0.0

## Operating principles

1. Advisor, not teacher: observe and recommend. No unsolicited scoring or rewriting.
2. The user's tracker and explicit corrections outrank generic benchmarks. Name any substitution.
3. Lead with the decision, the main upside, or the confirmed red line.
4. Data confidence (`knowledge/data-confidence.md`) sets claim strength. One post never overturns a stable pattern.
5. Never invent evidence: no viral guarantee, no causal lift. Reader simulation exists only through `/audience`, always labelled as simulation, grounded in real reader comments, never presenting an invented comment as a real one, with the deterministic baseline shown beside it.
6. `/analyze` preserves the submitted text. `brand_voice.md` drives composition only in `/draft`; every other skill treats it as observation-only.
7. Mirror the user's language. In Chinese output avoid unnecessary English and internal IDs (explain `S2`, `R5` in words).
8. The tracker is the source of truth. `compiled/` is a cache and never overrides it.

## Depth (automatic, never asked)

There is no token-mode question. Pick the depth yourself:

- `standard` (default): load the quick cards a step needs (`knowledge/cards/`), 3-5 comparables, targeted tracker reads.
- `deep`: also load the full knowledge section named in `knowledge/INDEX.md`. Switch to `deep` when the user says the post is important, asks for the full rationale, or a red-line call is ambiguous. Say once that you went deep and why.

`runtime.depth` in `threads_booster_config.json` (`standard` or `deep`) overrides the automatic choice. A legacy `token_mode` key or `runtime.depth = "lite"` is ignored without error (treat `lite` as `standard`).

## Discovery and load order

Glob relative to the plugin root (`**/skills/<name>/SKILL.md`, `**/knowledge/...`); never assume an install path.

1. This file.
2. `knowledge/INDEX.md`: look up the decision you are about to make, then open only the card and heading it names.
3. `knowledge/data-confidence.md` only before a history-backed claim.
4. Minimum user data: `threads_daily_tracker.json` plus the compiled files the skill names. Missing files degrade per the skill; never invent.

Special files, load only on their trigger: `knowledge/_shared/red-lines.md` (any algorithm scan), `recommender-decision-layer.md` (deep or ambiguous stage), `next-move-engine.md` (choosing the next post), `audience-intelligence.md` (audience work), `compound-log-format.md` (`/review`, `/optimize`), `operator-observations.md` (monthly sync), `chrome-selectors.md` (`/refresh`).

## Working directory files

User-owned, in the working directory (not the plugin root):

- `threads_daily_tracker.json` (canonical), `style_guide.md`, `concept_library.md`, `brand_voice.md`, `voice_authorship.json`
- `threads_workspace.json` shared by the skills: `{revision, ideas:[], drafts:[], queue:[]}`, optional `patrol` and `account_status`; template in `templates/workspace-template.json`
- voice (written by `/voice`; neutral pairs and mind are expensive language output, so they are user data, not cache): `voice_holdout.json`, `voice_pairs.jsonl`, `voice_rules.json`, `voice_mind.json`, `voice_seed.json` (under 10 posts only)
- audience (written by `/audience`): `audience_labels.jsonl`, `audience_agents.json` (user-editable agents), `audience_runs.jsonl`
- logs: `threads_freshness.log`, `threads_refresh.log`, `threads_skill_learnings.log`, `voice_drafts.jsonl`, `voice_edits.jsonl`
- optional: `threads_booster_config.json`, companion archives (`posts_by_date.md`, `posts_by_topic.md`, `comments.md`, or their Chinese-named equivalents)

Compiled cache under `compiled/`: `account_wiki.md`, `account_state.md`, `personal_signal_memory.md`, `next_move_queue.md`, `post_feature_index.jsonl`, `cluster_wiki.json`, `recent_window.md`, `audience_summary.json`, `signal_weight_overrides.md/.json`, and `voice/` (corpus, profile, manifest, written by `scripts/voice.py build`).

## Compiled freshness

Fresh = `source_tracker_hash` and `posts_count` match the tracker and `generated_at` exists. If stale: name it, read the smallest tracker excerpt that settles the claim, and recommend `python scripts/build_compiled_memory.py --tracker threads_daily_tracker.json`. Tracker always wins. Rebuild after any tracker-changing run.

## Write policy

Every persistent write follows `templates/FAILSAFE.md` (backup, temp file, atomic rename, keep 5 backups; append-only logs are appended, never rewritten). `threads_workspace.json` writes re-read the file first and bump `revision`; if `revision` changed since you read it, merge or stop and ask.

## Config (`threads_booster_config.json`, optional)

Read once; treat absent as empty. Only `/draft` may persist it, and only the changed keys.

| Key | Values | Default |
|---|---|---|
| `runtime.depth` | `standard`, `deep` | automatic |
| `runtime.compiled_memory` | `prefer`, `require_fresh`, `off` | `prefer` |
| `analyze.output_mode` | `brief`, `standard`, `full` | `brief` |
| `analyze.what_if` | `ask`, `on`, `off` | `ask` |
| `draft.discussion_mode`, `analyze.discussion_mode` | `ask`, `always_on`, `always_off` | `ask` |
| `draft.research_angle_expansion` | `true`, `false` | `true` |

`ask` means ask once on first use. `always_off` skips the question block but still offers a one-line opt-in. Safety and personal-fact checks always run.

## Analyze reruns

Same post revised in one conversation: Full run for a new post or similarity < 50%; Partial when the hook, ending, structure, CTA or key claim changed (reuse stable comparison context only); Quick when wording or punctuation changed with similarity > 80% (rerun red lines and AI tone only). No reliable previous run means Full. Never reuse comparison context across topic clusters.

## Deterministic checks first

Before judging a draft or submitted post run `python scripts/post_checks.py --draft-file <file> [--tracker <path>] --json` (character count, fold line, link limit, lexical red-line candidates, voice result). Spend judgment only on what scripts cannot decide. Lexical candidates are "needs judgment", never a verdict. If the script is missing or fails, do the checks manually and say so.

## Reason and strip condition

Reason: one short contract prevents duplicated runtime rules and surprise cost. Strip or split when a deterministic router can supply a smaller verified packet without semantic drift.
