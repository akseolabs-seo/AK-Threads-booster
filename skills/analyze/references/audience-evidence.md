# Audience Evidence (`/analyze` Step 4.5)

Runs when the user asks a pre-publish audience question — "會不會爆", "測試爆率", "哪版比較好", "虛擬觀眾", "preflight". Load `knowledge/_shared/audience-intelligence.md` first for the full gate, hierarchy, and boundaries. This file is the short operating checklist.

## Inputs

1. `compiled/reader_personas.json` / `.md` — the comment-type distribution (built by `scripts/build_reader_personas.py`).
2. The Step 2 comparison sets (nearest neighbors + top-quartile analogs).
3. Tracker comments only when a distribution bucket needs verification.

If `compiled/reader_personas.*` is missing, stale, or below Weak evidence, skip the distribution and output the <=3-line psychology note only.

## What to produce

For a preflight request, find the single bottleneck:

- **Stop** — stranger clarity, supported by Hook text + closest Hook analog.
- **Keep** — Hook promise paid within the first 30% of body.
- **Trust** — concrete case, constraint, mechanism, or source.
- **Pass-on** — one retellable unit, supported by close-analog share/repost shape when available.

Unknown evidence stays unknown. Comment distribution and What-If are hidden unless they change the recommendation.

## Reading the distribution

- Shares/counts describe how the existing audience has responded, not how the new draft will do.
- Confidence also requires distinct source posts: Strong >=20 comments/5 posts; Usable >=8/3; Weak >=4/2; otherwise Directional.
- When comments are absent, fall back to engagement-shape heuristics from `audience-intelligence.md` (e.g. high views + low engagement → hook worked, depth weak). Treat views-vs-baseline as a Stop proxy, not a measurement.

## Output shape

Compact, in `/analyze` Section 8:

```text
## Preflight Bottleneck
- Decision: [可發 / 先修一處 / 證據不足].
- Historical analogs: [post ids + what they prove].
- Bottleneck: [Stop / Keep / Trust / Pass-on] — [draft quote + evidence].
- Boundary: audience-evidence read, not a viral guarantee.
```

If skipped: `## Audience Evidence — skipped: [thin comment evidence / lite mode / not requested].`

## Reason + Strip When

Reason: Turns "會不會爆" into an evidence-anchored read (red-lines + historical analogs + real comment-type distribution + a short psychology note) instead of a self-scored simulation.

Strip when: real audience survey or native A/B data replaces historical-analogy audience reads.
