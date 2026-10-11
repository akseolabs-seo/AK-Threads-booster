# Cross-Platform Recommender Decision Layer

Version: 1.0.0

`reason`: 把公開推薦系統原始碼中可跨平台的判斷結構，轉成 AK-Threads-Booster 在選題、起草、分析、預測與復盤都能使用的決策契約；避免把某個平台的內部常數誤當成 Threads 規則。

`strip_when`: AK-Threads-Booster 有一個更好的、由 Threads 官方或帳號實測完整證明的分發決策層，且它已取代本文件的階段、決策表與證據邊界。

## Scope

This is a portable operating layer distilled from the public [`xai-org/x-algorithm`](https://github.com/xai-org/x-algorithm) source snapshot used by X Booster. It carries over the shape of a recommender decision, not X's implementation, constants, model weights, or serving configuration.

This file is an **operational inference** for AK-Threads-Booster. It is not a claim that Threads exposes these exact internal stages. Threads-specific rules still come from `knowledge/algorithm.md`, `knowledge/_shared/red-lines.md`, `knowledge/_shared/operator-observations.md`, and the user's tracker, in that order of applicable evidence.

## Evidence labels

Every important conclusion should carry one of these labels, explicitly or in the audit tag:

| Label | Meaning | What it permits |
|---|---|---|
| `source_mechanism` | A mechanism directly read in the pinned public X source | Explain the abstract pattern; do not predict Threads distribution |
| `threads_observed` | A current Threads official statement, policy, or dated platform observation already accepted by the Threads knowledge base | Use only within that documented claim and date |
| `account_observed` | A pattern in this account's tracker with post IDs, sample size, metrics, and alternatives where available | Calibrate this account; never silently promote it to a platform rule |
| `operational_inference` | A bounded writing or testing decision derived from one of the above | Recommend one action or experiment, never a guarantee |
| `unknown_not_proven` | The source, discovery surface, causal link, or live serving state is unavailable | Keep the field unknown and downgrade the claim |

Source mechanism is not platform evidence. A Threads post winning in the user's history is not X evidence. A local checklist passing is not proof of recommendation, impressions, or causality.

## The stage map

Use these as diagnostic stages in the workflow. They are a map for finding the next decision, **not** a claim about Threads' private pipeline.

### 1. Eligibility and context

Question: can the intended reader understand what this post is about without an adjacent post, private conversation, or unstated backstory?

Typical failure: a strong idea is inaccessible to a cold reader, or a safety/trust concern blocks the post before quality can matter.

Useful proof: cold-reader explanation, red-line scan, factual/link/media check, and the exact missing context.

### 2. Distribution hypothesis

Question: what kind of reader or surface could plausibly encounter this post, and why would the concept be relevant there?

Typical failure: the author calls a post “algorithm-optimized” without naming whether the idea is based on account history, semantic fit, an observed discovery surface, or only a hope.

Useful proof: known `discovery_surface`, topic/semantic cluster, comparable post IDs, or `unknown_not_proven` when none exists. Do not infer follower/stranger mix from views alone.

### 3. Reader action design

Question: what is the one primary useful behavior this post is designed to earn, and what secondary behavior is acceptable?

Typical failure: trying to maximize likes, replies, reposts, shares, follows, clicks, and dwell simultaneously, which produces an unclear post and empty CTA.

Useful proof: an explicit action vector plus the rate or qualitative sample that can later test it. An action target is a design hypothesis, not a probability.

### 4. Quality and trust gate

Question: does the post earn attention with a true, relevant, useful proposition rather than bait, manipulation, repetition, or unsupported certainty?

Typical failure: a later score or high historical engagement is used to excuse a red line, misleading hook, low-quality destination, or synthetic voice.

Useful proof: canonical R scan, hook-to-body payoff, source/personal-fact check, destination/media check, and the remaining risk.

### 5. Slate and portfolio role

Question: how does this post fit the recent account portfolio in angle, concept, format, register, and purpose?

Typical failure: repeating the same semantic cluster or hook promise because one old post performed well, causing fatigue and giving the learning loop no clean comparison.

Useful proof: recent-window comparison, semantic-cluster freshness, `slate_role`, and one named dimension that is deliberately held constant or changed.

### 6. Measurement and learning

Question: what observation would distinguish the hypothesis from a coincidental result?

Typical failure: raw likes are treated as a universal rank score, one post is treated as causal proof, or several variables change at once.

Useful proof: impressions/views denominator when available, action rates, useful-reply/share quality, matched comparison set, measurement window, and one next test.

## Decision sheet contract

Before substantive drafting or a next-topic recommendation, fill this sheet. If a field is not known, write `unknown_not_proven`; do not fill it with a platform-sounding guess.

```text
Objective:
Target reader / context:
One proposition:
Concept and semantic neighborhood:
Distribution hypothesis:
  evidence label:
Primary action:
Secondary action:
Negative experience to avoid:
Stage bottleneck / stage being tested:
Hard-gate status:
Slate role:
One test variable:
Measurement window and proof:
Confidence / missing evidence:
```

### Field rules

1. **One objective.** Choose one main outcome. Other outcomes are supporting observations, not equal optimization targets.
2. **One proposition.** State the entity, tension, mechanism, example, or consequence in one sentence. A post can be rich, but its center cannot be diffuse.
3. **Coherent neighborhood.** Add real related terms only when they improve comprehension. Topic tags and repeated keywords are not secret retrieval controls.
4. **Independent candidate.** The opener and body must establish enough context and payoff for the intended reader. A reply can be relational, but label that context rather than pretending it is an original discovery post.
5. **Natural action.** Design the information so the primary action is useful: portable insight for sharing, real distinction for replies, clear value for a follow, or a relevant extension for a click. Never ask for an empty action just because it is measurable.
6. **Negative experience is explicit.** Name the one likely harm to reach or trust: irrelevance, repetition, aggression, bait-and-switch, unsupported claim, low-quality destination, or manipulation. Use the canonical red-line file for hard warnings.
7. **Stage is a hypothesis.** A low-view post is not automatically a retrieval failure; a high-view/low-reply post is not automatically a discovery success. State what evidence would change the diagnosis.
8. **Portfolio role is not a boost.** “Original discovery”, “reply/conversation”, “proof/example”, “recap”, and “personal observation” describe the post's role. They do not carry a universal multiplier.
9. **One test variable.** Do not change topic, hook, length, media, CTA, timing, and format together. If several change, label the result hard to learn from.

## Diagnosis order

When a draft or result is weak, inspect in this order and stop at the first confirmed blocker:

1. hard gate or missing trust/context;
2. proposition and cold-reader comprehension;
3. hook promise and early body payoff;
4. primary action fit and portability;
5. semantic freshness and portfolio collision;
6. measurement quality and alternative explanations.

Do not reverse-engineer a hidden stage from a single metric. If no stage survives evidence, report `unknown_not_proven` and choose a safe, narrow test.

## What transfers and what does not

| Distilled pattern | Safe AK use | Boundary |
|---|---|---|
| Candidate isolation | Run the cold-reader test; make each original post stand alone | Does not prove Threads has the same candidate-ranking implementation |
| Multiple action predictions | Pick one primary action and one secondary action; measure separately | Do not add public counts as if they were hidden model inputs |
| Semantic representations | Keep one concept and a coherent entity/mechanism/example neighborhood | No keyword, hashtag, or topic-tag stuffing claim |
| Pre-score quality/visibility gates | Apply the canonical Threads R/S and trust checks before polishing upside | Do not recreate hidden moderation or promise a demotion without a documented rule |
| Recent history and diversity | Use recent-window fatigue, angle/format balance, and matched comparisons | No universal decay window, slate score, or portfolio multiplier |
| Impression-normalized measurement | Use views/impressions denominators when available; preserve raw counts | Missing denominator means the rate is unknown, not zero |
| Feedback loop | Save hypothesis → actual result → bounded next test | One post never establishes causality |
| Viewer/action sequence modeling | Use the user's own history as a prior when available | X viewer features and model representations do not transfer to Threads |
| X inventory, ranking weights, and serving constants | None | Do not port Thunder, SimClusters, Phoenix, UAS windows, VF rules, X cold-start thresholds, OON factors, or X action weights |

## Rule ledger

These are the durable rules this layer adds. Each has a failure mode, trigger, behavior, proof surface, and strip condition.

| Rule | Trigger | Failure mode | Changed behavior | Proof surface | Strip condition |
|---|---|---|---|---|---|
| Stage before tactic | User asks for “algorithm optimization”, a plan, or a post underperforms | A generic CTA or hook fix is applied to the wrong bottleneck | Name one stage and what would falsify it | Decision sheet plus audit diagnosis | A better evidence-backed diagnostic layer replaces it |
| Candidate isolation | Original/discovery post or stranger-fit question | Reader needs an earlier post to understand the point | Run the cold-reader test and repair context/payoff before reach tactics | Verbatim cold-reader result and post text | All supported post formats have reliable standalone context evidence |
| Action vector | Draft has multiple CTAs or vague “engagement” goal | Empty asks produce shallow or misleading optimization | Choose primary, secondary, negative experience and a natural design | Action-specific rates and useful-response sample | Tracker exposes a better validated objective model |
| Semantic neighborhood | Topic selection or draft has diffuse keywords/tags | Retrieval hope replaces a clear proposition | State one concept and related mechanism/example terms | Topic/cluster fields and comparable posts | Native semantic retrieval makes this contract redundant |
| Portfolio role | Repetition, series, or consecutive same-angle planning | One winner is copied until freshness and learning degrade | Label role, compare recent window, vary one portfolio dimension | Recent-window/cluster proof and `slate_role` | Account-level diversity model is validated and replaces the heuristic |
| Measurement discipline | Review, prediction, or experiment | Raw counts or one post are mistaken for causal ranking evidence | Use denominators, matched sets, uncertainty, and one next test | Tracker snapshots, rates, sample size, hypothesis chain | Native experiment attribution is available and reliable |

## Output minimum

For a plan or draft, show the decision sheet before or immediately beside the prose. For an analysis, report the single bottleneck stage and the pointed line-level change, if any. For a review, preserve:

```text
post_id -> decision sheet -> actual window -> action rates/quality -> matched comparison -> observed stage -> bounded next test
```

If any link is missing, name the missing proof surface and downgrade the conclusion. Do not replace missing evidence with confidence language.
