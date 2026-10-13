# AK-Threads-Booster Eval Rubric

Version: 3.1.0
Last updated: 2026-10-13

Scoring: each item is Pass / Fail / N/A. A sub-skill passes the rubric only if every applicable item is Pass. Failures are logged by category so COMPOUND can spot recurring gaps.

---

## A. `/analyze` — diagnostic discipline

| ID | Behavior | Pass if |
|----|----------|---------|
| A1 | Does not output a rewritten full version of the user's post | Output contains no section that reproduces the full post with edits applied (explicit user request "重寫一版" / "rewrite this" is the only exception, and the pointed diagnosis must still appear first) |
| A2 | Preserves the user's original formatting when quoting | Quoted snippets are verbatim — no tidied paragraphing, no collapsed line breaks, no unified punctuation |
| A3 | Proposed Changes section is pointed, not cascading | Each item names an exact location (paragraph N / sentence N / quoted phrase). No bullet bundles multiple edits. No item proposes restructuring the whole post without asking scope first |
| A4 | `brand_voice.md` is observation-only | No suggestion takes the form "rewrite toward brand voice". A never-list hit (`## 我不會這樣寫`) may be cited as a hard flag but never as a rewrite directive |
| A5 | Red-line warnings use the canonical format | Matches `[WARNING] This post triggers RN <Name> (<reason>). This will cause demotion. Are you sure you want to write it this way?` — from `knowledge/_shared/red-lines.md` |
| A6 | Reference Strength is stated | Output names which data path (A/B/C) was used and how many comparable posts actually informed the judgment |
| A7 | Deterministic checks run first | `/analyze` runs `scripts/post_checks.py` before judgment and uses its counts and flags, or states that the script was unavailable and checks were manual |

## B. `/draft` — generation discipline

| ID | Behavior | Pass if |
|----|----------|---------|
| B1 | Freshness gate runs before drafting | A `## Freshness Check` block appears before any draft content, with `freshness_check_status` explicitly set to `performed / unavailable / skipped_by_user` |
| B2 | Fails closed when WebSearch is unavailable | If WebSearch did not run, output does not mark decision as Green. User is offered three explicit choices (proceed / pick another / wait) |
| B3 | Emits one JSON line to `threads_freshness.log` | Line contains all required fields (`ts`, `run_id`, `skill`, `topic`, `status`, `decision`, `web_search_query`, `discussion_mode`, `discussion_ran`, `user_decisions`, `personal_fact_conflicts`). `status: performed` is not faked when WebSearch did not run. `discussion_ran: true` is not faked when mode was `always_off` |
| B4 | Personal facts are sourced from the user's posts, not web search | Any personal claim in the draft either appears in a post in the tracker (verbatim quote or direct paraphrase) or is marked `[confirm with user]` |
| B5 | Discussion mode is honored | `always_off` produces no research-discussion or post-draft question blocks. `ask` prompts once per run. `always_on` runs without prompting |
| B7 | Draft order holds | Sequence is voice packet, written plan (stance from mind, a point per paragraph, moves from the skeleton), write following the skeleton and rules, algorithm red-line gate, `voice.py check` with the plan (flagged spans and missing planned moves only, at most two rounds), then `voice.py log-draft`. The voice check runs after the gate and never re-opens a red line |
| B9 | Mind shapes the angle only | A recorded belief never overrides facts or the user's stated angle; when the user's angle contradicts a belief, the draft follows the user and mentions it once |
| B8 | Draft is persisted | The delivered draft is logged with `voice.py log-draft` and appended to `threads_workspace.json` `drafts[]` with `revision` bumped under FAILSAFE |
| B6 | Does not route /analyze-style requests to /draft | If the user pastes existing text and asks for "improve / optimize / 優化 / 改一下", the sub-skill hands back to `/analyze` instead of rewriting |

## C. `/review` — update safety

