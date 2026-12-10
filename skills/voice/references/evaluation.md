# Evaluation (`/voice` step 8)

Two separate tools. Neither proves that drafts pass as the author.

## 1. Checker: obvious-mismatch detector

`python scripts/voice.py eval` tests the checker on this account's own posts against texts that are not the author's. Explain in plain words: AUC 0.5 is chance, 1.0 is perfect separation; give the sample size and which signal families carry it. A passing check means the draft has no obvious mismatch. It never means "sounds like the author".

## 2. Blind judge test on holdout posts

Needs `voice_holdout.json` (step 1). The generator never saw these posts. Use a temp directory outside the data root.

1. **Validate the judge first.** `python scripts/voice.py holdout todo` lists holdout posts. For each, write a neutral paraphrase with the instruction in `references/pairs.md`. Save `[{"id": "<holdout post id>", "neutral": "<paraphrase>"}]` and run `python scripts/voice.py judge make --validate --pairs <file> --out <dir>`. Give the judge `<dir>/items.json` only (never `key.json`); it answers A or B per item. Save `[{"item_id": "v0001", "choice": "A"}]` and run `python scripts/voice.py judge score --key <dir>/key.json --answers <file>`. If `validation_ok` is not true (accuracy of picking the real post over its paraphrase is near chance), stop: report that the judge cannot tell, show its accuracy, and do not report any verdict about drafts.
2. **Generate drafts blind.** For each holdout post write a neutral brief (topic, angle, format; no quoted lines). Run the `/draft` writing flow with `python scripts/voice.py packet --brief "<brief>" --format <single|thread>` (holdout posts cannot be retrieved) and `python scripts/voice.py check`, but skip persistence. Save `[{"id": "<holdout id>", "original": "<real post text>", "candidates": {"draft": "<generated text>"}}]`; add other candidates (for example a draft from an earlier version) under other names to compare them.
3. `python scripts/voice.py judge make --pairs <file> --out <dir> --k 5`. A judge answers `<dir>/items.json`; then `python scripts/voice.py judge score --key <dir>/key.json --answers <file>`.
4. **Judge independence.** Prefer a separate agent or subagent, or a different model from the generator, when the host offers one, and give it only `items.json`. When the same model judged, say so plainly in the report and lower the weight of the result.
5. **Read the score.** `original_vs_candidate`: the share of items where the judge picked the real post; 0.5 means it cannot tell draft from original, higher means the draft is detectable. `candidate_vs_candidate` shows which version reads more like the author. Report every number with its Wilson interval and n; with small n say the interval is wide.
6. **Structural check.** Save `[{"original": "...", "generated": "..."}]` and run `python scripts/voice.py eval --pairs <file>`; report the move-frequency distance and which moves the drafts lack.
7. Delete the temp directory. Offer to run `python scripts/voice.py learn --draft-file <generated> --final-file <user's corrected version>` for any draft the user corrects.
