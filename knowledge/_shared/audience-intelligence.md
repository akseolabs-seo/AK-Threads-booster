# Virtual Audience (虛擬觀眾 / 虛擬群眾) — method

The method behind `/audience`. Account-agnostic: no reader types, word lists or thresholds belong to any one account; everything is derived from the user's own tracker or labelled `inferred`.

## The idea

Do not ask "will people like it". Ask: who stops, who reads to the end, who comments, who saves or forwards, and what the comment section becomes. The answer is a decision aid with a visible baseline next to it, never a prediction of virality.

The earlier (2.x) version failed because the model that wrote the draft role-played invented readers and scored its own work: agents without data, one context, everyone friendly, no calibration. Every guard below answers one of those failures.

## Six layers

Run in this order; the order is part of the method.

1. **Historical similarity.** Nearest neighbours, top-quartile analogs and the recent-fatigue set, each with real metrics relative to the account baseline. The draft is never scored in isolation.
2. **Hook-only gate.** Each hook-reading agent decides stop or scroll from the first one to three sentences (about the first 60 characters) alone, before the body is read. A good body cannot rescue a hook a stranger scrolls past.
3. **Comment-type inference.** The labelled reader comments on the analogs (and the post's engagement shape where comments are missing) set which agents matter for this draft. Weights come from data, not from taste.
4. **Agents.** The relevant agents react in a forced structure: stop, read-through, comment, save or forward as yes, maybe or no; a first reaction, one positive, one concrete negative, one change that would win them. Abstaining ("not my post") is allowed and must be explained.
5. **Discourse.** What the first wave of comments would become (see Discourse types) and what that does to the second wave.
6. **Counterfactuals and backtest.** At least three interventions compared before publishing; after publishing, the stored run is scored against the real outcome, and a leave-one-out backtest says whether the agents beat the baseline at all.

## Guards (hard rules)

| Old failure | Guard |
|---|---|
| Agents invented from nothing | Agents are built from the account's real reader comments and engagement shape. Each trait cites evidence or is labelled `inferred`. |
| Wrong corpus | Reader text comes only from fields that hold other people's words. The author's own replies are excluded and counted. |
| Same model scores its own draft | The run happens in a separate context that has not seen the drafting conversation (subagent, or the panel's own task). If that is impossible, say so in the output and lower confidence one tier. |
| Everyone says nice things | Hook gate before the body; every non-abstaining agent names one concrete negative; an all-positive result is rejected; scripts apply evidence caps the model cannot override. Output is tiers and rankings, not free scores. |
| No calibration | The deterministic baseline is always shown next to the agents' call. Every run is stored and later compared with the real outcome. A leave-one-out backtest reports whether the agents beat the baseline; if they do not, say so. |

Further rules: a "likely comment" may only be a real past comment quoted with its id; one post never changes an agent's weight (weights move only on `agents set` after new labels); every simulated reaction is marked as simulation; the result is never a guarantee.

## Reader corpus

Reader text lives in: `my_replies[]` items (`reply_to` is the reader's handle, `context` the reader's comment) and `comments[]` items that carry a non-author `user` handle. Entries without a handle, flagged as the author's, or carrying the account's own handle are excluded and reported (`author_own_excluded`). When the only source is `my_replies`, label mixes lean toward comments the author chose to answer; the coverage report says so. Check coverage before trusting any mix.

## Comment functions (label taxonomy)

Each reader comment gets one function, written by the agent with a verbatim quote and validated by script. Seed taxonomy; new labels are allowed with a definition.

| Label | Definition |
|---|---|
| `teach_me` | Asks how, asks for steps, tools, a method or an explanation. |
| `agreement` | Agrees or resonates ("this is me", "exactly"). |
| `skepticism` | Doubts the claim, asks for proof, pushes back on the logic. |
| `counterexample` | Offers a case that contradicts or limits the claim. |
| `joke_affinity` | Banter, humour or playful affinity with the author or post. |
| `case_addition` | Adds own experience, an example or extra information in support. |
| `dm_intent` | Wants to talk privately, asks to be contacted, asks for a resource offsite. |
| `status_signal` | Signals expertise or standing, positions self next to the author. |
| `thanks` | Thanks or praises without adding substance. |
| `other` | Fits none of the above. |

`silent_save` is not a label: it is derived from engagement shape (`reply_heavy`, `share_heavy`, `fan_only`, `view_only`, `balanced`, `unknown`, relative to the account's own median rates). A share-heavy post with below-median replies is a silent-save post. Shape is the fallback for posts without reader text; below 5 measurable posts it is `unknown`.

## Audience agents

Six to twelve per account, stored in `audience_agents.json`. Fields: `id`, `name`, `who`, `stop_triggers`, `comment_triggers`, `save_forward_triggers`, `scroll_triggers`, `evidence_bar`, `typical_comments` (real quotes with utterance ids), `evidence.labels`, `basis`.

- `basis: data`: built from labelled comments; weight is computed by script from the evidenced share, shrunk toward zero while few comments are labelled.
- `basis: inferred`: no comment evidence; weight is a capped prior (never above 0.15). Two always exist: `cold_start_stranger` (meets the post in a feed, owes the author nothing) and `silent_saver` (reads, saves or forwards, does not comment).
- `basis: user`: written or edited by the user, preserved across rebuilds. A user's own audience notes may seed names and triggers; each trait still needs evidence or the `inferred` label.

## Discourse types

| Type | What the comments look like | Effect |
|---|---|---|
| 求教 | Questions about steps, tools, cost, how to | Positive; signals substance to the second wave. Typical of how-to and demos. |
| 抬槓 | Argument about feasibility, risk, "is it just a toy" | Reach-positive but can cost trust if the claim looks inflated. |
| 共鳴 | "Same here", banter, encouragement | Warm, moderate; does not always travel. |
| 冷場 | Impressed, nothing to answer | Low. Fix: give readers a concrete question, limit, cost or failure point to engage with. |
| 質疑 | "Too sure, no proof, reads like an ad" | Risky; may reach but harms trust. Fix: add proof, a number, a limit. |

## Evidence caps

The engine caps a tier at `mid` when the draft lacks the feature that dimension needs, unless at least half of the account's own top-quartile analogs (three or more) also lack it:

- Stop: a number, question or quoted term in the first three sentences.
- Depth: enough length or a list/steps to read through.
- Discourse: a question, number or list that gives readers a handle.
- Spread: something to keep or pass on (media, link, number, list).

Fatigue has a floor instead: if recent posts are textually close to the draft, the fatigue risk cannot be below `mid`. A stranger-hook "no" forbids a high Stop tier and the top verdict; fewer than three reliable neighbours caps confidence at Directional.

## Demo and tool posts

These posts most often draw "cool" and no reply: readers cannot tell how to answer, technical readers find nothing to keep, strangers see the author's toy. Treat the caps above strictly and require at least one of: a real demo or screenshot, a short structure or workflow, cost or time or tool list, a failure point or limit, a productisation or trend judgment, or one sentence a non-specialist understands. Without any, Spread and Discourse stay at most `mid`.

## Verdict, tiers and confidence

Tiers are `low|mid|high` for Stop, Depth, Discourse, Spread, plus Fatigue and AI-slop risk. Verdicts: 真爆文候選 (Stop and Spread high, Depth at least mid, fatigue not high, several agents would save or forward), 中高機率 (Stop and Spread at least mid-high, a clear reason to be in the feed, missing proof or a sharp line), 安全文 (solid Depth, weak Stop or Spread; useful, not a breakout), 暫時不要發 (AI-slop or fatigue high, every high-weight agent says "not for me", or no discourse handle). The script enforces caps, floors and the stranger rule; the rest is the method.

Confidence (`Weak`, `Directional`, `Usable`, `Strong`) is capped by the brief from baseline size, scored neighbours and labelled analog comments; the result may be lower, never higher.

## Review and error types

After publishing, `audience.py review` pairs stored runs with the published post and compares the verdict tier with the actual relative-views tercile, the predicted discourse type with the labelled mix, and the baseline's tier with the same outcome. Script error types: `agent_overestimated`, `agent_underestimated`, `hook_gap`, `fatigue_miss`, `none`. The agent may add judgments the script cannot make: `comment_type_miss`, `proof_gap`, `platform_noise` (sample too noisy to update anything). One post adds evidence; it never overturns a stable trend or rewrites weights.

## 不要產生假觀眾

Forbidden: every agent saying good things; presenting generic reader reactions as an accurate prediction; saying "likely to go viral" with no history; presenting an imagined comment as a real one; letting a low-weight agent's taste decide the verdict; rewording a rejected result until it passes.

Required: say which agents carry weight and where each weight came from (label mix, shape, or prior); say which judgments come from history and which are simulation; name the biggest uncertainty; show the baseline call next to the agents' call; downgrade when proof, numbers or structure are missing.

## Confidence gates

Apply `knowledge/data-confidence.md`. Directional data: no audience run beyond the red-line scan and a short note. Weak: a run may be shown only with the baseline and with every claim marked Weak. Usable and above: full run.

## Reason + Strip When

Reason: the user wants the audience question answered with the owner's concept (who stops, reads, comments, saves) while the 2.x failure modes (invented readers, self-scoring, no calibration) stay impossible.

Strip when: the platform exposes real audience survey or native A/B data, or the leave-one-out backtest shows for several accounts that the agents never beat the baseline, in which case keep only the deterministic brief.
