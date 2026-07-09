# Audience Evidence (`/analyze` Step 4.5)

Runs when the user asks a pre-publish audience question — "會不會爆", "測試爆率", "哪版比較好", "虛擬觀眾", "preflight". Load `knowledge/_shared/audience-intelligence.md` first for the full gate, hierarchy, and boundaries. This file is the short operating checklist.

## Inputs

1. `compiled/reader_personas.json` / `.md` — the comment-type distribution (built by `scripts/build_reader_personas.py`).
2. The Step 2 comparison sets (nearest neighbors + top-quartile analogs).
3. Tracker comments only when a distribution bucket needs verification.

If `compiled/reader_personas.*` is missing, stale, or below Weak evidence, skip the distribution and output the <=3-line psychology note only.

## What to produce

For a preflight request, layer strongest-first:

- **Red-lines** — any Step 5 red-line hit caps upside; say so.
- **Historical similarity** — 2-4 comparable posts with real views/replies/reposts/shares, and why the draft is stronger/weaker/different.
- **Comment-type distribution** — read the buckets for the draft's topic cluster (use the `by_topic` breakdown when present). Say which comment types this audience tends to leave, with the bucket's confidence tier. Do not invent sample comments.
- **What-If** — only when the comparable set is >=5, hand one intervention to `references/what-if.md`. Historical analogy, never causal.
- **Psychology note (<=3 lines)** — most likely stop point, most likely share blocker, one uncertainty.

## Reading the distribution

- Shares/counts describe how the existing audience has responded, not how the new draft will do.
- Confidence tiers: `Strong` >=20 · `Usable` >=8 · `Weak` >=4 · `Directional` <4 comments. Directional buckets are noise-level.
- When comments are absent, fall back to engagement-shape heuristics from `audience-intelligence.md` (e.g. high views + low engagement → hook worked, depth weak). Treat views-vs-baseline as a Stop proxy, not a measurement.

## Output shape

Compact, in `/analyze` Section 8:

```text
## Audience Evidence
- Decision read: [likely strong / mixed / weak], honest about confidence.
- Historical analogs: [post ids + what they prove].
- Comment-type distribution (this cluster): [teach_me X% / skepticism Y% / ...], confidence [tier].
- Likely stop point: [one line]. Likely share blocker: [one line].
- Boundary: audience-evidence read, not a viral guarantee.
```

If skipped: `## Audience Evidence — skipped: [thin comment evidence / lite mode / not requested].`

## Reason + Strip When

Reason: Turns "會不會爆" into an evidence-anchored read (red-lines + historical analogs + real comment-type distribution + a short psychology note) instead of a self-scored simulation.

Strip when: real audience survey or native A/B data replaces historical-analogy audience reads.
