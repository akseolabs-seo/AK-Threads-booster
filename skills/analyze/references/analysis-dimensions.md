# Analysis Flow Dimensions (`/analyze` Steps 1–6)

---

## Step 1: Extract Post Features

Extract and label:

- content type · hook type · hook promise · topic tags · semantic cluster · word count · paragraph count · emotional arc · ending pattern · comment trigger type · likely sharing motivation
- decision-sheet fields when supplied: objective · target reader/context · proposition · semantic neighborhood · distribution hypothesis · primary/secondary action · negative experience · stage hypothesis · slate role · test variable; unknown fields remain unknown

## Step 2: Build Comparison Sets

Construct from the user's history when possible:

1. **Nearest neighbors** — 3–5 posts most similar on content type, hook type, topic, word count, emotional arc.
2. **Top-quartile reference set** — user's top 25% posts by views, or strongest available proxy if views are missing.
3. **Recent repetition set** — last 5–10 posts to measure topic freshness and collision risk.
4. **Semantic-cluster freshness set** — recent posts semantically close even if wording differs.

If one set cannot be built, say so explicitly and continue with the sets that are available.

---

## Step 3: Dimension 1 — Style Matching

Compare the draft against the user's own style patterns:

- hook type performance
- hook promise fulfillment versus historically strong posts
- word count range
- ending pattern
- pronoun usage density
- paragraph structure
- content type performance
- emotional arc performance
- signature phrases / recurring phrasing

Use phrasing like:

- "This post uses a direct-statement opening. Your similar direct-statement posts averaged X views, while your top-quartile question hooks averaged Y, for your reference."
- "Word count is 380. Your strongest range in similar posts is 320–430, for your reference."

---

## Step 4: Dimension 2 — Psychology Analysis Lens

Use the psychology knowledge base to analyze:

- hook mechanism identification
- hook/payoff gap
- emotional arc strength
- sharing motivation
- share motive split
- trust-building elements
- cognitive bias usage
- likely comment depth
- retellability

Anchor in the user's history whenever possible:

- "Based on your data, your audience responds most strongly to information-gap hooks."
- "Your highest-share posts usually combined practical value with identity signaling. This post leans more toward X than Y, for your reference."

---

## Step 4.5: Audience Evidence

Runs only when the user asks a pre-publish audience question — "會不會爆", "測試爆率", "哪版比較好", "preflight", or similar. Load `knowledge/_shared/audience-intelligence.md`, then follow `references/audience-evidence.md`.

Purpose: give an evidence-anchored read of how the draft is likely to land, without simulating readers or self-scoring.

Layer, strongest evidence first:

- red-line scan (a hit caps upside)
- historical post similarity — comparable posts with real metrics and why the draft is stronger/weaker/different
- comment-type distribution from `compiled/reader_personas.*` — how this audience actually comments on comparable posts, per topic cluster where data allows
- What-If (only when comparable set >=5) — one intervention, historical analogy, never causal
- a <=3-line psychology note: likely stop point, likely share blocker, one uncertainty

Rules:

- Use `compiled/reader_personas.json` / `.md` before tracker comments.
- If the distribution is missing, stale, or below Weak evidence, skip it and output the psychology note only.
- Do not invent sample comments; predict comment types instead.
- Do not claim causal lift or a viral guarantee.
- Add Audience Evidence status (skipped / distribution shown) to the Audit Tag when relevant.

---

## Step 5: Dimension 3 — Algorithm Alignment Check

Load canonical red-line and signal definitions from `knowledge/_shared/red-lines.md` (Glob `**/knowledge/_shared/red-lines.md`). Do not inline an R-list — that file is the single source of truth shared with `/draft`.

Run three rounds:

- **Round 1: Red Line Scan** — walk the Round 1 table (R1, R2, R3, R4, R5, R6, R7, R10, R11). Warn directly on any hit, using the canonical warning format defined in `red-lines.md`.
- **Round 2: Suppression Risk Scan** — walk the Round 2 table (R8, R9, R12 stacking) plus unnumbered risks (topic freshness decay, freshness-budget / cluster fatigue, low stranger-fit, low shareability). When R12 applies, raise it **in addition to** the individual risks, not instead of them.
- **Round 3: Signal Assessment** — walk the Round 3 table (S1, S2, S3, S6, S7, S8, S9, S14). Use advisory tone only — signals are diagnostic, not commands.

### Stage diagnosis after the R/S scan

Choose one strongest bottleneck, in this order: hard gate/context → proposition and
cold-reader comprehension → hook/early payoff → primary-action fit →
quality/trust → slate/freshness → measurement. This order is a workflow heuristic
from the cross-platform recommender layer, not a Threads serving claim. If the
available evidence cannot distinguish the stage, return `unknown_not_proven` and
do not manufacture a tactic.

---

## Step 5.5: What-If Projection

Load `references/what-if.md` when the user asks whether a proposed change is worth making, or when the top issue has a clear single intervention.

Rules:

- Use historical analogy / comparison-set shifting only.
- Project one intervention at a time.
- Do not call the result causal lift.
- Refuse precise numeric shifts when comparable set is too small.

---

## Step 6: Dimension 4 — AI-Tone Detection

Run sentence-level, structure-level, and content-level scanning using the AI-detection knowledge base.

Flag:

- fixed phrase hits
- consecutive quotable lines
- overly balanced contrast pairs
- performative pivots
- rhetorical questions that stand in for argument
- overly complete judgments
- excessive formal connectors
- emotion-label words
- philosophical endings
- overly uniform lists
- overly even paragraph rhythm
- stacked closing functions
- one-sided evidence
- abstract judgments without concrete support
- unnecessary knowledge display

Report only what is materially noticeable. If AI-tone density is low, say so briefly.
