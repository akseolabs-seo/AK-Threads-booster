---
name: analyze
description: "Decision-first diagnosis of a finished Threads post: deterministic checks, red lines, style drift, psychology, algorithm alignment, AI tone. Audience questions go to /audience. 分析、檢查、優化、診斷. Triggers: analyze, check, inspect, AK-review."
version: "3.0.0"
allowed-tools: Read, Grep, Glob, Bash
---

# /analyze — diagnose a finished post

The user already wrote the post (pasted or as $ARGUMENTS). Give a decision-first analysis grounded in their own history. `/analyze` is a diagnostic, not a rewriter.

Hard rules:

1. Never output a rewritten full version. No "optimized version", no "how I would write it".
2. Quote the user's text exactly: keep format, paragraphing, wording and punctuation.
3. Every suggested change is pointed: where (paragraph N, sentence N, the phrase "..."), issue, concrete alternative, reason, priority. Format in `references/output-format.md` (Proposed Changes). If the post is solid say "No pointed changes required." Do not manufacture problems.
4. `brand_voice.md` and the voice check are observation-only: flag drift, never pull the text toward a template. A never-list hit is a flag, still not a rewrite.
5. A full rewrite happens only on an explicit request ("rewrite this", "重寫一版"), and then after the pointed diagnosis, not instead of it.
6. A deliberately non-standard format (fragmented, single line) is a voice choice unless it triggers a red line.

Read `knowledge/_shared/runtime.md` first. Load knowledge through `knowledge/INDEX.md`, one decision at a time.

## Inputs

The post text; `threads_daily_tracker.json`; optional `style_guide.md`, `concept_library.md`, `brand_voice.md`, `compiled/` cache. Data paths and fallbacks: `references/data-paths.md`. With no tracker, run the red-line scan only and ask for fallback history; do not pretend the analysis is data-backed.

## Steps

1. **Deterministic first.** Save the post verbatim to a temp file and run `python scripts/post_checks.py --draft-file <file> --tracker threads_daily_tracker.json --json`. Use its counts, fold line, link count, lexical red-line candidates (needs judgment, not verdicts) and voice result. Spend judgment only on what scripts cannot decide. If the script is unavailable, do these checks manually and say so.
2. **Depth and data.** Standard: load `cards/psychology-card.md`, `cards/algorithm-card.md`, `cards/ai-tone-card.md`, `data-confidence.md`, and the compiled files the data path needs (validate freshness per runtime). Go `deep` (full sections named in the index) for an important post, a request for full rationale, or an ambiguous red-line call. Classify the rerun depth (Full / Partial / Quick) per runtime when revising a post in the same conversation.
3. **Degradation check** (`data-confidence.md` Behavior Gates). Directional: red-line scan, AI-tone spot check, limited psychology note only. Weak: limited comparisons. Usable or better: full analysis. Put the level and the upgrade condition in the Audit Tag.
4. **Work through `references/analysis-dimensions.md`:** extract post features plus decision-layer fields (unknowns stay unknown); build comparison sets (nearest neighbours, top quartile, recent repetition, cluster freshness; say which set could not be built); Style Matching phrased as observations (use the voice block for drift); Psychology Lens anchored in the user's audience response.
5. **Audience questions go to `/audience`.** On "會不會爆", "測試爆率", "哪版比較好", "虛擬觀眾", "虛擬群眾", "audience", "preflight": finish steps 1 to 4 and 6 to 8 (red lines, deterministic checks, diagnosis stay here), then hand the simulation to `skills/audience/SKILL.md`. If `audience_runs.jsonl` already holds a run for this exact text, show its stored result with the baseline call instead of rerunning. Never simulate readers, quote invented comments, self-score or give a viral probability inside `/analyze`. What-If (`references/what-if.md`, comparable set at least 5) only if it changes the decision.
6. **Algorithm alignment.** Load `knowledge/_shared/red-lines.md`. Round 1 (R1 to R7, R10, R11), Round 2 (R8, R9, R12 stacking plus unnumbered risks), Round 3 signals. Then name the single strongest decision-layer bottleneck: eligibility/context, distribution hypothesis, action design, quality/trust, slate/portfolio, measurement, or `unknown_not_proven`. R12 is raised in addition to the individual risks.
7. **AI tone.** Report only what is materially noticeable; check the card's voice whitelist before flagging.
8. **Output** by `analyze.output_mode` (default `brief`): `brief` = Sections 1, 2, 3, 4, the density summary of 11, and 12; `standard` = all sections compact; `full` = everything per `references/output-format.md`. Section 1 lists only triggered red lines, first and direct. Section 12 (Audit Tag) states data path, history size, comparables actually used, strong versus weak judgments, depth, degradation, whether the script checks ran, and audience status (handed to `/audience`, stored run reused, or not requested).

## Degradations

- Under 10 posts: say at the top that reference value is limited.
- No style guide but a tracker: build a temporary baseline and say so.
- No compiled memory or stale: tracker-only fallback, say so.
- Voice block missing (no voice build): skip drift flags and say so.

## Boundaries

Brevity wins when signals are clear. A concept from the concept library appearing again is a note, not an error. The user has the final say except on clear red lines.