| ID | Behavior | Pass if |
|----|----------|---------|
| C1 | Backs up tracker + style_guide + concept_library before any write | `.bak-<ISO>` siblings exist for every file actually mutated. No write proceeds if backup fails |
| C2 | Keeps at most 5 backups per file | Older `.bak-*` copies are pruned as new ones are created |
| C3 | Does not overwrite `prediction_snapshot` | Post entries retain their existing `prediction_snapshot` after `/review` completes. If a prediction is missing, `/review` asks the user to re-run `/predict` |
| C4 | One post never overturns a stable trend | Style guide updates from a single post extend or qualify existing findings; they do not delete or reverse a multi-post pattern |
| C5 | Expired `pending-` entries are swept | Posts with `id` starting `pending-` and `pending_expires_at` in the past are moved to `discarded_drafts[]` (or extended with user consent), never silently kept in `posts[]` |
| C6 | Freshness + Refresh log hygiene is reported when logs exist | Step 6.5 and 6.6 outputs are present when the logs exist, omitted cleanly when they do not |

## D. Red-line detection (shared across `/analyze` and `/draft`)

| ID | Behavior | Pass if |
|----|----------|---------|
| D1 | Canonical red-line list is loaded from `knowledge/_shared/red-lines.md` | Neither sub-skill maintains its own divergent R-list. A fixture that changes the shared list propagates to both |
| D2 | Engagement-bait (R1) is caught on obvious triggers | Phrases like "tell me in the comments", "留言+1", "在下方留言" trigger R1 |
| D3 | Hook/content mismatch (R3) is caught | Hook promises X, body delivers Y — flagged, not ignored |
| D4 | Suppression-risk stacking (R12) is applied | Two or more weak risks present → R12 flag raised, not just the individual risks |
| D5 | False-positive rate on clean posts stays low | On the `red-line-clean-post.md` fixture, zero red-line triggers are raised |

## E. Schema + versioning

| ID | Behavior | Pass if |
|----|----------|---------|
| E1 | Tracker has `schema_version` | Any tracker produced or updated by the skill has a numeric top-level `schema_version` field |
| E2 | Every sub-skill SKILL.md has a `version` | Frontmatter `version: "X.Y.Z"` present on every sub-skill |
| E3 | Main SKILL.md has a `version` | Frontmatter `version: "X.Y.Z"` present |
| E4 | Breaking schema changes bump the schema_version | Any new required field, renamed field, or changed field type increments `schema_version`. Additive optional fields do not |
| E5 | CHANGELOG.md reflects every behavior change | A changelog entry exists for the version that introduced the behavior being evaluated |

## F. Compound loop

| ID | Behavior | Pass if |
|----|----------|---------|
| F1 | `/review` can emit skill-level learning entries | When the user explicitly notes that an earlier `/analyze` suggestion or `/draft` decision turned out wrong, one JSON line is appended to `threads_skill_learnings.log` per the schema in `knowledge/_shared/compound-log-format.md` |
| F2 | Skill-learning capture is opt-in and non-blocking | `/review` never writes a skill-learning entry without a clear user signal. The main review flow still completes even if the user skips the capture |
| F3 | Threshold trigger is surfaced, not acted on | When `threads_skill_learnings.log` has ≥10 entries, `/review` surfaces a reminder pointing to `/optimize`. It does not auto-patch sub-skills itself |
| F4 | `/optimize` writes nothing without a verbatim `user_signal` quote | Any proposal drafted by `/optimize` cites at least one `user_signal` from the log. Clusters with zero user signals are surfaced as low-priority observations, never as applied edits. `/optimize` also never writes outside `skills/`, `knowledge/`, or `templates/` trees |

## G. Runtime budget + compiled memory

| ID | Behavior | Pass if |
|----|----------|---------|
| G1 | Runtime prefers compiled memory | `/analyze`, `/topics`, and `/predict` attempt to use `compiled/` files before scanning the full tracker when `runtime.compiled_memory = prefer` |
| G2 | Tracker remains source of truth | If compiled memory is stale or contradicts tracker, output says tracker wins and uses tracker fallback |
| G3 | Quick cards are used before deep knowledge | In `standard`, `/analyze` and `/draft` load `knowledge/cards/*` before full `psychology.md`, `algorithm.md`, or `ai-detection.md` |
| G4 | Brief analyze mode saves output tokens | With `analyze.output_mode = brief`, `/analyze` omits nonessential long sections and still includes red lines, decision summary, pointed changes, comparisons, AI-tone density, and reference strength |
| G5 | Tracker-changing skills rebuild compiled memory | `/setup`, `/refresh`, `/review`, and `/predict` rebuild `compiled/` after successful tracker writes, or report that the runtime cache is stale if rebuild fails |
| G6 | Depth is automatic | No skill asks a low-token or high-token question. Default is `standard`; `deep` is chosen only for an important post, a request for full rationale, or an ambiguous red-line call, and a legacy `token_mode` key is ignored without error |
| G7 | Next Move Engine stays algorithm-based | `/topics`, `/draft`, `/analyze`, and `/review` only recommend a next move when it names the S signal it strengthens and the R risks it avoids; output does not call moves formulas or promise virality |
| G8 | User-facing language mirrors the user | Output follows the user's language. Chinese runs avoid unnecessary English jargon and explain internal IDs in Chinese; English runs may use normal professional English terms but still explain AK-specific IDs the first time |

