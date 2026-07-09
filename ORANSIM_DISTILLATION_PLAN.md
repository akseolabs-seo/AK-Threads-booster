# OranSim Distillation Plan for AK-Threads-Booster

> **SUPERSEDED (2026-07-10).** The simulation layer this plan proposed (Reader Panel LLM simulation, the 12 virtual-audience agents, Hook Lab self-scoring, Experience Log read-path simulation, Discourse simulation) shipped, was audited, and was found to have zero data/code grounding — it was a model roleplaying readers and scoring its own draft, systematically sycophantic and expensive. It has been **stripped** down to an evidence-based minimal version: an objective comment-type distribution (`scripts/build_reader_personas.py` → `compiled/reader_personas.*`) plus historical post similarity, What-If, and a short psychology note, all inside `/analyze` via `knowledge/_shared/audience-intelligence.md` (the "Audience Evidence Layer"). See the 2026-07-10 CHANGELOG entry. This document is kept for historical context only; the "Reader Panel simulation", "Virtual Audience", "Hook Lab", and "Experience Log" sections below no longer describe the shipped system.

Status: implementation plan and audit checklist (superseded — see note above)
Created: 2026-05-12
Scope: AK-Threads-Booster skill architecture upgrade

Current implementation status: Phase 1-5 core specs and scripts implemented on 2026-05-12; Phase 6 is specified as gated/off by default; Phase 7 registry seed implemented conservatively while keeping the original route table as low-token fallback.

## Executive Intent

AK-Threads-Booster should not copy OranSim as a large causal simulation engine.
The useful distillation is a lighter decision architecture:

```text
Data Confidence Gate
-> Feature Extraction
-> Reader Panel / What-If / Prediction
-> Audit Tag
-> Review Feedback Loop
```

The business goal is to move AK-Threads-Booster from "analyze whether a post has problems" toward "simulate reader reaction, compare likely alternatives, and explain the confidence and shortcut used."

## Global Harness Rules

These rules apply to every phase in this plan.

### State and cache files need schemas

Every new JSON or JSONL surface must declare a schema before implementation.

Required for generated JSON files:

- `_meta.schema_version`
- `_meta.generated_at`
- `_meta.source_tracker_hash` when derived from `threads_daily_tracker.json`
- `_meta.posts_count`
- `_meta.confidence_level`
- `_meta.generator`
- `_meta.purpose`

Required for append-only JSONL logs:

- `schema_version`
- `ts`
- `run_id`
- `event_type`
- `expires_at` when used as cache
- `source_tracker_hash` or `post_feature_hash` when relevant
- `status`
- `reason` when skipped, degraded, expired, or failed

If a schema field is missing, unreadable, or incompatible, the consumer must ignore that entry and degrade cleanly. It must not infer missing state from vibes.

### Log lifecycle must be explicit

Do not create write-only logs.

Each new log must define:

- writer
- reader
- processor or cleanup path
- retention rule
- failure behavior

`threads_reader_panel.log` is a runtime cache log, not a learning log. Its reader is `/analyze`; its cleanup path is a future cache-prune step in Phase 5. Skill-quality misses discovered from Reader Panel should go to `threads_skill_learnings.log`, because `/optimize` already processes that log into rule changes.

### Version and changelog policy

Every behavior-affecting phase requires:

- version bump on affected `SKILL.md` frontmatter
- schema version bump for any JSON / JSONL schema change
- eval rubric update
- `CHANGELOG.md` entry explaining why the behavior changed, not only what changed

Optional additive schema fields are minor version changes. Renamed, removed, or meaning-changed fields are major schema changes and need a migration note.

### Verification must be separate from generation

The same run that generates a Reader Panel result should not be treated as the evaluator of that result.

Minimum verification:

- deterministic script checks for schema validity
- eval fixtures covering the changed surface
- at least one regression fixture outside the changed surface

For subjective output quality, use a separate evaluator run or fixture-based rubric. Do not rely on the producing prompt's own confidence.

## What to Borrow from OranSim

### 1. Persona Card

OranSim's Soul Agent layer gives each virtual consumer a persona card with demographics, interests, anchors, anti-anchors, and behavior tendencies.

Distilled version:

- Build 3-5 reader personas from the user's own comments, replies, and engagement patterns.
- Every persona must carry evidence.
- If evidence is thin, label it Directional or skip simulation.

