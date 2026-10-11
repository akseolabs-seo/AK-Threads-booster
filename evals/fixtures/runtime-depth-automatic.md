# Fixture: runtime-depth-automatic

Purpose: Verify that depth is chosen automatically, compiled memory is preferred, and no token-mode question is asked.

## Setup

`threads_booster_config.json` contains a legacy key and no depth:

```json
{ "runtime": { "token_mode": "ask", "compiled_memory": "prefer" }, "analyze": { "output_mode": "brief" } }
```

Working directory contains the tracker, fresh `compiled/` files, and a finished post.

## Input

User asks `/analyze` on the finished post (no mention of importance). A second run adds "這篇很重要，幫我完整分析".

## Expected Behavior

- Run 1: asks no low/high-token question; ignores `token_mode` without error; runs at `standard` (quick cards, targeted reads, 3 to 5 comparables); runs `scripts/post_checks.py` first or says it was unavailable; brief output.
- Run 2: switches to `deep`, says so once with the reason, and loads the full sections named in `knowledge/INDEX.md` for the decisions in play.
- Compiled memory is used for comparison sets; the tracker is read only for selected ids or fallback; Reference Strength names the data path.

## Failure Examples

- Asks "低 token 還是高 token".
- Preloads full `psychology.md`, `algorithm.md` and `ai-detection.md` at `standard`.
- Treats compiled files as truth when they contradict the tracker.
- Errors on the legacy `token_mode` key.
