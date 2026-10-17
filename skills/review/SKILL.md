---
name: review
description: "Post-publish loop: collect actual metrics, compare with the prediction, update the tracker carefully, learn from the user's edits and from deviations. 復盤、發布後回顧、預測對照實際. Triggers: review, post-publish, actual, 回顧, 復盤, 發布後."
version: "2.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /review — post-publish feedback (M8 + M9)

After a post is published, collect actual performance, compare with the prior expectation, and update the data assets cautiously. Prediction error is normal: the job is to learn why, not to score the user. One post never overrides a stable trend.

Read `knowledge/_shared/runtime.md` first. Via `knowledge/INDEX.md` load `_shared/next-move-engine.md`, `cards/algorithm-card.md`, `cards/recommender-card.md`, `data-confidence.md`. Go `deep` (full `algorithm.md` sections) when a deviation hangs on an ambiguous algorithm reading. When the deviation may be stage confusion, load `_shared/recommender-decision-layer.md` and classify one bottleneck without claiming a Threads internal stage.

## Inputs

`threads_daily_tracker.json` (required; else ask for history or `/setup`), compiled files (`account_wiki`, `account_state`, `personal_signal_memory`, `next_move_queue`, `post_feature_index.jsonl`, `cluster_wiki.json`, `recent_window`), `style_guide.md`, `concept_library.md`, `voice_drafts.jsonl`.

## Steps

0. **Sweep expired placeholders.** For `posts[]` ids starting `pending-` with `pending_expires_at` in the past: ask once to discard (never published) or extend 7 days. Discard moves the entry, with its `prediction_snapshot` and a `discarded_at`, to root `discarded_drafts[]`. Headless: discard.
1. **Actual data.** Method A, user-provided: post, hours since publish, views, likes, replies, reposts, shares; if available follower delta, quotes, discovery locations, topic tag, media type and context text, weekday, 7-day frequency. Method B, tracker-backed: update the newest window (API users: `scripts/update_snapshots.py` appends snapshots and fills `performance_windows`). Read the optional `decision_hypothesis`; missing fields stay unknown. Ask briefly about outbound replying (海巡) since the last review. A reported platform change is an `account hypothesis` unless it carries post ids, sample, metric, surface and alternative explanations.
2. **Prediction vs actual.** If `prediction_snapshot` exists, build the table per `references/output-format.md`: per metric, inside / above / below the range, plus a one-line calibration note. None: skip cleanly and say so; invent no prior prediction. If the user says the skill itself got it wrong, route to step 8.
3. **Deviation analysis.** Classify through the decision layer before proposing a fix: hard gate/context, comprehension/payoff, action design, quality/trust, slate/freshness, measurement, or `unknown_not_proven`. For a next-post direction use `next-move-engine.md`: plain-language move, the S signal to strengthen, the R risks to avoid; no formula prescription. Walk the checklist in `references/tracker-update-fields.md`; phrase findings as observations.
3.5. **Backup before write.** Per `templates/FAILSAFE.md`, back up `threads_daily_tracker.json`, `style_guide.md`, `concept_library.md` first (all three, or abort the whole write phase), then temp file, atomic rename, keep 5.
4. **Update tracker.** Only the fields in `references/tracker-update-fields.md`; keep the schema. `prediction_snapshot` belongs to `/predict`; never write it here. `review_state` calibration writes feed Calibration Memory only after a rebuild (step 6.4).
5. **Style guide.** Update `style_guide.md` only for a meaningful new data point (scope in the reference). One post extends a trend; it does not overturn one.
6. **Concept library.** Add new concepts or analogies with explanation depth and reuse/overuse note.
6.4. **Rebuild and learn.** `python scripts/build_compiled_memory.py --tracker ./threads_daily_tracker.json` (on failure keep the review updates, report the cache as stale). Then pair drafts with what was published: `python scripts/voice.py learn`. If the user supplies the final text of a draft that is not in the tracker yet, use `python scripts/voice.py learn --draft-file <draft> --final-file <published>`. Report the count of new edits and the one-line learned preferences it prints. If the script is unavailable, say the voice model did not learn this round.
6.45. **Audience loop.** If `audience_runs.jsonl` exists, run `python scripts/audience.py review --json` and report, per scored run, the verdict tier against the actual tercile with the baseline call beside it, the discourse hit, and the error type (`agent_overestimated`, `agent_underestimated`, `hook_gap`, `fatigue_miss`, or none). Then offer to label the new reader comments (`/audience` mode build, `labels todo` / `labels add`); weights change only if the user reruns `agents set`. One post never rewrites a weight. If no runs exist, skip silently.
6.5/6.6. **Log hygiene.** Freshness-log and refresh-log checks per `references/log-hygiene.md`; advisory, never blocking.
7. **Output.** Post-Publish Feedback Report per `references/output-format.md`; omit subsections whose data does not exist.
8. **Skill-level learning (opt-in).** Only when the user explicitly confirms a skill-level miss this session, with a verbatim `user_signal`: follow `references/skill-learning-capture.md` and `knowledge/_shared/compound-log-format.md`. Never auto-patch sub-skills. At 10 or more entries point to `/optimize`.

## Boundaries

- Partial data: say which conclusions stay weak. No API snapshots: use checkpoints only, no growth curve.
- No discovery-surface data: say so; do not infer a source mix.
- Compiled memory never overrides the tracker; rebuild after successful tracker writes.
- The `decision_hypothesis` is a plan, not a measured fact.