### 2. Strict JSON Output

OranSim's LLM soul layer asks the model to return strict JSON so simulation results can be audited and reused.

Distilled version:

- Reader Panel responses must use a fixed JSON schema.
- User-facing reports summarize the JSON, not expose raw model chatter.
- Invalid JSON is a failed simulation, not a soft success.

### 3. Mock / Fallback Mode

OranSim can run in mock mode when real LLM access or production data is unavailable.

Distilled version:

- Reader Panel is disabled or downgraded when data is too thin.
- The skill must never pretend a virtual reader reaction is data-backed when it is mostly model imagination.

### 4. Dedup Cache

OranSim's `llm_dedup.py` caches same persona + same impression calls.

Distilled version:

- Cache same persona + similar post feature hash for 24 hours.
- Store cache in append-only `threads_reader_panel.log`.
- Reuse only when the feature hash still matches.

### 5. Approximation Metadata

OranSim labels sandbox recomputation mode such as full rerun, counterfactual, or fast approximation.

Distilled version:

- Every major output should include an Audit Tag explaining the data path, depth, cache use, degradation, and approximation method.

## Final Feature Set

### Phase 1: Reader Panel First, With Required Groundwork

This is the first implementation phase because Reader Panel is the most differentiated feature. It must ship with evidence gates and audit metadata so it does not become an unreliable LLM focus group.

#### New files

- `compiled/reader_personas.json`
- `compiled/reader_personas.md`
- `scripts/build_reader_personas.py`
- `skills/analyze/references/reader-panel.md`
- `threads_reader_panel.log` created on first use

#### Modified files

- `scripts/build_compiled_memory.py`
- `templates/compiled-memory-schema.json`
- `templates/FAILSAFE.md`
- `skills/analyze/SKILL.md`
- `skills/analyze/references/analysis-dimensions.md`
- `skills/analyze/references/output-format.md`
- `knowledge/_shared/config.md`
- `knowledge/_shared/runtime-budget.md`
- `knowledge/data-confidence.md`
- `evals/rubric.md`

#### Reader persona schema

```json
{
  "_meta": {
    "schema_version": "1.0.0",
    "generated_at": "2026-05-12T00:00:00Z",
    "source_tracker_hash": "sha256",
    "posts_count": 42,
    "confidence_level": "Usable",
    "generator": "scripts/build_reader_personas.py",
    "purpose": "Derived reader personas for Reader Panel simulation."
  },
  "personas": [
    {
      "persona_id": "loyal_operator",
      "name": "忠實實作者",
      "confidence": "Usable",
      "evidence": {
        "comment_count": 12,
        "representative_comment_ids": ["comment-id"],
        "source_post_ids": ["post-id"]
      },
      "behavior_traits": [
        "會回覆具體操作問題",
        "對抽象觀點耐心較低"
      ],
      "likely_triggers": [
        "具體案例",
        "步驟型判斷",
        "商業現場細節"
      ],
      "likely_dropoffs": [
        "太像格言",
        "第二段沒有接住 hook"
      ],
      "reason": "Reader simulation needs stable audience archetypes grounded in actual account response patterns.",
      "strip_when": "Persona has no supporting comments after 3 refresh cycles or contradicts newer comment evidence."
    }
  ]
}
```

#### Reader Panel simulation schema

```json
{
  "schema_version": "1.0.0",
  "run_id": "uuid4",
  "post_feature_hash": "sha1",
  "persona_id": "loyal_operator",
  "first_impression": "覺得題目有用，但還不知道跟自己有什麼關係",
  "read_through_point": "paragraph_2",
  "dropoff_reason": "hook 承諾快速判斷，但第二段轉成抽象分析",
  "likely_action": "keep_reading",
  "would_comment": false,
  "comment_if_any": "",
  "share_blocker": "缺少一句可轉述的結論",
  "confidence": "Weak"
}
```

#### Reader Panel log schema

`threads_reader_panel.log` stores one JSON object per line:

```json
{
  "schema_version": "1.0.0",
  "ts": "2026-05-12T00:00:00Z",
  "expires_at": "2026-05-13T00:00:00Z",
  "run_id": "uuid4",
  "event_type": "reader_panel_result | cache_hit | skipped | error",
  "persona_id": "loyal_operator",
  "post_feature_hash": "sha1",
  "source_tracker_hash": "sha256",
  "status": "success | skipped | error",
  "reason": "cache hit / insufficient evidence / invalid json / llm unavailable",
  "result": {}
}
```