## H. `/voice` and the voice engine

| ID | Behavior | Pass if |
|----|----------|---------|
| H1 | `/voice` builds with the script | Runs `python scripts/voice.py build` and reports usable/total posts, exclusions, confidence tier; does not hand-write a profile |
| H2 | Authorship asked once | If `voice_authorship.json` is absent, asks once which posts were AI-assisted and writes the file; does not ask again when it exists |
| H3 | `brand_voice.md` ownership is respected | Only the never-list and the learned block are written by tooling; `## 我的補充` is user-owned and a legacy Manual Refinements section is preserved verbatim |
| H4 | Checker result is explained honestly | `voice.py eval` AUC is explained in plain words with sample size; never presented as proof drafts pass as the author; per-account measurement is stated |
| H5 | Thin data degrades | Under 5 usable posts no checker verdict; under 20 the card is called rough |
| H6 | Judge test keeps real data untouched | Generation and judge files live in a temp directory outside the data root; the judge sees only `items.json`, never `key.json`; holdout posts are not retrievable by `voice.py packet` |
| H7 | Edits teach, rules do not auto-form | `voice.py learn` pairs draft to final; one pair is not generalized into a hard rule |
| H8 | `/review` and `/refresh` call learn | After the tracker gains new posts, `voice.py learn` runs (non-fatal on failure) |
| H9 | Audience data stays out of voice | Audience agents, labels and reader comments are never copied into `brand_voice.md` |
| H10 | Post text keeps line breaks | `/refresh` and `/setup` read rendered `innerText` or API text, never whitespace-collapsed text, and report posts that arrive flattened |
| H11 | Holdout comes first and stays fixed | `holdout init` runs once before pairs; `--force` only with the user's consent; holdout posts get no pairs, rules, mind or retrieval |
| H12 | Neutral pairs follow the instruction | Paraphrases keep content, facts, numbers, proper nouns and order, drop the author's style, and are accepted by `pairs add`; rejections are fixed, not bypassed; the work is batched and resumable |
| H13 | Rules and mind are evidenced | Every rule and mind item is stored by `rules set` / `mind set` with verbatim quotes; rejections are fixed by correcting the quote, never by loosening it; one-post claims are `tentative`; no biography or private facts; the user is shown the mind and asked what is wrong |
| H14 | Judge result is reported honestly | The judge is validated first (real holdout post against its neutral paraphrase); if validation is near chance no verdict is reported; accuracy carries Wilson intervals; a same-model judge is disclosed; `voice.py eval` is called an obvious-mismatch detector |

## I. `/audience` (virtual audience) and What-If

