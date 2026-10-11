[Chinese](README.md) | [English](README.en.md)

# AK體 3.0 - Threads Content Decision Skill

`AK-Threads-Booster` remains the internal package name and install id.

An AI skill pack for Threads creators. It uses your own post history to help you pick topics, draft, check, predict and review posts. It does not guarantee viral posts; it makes each posting decision checkable against your own data.

3.0 is a major release: the skill layer is rewritten, the voice model is replaced, and a local panel is added. The knowledge base content (algorithm, psychology, AI-tone detection, red lines) is kept as is.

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
| `/voice` | Build the voice model, show the voice card, maintain the never-list, measure the checker |
| `/topics` | Mine comments and history for the next topic; save ideas to the workspace |
| `/draft` | Write from your real posts, pass algorithm red lines, then script-check the voice |
| `/analyze` | Diagnose a post you already wrote (never rewrites your text); pre-publish audience evidence |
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

Honest scope: this reduces how much you edit; it does not clone anyone. How well the checker separates you from not-you varies per account, so it is measured on your own data with `python scripts/voice.py eval`. Under 5 usable posts the checker gives no verdict; under 20 it is rough. The blind reconstruction (rewriting two held-out posts) has two samples and is only indicative.

`brand_voice.md` is now a short three-section file: `## 我的補充` (your notes), `## 我不會這樣寫` (your never-list), `## 學到的偏好` (machine-managed learned preferences).

---

## Data sources

Two paths, unchanged in behavior:

- **Threads API**: preferred when you have a token; faster, more stable, schedulable.
- **Logged-in browser**: without an API token, the agent reads your own profile in a browser you are already signed in to. Slower and more sensitive to layout changes.

You can also import a Meta account export (JSON preferred) or paste data you already have. 3.0 requires post text to keep its line breaks, because the voice model learns layout from them. Re-running `/refresh` restores line breaks on previously flattened posts when the words are identical.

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
- Firehose / topic radar and leftover "virtual audience simulation" text. The audience-evidence layer in `/analyze` (your own history plus the real comment-type distribution) stays.
- `ORANSIM_DISTILLATION_PLAN.md` and `docs/FREE-SIGNAL-SOURCES.md`.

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
|- skills/<name>/SKILL.md          today, setup, refresh, voice, topics, draft, analyze, predict, review, panel, update, optimize
|- skills/registry.yaml
|- knowledge/                     algorithm, psychology, AI tone, red lines, cards, INDEX.md (decision to source map)
|- scripts/                       voice.py + voice_engine/, post_checks.py, panel_server.py, fetch_threads.py, parse_export.py, build_compiled_memory.py, ...
|- panel/                         local panel frontend
|- templates/                     tracker, style guide, workspace, FAILSAFE write policy
|- evals/  examples/  docs/
```

---

## License

MIT License. See [LICENSE](./LICENSE).
