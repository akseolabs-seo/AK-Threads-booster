---
name: today
description: "The daily loop in one command: data freshness, yesterday against your baseline, ideas mined from your own material and field, then draft and check. 今天、今天發什麼、每日流程. Triggers: today, daily, what to post today, 今天, 今天發什麼."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, WebSearch, WebFetch
---

# /today — the daily loop

Decision-first and short. One pass: is the data fresh, how did yesterday's post do against this account's own baseline, which idea next, then hand off to `/draft` and `/analyze`.

Read `knowledge/_shared/runtime.md` first. Use `knowledge/data-confidence.md` only to name the confidence tier of the baseline.

Agents that can read past conversations or search run the full proactive pack in `knowledge/_shared/proactive-playbook.md` (history mining, in-field hot topics, patrol candidates, one ready draft) without waiting to be asked.

## Inputs

`threads_daily_tracker.json` (required; else `/setup`), `threads_workspace.json` (`ideas[]`, `queue[]`), compiled `account_state.md`, `next_move_queue.md`, `cluster_wiki.json`, `recent_window.md`.

## Steps

1. **Freshness.** Read the tracker's `last_updated`. If it is more than 24 hours old (or missing), say so in one line and offer `/refresh` first. Continue with stale data only if the user declines, and label every later number "as of <last_updated>".
2. **Yesterday vs baseline.** Find the post(s) from the previous calendar day (user's timezone). Baseline = median views of the 30 posts before that post, with sample size n (use fewer if the history is shorter; under 8 posts print "baseline too thin" and show raw numbers only). Report views, replies, shares/reposts and the ratio to the baseline in one or two lines. A post under 24 hours old is early data: say so. No post yesterday: say so and give days since the last post. One post is an observation, not a verdict.
3. **Shortlist 3 ideas.** First `ideas[]` with `status: new`, ranked by fit with recent distribution and freshness; fill the remaining slots with `/topics` logic (comment demand, semantic freshness, next-move state; see `skills/topics/SKILL.md`, steps 1 to 4). Each idea: one line, why now (evidence), freshness caution if any. Also draw from the playbook sources (own conversations and notes, same-field hot topics); search externally only inside the user's field. For each idea add the one proposition, the first two sentences and why it beats the neighbouring posts.
4. **Hand off on pick.** When the user picks one (or gives their own), mark it `drafting` in the workspace (FAILSAFE, re-read, bump `revision`) and follow `skills/draft/SKILL.md`. After the draft, offer `/analyze` on the edited text, and optionally a `/audience` run on the chosen draft (simulation, with the baseline beside it; build the roster first if `audience_agents.json` is missing). Deliver ready-to-paste first-comment and 6–8h self-reply copy with the draft, offer `/patrol` for same-field replies, and commit to checking actual 24–36h numbers against the account baseline afterwards (report honestly whether it beat the median or not). If the queue holds a planned slot for today, mention it.
5. **Output.** Lead with the one thing to do now. Shape: freshness line; yesterday line with baseline and n; three ideas; the question "which one?".

## Degradations

- Tracker under 10 posts: skip the baseline, show raw yesterday numbers, say the reference value is limited.
- No workspace file: create it from `templates/workspace-template.json` (without `_docs`) only when saving an idea.
- No compiled memory: use the tracker directly and say so.

## Boundaries

Do not draft, analyze or predict until the user has picked an idea. Never save ideas without a pick. Never invent yesterday's numbers.
