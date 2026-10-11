# Recommender Decision Quick Card

Version: 1.0.0

Use this in `lite` and `standard` runtime before `/draft`, `/analyze`, `/topics`, `/predict`, or `/review` applies an algorithm argument. Load `knowledge/_shared/recommender-decision-layer.md` in `deep` mode, when the user asks for detailed rationale, or when the quick card cannot resolve a boundary.

This is a platform-agnostic operational inference distilled from the public X algorithm source. It does not assert that Threads has the same private stages.

## Six-stage diagnosis

1. Eligibility/context — can the intended reader understand the post alone?
2. Distribution hypothesis — what reader/surface might plausibly encounter it, and what evidence supports that?
3. Action design — one primary action, one secondary action, one negative experience to avoid.
4. Quality/trust — red lines, factual support, hook payoff, media/link quality, manipulation, authenticity.
5. Slate/portfolio — recent semantic freshness, angle/format diversity, and one deliberate role.
6. Measurement — denominator, matched comparison, one test variable, one next move.

## Decision sheet

```text
Objective -> target reader/context -> one proposition + semantic neighborhood
-> distribution hypothesis + evidence label -> primary/secondary action
-> negative experience -> stage bottleneck -> hard-gate scan
-> slate role -> one test variable + proof window
```

Unknowns stay `unknown_not_proven`. A stage label is a workflow hypothesis, not a Threads implementation fact.

## Three non-negotiable checks

- Every original post passes a cold-reader test; adjacent posts do not supply missing context.
- A metric is not a hidden rank weight. Use action-specific rates when views/impressions exist; keep raw counts and qualitative response quality separate.
- One post is not causal proof. Use a matched historical set and change one variable at a time.

## Do not port from X

Never transfer Thunder windows/caps, SimClusters IDs or gates, Phoenix weights/architecture, UAS timing, VF rule order, X cold-start thresholds, OON factors, DPP parameters, or X action weights into Threads.

## reason + strip_when

Reason: daily Threads runs need the decision structure without loading the full source-boundary document.

Strip when: the full layer becomes cheaper to load routinely, or a validated Threads-native decision layer replaces it.
