---
name: topics
description: "Mine comments and history to recommend the next worthwhile topics and save chosen ideas to the workspace. 選題、靈感、下一篇寫什麼. Triggers: topics, topic, ideas, 選題, 寫什麼."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, WebSearch, WebFetch
---

# /topics — pick the next topic

Recommend the next most worthwhile topics for this account: ones the audience actually asked for, that still have freshness left, and that give the next post a better chance to travel. Not generic traffic chasing.

Read `knowledge/_shared/runtime.md` first. Load, via `knowledge/INDEX.md`: `_shared/next-move-engine.md`, `cards/psychology-card.md`, `cards/algorithm-card.md`, `cards/recommender-card.md`, `data-confidence.md`. Go `deep` (full sections) only for an external-freshness or suppression ambiguity, or a topic audit. Load `_shared/recommender-decision-layer.md` when a stage or distribution claim is ambiguous (stages are workflow hypotheses, not Threads internals).

## Inputs

`threads_daily_tracker.json` (required; else `/setup`), compiled `account_wiki`, `account_state`, `personal_signal_memory`, `next_move_queue`, `post_feature_index.jsonl`, `cluster_wiki.json`, `recent_window`, `signal_weight_overrides`; `style_guide.md`, `concept_library.md`; `threads_workspace.json` `ideas[]`; an optional user topic bank (read, never modify).

## Steps

0. **Own material first.** Per `knowledge/_shared/proactive-playbook.md` (A and B): mine past conversations, memory and notes the tools can read (otherwise ask the user to paste a recent thought) for first-hand experience, counter-intuitive findings, concrete pitfalls and real cases; drop truisms. Then look for hot topics inside the user's own field only, never cross-field trends. Give each item its proposition, reader pain and why it beats the neighbouring posts.
1. **Comment demand.** From the tracker: recurring questions, pain points, misconceptions, angles, strongest emotional reactions. Rank the user's own replies as stronger demand: reply followed by a follow-up question (highest), long answer (high), same question on several posts (medium), one-off (weak). Show validated demand first.
2. **History.** Recent topic distribution, performance by content type, best view/reply/share topics, DM-share potential if recorded. Use compiled memory first; read tracker detail only for the clusters that drive a recommendation.
3. **Semantic freshness.** Follow `references/freshness-signals.md` (Step 2.5): suppress `fatigue_risk = high`, boost long-untouched high performers.
4. **Candidates.** Build from the next-move state, recent distribution, performance, comment demand, days since the last post, content-type balance, semantic-neighbourhood fit, concept-library extensions, and open `ideas[]`. For each candidate fill: one proposition and semantic neighborhood, distribution hypothesis plus evidence label, primary action, negative experience to avoid, slate role, one test variable. Rank no candidate from a hidden-platform claim; without discovery-surface data or account history the hypothesis is `unknown_not_proven` and the recommendation stays directional. Where `compiled/signal_weight_overrides.md` shows a signal `contradicts` its universal weight with enough n, trust the account data and say so.
5. **External freshness.** Follow `references/freshness-signals.md` (Step 3.5): reuse unexpired query-matched log entries, else search each candidate and classify Green, Yellow (reframe) or Red (drop and replace). If search is unavailable mark `freshness_external: unverified`. Append one audit line per checked candidate to `threads_freshness.log`; never mark `performed` for a search that did not run.
6. **Monthly sync.** On the first run of a calendar month, or on "更新演算法", offer the check in `references/monthly-sync.md`. Offer only; never block.
7. **Output.** Name the recommended next move first, in the user's language (no unnecessary English, explain `S2` style IDs). Then 3 to 5 recommendations:

```text
### Recommendation N: [topic]
- Source: comment demand / historical high performer / concept extension / content balance
- Reasoning: [data-backed]   - Related posts: [best comparable and why]
- Estimated range: [directional only when data is thin]
- External freshness: Green / Yellow with reframe / Unverified   - Self-repetition: None / Recent / High
- Suggested angle: [1-2]   - Notes: [concept reminder, freshness caution]
- Decision layer: [stage bottleneck / distribution hypothesis + evidence label / primary action / slate role / one test variable]
```

Close with: comment-insight summary, days since the last post and recent distribution, and any freshness or repetition warnings.

8. **Save chosen ideas.** When the user picks (or says "save these"), append each to `ideas[]` in `threads_workspace.json` (`source: "topics"`, `status: "new"`, short `evidence`; shape in `templates/workspace-template.json`). Create the file from the template if absent. Follow FAILSAFE: re-read, bump `revision`, backup, atomic rename. Never save without the user's pick.

## Degradations

- `Directional` data: generic ideas with a clear upgrade condition, no account-specific proof. `Weak`: lean on comment demand over performance patterns.
- No comments: say the recommendations rest on performance history. Under 5 posts: ask for more history or pasted samples.
- Last post 3 or more days ago: note that the comeback post matters and bias toward a topic type the user historically handles well.
