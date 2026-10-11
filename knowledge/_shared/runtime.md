# AK-Threads-Booster Runtime

Canonical runtime contract. Every analytical sub-skill reads this first. Maintenance rationale lives in `docs/MAINTENANCE.md`.

Version: 2.5.0

## Operating rules

1. Consultant, not teacher: observe and recommend; no unsolicited rewrite or scoring.
2. User tracker and explicit corrections outrank generic benchmarks. Name substitutions.
3. Put the decision, main upside, or confirmed red line first.
4. Data confidence controls claim strength; one post never overturns a stable pattern.
5. `/analyze` preserves submitted text. `brand_voice.md` composes only in `/draft`; elsewhere it is observation-only.
6. Mirror the user's language. Chinese output avoids unnecessary English/internal IDs.
7. Tracker is source truth. Compiled files are indexes/caches and never override it.

## Token gate — resolve before other knowledge or user data

Read `threads_booster_config.json` (empty if absent). If `runtime.token_mode` is absent or `ask` in an interactive run, ask once:

- 低 token：快、省量，適合日常；compiled-first，最多 3 個 comparables，brief output，有歧義才升級。
- 高 token：讀完整知識與較深歷史，適合重要貼文；較慢、較耗量。

Mappings:

| Choice | depth | compiled_memory | analyze.output_mode |
|---|---|---|---|
| low / 低 token | `lite` | `prefer` | `brief` |
| high / 高 token | `deep` | `off` | `full` |

Low choice sets `runtime.depth = "lite"`; high choice sets `runtime.depth = "deep"`.

Headless/no-question runs default low. Only `/draft` may persist config; it writes only changed keys and preserves the rest.

Config defaults: `token_mode=ask`, `depth=lite` after a low choice, `compiled_memory=prefer`, `*.discussion_mode=ask`, `draft.research_angle_expansion=true`, `analyze.output_mode=brief`, `analyze.what_if=ask`.

Valid depth: `lite|standard|deep`. Valid compiled mode: `prefer|require_fresh|off`. Valid discussion mode: `ask|always_on|always_off`.

- `lite`: compiled-first; load each quick card only at its step; max 3 comparables; full knowledge only for ambiguity/red line.
- `standard`: quick cards, 3–5 comparables, targeted tracker proof.
- `deep`: full relevant knowledge and tracker context.

Discussion mode: `ask` asks on first invocation; `always_on` runs the skill's question block; `always_off` skips it but offers one-line opt-in. Safety/personal-fact checks always run.

## Discovery and load order

Glob relative to plugin root; never assume an install path.

1. This file and token gate.
2. Freshness-check compiled memory if enabled.
3. In lite/standard, load only needed cards from `knowledge/cards/`; include `recommender-card.md` whenever the route makes an algorithm, distribution, action, or experiment judgment. In deep/ambiguity load the relevant full knowledge file.
4. Load `knowledge/data-confidence.md` only for history-backed claims.
5. Load the minimum user data and source excerpts needed. Missing files degrade per the sub-skill; never invent evidence.

Canonical compiled files: `account_wiki.md`, `account_state.md`, `personal_signal_memory.md`, `next_move_queue.md`, `post_feature_index.jsonl`, `cluster_wiki.json`, `exemplar_bank.md`, `exemplar_index.jsonl`, `recent_window.md`, `voice_runtime_pack.md/.json`, `voice_fingerprint.md/.json`, `reader_personas.md/.json`, `signal_weight_overrides.md/.json` under `compiled/`.

User data: `threads_daily_tracker.json`, `style_guide.md`, `concept_library.md`, `brand_voice.md`, `voice_corrections.jsonl`, `voice_generation_feedback.jsonl`, `threads_freshness.log`, `threads_refresh.log`, `threads_skill_learnings.log`, optional topic banks and legacy Chinese equivalents.

Special routes: `red-lines.md` for algorithm warnings; `recommender-decision-layer.md` for deep cross-platform decision rationale; `next-move-engine.md` only when choosing the next move; `audience-intelligence.md` only for preflight audience questions; `compound-log-format.md` only for review/optimize; `chrome-selectors.md` only for refresh.

## Compiled freshness

Fresh requires matching `source_tracker_hash`, matching `posts_count`, and `generated_at`.

- stale lite: name it and read the smallest tracker excerpt;
- stale standard: verify relevant claims against tracker and recommend rebuild;
- stale deep: use sources directly and rebuild afterward.

Tracker always wins. Rebuild with `scripts/build_compiled_memory.py` after tracker-changing runs.

## Analyze output and reruns

`brief`: red lines, decision, pointed changes, highest-upside comparison, AI-tone density, reference strength, plus preflight only when requested. `standard`: compact normal sections. `full`: complete output reference.

Same-post reruns:

- Full: new post or similarity <50%.
- Partial: Hook, ending, structure, CTA, or key claim changed; reuse only stable comparison context.
- Quick: wording/punctuation/light tone with similarity >80%; rerun red lines + AI tone.

No reliable previous run means Full. Never reuse context across topic clusters.

## Preflight audience gate (`/analyze` only)

On `會不會爆 / 哪版比較好 / 虛擬觀眾 / preflight`:

- lite: qualitative Stop/Keep/Trust/Pass-on bottleneck; historical analog only if already available;
- standard: up to 3 analogs; optional comment distribution only if it changes the decision;
- deep: fuller analogs and optional What-If when comparable set >=5.

Return `可發 / 先修一處 / 證據不足`. No simulated readers, invented comments, self-scores, causal lift, or viral guarantee. `reader_personas.*` is a comment-distribution index, not Brand Voice; verify important buckets against tracker. Thin/stale evidence becomes unknown, not a numeric-looking verdict.

## Reason and strip condition

Reason: one short contract prevents duplicated runtime rules and surprise token cost. Strip or split only when deterministic routing can supply an even smaller verified packet without semantic drift.
