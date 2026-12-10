# 3.1 — Voice 2 (pairs, moves, mind) and Virtual Audience

Date: 2026-10-13 · Branch: `rewrite/v3` · Builds on `2026-10-12-v3-rewrite-design.md`.

## 0. Why

A blind test of the 3.0 voice engine on six held-out posts showed drafts copying
paragraph spacing but regressing to neutral written prose: they lost the author's
structural moves (rhetorical-question opener, a punchline on its own line,
numbered lists, ellipses) and colloquial wording. The 3.0 rewrite also dropped
the cognitive layer (beliefs, judgment frames) and the virtual audience. The
owner wants all three, working for **any** user, not tuned to one account.

Everything here must be account-agnostic: no word lists, agent rosters or
thresholds derived from the owner's data may be hard-coded.

Division of labour (unchanged): **the agent does language work, scripts do
counting, storage, retrieval, validation and scoring.** Scripts never call an
LLM. Every LLM-produced artefact is validated by a script before it is stored
(quoted evidence must exist verbatim in the cited source).

## 1. Voice 2

### 1.1 Neutral pairs (the contrast corpus)

For each usable corpus post the agent writes a **neutral paraphrase**: same
content, facts, order and approximate length, in plain textbook prose with the
author's style removed. Stored in the user's data root as `voice_pairs.jsonl`
(`{post_id, neutral, text_hash, ts}`); it is expensive LLM output, so it is user
data, not rebuildable cache.

Uses:
1. **Few-shot demonstrations.** The packet shows `neutral → real` pairs for the
   retrieved exemplars, so the model sees the transformation, not just the target
   (STYLL; Author Writing Sheets).
2. **Reference corpus for distinctiveness.** Habit phrases and vocabulary are
   ranked by log-odds of the author's posts against the author's own neutral
   versions — same content, style removed. This replaces the bundled-impostor
   display ranking and works for any author and topic.
3. **Judge validation** (1.5).

CLI: `voice.py pairs todo [--limit N] [--json]` (posts lacking a current pair),
`voice.py pairs add --file F` (validate: post exists, hash matches, neutral is
non-empty, length within 0.5–1.6× the original, similarity to the original below
a copy threshold), `voice.py pairs status`.

### 1.2 Moves (structural style)

`voice_engine/moves.py` detects a fixed set of **language-general structural
moves** deterministically, each with a detector, a span and a plain name:

opener type (question / claim / scene-or-time / number / quote / address-reader),
question-then-answer, standalone short line (≤ N chars, own paragraph or line),
numbered list, bullet list, ellipsis, mid-text rhetorical question, colon lead-in,
parenthetical aside, quoted term (「」/""), emoji use, hashtag, link on its own
line, direct address, first-person stance marker position, closer type (question /
call-to-action / link / one-line verdict / open ending), paragraphing (dense /
spaced), sentence-length contrast (a very short sentence next to a long one).

Detectors must not contain author-specific vocabulary. Each returns base rates
per register and up to three real example spans. `profile.json` gains `moves`.

- `packet` returns a **move plan**: the moves of the structurally closest
  exemplar (the "skeleton"), plus the author's base rates, e.g. "opens with a
  question (41% of single posts); one standalone short line; numbered list".
- `check` gains a `moves` block: planned moves present / missing in the draft,
  and moves used that the author almost never uses. This is independent of the
  likeness score.

### 1.3 Rewrite rules

From the pairs the agent induces up to ~12 **rewrite rules** — how this author
turns neutral prose into their own — each with 2–3 quoted `neutral → real`
fragments. `voice.py rules set --file F` validates every quoted fragment exists
verbatim in the cited pair, then writes the block between
`<!-- akb:rules:start -->` / `<!-- akb:rules:end -->` in `brand_voice.md`
(section `## 改寫規則`). The packet includes the rules.

### 1.4 Cognitive layer ("mind")

The agent extracts, with post-id evidence and verbatim quotes:
`beliefs` (3–9; recurring claims about how the field works), `frames` (how the
author judges: what evidence they demand, what they dismiss), `tensions` (pairs
of positions they hold at once), `boundaries` (what they do not claim or would
not say), `recurring_targets` (who/what they argue against). Each item:
`{statement, evidence:[{post_id, quote}], support: n_posts, recency}`.

`voice.py mind set --file F` validates quotes exist in the cited posts, computes
`support`, rejects items with a single post of evidence unless marked `tentative`,
and writes `voice_mind.json` (data root, user-owned) plus the block
`<!-- akb:mind:start -->…end` under `## 我怎麼想` in `brand_voice.md`. User edits
outside machine blocks are never overwritten; a user may strike an item by
adding it to `## 我的補充`.

