# Audience Evidence Layer

This is the evidence-based audience check that runs **inside `/analyze`** when the user asks "會不會爆", "測試爆率", "哪版比較好", "虛擬觀眾", "preflight", or any pre-publish pressure question.

It is not a focus group, a reader simulation, or a panel of imagined agents. It is a small set of checks grounded in the user's own data. When the data is thin, it degrades to a short qualitative note instead of manufacturing confidence.

## What it runs

For a preflight request, `/analyze` identifies one bottleneck using four evidence gates:

1. **Stop** — does a stranger know the subject and tension? Use same-format Hook analog views only as a proxy.
2. **Keep** — does the first 30% of the body pay off the Hook?
3. **Trust** — is there a concrete case, constraint, mechanism, or source?
4. **Pass-on** — is there one unit a reader can retell or DM? Use shares+reposts/view from close analogs when available.

Each gate cites draft text plus a historical post ID/metric; unavailable evidence is `unknown`. Return only `可發`, `先修一處`, or `證據不足`, with the single highest-impact bottleneck. Comment-type distribution and What-If are optional supporting notes only when they change that decision.

Output is honest about confidence and never claims a viral guarantee.

## Comment-type distribution

`compiled/reader_personas.*` (built by `scripts/build_reader_personas.py`) is an **objective count** of the user's real non-author comments, bucketed by observable wording:

- `teach_me` — asks how/tool/setup/steps
- `agreement` — resonance, "same", agreement
- `skepticism` — asks for proof, feasibility, caveat
- `case_addition` — adds their own case or context
- `other` — no clear keyword signal
- plus a metric-derived `silent_save` signal (share+repost outweighs replies)

Each bucket carries a share %, a real count, real representative quotes, and a confidence tier. A `by_topic` breakdown appears only where a topic has >=4 comments.

Read it as "this is how this audience has historically responded", not "this is how the new draft will do". Do not turn a bucket into a persona and do not invent sample comments.

### Confidence tiers (per bucket and overall)

- `Strong` >=20 comments · `Usable` >=8 · `Weak` >=4 · `Directional` <4.
- Directional buckets are noise-level: mention them, never lean on them.

## Indicator-shape heuristics

When comments are missing, engagement shape is a weaker fallback signal:

- high views vs the comparable baseline, low engagement → the Hook may have worked while depth/action value lagged; without discovery source, do not infer cold vs follower reach.
- high shares/reposts, low replies → silent-spread audience; value is saveable, not argue-able.
- low views, high reply rate → follower-fit worked but cold reach was weak.
- views vs comparable baseline is the closest available Stop proxy; treat it as a proxy, not a measurement.

## Evidence hierarchy

Use the strongest available source in this order:

1. `threads_daily_tracker.json`
2. fresh compiled memory (`account_state.md`, `post_feature_index.jsonl`, `cluster_wiki.json`, `recent_window.md`, `reader_personas.*`)
3. human companion files (`posts_by_topic.md`, `comments.md`, or legacy Chinese equivalents)
4. qualitative note only

Never call this layer data-backed without tracker or companion evidence.

## Confidence gates

Apply `knowledge/data-confidence.md`:

- `Directional`: no distribution scoring. Output the <=3-line psychology note only and mark the audience check as skipped in the Audit Tag.
- `Weak`: comment-type distribution may be shown but every bucket is labeled Weak/Directional; no numeric performance claim.
- `Usable` / `Strong` / `Deep`: full layer may run, subject to runtime depth and config.

## Boundaries

- No causal-lift, "will go viral", or "guaranteed" language. Say "this comparable set historically…" or "this audience tends to…".
- No invented sample comments unless the user explicitly asks for copy examples. Predict comment *types* instead.
- The comment-type distribution is audience-response evidence, not Brand Voice. Do not copy it into `brand_voice.md` as writing rules.

## Reason + Strip When

Reason: The user needs an audience read grounded in their own account — red-lines, historical analogs, and a real comment-type distribution — not a confident invented focus group.

Strip when: The platform provides real audience survey data, native A/B tests, or enough post-level causal experiments to replace historical-analogy audience reads.
