# Data Confidence Rubric

> Shared across all AK-Threads-Booster skills. Every skill that makes claims based on the user's tracker or style files must honestly label how strong the evidence is before presenting conclusions.

---

## Why this exists

Fans run this skill from day one, often with very little data. Without a shared rubric, different skills used different thresholds and told the user different things about the same dataset. This file is the single source of truth.

All skills must classify the available data using the levels below and carry the label into the output. Do not skip this step.

---

## Levels

The level is determined by the count of **comparable posts** — historical posts that match the current task on at least 2 of: content type, hook type, topic cluster, word-count band.

| Level | Comparable posts | Meaning | What you may say |
|-------|-----------------|---------|-----------------|
| **Directional** | < 5 | Not enough data for stable conclusions. Observations are one-off, not patterns. | "For your reference, but sample is too small to call a pattern." |
| **Weak** | 5–9 | Enough to notice a tendency, not enough to treat as evidence. | "There is a lean toward X, but confidence is low." |
| **Usable** | 10–19 | Stable enough to guide decisions, still sensitive to outliers. | "Based on your history, X tends to outperform Y, for your reference." |
| **Strong** | 20–49 | Reliable working baseline. | "Your data consistently shows X." |
| **Deep** | 50+ | Cross-analysis becomes meaningful (e.g., hook × topic × time). | "You can trust multi-dimensional splits here." |

---

## Behavior Gates

Confidence levels change what a sub-skill is allowed to do. They are not only labels.

| Level | `/predict` | `/analyze` | `/voice` | `/topics` | `/draft` |
|-------|------------|------------|----------|-----------|----------|
| **Directional** | Do not produce a data-backed numeric prediction. Ask for `/setup`, `/refresh`, or pasted history. | Red-line scan, AI-tone spot check, and very limited psychology note only. Skip the comment-type distribution and audience scoring. | Produce preliminary observations only, not a formal `brand_voice.md` rewrite unless the user explicitly accepts thin evidence. | Generic topic ideas only, with clear upgrade condition. | Do not claim data-backed calibration. Use only red-line safety and clearly mark the draft as weakly calibrated. |
| **Weak** | Directional expectation only. No precise ranges. | Red lines, AI tone, limited comparisons. The audience-evidence layer may show the comment-type distribution only if it has evidence, with every bucket marked Weak/Directional. | Core dimensions only; skip low-evidence micro-features. | Mine comments and recent history, but do not over-weight performance patterns. | Use `brand_voice.md` and red lines; avoid historical-performance claims. |
| **Usable** | Full range with sample caveat. Use quantile only if comparable set reaches the threshold. | Full analysis with thin areas marked. The audience-evidence layer may run with caveats when requested. | Full output with evidence labels. | Full recommendations with fewer cross-splits. | Full flow with softer calibration language. |
| **Strong** | Full range, momentum, and scenario comparison allowed. | Full analysis and the audience-evidence layer allowed. | Full creation genome. | Full recommendations. | Full flow. |
| **Deep** | Multi-dimensional splits allowed. | Full analysis, the audience-evidence layer, and What-If allowed when relevant. | Full creation genome with temporal shifts. | Full recommendations with cross-cluster logic. | Full flow with stronger historical calibration. |

Upgrade condition must be explicit when a skill degrades. Example:

```text
再累積 5 篇有 metrics 的貼文並跑一次 /refresh，就可以從 Weak 升到 Usable 的比較集判斷。
```

---

## Dataset-level gates

Beyond the per-task count above, apply these gates at the dataset level:

- **Fewer than 5 posts total in tracker**: descriptive only. Do not run `/predict` or data-backed `/analyze`. Say so explicitly.
- **Fewer than 10 posts total**: `/analyze`, `/predict`, `/topics` may run but must state that the reference base is limited.
- **20+ posts**: solid working baseline for all skills.
- **50+ posts**: strong cross-analysis baseline; `/voice` can extract micro-features reliably.

---

## How to surface this in output

Every skill that produces analysis must include a `Reference Strength` section (or equivalent) at the end with:

- Data path used (full tracker / tracker-only fallback / temporary paste-in)
- Total posts in tracker
- Comparable posts used for this task
- Level label (Directional / Weak / Usable / Strong / Deep)
- Which specific claims are strong vs weak

Example:

```text
### Reference Strength
- Data path: full tracker (tracker + style_guide + brand_voice)
- Posts in tracker: 34
- Comparable posts used: 8
- Level: Weak
- Strong claims: hook type outperforms question hooks in your history
- Weak claims: word-count band recommendation (only 3 posts in range)
```

---

## Honest-degrade rules

When data is thin:

1. Do not substitute generic platform benchmarks without saying so.
2. Do not present weak conclusions as strong. Use the label.
3. When a specific comparison set is too small, state which set failed and why, then continue with the sets that did meet threshold.
4. If the user paste-in is the only data source, label the entire analysis `Temporary — not persisted`.

The user can still make good decisions with a Weak or Directional label. They cannot make good decisions if you pretended Weak was Strong.
