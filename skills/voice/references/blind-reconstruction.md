# Blind reconstruction (`/voice` step 6)

Purpose: test the pipeline on posts the model has not seen. Never write into the user's real `compiled/voice/`.

1. Pick 2 recent usable posts the user confirms they wrote themselves (not in `assisted_ids` or `assisted_ranges` of `voice_authorship.json`). Ask for consent to use them as held-out tests.
2. Write a one-sentence brief for each: topic, angle, format (`single` or `thread`). Do not quote or paraphrase the post's lines.
3. Create a temp directory. Copy `threads_daily_tracker.json`, `brand_voice.md` and `voice_authorship.json` into it, remove the two chosen posts from the copy's `posts` (list or id-keyed dict), and build there: `python scripts/voice.py --tracker <tmp>/threads_daily_tracker.json build`.
4. For each brief: `python scripts/voice.py --tracker <tmp>/threads_daily_tracker.json packet --brief "<brief>" --format <single|thread>`, write the post from the exemplars the way `/draft` does (card is a checklist, not a generator), then `check --draft-file <file>` and fix flagged spans only, at most two rounds.
5. Save `[{"original": "...", "generated": "..."}, ...]` to `<tmp>/pairs.json` and run `python scripts/voice.py --tracker <tmp>/threads_daily_tracker.json eval --pairs <tmp>/pairs.json`.
6. Show each pair side by side with the percentile and flags. Ask which lines feel "not me". If the user supplies a corrected version, run `python scripts/voice.py --tracker threads_daily_tracker.json learn --draft-file <generated> --final-file <corrected>` against the real data root.
7. Delete the temp directory. Report the pair result with n = 2 and say two posts prove little.