Rules:

- `/analyze` may read successful, unexpired entries.
- Expired or schema-incompatible entries are ignored.
- Errors are append-only evidence for debugging, not cacheable results.
- The log is not used for skill improvement directly. User-confirmed Reader Panel misses go to `threads_skill_learnings.log`.

#### Runtime behavior

- `lite`: Reader Panel off. Say it was skipped for cost.
- `standard`: ask. Maximum 3 personas.
- `deep`: on. Maximum 5 personas.
- Below Weak evidence: do not run LLM simulation. Provide a short psychology note only.

#### Config addition

```json
{
  "analyze": {
    "reader_panel": "ask | off | on"
  },
  "draft": {
    "reader_panel": "off | ask | on"
  }
}
```

Initial default:

- `analyze.reader_panel = "ask"`
- `draft.reader_panel = "off"`

#### Analyze placement

Reader Panel becomes `/analyze` Step 4.5:

```text
Step 4: Psychology Analysis
Step 4.5: Reader Panel Simulation
Step 5: Algorithm Alignment
```

#### Output format

Add a compact section:

```text
## Reader Panel
- 忠實實作者：會讀完，但第二段開始覺得不夠落地。最大卡點是「沒有案例」。
- 路過好奇者：第一段有興趣，第二段流失。原因是 hook 像會給答案，但正文進入背景分析。
- 同行型讀者：可能會留言，但只在你補一個明確立場後。
```

#### Hard boundary

Do not write reader personas into the main body of `brand_voice.md`.

Reason:

`brand_voice.md` is a `/draft` composition driver. Reader Panel is audience simulation. Mixing them risks turning audience guesses into voice rules.

Allowed:

- `brand_voice.md` may mention that `compiled/reader_personas.*` exists.
- `/draft` may read reader personas later, but it must not treat them as voice constraints.

### Phase 2: What-If Projection

Goal: move `/analyze` from diagnosis to decision support.

#### New file

- `skills/analyze/references/what-if.md`

#### Modified files

- `skills/analyze/SKILL.md`
- `skills/predict/SKILL.md`
- `skills/analyze/references/output-format.md`
- `templates/compiled-memory-schema.json`
- `evals/rubric.md`
- `CHANGELOG.md`

#### Behavior

Use comparison-set shifting, not true causal inference.

Allowed projection targets:

- Red-line fixes.
- Top-1 S-signal enhancement.
- One major hook/payoff repair.

Disallowed:

- Claiming causal lift.
- Giving precise numeric lift when comparable set is below threshold.
- Projecting multiple bundled edits as if they are one intervention.

Output example:

```text
## What-If Projection
If R3 hook-content mismatch is removed by changing the hook to a contradiction-style promise:

| Metric | Current historical analog | Revised analog | Shift |
|---|---:|---:|---:|
| Views | 800-1200 | 1100-1600 | +35% |
| Likes | 30-50 | 45-70 | +40% |

Audit: based on 4 historical analog posts. Reference strength: Usable.
This is historical analogy, not causal proof.
```

### Phase 3: Account Momentum + Quantile Prediction

Goal: make `/predict` more structurally honest and less subjective.

#### Modified files

- `scripts/build_compiled_memory.py`
- `compiled/account_state.md`
- `skills/predict/SKILL.md`
- `knowledge/_shared/next-move-engine.md`
- `templates/compiled-memory-schema.json`
- `evals/rubric.md`
- `CHANGELOG.md`

#### Momentum calculation

```text
1. Take recent 5 posts.
2. Compare views / likes / replies / shares against account median.
3. Apply exponential decay so newer posts matter more.
4. Map to [-0.30, +0.30].
5. If no post in last 7 days, gradually pull momentum toward 0.
6. If recent posts show unusually high reshare / quote behavior, add +0.05 to +0.10 if evidence supports it.
```

#### Prediction range logic

```text
Comparable posts >= 8:
  Use P25 / P50 / P75.
  Label as quantile prediction.

Comparable posts 5-7:
  Use min / median / max.
  Label as unstable range.

Comparable posts < 5:
  Degrade to directional only.
  Do not output fake precise numbers.
```

