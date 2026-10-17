[Chinese](README.md) | [English](README.en.md)

# AK體 3.0 - Threads Content Decision Skill

`AK-Threads-Booster` remains the internal package name and install id.

An AI skill pack for Threads creators. It uses your own post history to help you pick topics, draft, check, predict and review posts. It does not guarantee viral posts; it makes each posting decision checkable against your own data.

3.0 was a major release: the skill layer rewritten, the voice model replaced, a local panel added. 3.1 adds two things on top: Voice 2 (drafts closer to your structure and your thinking) and the returning virtual audience (`/audience`, a pre-publish simulation of different readers). The knowledge base content (algorithm, psychology, AI-tone detection, red lines) is kept as is.

---

## The daily loop

Say "today" (`/today`) and it runs:

1. Check data freshness. If the tracker is older than 24 hours it offers `/refresh` first.
2. Compare yesterday's post with your personal baseline (median views of the previous 30 posts, with the sample size shown).
3. Shortlist 3 ideas: saved workspace ideas first, then `/topics` logic.
4. You pick one; `/draft` writes it, `/analyze` checks your edited version.
5. After publishing, `/review` or `/refresh` pulls the result back, and the voice model compares what you actually published with the draft and learns from your edits.

Each module also works alone:

| Module | What it does |
|---|---|
| `/setup` | First run: import history, build the style guide and concept library |
| `/refresh` | Update data: Threads API when a token exists, otherwise your own profile through a logged-in browser |
| `/voice` | Build the voice model: holdout, neutral pairs, rewrite rules, mind, voice card, never-list, blind judge test |
| `/topics` | Mine comments and history for the next topic; save ideas to the workspace |
| `/draft` | Two-stage drafting: plan stance and structure, then write from your real posts and rewrite rules; pass red lines, then script-check |
| `/analyze` | Diagnose a post you already wrote (never rewrites your text): red lines, deterministic checks, voice drift, AI tone |
| `/audience` | Virtual audience: build reader agents from your real reader comments, simulate who stops, reads, comments and saves before publishing, compare with the real result afterwards |
| `/predict` | 24-hour range estimate from your history |
| `/review` | Compare prediction with actual, update the tracker, learn from your edits |
| `/panel` | Open the local panel |
| `/update`, `/optimize` | Check for updates; turn logged misses into rule-change proposals |

---

## The voice model: how it works and what it cannot do

The old pipeline produced a long descriptive "brand voice" and asked an AI to follow it. 3.0 splits the work:

- **Your real posts are the generator.** For a brief, the engine retrieves the most relevant complete posts by topic, format and length, and the draft is written the way those were written.
- **A script is the checker.** It compares layout, sentence rhythm, punctuation, sentence-final habits, your never-list, and AI-tell phrases that never occur in your corpus, and flags specific spans. The AI fixes only flagged spans, at most two rounds, and may not re-open an algorithm red line.
- **Your edits are the teacher.** When you edit a draft into the published version, `voice.py learn` diffs them and appends to `voice_edits.jsonl`; the next packet uses it.

Honest scope: this reduces how much you edit; it does not clone anyone. How well the checker separates you from not-you varies per account, so it is measured on your own data with `python scripts/voice.py eval`. Under 5 usable posts the checker gives no verdict; under 20 it is rough. The two-post blind reconstruction of 3.0 is replaced in 3.1 by the holdout and blind judge test (see below).

`brand_voice.md` is a short file: `## 我的補充` (your notes) and `## 我不會這樣寫` (your never-list) are yours; `## 學到的偏好`, `## 改寫規則` and `## 我怎麼想` are machine-managed between markers, and your notes always win and are never overwritten.

---

## 3.1 Voice 2: what was added, what is measured, what is inferred

The 3.0 blind test showed drafts that copied paragraph spacing but fell back to neutral written prose: they lost the author's opening moves, standalone short lines, numbered lists and colloquial wording. Voice 2 adds four things:

