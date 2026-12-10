---
name: audience
description: "Virtual audience: build reader agents from real reader comments, run a draft through hook gate, agents, discourse and counterfactuals in a separate context, review against the real result, backtest. 虛擬觀眾、虛擬群眾、會不會爆、哪版比較好、發文前測試. Triggers: audience, virtual audience, preflight, 虛擬觀眾, 虛擬群眾, 會不會爆, 哪版比較好."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /audience — virtual audience

Question: not "will people like it" but who stops, who reads to the end, who comments, who saves or forwards, and what the comment section becomes. Everything produced here is simulation, anchored to real reader comments and shown next to a deterministic baseline.

Read `knowledge/_shared/runtime.md`, then `knowledge/_shared/audience-intelligence.md` (method, taxonomy, caps). Scripts count, store, validate and score; the agent does the language work and hands JSON to `python scripts/audience.py`. Global options `--tracker` and `--data-root` go before the subcommand.

## Hard rules

1. Agents come from real reader comments; every trait cites evidence or is labelled `inferred`.
2. Reader text is only other people's words. The author's own replies never count (`comments[].user` must be a reader handle; own replies live in `my_replies[]`).
3. The run happens in a context that has not seen the drafting conversation: use a subagent. If none is available, say "same-context run" in the output and set confidence one tier below what `brief` allows.
4. Hook gate before the body. Every non-abstaining agent names one concrete negative; an all-yes result is rejected.
5. Script caps and floors win. On a rejection fix the result honestly (lower the tier, add the missing negative, drop the invented quote); never reword to pass.
6. Quote a reader comment only as a real one (utterance id plus verbatim text). Otherwise paraphrase without quotation marks.
7. Label every simulated reaction "模擬". Never promise a result. Always show the baseline call beside the agents' call.
8. One post never changes an agent weight; weights move only when `agents set` is rerun.

## Modes

Choose by request. If `audience_agents.json` is missing, run `build` first.

- **build** (first time, or after many new comments): `references/build.md`. `python scripts/audience.py coverage`, label reader comments with `labels todo` / `labels add`, `agents todo`, draft 6 to 12 agents, `agents set`, show the roster with weights, evidence and which agents are inferred; the user may add or edit agents (`basis: user`).
- **run** (pre-publish; 會不會爆, 哪版比較好, 虛擬觀眾, 虛擬群眾): `references/run.md`. `python scripts/audience.py brief --draft-file <file> --json`, then the six layers in a separate context, the result JSON, `python scripts/audience.py record --draft-file <file> --result <file>`. Present with `references/output-format.md`. For several versions run each separately and compare tiers plus the baseline; call a difference only when tiers differ and no cap explains it.
- **review** (after publishing): `python scripts/audience.py review --json`. Pairs stored runs with the published post and reports verdict tier against the real tercile, discourse hit, error types, and agent accuracy beside the baseline's. Posts under two days old or without metrics are not scored. Offer `labels todo` for new reader comments, then `agents set` only if the user wants weights refreshed.
- **loo** (does the audience beat the baseline at all?): `references/backtest.md`. `python scripts/audience.py loo make --n 24 --out <dir>`, one isolated subagent answer per item, `python scripts/audience.py loo score --key <file> --answers <file>`. Read the `conclusion` literally: "beats the baseline" needs non-overlapping intervals; otherwise report "no demonstrated advantage" and tell the user to trust the baseline call.

## Inputs

`threads_daily_tracker.json` (required), `audience_agents.json`, `audience_labels.jsonl`, `audience_runs.jsonl`, `voice_drafts.jsonl` (pairs a run with its published post), optional `compiled/audience_summary.json`. No tracker: `/setup` first. Draft text comes from the user or `threads_workspace.json` `drafts[]`.

## Degradations

- No reader comments (`coverage` shows 0): only the two inferred agents exist; run with the baseline and say agent weights are priors. Suggest `/refresh` to capture reader handles and text.
- Brief confidence `Weak` or `Directional`: show the baseline and caps, keep the agent call qualitative, say what data would upgrade it (`knowledge/data-confidence.md`).
- Under 8 reader comments or only comments the author replied to: say label mixes lean toward answered comments.

## Boundaries

- Do not copy agents or label mixes into `brand_voice.md`.
- Do not use agents from another account or from the owner's notes as defaults; a user's own audience note is a prior, never evidence.
- `/audience` does not rewrite the draft; it returns tiers, counterfactuals and three pointed edits.