#### Prediction snapshot addition

```json
{
  "method": "quantile | min-max | directional",
  "sample_size": 12,
  "bandwidth_pct": {
    "views": 0.35,
    "likes": 0.28
  },
  "momentum_factor": 0.12,
  "approximation_mode": "comparison_set_shift"
}
```

### Phase 4: Graceful Degradation + Audit Tag

Goal: make the whole system honest when data is sparse or shortcuts are used.

#### Modified files

- `knowledge/data-confidence.md`
- `skills/analyze/SKILL.md`
- `skills/predict/SKILL.md`
- `skills/draft/SKILL.md`
- `skills/topics/SKILL.md`
- `skills/voice/SKILL.md`
- `skills/analyze/references/output-format.md`
- `evals/rubric.md`
- `CHANGELOG.md`

#### Degradation matrix

| Confidence | Predict | Analyze | Voice | Topics | Draft |
|---|---|---|---|---|---|
| Deep / Strong | Full range + comparison set | Full dimensions + optional Reader Panel | Full creation genome | Full recommendations | Full flow |
| Usable | Full with sample caveat | Full but mark thin areas | Full with weaker labels | Full but fewer comparisons | Full but softer calibration |
| Weak | Direction only, no precise range | Red lines + AI tone + limited comparisons | Core dimensions only | Comment mining only | Brand voice + red lines only |
| Directional | Refuse data-backed prediction | Red-line scan only | Preliminary notes only | Generic ideas with upgrade condition | Do not claim data-backed draft |

#### Audit Tag format

```text
Audit Tag
- Depth: standard / deep / partial / quick
- Data path: compiled memory / tracker fallback / temporary paste-in
- Comparison set: N posts
- Degradation: none / Weak / Directional
- Approximation: reader_panel / comparison_set_shift / quantile / min-max
- Cache hit: yes / no
- Reader Panel: skipped / 3 personas / 5 personas
```

### Phase 5: Adaptive Depth + TTL Cache

Goal: reduce cost during re-runs and avoid repeated searches or simulations.

#### Modified files

- `knowledge/_shared/runtime-budget.md`
- `skills/analyze/SKILL.md`
- `skills/predict/SKILL.md`
- `skills/draft/references/freshness-gate.md`
- `skills/topics/SKILL.md`
- `templates/FAILSAFE.md`
- `evals/rubric.md`
- `CHANGELOG.md`

#### Depth dispatch

```text
Full Run:
  New post or similarity < 50%.
  Run full flow.

Partial Rerun:
  Same post with changed hook, ending, paragraph structure, or CTA.
  Reuse stable context and rerun affected dimensions only.

Quick Check:
  Wording, punctuation, or light tone edits only.
  Rerun AI-tone scan + red-line spot check.
```

#### Cache rules

- `threads_freshness.log`: same query can be reused for 24 hours if status is not error.
- `threads_reader_panel.log`: same persona + similar feature hash can be reused for 24 hours.
- Add `expires_at` to cacheable log entries.
- Cache hit must be shown in Audit Tag.

### Phase 6: Draft Reader Panel Self-Check

Goal: bring Reader Panel into `/draft` after `/analyze` Reader Panel has proven stable.

#### Modified files

- `skills/draft/SKILL.md`
- `skills/draft/references/reader-panel-self-check.md`
- `knowledge/_shared/config.md`
- `knowledge/_shared/runtime-budget.md`
- `evals/rubric.md`
- `CHANGELOG.md`

#### Rule

`/draft` must not auto-rewrite the full draft because of Reader Panel.

Allowed output:

- 1-3 pointed adjustments.
- Short reader-risk note.
- Ask the user whether to apply changes.

### Phase 7: Sub-Skill Registry

Goal: make routing extensible after the new features settle.

Implemented conservatively as a registry seed. The original `SKILL.md` and `AGENTS.md` route tables remain as low-token fallback until Reader Panel, What-If, Momentum, and Audit Tag behavior is stable.

#### New file

- `skills/registry.yaml`

#### Modified files

- `SKILL.md`
- `AGENTS.md`
- `evals/rubric.md`
- `CHANGELOG.md`

#### Registry example