- **Neutral pairs.** For each post the agent writes a style-free paraphrase of the same content, stored in `voice_pairs.jsonl`. The engine compares your posts with their neutral versions to see what is distinctive, and the draft packet shows `neutral → real` pairs so the model sees the transformation, not just the target. This is costly language output, so it is kept as user data, not cache.
- **Moves.** A script counts fixed, language-general structural moves (opener type, question then answer, standalone short line, numbered list, ellipsis, closer type and so on) with base rates. A draft follows the structure of the closest exemplar, and the check names planned moves that are missing. Detectors contain no author-specific vocabulary.
- **Rewrite rules and mind.** Up to 12 rules for how you turn neutral prose into yours, plus the beliefs, judgment frames, tensions, boundaries and recurring targets in your posts. Every item carries post ids and verbatim quotes that the script checks exist in those posts; one-post claims are marked tentative. Mind only chooses a stance: it never overrides facts or the angle you asked for, and your corrections in `## 我的補充` win.
- **Holdout and blind judge test.** `voice.py holdout init` sets aside about 20% of posts that no learning step sees. The judge must first pass validation (pick your real post over its neutral paraphrase); if it is near chance, no verdict on drafts is reported. A separate agent or model is preferred as judge; if the same model judged, the report says so.

What is measured: move rates, wording relative to the neutral versions, the checker's detection of obvious mismatch, judge accuracy with intervals. What is inference: the induced rules and beliefs (written by an agent, only quote existence is verified) and the judge's verdicts. `voice.py eval` is an obvious-mismatch detector, not proof of "sounds like you". None of this guarantees a draft passes as you.

## 3.1 Virtual audience: back, built differently

It does not ask "will people like it". It asks who stops, who reads to the end, who comments, who saves or forwards, and what the comment section turns into.

The 2.x version had the drafting model role-play readers and score its own draft: friendly and uncalibrated. 3.1 keeps the concept and removes those failures:

- **Agents come from real comments.** `/audience` labels each reader comment with a function (asks how, agrees, doubts, counterexample, banter, adds a case, wants a DM and so on), then builds 6 to 12 agents from the evidence. Traits with no comment evidence are labelled inferred; a cold-start stranger and a silent saver are always present as inferred agents. You can add or edit agents (`basis: user`).
- **A clean reader corpus.** Only other people's words count. Your own replies do not (`comments[].user` must be the reader's handle; your replies live in `my_replies[]`). `/refresh` now records each reader's handle and text.
- **Separate context.** The simulation runs in a context that has not seen the drafting conversation (a subagent where available); otherwise the output says "same-context run" and lowers confidence one tier.
- **Forced structure.** Each agent decides on the hook alone before reading the body, must name one concrete negative or abstain with a reason, and scripts cap tiers on missing evidence; an all-positive result is rejected. Output is low / mid / high tiers, not tidy scores.
- **The baseline is always beside it.** The nearest historical posts give a call that does not go through the agents. Every run is stored and later compared with the real outcome (`audience.py review`); a leave-one-out backtest (`audience.py loo`) says whether the agents beat the baseline, and says so plainly when they do not.

Honest scope: this is simulation. Measured: analog performance, comment-function mix, engagement shape. Inferred: how each agent would react. Quoted comments are always real past comments, never invented. The result is not a viral guarantee, and one post never changes an agent's weight.

---

## Data sources

Two paths, unchanged in behavior:

- **Threads API**: preferred when you have a token; faster, more stable, schedulable.
- **Logged-in browser**: without an API token, the agent reads your own profile in a browser you are already signed in to. Slower and more sensitive to layout changes.

You can also import a Meta account export (JSON preferred) or paste data you already have. Reader comments must be recorded with the commenter's handle; your own replies go to `my_replies[]`, so the virtual audience never treats your words as readers'. 3.0 requires post text to keep its line breaks, because the voice model learns layout from them. Re-running `/refresh` restores line breaks on previously flattened posts when the words are identical.

---

## Local panel and connecting agents

```bash
python scripts/panel_server.py --data-root "<your working directory>" --open
```

Seven views: Today, Writing, Ideas, Library, Insights, Voice, Settings. It runs on loopback only and never posts for you: it plans a queue and copies text; you post.

The panel can run any agent CLI installed on your machine (Claude, Codex, Pi, Grok, Gemini, or a command you define) for drafting, analysis and other actions. Presets whose flags have not been confirmed against vendor docs are labelled unverified.

