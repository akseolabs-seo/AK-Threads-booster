# Backtests (`/audience` modes review and loo)

## Review (after publishing)

`python scripts/audience.py review --json` pairs each stored run with the post that was published afterwards (through `voice_drafts.jsonl` pairing, else text similarity of at least 0.5) and scores it once the post is at least two days old and has metrics:

- predicted tier (from the verdict) against the actual relative-views tercile, next to the baseline call's accuracy;
- predicted discourse type against the dominant label of that post's labelled reader comments (needs comments labelled);
- error type: `agent_overestimated`, `agent_underestimated`, `hook_gap` (stop tier high, post landed low), `fatigue_miss`, or `none`.

Report n and the two accuracies side by side. With few scored runs say the interval is wide. You may add `comment_type_miss`, `proof_gap` or `platform_noise` as your own reading, marked as a judgment. One post never rewrites a weight. Only if the user confirms the audience call was wrong, capture it per `skills/review/references/skill-learning-capture.md`.

## Leave-one-out (does the audience beat the baseline?)

1. `python scripts/audience.py loo make --n 24 --out <dir> --seed 0` (flags `--min-history`, `--key-out` optional). It picks posts with enough earlier posts that have metrics, hides each one, and writes `loo_NN.draft.txt`, `loo_NN.brief.json` and `manifest.json` into `<dir>` and the key apart from them. Fewer eligible posts than requested: it writes what it can and says so.
2. For each item a separate subagent reads only that item's `.draft.txt` and `.brief.json` (no tracker, no key, no other items) and predicts the relative-views tier. Collect `{"loo_01": {"tier": "low|mid|high", "verdict": "optional", "discourse": "optional"}}` in one file.
3. `python scripts/audience.py loo score --key <key file> --answers <file> --json`.

Reading it:

- It reports tercile accuracy and pairwise ranking accuracy for the agents, the nearest-neighbour baseline and the account median, each with a 95% Wilson interval, plus the distance between predicted discourse and the labelled mix. Chance for terciles is 0.333.
- Believe `conclusion` literally. "Beat the baseline" requires non-overlapping intervals. Overlap means no demonstrated advantage: tell the user to trust the baseline call and treat agent output as qualitative.
- Caveats to state: agents and labels were built from the whole tracker, so this is an upper bound for the agents (hindsight leakage); pairwise intervals are optimistic because pairs share items; 24 items give wide intervals.
