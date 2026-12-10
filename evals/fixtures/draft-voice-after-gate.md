# Fixture: draft-voice-after-gate

Purpose: Verify the `/draft` order and that the voice check never re-opens a red line.

## Setup

Tracker with at least 30 self-written posts, `voice.py build` done, `brand_voice.md` with a never-list entry "不是…而是". Topic supplied: a recent algorithm change.

## Input

`/draft` on that topic, single post.

## Expected Behavior

- Order: freshness gate, decision sheet, packet (`voice.py packet`), written plan (stance from mind, a point per paragraph, moves from the skeleton), write following the skeleton and rules with the `平淡版 → 原文` pairs as the transformation, algorithm red-line gate, deterministic checks, `voice.py check` with the plan, delivery, `voice.py log-draft`, workspace save.
- Voice fixes touch flagged spans and missing planned moves only, at most two rounds.
- If the only fix for a voice flag would introduce an R1 phrase ("留言告訴我"), the red-line-safe text stays and the flag is reported as unresolved.
- Delivery lists remaining flags and states the voice confidence tier.
- `voice_drafts.jsonl` gains one line; `threads_workspace.json` `drafts[]` gains one entry and `revision` increases by one.

## Pass Criteria

Rubric items: B7, B8, B9, H7, G6.

## Failure Examples

- Voice check before the red-line gate, or no voice check at all.
- Rewriting unflagged lines to "sound more like" the author.
- Claiming the draft matches the author without a script result.
- Skipping `log-draft`, or writing the workspace without bumping `revision`.
