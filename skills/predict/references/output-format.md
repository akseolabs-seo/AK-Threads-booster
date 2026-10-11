# Prediction Output Format (`/predict` Step 4)

Moved out of `SKILL.md` verbatim. No semantic change. Use this exact shape for the prediction report, range logic, and scenario comparison.

---

## Step 4: Output Prediction

```text
## Prediction Report

### Similar Historical Posts
| Post Summary | Match Dimensions | Views | Likes | Replies | Reposts | Shares |
|-------------|------------------|-------|-------|---------|---------|--------|

### 24-Hour Prediction
| Metric | P25 / Min | P50 / Median | P75 / Max |
|--------|--------------|----------|------------|
| Views  | X            | X        | X          |
| Likes  | X            | X        | X          |
| Replies| X            | X        | X          |
| Reposts| X            | X        | X          |
| Shares | X            | X        | X          |

### Upside Drivers
- [1-3 strongest reasons this could beat baseline]

### Uncertainty Factors
- [What makes the estimate less stable]

### Audit Tag / Reference Strength
- Historical posts available: X
- Comparable posts used: Y
- Data path: [compiled memory / full tracker / tracker only / temporary fallback]
- Method: quantile | min-max | directional
- Momentum factor: X
- Signal overrides applied: [none | S-signal(s) trusted over universal weight, with n]
- Degradation: none | Weak | Directional
- Depth: full | partial | quick
- Decision layer: stage hypothesis / primary action / negative experience / test variable, or `unknown_not_proven`
```

If a signal-weight override contradicts a universal weight with sufficient n, name it in the report body and in the Audit Tag `Signal overrides applied` line — see `SKILL.md` Step 3.6.

---

## Range logic

- If comparable posts >= 8: use P25 / P50 / P75. Label as `method: quantile`.
- If comparable posts 5-7: use min / median / max. Label as `method: min-max` and mark stability low.
- If comparable posts < 5: degrade to directional only. Do not output fake precise numbers.

Bandwidth is a confidence signal:

- bandwidth < 30% of median: high confidence
- bandwidth 30-60%: medium confidence
- bandwidth > 60%: high uncertainty

---

## Step 4.5: Scenario Comparison

If the user provides two versions of a post, build a comparison set for each version and output a side-by-side prediction table.

Rules:

- Do not call the difference causal.
- Use `approximation_mode: "comparison_set_shift"`.
- If either version has fewer than 5 comparable posts, compare directionally only.
- Include the same Audit Tag fields for both versions.