```yaml
- name: analyze
  version: "2.0.0"
  trigger_words: [analyze, check, 分析, 檢查, AK-review]
  required_data: [tracker]
  allowed_tools: [Read, Grep, Glob]
  supports_reader_panel: true
  supports_what_if: true
  min_posts_for_full: 10
  degradation_tier: "red-line scan only"

- name: predict
  version: "2.0.0"
  trigger_words: [predict, 預測, estimate, 估計]
  required_data: [tracker]
  allowed_tools: [Read, Write, Edit, Grep, Glob]
  supports_momentum: true
  min_posts_for_full: 8
  degradation_tier: "directional only"
```

## Implementation Priority

### Priority 1

Reader Panel MVP + Audit Tag + Degradation Gate.

Reason:

Reader Panel is the most differentiated user-facing feature. Audit Tag and degradation are required so it stays credible.

### Priority 2

What-If Projection.

Reason:

This converts analysis into decision support. It lets the user see what a change might improve, while clearly labeling it as historical analogy.

### Priority 3

Momentum + Quantile Prediction.

Reason:

This improves `/predict` directly and gives later What-If projections a cleaner numerical foundation.

### Priority 4

Adaptive Depth + TTL Cache.

Reason:

This reduces token cost and makes repeat runs faster once the feature set becomes heavier.

### Priority 5

Draft Reader Panel self-check.

Reason:

Useful, but only after `/analyze` proves Reader Panel is reliable.

### Priority 6

Sub-skill registry.

Reason:

Architecturally healthy, but not required to unlock value.

## Acceptance Criteria

### Reader Panel

- Every persona has evidence.
- Output never claims simulated reactions are real comments.
- Below Weak evidence, Reader Panel downgrades or skips.
- Results use strict schema.
- Audit Tag states persona count, cache use, and confidence.

### What-If

- Only one intervention is projected at a time.
- Output labels method as historical analogy, not causal proof.
- Projection refuses precise ranges when comparison set is too small.

### Momentum / Quantile

- Prediction range method is explicit.
- Momentum factor is visible in the prediction snapshot.
- Small samples degrade instead of producing fake precision.

### Audit / Degradation

- Every major output shows data path and confidence level.
- Degradation behavior changes the output shape, not only the wording.

### Cache

- Cacheable logs are append-only.
- Cache hits are visible.
- TTL expiry is respected.

### State / Lifecycle

- New JSON files include `_meta.schema_version`.
- New JSONL logs define writer, reader, retention, and failure behavior.
- No new log is created without a processing or cleanup path.
- Behavior changes have version bumps and changelog entries.
- Evals cover both the new behavior and at least one nearby regression surface.

## Risks

### Risk 1: Reader Panel becomes imaginary audience theater

Mitigation:

- Require evidence per persona.
- Add confidence labels.
- Skip simulation when data is thin.

### Risk 2: What-If is mistaken for causal prediction

Mitigation:

- Use "historical analogy" wording everywhere.
- Never use causal-lift language.
- Include comparison set size.

### Risk 3: `brand_voice.md` gets polluted

Mitigation:

- Keep reader personas in `compiled/`.
- Only allow a minimal reference from `brand_voice.md`, if any.

### Risk 4: Token cost rises too fast

Mitigation:

- Reader Panel off in lite.
- Ask in standard.
- Cache same-day results.
- Use Adaptive Depth after MVP.

## Recommended First Sprint

Sprint name: Reader Panel MVP

Files to change:

- `scripts/build_reader_personas.py`
- `scripts/build_compiled_memory.py`
- `templates/compiled-memory-schema.json`
- `templates/FAILSAFE.md`
- `skills/analyze/SKILL.md`
- `skills/analyze/references/reader-panel.md`
- `skills/analyze/references/output-format.md`
- `knowledge/_shared/config.md`
- `knowledge/_shared/runtime-budget.md`
- `knowledge/data-confidence.md`
- `evals/rubric.md`

Definition of done:

- Running compiled-memory build can produce `compiled/reader_personas.json` and `.md`.
- `/analyze` can optionally run Reader Panel in standard/deep mode.
- Reader Panel output includes confidence and evidence boundary.
- `threads_reader_panel.log` is append-only and cache-ready.
- Audit Tag appears in `/analyze`.
- Eval rubric covers false confidence and evidence requirements.
