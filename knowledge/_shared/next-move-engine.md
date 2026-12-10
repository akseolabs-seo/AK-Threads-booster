# Next Move Engine

Version: 1.3.0

Use this when `/topics`, `/draft`, `/analyze`, or `/review` needs to recommend what kind of post should come next.

The engine is not a formula bank. It is a decision layer:

```text
Red-Line Filter -> Signal Targeting -> Psychology Fit -> Anti-AI Texture -> Next Move
```

## Core Rule

A next move is valid only when it can answer all four questions:

1. Which R risks must be avoided?
2. Which S signal should this post strengthen?
3. Which audience psychology mechanism makes that signal plausible?
4. Which anti-AI texture prevents the post from sounding templated?

If a proposed move cannot name its R risks and S targets, do not put it in the queue.

The move must also name the recommender-decision stage it is trying to affect, the
distribution hypothesis (or `unknown_not_proven`), and one test variable. These
fields keep a useful tactic from being mislabelled as a universal algorithm rule.
Read `knowledge/cards/recommender-card.md` in standard mode and the full
`knowledge/_shared/recommender-decision-layer.md` when the stage is ambiguous.

## Three-Axis State

Read `compiled/account_state.md` when available. It summarizes:

- Algorithm state: reach, reply behavior, share behavior, freshness pressure, and red-line watch.
- Audience psychology state: hook payoff, useful tension, concrete experience, and retellability.
- Anti-AI state: possible template feel, over-polish, generic phrasing, and missing personal judgment.
- Momentum state: whether recent posts are running above, below, or near the account median.

The tracker remains the source of truth. If the compiled state is stale or weak, say so and verify against `threads_daily_tracker.json`.

## Momentum Rule

Momentum is a bounded adjustment signal, not a promise.

- `momentum_score > +0.05`: the account is currently above baseline. Prefer a next move that extends the same audience promise or semantic neighborhood, unless freshness risk is high.
- `momentum_score < -0.05`: the account is below baseline. Prefer changing topic cluster, hook framing, or content type instead of repeating the same pattern harder.
- `-0.05 <= momentum_score <= +0.05`: treat as neutral. Choose by comment demand, freshness, and S/R fit.

Never tell the user that momentum guarantees reach. Use phrasing like:

```text
近期動量偏正，所以這個方向值得延續；但還是要先避開 R5 題材疲勞。
```

## Personal Signal Memory

Read `compiled/personal_signal_memory.md` when available.

This file stores personal account signals only. It must not become:

- a generic case-study library
- a universal growth advice file
- a formula list
- a reason to copy wording from old posts

Use it as a compact memory of what repeatedly seems to matter for this account.

## Signal Weight Overrides

Read `compiled/signal_weight_overrides.md` when ranking moves by which S signal they strengthen.

Official Threads signals define candidate features, not universal numeric weights. Use an account override only when it has sufficient n and a backtest-worthy association. When `global_status` is `insufficient`, make no numeric adjustment and do not rank a move from a cross-app multiplier.

## Queue Files

Read `compiled/next_move_queue.md` when available.

Each move should include:

- Algorithm Target: positive S signals to strengthen
- Must Avoid: R risks to check before drafting
- Stage Hypothesis: eligibility/context, distribution, action, quality/trust, slate, or measurement
- Distribution Hypothesis: observed account/platform evidence, or `unknown_not_proven`
- Primary Action: one intended useful behavior
- Negative Experience: one outcome to reduce
- Test Variable: one change and its proof window
- Use When: account-state condition
- Good For: likely business or audience effect
- Human Texture: anti-AI and psychology guidance

## Default Moves

### 補人格判斷

Use when the account has enough information value but lacks personal judgment, constraint, or lived texture.

- Targets: S2 deep-comment trigger, S3 dwell time, S8 trust graph
- Avoid: R4 low-originality, R10 unlabeled AI content, R12 stacked soft risks
- Human texture: concrete experience, tradeoff, limitation, or a small moment of uncertainty
- Decision layer: quality/trust and action; primary action is a substantive reply, with the case or constraint as the test variable

### 澄清分歧

Use when the account needs better discussion quality without turning into engagement bait or rage bait.

- Targets: S2 deep-comment trigger, S7 semantic consistency, S9 recommendability to strangers
- Avoid: R1 engagement bait, R2 clickbait, R7 sensationalist sensitive-topic framing, R8 negative feedback trigger, R12 stacked soft risks
- Human texture: a real distinction with evidence, not a broad attack or artificial controversy
- Decision layer: comprehension and action; primary action is an on-topic reply, not a generic engagement ask

### 擴散型實用觀點

Use when the account needs stranger-fit and shareability, and the topic still has freshness budget.

- Targets: S1 DM-sharing potential, S3 dwell time, S9 recommendability to strangers, S14 topic freshness budget
- Avoid: R3 hook-content mismatch, R4 low-originality, R5 consecutive same-topic posting, R6 low-quality link destination, R9 topic mixing
- Human texture: one clear retellable point plus personal judgment; avoid generic AI checklist structure
- Decision layer: eligibility/comprehension and portability; primary action is a useful share, with semantic freshness as the test variable
- Note: keep the link out of the body (first comment or last part of the thread); a high-quality destination is still required (see `red-lines.md` R6)

### 主動回覆擴散（海巡）

Use when reach is compressed or the account needs new-audience exposure cheaply. Under the current stranger-first distribution (operator-observed 2026-07, see `operator-observations.md`), outbound replies to others' posts are the cheapest exposure lever — Mosseri: the fastest-growing creators reply roughly as much as they post.

- Targets: S9 recommendability to strangers (primary — replies surface the account to new audiences), S7 semantic consistency (reply inside your topic clusters), S8 trust graph
- Avoid: R1 engagement bait (no spammy copy-paste reply patterns — low-effort volume replying is itself a red-line risk), R8 negative feedback trigger
- Human texture: add a case, a respectful counterpoint, or an extension — push the other person's post one step forward; quality over volume
- Decision layer: distribution hypothesis and trust; primary action is a useful conversation, and discovery surface remains account-observed or unknown
- This is an account-level activity, not a post: log it in the tracker's `account.outbound_reply_activity` so `/review` can correlate it with reach

### 輪換切角（防 Topic Fatigue）

Use when the last several posts share one angle or sentence shape. Keep the domain, change the angle: case teardown, a pitfall you hit, answering a reader's counterexample, a data or screenshot breakdown.

- Targets: S14 topic freshness budget, S7 semantic consistency
- Avoid: R5, R9
- Human texture: a different kind of evidence, not a reworded repeat
- Decision layer: slate/portfolio; test variable is the angle

## User-Facing Language

Mirror the user's language in the current run.

If the user writes in Chinese, use clear Chinese and avoid unnecessary English jargon. If an English term or internal ID is necessary, explain it in Chinese the first time:

- `S2` means "深留言觸發", or whether a post can invite real, detailed replies.
- `S9` means "陌生人推薦性", or whether people who do not know the account can still understand why the post matters.
- `R1` means "互動誘導", such as asking people to comment, like, share, or tag only to boost reach.

If the user writes in English, use normal English professional terms freely. Still explain internal IDs such as `S2` or `R1` the first time because those are AK體-specific labels.

Avoid dumping internal labels into user-facing output. Internal labels are for precision; the user should receive clear decisions.

## reason + strip_when

Reason: AK's next-step recommendations must be algorithm-based without becoming a template or formula system.

Strip when: The skill no longer recommends next-post direction, or the R/S signal system is replaced by a better canonical decision layer.
