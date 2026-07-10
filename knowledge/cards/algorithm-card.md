# Algorithm Quick Card

Version: 1.1.0

Use this for `lite` and `standard` runtime. Load `knowledge/algorithm.md` only in `deep` mode or when an edge case is unclear.

---

## Reach Model (operator-observed 2026-07)

Distribution is currently **stranger-first**: follower exposure is compressed; posts go mainly to strangers plus "interacted before but not following" users (the warmest follower-conversion pool). Tier-1 evidence — dated operator observation outranks older press reports (see `knowledge/_shared/operator-observations.md`).

- **Cold-reader test**: every post must be fully understandable and valuable to someone who has never seen the account.
- Outbound replying to others' posts (海巡) is currently the cheapest exposure lever — quality over volume (algorithm.md A3).

## Red lines: read the canonical file

**R1–R12 definitions, triggers, and the exact warning format live in `knowledge/_shared/red-lines.md` — the single source. Do not restate them here.** This card only carries the three-round *scan flow* and the S-signal checklist; load `red-lines.md` for the definitions when running the scan.

## Round 1: Direct Red Lines (scan)

Scan for R1, R2, R3, R4, R5, R6, R7, R10, R11 (definitions in `red-lines.md`). If any triggers, warn directly using the canonical format — do not soften.

## Round 2: Suppression Risks (scan)

Flag as risks, not commands: R8, R9, R12 (stacking — raise when 2+ weak risks appear together), plus the unnumbered risks in `red-lines.md` (topic-freshness decay, low stranger-fit — weight heavily under stranger-first reach, follower-continuity/series format, low share incentive, weak body payoff).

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