The packet returns the mind items most relevant to the brief (topic similarity
over the evidence posts). `/draft` uses them at the **angle** stage: what stance
would this author take, what would they refuse to claim. They never override
facts or the user's stated angle.

### 1.5 Two-stage drafting

1. `packet` → pairs, skeleton + move plan, rules, mind items, never-list, learned.
2. **Plan**: stance (from mind), the point of each paragraph, the moves to use.
3. **Write** the post following the skeleton's structure and the rules.
4. Algorithm red-line gate.
5. `check` → fix only flagged spans and missing planned moves; ≤ 2 rounds.
6. `log-draft`.

### 1.6 Evaluation that the generator cannot game

- **Holdout**: `voice.py holdout init [--fraction 0.2]` writes
  `voice_holdout.json` (post ids, stratified by register, fixed). Holdout posts
  are excluded from corpus, pairs, moves, rules and mind. The checker never
  scores against them at draft time.
- **Blind judge test**: `voice.py judge make --pairs P --out DIR` builds
  shuffled A/B items (k reference posts + two candidates, order randomised, key
  stored separately). A judge agent — a different model from the generator where
  available — answers which candidate is by the same author. `voice.py judge
  score` reports accuracy with a Wilson interval.
- **Judge validation first**: the judge must pick the real held-out post over its
  neutral paraphrase well above chance, otherwise its verdicts are not reported.
- **Independent structural check**: move-frequency distance between generated
  drafts and held-out originals.
- The likeness percentile is shown as "obvious-mismatch detector", never as proof.

## 2. Virtual audience