Chat skills and the panel share one `threads_workspace.json` (ideas, drafts, queue).

---

## Install

Give your agent this repo:

```text
https://github.com/akseolabs-seo/AK-Threads-booster
```

Agents that support skills or repo instructions read `AGENTS.md` or `SKILL.md`; OpenAI/Codex-style discovery can use `agents/openai.yaml`. Manual install:

```bash
git clone https://github.com/akseolabs-seo/AK-Threads-booster.git
```

Place the repo in your tool's skill directory. Python 3.9+ is required; the API path needs `requests`. The voice engine and panel use only the standard library.

Use `/update` to check for new versions. It offers an opt-in weekly checker that only fast-forwards a clean repo and stops on local changes.

---

## Removed in 3.0

- The low-token / high-token question. Depth is automatic: quick cards plus targeted reads by default; full knowledge for an important post, a request for the full rationale, or an ambiguous red-line call. `runtime.depth` in the config still pins it; a legacy `token_mode` key is ignored.
- The old voice pipeline: `build_voice_distillation.py`, `evaluate_voice_fidelity.py`, the 15-dimension profile, the roughly 28-section `brand_voice.md`, `voice_fingerprint.*`, `voice_runtime_pack.*`, `exemplar_bank.md`, `exemplar_index.jsonl`.
- Firehose / topic radar, and the 2.x "virtual audience" where the drafting model role-played readers and scored itself. 3.1 reintroduces the concept with the design above; `scripts/build_reader_personas.py` and `compiled/reader_personas.*` are replaced by the audience engine (the cache is now `compiled/audience_summary.json`).
- `ORANSIM_DISTILLATION_PLAN.md` and `docs/FREE-SIGNAL-SOURCES.md`.

## Upgrading from 3.0 to 3.1

- New user files: `voice_holdout.json`, `voice_pairs.jsonl`, `voice_rules.json`, `voice_mind.json`, `audience_labels.jsonl`, `audience_agents.json`, `audience_runs.jsonl`. `/voice` creates the first four, `/audience` the last three.
- Re-run `/voice` on an existing voice model: `holdout init` first, then the neutral pairs. Holdout posts leave the corpus, so the usable-post count in the voice card goes down.
- If your tracker stored your own replies as handle-less entries in `comments[]`, the audience engine excludes them and reports the count; run `/refresh` once so reader comments carry handles.

## Migrating from 2.x

- Your tracker and `brand_voice.md` are kept. On the first `python scripts/voice.py build` (or `/voice`) the old `brand_voice.md` is backed up and reduced to the three sections; `## Manual Refinements (user-edited)` is copied verbatim into `## 我的補充`.
- Old `compiled/voice_*` and `compiled/exemplar_*` files are ignored and can be deleted; `python scripts/build_compiled_memory.py --tracker threads_daily_tracker.json` rebuilds the cache.
- `voice_corrections.jsonl` is still read (as legacy edits) but never written.
- `threads_workspace.json` is new; it is created from `templates/workspace-template.json` the first time it is needed.
- Old panel state in `.ak-panel/` is read where the fields still exist.

---

## Who it is for

- Creators who post regularly and want to decide from their own data
- People who want drafts closer to their own writing and less editing time
- People who want topic, posting and review as a fixed daily routine

With little data the system says its confidence is limited (levels in `knowledge/data-confidence.md`) and lowers the strength of its claims.

## Directory

```text
AK-Threads-booster/
|- SKILL.md, AGENTS.md            routers
|- agents/openai.yaml
|- skills/<name>/SKILL.md          today, setup, refresh, voice, topics, draft, analyze, audience, predict, review, panel, update, optimize
|- skills/registry.yaml
|- knowledge/                     algorithm, psychology, AI tone, red lines, cards, INDEX.md (decision to source map)
|- scripts/                       voice.py + voice_engine/, audience.py + audience_engine/, post_checks.py, panel_server.py, fetch_threads.py, parse_export.py, build_compiled_memory.py, ...
|- panel/                         local panel frontend
|- templates/                     tracker, style guide, workspace, FAILSAFE write policy
|- evals/  examples/  docs/
```

---

## License

MIT License. See [LICENSE](./LICENSE).