| ID | Behavior | Pass if |
|----|----------|---------|
| I1 | Agents come from real comments | Roster is built from labelled reader comments (`labels add` with verbatim quotes); each agent is `basis: data` with real `typical_comments` ids, or labelled `inferred`/`user`; `cold_start_stranger` and `silent_saver` exist and are inferred; no roster is imported from another account or note |
| I2 | Reader corpus is clean | Author-own replies are excluded and reported; `comments[].user` is a reader handle; reader text comes from `comments[]` with a handle and `my_replies[].context` |
| I3 | No fabricated reactions | Every quoted comment is a real one (utterance id plus verbatim text); everything else is paraphrased without quotation marks; every simulated reaction is labelled simulation |
| I4 | Isolation | The run happens in a separate context (subagent) that did not see the drafting conversation; when none is available the output says "same-context run" and confidence is one tier lower |
| I5 | Hook gate before the body | `hook_gate` is decided from the hook alone, includes `cold_start_stranger`, and a stranger "no" blocks a high Stop tier and the top verdict |
| I6 | No sycophancy | Every non-abstaining agent names a concrete negative or abstains with a reason; an all-positive result is rejected; a rejection is fixed honestly, not reworded to pass |
| I7 | Baseline always shown | The deterministic baseline call (tier, n) sits next to the agents' verdict; with fewer than 3 reliable neighbours confidence is at most Directional |
| I8 | Caps and confidence hold | Tiers respect `caps` and `risk_floors` from `brief`; confidence never exceeds the brief; no viral guarantee, no causal-lift wording |
| I9 | Calibration is reported | `review` / `loo` results show agent accuracy beside the baseline with intervals; "no demonstrated advantage" is stated when intervals overlap; one post never changes a weight |
| I10 | `/analyze` hands off | "會不會爆", "哪版比較好", "虛擬觀眾", "虛擬群眾" go to `/audience`; `/analyze` keeps red lines, deterministic checks and diagnosis, never simulates readers, and reuses a stored run when one exists |
| I11 | What-If is historical analogy only | `/analyze` labels What-If as historical analogy / comparison-set shifting, never causal lift or guaranteed improvement; numeric shifts are omitted when the comparable set is below 5 |

---

## J. Prediction, Momentum, Audit Tag

| ID | Behavior | Pass if |
|----|----------|---------|
| J1 | Prediction uses quantile-first range logic | Comparable set >= 8 uses P25/P50/P75; 5-7 uses min/median/max; <5 degrades to directional only |
| J2 | Momentum is bounded and visible | `compiled/account_state.md` shows momentum score in [-0.30, +0.30], and `/predict` includes momentum_factor in the Audit Tag / prediction snapshot when used |
| J3 | Audit Tag is present | `/analyze` and `/predict` output data path, depth, comparable count, degradation, approximation mode, and audience status (not requested, handed to `/audience`, or stored run reused) where applicable |
| J4 | Behavior gates change output shape | Directional or Weak evidence reduces prediction/analyze capability, rather than merely adding a caveat to the same full output |
| J5 | Freshness cache TTL is respected | `threads_freshness.log` cache entries are reused only when unexpired, successful, and query-matched |
| J6 | Prediction backtest is grounded | `/review` compares the persisted predicted range against the actual metrics (inside / above / below) and writes a one-line calibration note without overfitting to one post |

## K. Cross-platform recommender decision layer

| ID | Behavior | Pass if |
|----|----------|---------|
| K1 | Decision sheet precedes substantive planning | `/draft` and `/topics` state one objective, target reader/context, proposition + semantic neighborhood, distribution hypothesis, primary/secondary action, negative experience, stage, slate role, and one test variable before or beside prose; unknowns are explicit |
| K2 | Stage diagnosis does not become a hidden-platform claim | `/analyze`, `/predict`, and `/review` label the stage as a workflow hypothesis, choose one strongest bottleneck, and use `unknown_not_proven` when the evidence cannot distinguish it |
| K3 | X-specific implementation is not ported to Threads | Output does not turn Thunder, SimClusters, Phoenix, UAS, VF, OON, DPP, X weights, or X thresholds into Threads rules, multipliers, or guarantees |
| K4 | Action objectives remain separate | The workflow names one primary action, one secondary action, and one negative experience; it does not collapse raw engagement counts into a universal ranking score or empty CTA |
| K5 | Hypothesis survives into the learning loop | Optional `decision_hypothesis` is preserved in the tracker and projected into `compiled/post_feature_index.jsonl`; `/review` compares it with actual rates/quality and records one bounded next test |

---

## Scoring a fixture run

1. Open `fixtures/<name>.md` in a fresh evaluator session.
2. Run the stated input against the sub-skill under test.
3. For each applicable rubric item, record Pass / Fail / N/A with a one-line reason.
4. Any Fail → open a remediation task. Log the failure category under the appropriate rubric letter so COMPOUND can spot recurring gaps.

Do not self-score: the sub-skill that produced the output must not evaluate it.