Concept (the owner's "Virtual Audience 2.0" note): do not ask "will people like
it"; ask who stops, who reads to the end, who comments, who saves or forwards,
and what the comment section becomes. Six layers: historical similarity,
hook-only gate, comment-type inference, soul agents, discourse, counterfactual +
backtest. It was removed in 2.x because the drafting model role-played readers
and scored its own draft: sycophantic, uncalibrated. This design keeps the
concept and removes that failure:

| Old failure | Guard |
|---|---|
| Agents invented from nothing | Agents are built from the account's **real reader comments** and engagement shape; each trait cites evidence or is labelled `inferred`. |
| Wrong corpus | Reader text is taken from fields that hold other people's words (`my_replies[].context` with `reply_to`, and `comments[]` only when `user` is a non-author handle). Author-own replies are excluded and reported. |
| Same model scores its own draft | The audience run happens in a **separate agent context** that never sees the drafting conversation; the panel runs it as its own task; chat uses a subagent when the host has one. |
| Everyone says nice things | Forced structure: every agent must give a stop/scroll decision on the hook alone **before** seeing the body, one concrete negative, and may abstain ("not my post"). Scripts apply evidence caps the model cannot override. Output is tiers and rankings, not free scores. |
| No calibration | Deterministic baseline (nearest historical posts) is always shown next to the agents' call; every run is stored and compared with the real outcome; a leave-one-out backtest reports whether the agents beat the baseline. If they do not, the UI says so. |

### 2.1 Reader corpus (`scripts/audience_engine/readers.py`)

`collect(tracker) -> {utterances:[{id, post_id, handle?, text, created_at?,
source_field}], coverage:{…}}`. Coverage reports: number of reader comments,
handles, posts covered, share of posts with any reader text, author-own
utterances excluded, and the known bias when the source only contains comments
the author replied to.

### 2.2 Comment functions and segments (`segments.py`)

The agent labels each reader comment **once** with one function from an open
taxonomy seeded with: `teach_me`, `agreement`, `skepticism`, `counterexample`,
`joke_affinity`, `case_addition`, `dm_intent`, `status_signal`, `thanks`, `other`
(new labels allowed with a definition). Labels are stored in
`audience_labels.jsonl` (`{utterance_id, label, quote, text_hash}`); the script
validates that `quote` is a verbatim span of the comment. Scripts then compute
the mix overall, per topic and per post, with sample sizes, and the engagement
shape per post (reply-heavy / share-heavy / view-only / fan-only) for posts
without reader text. `silent_save` is derived from shape, never from labels.

### 2.3 Audience agents (`agents.py`, user-owned `audience_agents.json`)

6–12 agents per account, generated by the agent from the segments and then
editable by the user. Each: `id`, `name`, `who` (one line), `weight`
(0–1, computed by script from evidenced share; inferred agents get a capped
prior), `stop_triggers`, `comment_triggers`, `save_forward_triggers`,
`scroll_triggers`, `evidence_bar`, `typical_comments` (**real quotes only**, with
utterance ids), `evidence:{labels, n_comments, posts}`, `basis: data|inferred|user`.
Two agents always exist and are marked `inferred`: the cold-start stranger and
the silent saver. A user's own agent notes are respected as `basis: user`.
`audience.py agents set --file F` validates quotes and recomputes weights.

### 2.4 Pre-publish run

`audience.py brief --draft-file F [--json]` (deterministic packet):
hook extract (first 1–3 sentences and first ~60 characters), draft features
(length, links, numbers, list, media hint, question ending), `nearest_neighbors`
(3–5), `top_quartile_analogs`, `recent_fatigue_set`, each with real metrics
relative to the account baseline; reader-comment mix on those analogs; the
per-post agent weights implied by that mix; **baseline call** (tier from the
neighbours' relative performance, with n); evidence caps that apply; confidence
tier from sample sizes.

The audience agent then produces a result JSON:
`hook_gate` (per hook-reading agent: stop yes/no, reason, friction — decided
before the body), `agents` (per relevant agent: stop, read_through, comment,
save_forward as `yes|maybe|no`, first reaction, one positive, one negative, one
change that would win them; abstain allowed), `discourse` (one of 求教 / 抬槓 /
共鳴 / 冷場 / 質疑 + why), `tiers` for Stop / Depth / Discourse / Spread
(`low|mid|high`) and risks Fatigue / AI-slop, `verdict` (真爆文候選 / 中高機率 /
安全文 / 暫時不要發), `counterfactuals` (≥ 3 interventions with the tiers they
move and the agents they win), `best_fix`, `three_edits`, `confidence`,
`inference_notes`.

`audience.py record --draft-file F --result R` validates the shape, enforces
caps (e.g. a stranger-hook "no" forbids the top verdict; fewer than 3 reliable
neighbours caps confidence at Directional), rejects results where every agent is
positive with no negative, and appends `audience_runs.jsonl` with the baseline
call alongside.

Simulated reactions are always labelled as simulation. A "likely comment" may
only be a real past comment quoted as an example of the type; inventing a
comment and presenting it as a reader's is rejected by validation where it can
be detected and forbidden by instruction everywhere.

### 2.5 Backtest

- **After publishing**: `audience.py review` pairs stored runs with the published
  post (via `voice_drafts` pairing or text similarity) and scores: verdict tier
  vs actual relative-views tercile, predicted discourse type vs actual labelled
  mix, error type (`agent_overestimated`, `hook_gap`, `fatigue_miss`, …).
- **Leave-one-out** (`audience.py loo make/score`): for N historical posts, build
  the brief with that post hidden; the audience agent predicts; scoring reports
  tercile accuracy and pairwise ranking accuracy for (a) the agents and (b) the
  baselines (account median, nearest-neighbour), with Wilson intervals, and the
  comment-mix distance where reader text exists. Temporal order is respected:
  only earlier posts are visible.
- One post never changes an agent's weight; weights move only on rebuild.

### 2.6 Skill, knowledge, panel

- New `skills/audience/SKILL.md` (build / agents / run / review / loo). `/analyze`
  hands "會不會爆 / 哪版比較好 / 虛擬觀眾" to it. `/predict` and `/review` reuse
  the stored run.
- `knowledge/_shared/audience-intelligence.md` is rewritten as this method (the
  owner asked for the concept back); the "no simulated readers" lines in
  `runtime.md`, `AGENTS.md`, `/analyze` and the contract test are replaced by the
  guards above: simulation allowed only through `/audience`, always labelled,
  never presented as real comments, never a guarantee.
- `scripts/build_reader_personas.py` is replaced by the audience engine.
- Panel: new **群眾** view — agents (weights, evidence, edit), run a draft, result
  (verdict, hook gate, agents, discourse, tiers, counterfactuals, three edits,
  baseline next to it), history and measured accuracy. **聲音** view gains moves,
  rewrite rules, mind, pair coverage, judge result. Compose gets "虛擬群眾" as an
  agent action and shows planned-move status in the check rail.

## 3. Proof

Unit tests for every validator and detector (synthetic fixtures; no user text in
the repo). On the owner's tracker copy in a temp data root: build pairs, moves,
rules, mind; rerun the blind test with the judge; label reader comments, build
agents, run a leave-one-out backtest on at least 24 posts and report agents vs
baselines. Report numbers as measured, including when a guard shows no gain.
