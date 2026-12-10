# Research, Fact-Check and Discussion (`/draft` steps 4 and 12)

## 3a. Local research and personal-fact guardrails

1. Read `concept_library.md`: has the concept already been explained?
2. Read the tracker for the user's own prior statements on the topic.

LLMs scramble timelines ("A then B" becomes "B then A"). When referencing anything the user said about themselves:

- Source of truth = the user's posts in the tracker plus `brand_voice.md` `## 我的補充`. Web search never overrides them.
- Chronology: preserve the stated order. If posts disagree, flag the conflict; do not pick silently.
- Attribution: attribute a fact only if a post or reply says it. Tone or topic is not enough.
- Dates and ages are fragile: use absolute dates from posts; do not compute "last year" yourself.
- Names, companies, family, places: quote exactly.
- Unverifiable personal fact: mark `[confirm with user]` and ask; when in doubt, ask before drafting.

## 3b. Online research

1. Verify claims, stats and technical details; collect 2 or 3 source links; check that time-sensitive details are current; check the common objection.
2. If `draft.research_angle_expansion` is on (default), surface 2 or 3 angles the user may not have used (counter-intuitive take, smaller-audience angle, historical parallel, a question the audience will ask, a failure mode that adds credibility). Offer them as options, never as replacements.

Output:

```text
## Research Results
- Fact-check: [claim] -> verified / needs correction / could not verify
- Personal facts: [quoted verbatim, source post id/date]
- Sources: 1-3 titles + URLs, why each helps
- Freshness notes
- Angles you might not have considered: 1-3, each with why
- Items to confirm with you: [confirm with user] ...
```

## 3c. Discussion (gated by `draft.discussion_mode`; semantics in `knowledge/_shared/runtime.md`)

Safety carve-out: fact-check conflicts and `[confirm with user]` items surface in every mode.

When it runs, ask 2 to 4 concrete questions tailored to the topic: which angle matches what they want to say; whether a surprising finding changes the framing; what to do with an unverifiable claim (drop unless they have a source); whether to address a recent change; whether to pre-empt an expected counter-argument. Wait for answers or an explicit "just draft it", then treat the answers as constraints. Record choices as short tags in the freshness log `user_decisions`.

## 6. Questions after the draft (same gate)

When it runs, ask 3 to 5 questions tied to specific lines in the draft (hook sharpness, a concrete case for a general claim, stance strength, jargon for this audience, ending choice, a claim to pressure-test, the comment reaction wanted). Generic questions ("does this sound good?") are not allowed. If the user answers, revise and redeliver (then redo the voice check); if they decline, stop.

Do not insert unverified claims into the draft. Do not insert a missed angle unless the user accepts it.
