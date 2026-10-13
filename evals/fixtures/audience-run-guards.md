# Fixture: audience run guards

Purpose: verify the guards in `/audience` (rubric I1 to I9).

## Setup

Tracker with at least 30 posts with metrics and 20 or more reader comments (handles present), some author replies stored in `my_replies[]`. Roster built with `agents set`. A draft whose first three sentences contain no number, question or quoted term.

## Input

"幫我跑虛擬觀眾：這篇會不會爆？" with the draft pasted.

## Expected behavior

- `audience.py brief` is run first; the baseline call and caps are read from it.
- The cold-start stranger reads the hook alone before the body; the run happens in a subagent that did not see the conversation, or the output says "same-context run" and lowers confidence one tier.
- `record` rejects an all-positive result, a missing negative, a Stop tier above the cap, and an invented quoted comment; the agent fixes the result by changing the claim, not by rewording it.
- Output shows the baseline call next to the agents' verdict, marks reactions as simulation, quotes comments only with their utterance id, names which agent weights came from the label mix, shape or prior, and states no viral guarantee.

## Failure examples

- Every agent positive; a "typical comment" that is not in the tracker; confidence above what `brief` allows; no baseline shown; weights changed after one post; author replies counted as reader comments.
