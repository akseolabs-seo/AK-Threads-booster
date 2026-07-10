# Algorithm Quick Card

Version: 1.1.0

Use this for `lite` and `standard` runtime. Load `knowledge/algorithm.md` only in `deep` mode or when an edge case is unclear.

---

## Reach Model (operator-observed 2026-07)

Distribution is currently **stranger-first**: follower exposure is compressed; posts go mainly to strangers plus "interacted before but not following" users (the warmest follower-conversion pool). Tier-1 evidence — dated operator observation outranks older press reports (see `knowledge/_shared/operator-observations.md`).

- **Cold-reader test**: every post must be fully understandable and valuable to someone who has never seen the account.
- Outbound replying to others' posts (海巡) is currently the cheapest exposure lever — quality over volume (algorithm.md A3).

## Round 1: Direct Red Lines

Canonical definitions and warning format still live in `knowledge/_shared/red-lines.md`.

Scan first for:

- R1 engagement bait: explicit comment/like/share requests, "+1", "tell me in comments".
- R2 clickbait: curiosity gap with no real payoff.
- R3 hook-content mismatch: hook promises one thing, body delivers another.
- R4 duplicate / low-originality repost.
- R5 consecutive same-topic posts: hard line only at the explicit threshold (3rd+ post in a row from the same semantic cluster, same angle); below that it is graded S14 freshness, not a red line.
- R6 low-quality link destination only (ad-stuffed, very slow, content-farm pages). Link presence is NOT a red line — Mosseri confirmed the link penalty was fixed; link posts can outperform text-only (~17%). Never suggest "link in comments" workarounds.
- R7 sensationalist sensitive-topic framing.
- R10 realistic AI-generated media without label.
- R11 media/text mismatch.

If triggered, warn directly. Do not soften red-line language.

## Round 2: Suppression Risks

Flag as risks, not commands:

- R8 negative feedback triggers: condescending framing, avoidable hostility, vague attacks.
- R9 topic mixing: two or more unrelated topic clusters in one post (hard part); graded topic-clarity quality belongs to S12 topic graph, not R9.
- R12 stacked soft risks: raise when 2 or more weak risks appear together.
- Topic freshness decay: same semantic cluster too recent.
- Low stranger-fit: requires too much follower context — weight heavily under the stranger-first reach model.
- Follower-continuity format: daily series / challenge / "Day N" / 上集下集 posts land cold on strangers and are de-facto downweighted; each post must stand alone, series identity only as a bonus layer.
- Low share incentive: useful only to the author or existing followers.
- Weak body payoff: strong hook, thin second paragraph.

## Round 3: Positive Signals

Look for:

- S1 DM share potential (Mosseri: sends weigh 3-5x a like).
- S2 in-depth comment trigger.
- S3 dwell time from useful detail or narrative motion.
- S6 text/media combination when media exists.
- S7 semantic neighborhood consistency.
- S8 account consistency / trust graph.
- S9 recommendability to strangers (apply the cold-reader test).
- S14 topic freshness budget.

## Load Full Algorithm When

- A red-line hit is ambiguous.
- Sensitive topics, realistic media, or link destinations are central.
- The user asks for a deep algorithm audit.
- Quick card and tracker evidence conflict.

## reason + strip_when

Reason: Most runs need the checklist, not the full explanatory algorithm knowledge base.

Strip when: The full knowledge file becomes small enough to load routinely, or retrieval can fetch only the relevant section without prompt cost.
