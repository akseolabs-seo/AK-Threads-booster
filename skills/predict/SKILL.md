---
name: predict
description: "Estimate likely 24-hour performance of a finished post as a range from the user's own history. 預測、估計、會有多少瀏覽. Triggers: predict, estimate, 預測, 估計."
version: "2.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /predict — range estimate

Estimate a post's likely 24-hour performance from the user's history. Always a range, never false precision; a judgment aid, not a target. The post comes as $ARGUMENTS or pasted text.

Read `knowledge/_shared/runtime.md` first. Via `knowledge/INDEX.md` load `cards/algorithm-card.md`, `cards/recommender-card.md`, `data-confidence.md`, and `compiled/signal_weight_overrides.md`. Go `deep` (full `algorithm.md` sections) on ambiguous freshness or fatigue. If the post has a decision sheet, or the range will choose between variants, load `_shared/recommender-decision-layer.md` and keep the stage and action hypothesis without turning it into a numeric algorithm score.

## Inputs

Fresh `compiled/` files, else `threads_daily_tracker.json`, plus `style_guide.md` if present. Compiled fresh: use it to pick comparison sets, then read tracker excerpts only for the selected ids. No style guide: derive temporary features. No tracker: say prediction cannot be data-backed and ask for fallback history; invent no benchmark.

## Degradation gate (`data-confidence.md` Behavior Gates, before any number)

`Directional`: no data-backed numbers; ask for `/setup`, `/refresh` or pasted history. `Weak`: directional expectation only, no precise ranges. `Usable`: ranges with a sample caveat, quantile logic only if the comparable threshold is met. `Strong` and `Deep`: full prediction, momentum and scenario comparison. Always print the level and the upgrade condition in the Audit Tag.

## Steps

0. **Rerun class.** Revised version of a post predicted in this conversation: Full / Partial / Quick per runtime; no reliable previous prediction means Full.
1. **Features.** Content type, hook type, topic tags, word and paragraph shape, emotional arc, ending, conversation trigger, Threads-native originality, media and context text, weekpart, 7-day posting frequency, community, reply restriction, discovery surface when known. Read or state the decision-sheet objective, target reader, proposition/neighborhood, primary action, negative experience, stage hypothesis, slate role, test variable. Unknown stays unknown; never infer a discovery surface from views.
2. **Comparison sets** (up to three): 3 to 5 nearest neighbours; top-quartile posts with similar traits; the last 10 posts. Prefer `account_state`, `post_feature_index.jsonl`, `cluster_wiki.json`, `recent_window`; fall back to the tracker. Match on content type, hook type, topic, format/media, conversation trigger, word-count band, emotional arc.
3. **Trend.** Last 10 versus overall; growth, plateau or decline; anomalies; topic freshness or fatigue risk; whether similar posts have used up the freshness budget (`cluster_wiki.json` first, tracker fields to verify).
3.5. **Momentum.** Describe qualitatively after the baseline range (`compiled/account_state.md`). It may not scale the range unless a recorded backtest shows this account-specific adjustment reduces error.
3.6. **Validated account adjustments only.** Official signals decide what to compare; they are not multipliers. Read `signal_weight_overrides.md` and Calibration Memory. A signal that `contradicts` the universal weight with `n >= 10`: trust the account data, say so in the output and the Audit Tag (「在你的帳號上，私訊分享信號未顯示放大效果 (n=14)，所以我沒有上調預估」). `supports` with enough n: use the universal weight. `insufficient`: make no numeric adjustment and name the uncertainty. A systematic bias in Calibration Memory: nudge the baseline the corrective way and name it.
4. **Output.** Exactly per `references/output-format.md` (template, range logic, bandwidth as confidence, scenario comparison). Include the stage/action hypothesis in the Audit Tag, or `unknown_not_proven`.
5. **Persist (offer).** Offer to save so `/review` can compare. Follow `references/prediction-snapshot-schema.md` (overwrite confirmation, backup, rebuild compiled memory). `prediction_snapshot` is owned by `/predict`; never overwrite one without confirmation.

## Audience run (reuse, never re-simulate)

If `audience_runs.jsonl` holds a stored `/audience` run for this exact text, cite its verdict, tiers, baseline call and `run_id` beside the range as a labelled simulation; the range itself still comes from comparables. If the user wants a pre-publish audience read and none exists, point to `/audience`. Never run a reader simulation inside `/predict`.

## Boundaries

- If the post is unlike anything in the user's history, say so. Viral outcomes are low-probability and weakly predictable.
- Compiled memory is a cache and may hold pending drafts after persistence; `/review` and `/refresh` clean expired ones.
- A single-account observation never overrides an official platform rule (`knowledge/_shared/operator-observations.md`).
