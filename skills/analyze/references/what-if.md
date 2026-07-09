# What-If Projection (`/analyze` Step 5.5)

What-If Projection is a decision-support layer. It is not causal inference.

Use it to estimate how one specific edit might shift the post toward a different historical comparison set.

## Core Rule

Always call the method historical analogy or comparison-set shifting.

If the Audience Evidence layer surfaced the intervention, say that the audience read chose the behavioral edit and What-If is only comparing historical analog sets. Do not merge the two into a causal claim.

Do not say:

- causal lift
- this will increase views
- guaranteed improvement
- Pearl counterfactual

Allowed wording:

```text
在你的歷史資料裡，這類改法比較接近另一組表現分佈；所以它可能把參考區間往上移。
```

## Allowed Interventions

Project only one intervention at a time:

1. Fixing a triggered red line.
2. Repairing the highest-impact hook/payoff mismatch.
3. Strengthening the top-1 S signal.

Do not bundle several changes and present them as one projection.

## Data Gate

- Comparable set >= 8: use P25 / P50 / P75.
- Comparable set 5-7: use min / median / max and mark unstable.
- Comparable set < 5: do not output numeric shift. Give directional note only.

If the intervention changes the semantic cluster, say comparison is less stable.

## Output Format

```text
## What-If Projection
Intervention: [single edit]
Method: historical analogy, not causal proof
Comparable posts: N

| Metric | Current analog | Revised analog | Shift |
|---|---:|---:|---:|
| Views | 800-1200 | 1100-1600 | +35% |

Confidence: Usable
Boundary: this compares historical analog sets; it does not isolate causality.
```

## Prediction Snapshot Fields

When persisted by `/predict`, use:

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

## Reason + Strip When

Reason: Users need to decide whether a proposed change is worth making, not only whether a problem exists.

Strip when: The skill gains real A/B or causal experiment data that can replace historical analogy, or evals show users repeatedly misinterpret the section despite the boundary language.
