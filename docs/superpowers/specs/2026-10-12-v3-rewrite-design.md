# AK-Threads-Booster 3.0 — rewrite design

Date: 2026-10-12 · Branch: `rewrite/v3` · Baseline commit: `12fe453`

The owner calls this "the real 2.0 overhaul". Files already carry 2.6.0, so the
release version is **3.0.0**.

## 1. Goals and non-goals

Goals

1. Drafts that sound like the author: replace the Brand Voice pipeline with an
   exemplar-retrieval engine, a deterministic voice check, and edit learning.
2. A leaner skill layer that calls the existing knowledge base. The knowledge
   content (algorithm, patents, psychology, AI detection, red lines, cards) is
   kept as is.
3. A new local panel: clean, light-first, Apple-like; structured like the SEO
   Coach GSC panel (engine / core / views / app / local / demo / locales).
4. The panel can run any locally installed agent CLI (Claude, Codex, Pi, Grok,
   Gemini, or a user-defined command).
5. Everything still works natively from agent chat (sub-skills stay invocable).

Non-goals

- No API publishing or auto-posting. The panel plans a queue and copies text; the
  user posts. (Untestable here without a live token, and it acts publicly.)
- No team features, cross-posting, or third-party viral libraries.
- Data acquisition is unchanged: browser-profile scraping via `/refresh`, or the
  Threads API via `scripts/fetch_threads.py`.
- No new runtime dependencies. Python stdlib only; frontend has no build step.

## 2. Repository layout after the rewrite

```
SKILL.md, AGENTS.md              router (short, kept in sync)
skills/<name>/SKILL.md           rewritten sub-skills (+ new skills/today/)
skills/registry.yaml             updated
knowledge/**                     content untouched; add knowledge/INDEX.md
knowledge/_shared/runtime.md     rewritten (runtime contract, not KB content)
scripts/voice_engine/            NEW package (stdlib only)
scripts/voice.py                 NEW CLI
scripts/post_checks.py           NEW deterministic pre-publish checks (+CLI)
scripts/panel_app/               NEW server package
scripts/panel_server.py          thin entry point (same name as before)
scripts/tests/                   updated; old voice tests replaced
panel/                           NEW frontend (old files removed)
```

Removed: `scripts/build_voice_distillation.py`, `scripts/evaluate_voice_fidelity.py`,
their tests, `skills/voice/references/*` that describe the old 15-dimension
profile, the Firehose/topic-radar code, `scripts/setup_firehose.py`,
`docs/FREE-SIGNAL-SOURCES.md`, `ORANSIM_DISTILLATION_PLAN.md`.

`scripts/build_compiled_memory.py` keeps working and calls the new engine's
`build` instead of the old distillation.

## 3. Voice engine

Principle: **the author's real posts are the generator; measurements are the
checker; the author's edits are the teacher.** No long descriptive profile.

### 3.1 Files

Working directory (user-owned):

| File | Purpose |
|---|---|
| `brand_voice.md` | Short, human-owned. Three sections: `## 我的補充`, `## 我不會這樣寫`, `## 學到的偏好`. The last is machine-managed between `<!-- akb:learned:start -->` / `<!-- akb:learned:end -->`. Everything else is never overwritten. A legacy `## Manual Refinements (user-edited)` section is migrated verbatim into `## 我的補充`. |
| `voice_authorship.json` | Unchanged: AI-assisted post IDs / date ranges to exclude. |
| `voice_drafts.jsonl` | NEW append-only: every delivered draft `{id, ts, brief, format, text, exemplar_ids, source}`. |
| `voice_edits.jsonl` | NEW append-only: `{ts, draft_id, post_id?, removed[], added[], replaced[{from,to}], similarity, origin}`. |
| `voice_corrections.jsonl` | Legacy; read as edits with `origin: "legacy"`. Never written. |

Compiled (rebuildable): `compiled/voice/corpus.jsonl`, `profile.json`,
`profile.md`, `manifest.json` (`source_tracker_hash`, `posts_count`,
`generated_at`, `engine_version`).

### 3.2 Modules (`scripts/voice_engine/`)

- `corpus.py` — load any tracker shape (list or dict-keyed `posts`, `thread_parts`,
  legacy fields) through the existing shared loader; keep **verbatim text with
  line breaks**; drop truncated, reply-only, and AI-assisted posts; tag each post
  with deterministic register features: `format` (single / thread, part count),
  length bucket, layout style (dense / airy / list), opener type, tracker
  `content_type` and `topics`, age, metrics.
- `features.py` — CJK-aware, stdlib only. Character n-grams (1–3), punctuation
  profile, line-length and blank-gap layout, sentence-length distribution,
  clause-final characters (open set, derived from data — not a fixed list),
  emoji, code-switching, and open-vocabulary habit phrases discovered by
  frequency + cohesion (PMI) + boundary entropy, ranked by **cross-topic
  dispersion** so topic words do not pass as voice. No closed marker list.
- `profile.py` — per-register and overall distributions, plus a short voice card.
- `retrieve.py` — given a brief, return the k most useful exemplars: hybrid of
  topic similarity (char n-gram TF-IDF cosine), register match (format, length),
  recency, with MMR diversity. Engagement is a tie-breaker only. Always full text.
- `check.py` — score a draft against the author: layout, sentence rhythm,
  punctuation, clause-final habits, never-list hits, and "foreign phrases"
  (entries from the bundled AI-tell list that never occur in the author's
  corpus). Returns an author-likeness score with its **percentile against the
  author's own leave-one-out scores**, plus copy-leak against any single exemplar.
- `learn.py` — match logged drafts to newly published posts (or an explicit
  draft/final pair), compute the diff, append `voice_edits.jsonl`, and regenerate
  the learned block in `brand_voice.md`. One edit takes effect immediately.
- `evaluate.py` — (a) discrimination: leave-one-out author posts vs impostor
  texts, report AUC overall and per feature family; (b) score supplied
  `{original, generated}` pairs.
- `api.py` — the only import surface for other code (below).

### 3.3 Python API (`scripts/voice_engine/api.py`)

```python
build(tracker_path, out_dir=None) -> dict          # manifest + summary; writes compiled/voice
packet(tracker_path, brief, fmt=None, length=None, k=4, max_chars=6000) -> dict
    # {"exemplars":[{"id","text","why","created_at","format"}], "card":{...},
    #  "never":[...], "learned":[...], "confidence":"...", "markdown":"..."}
check(tracker_path, text) -> dict
    # {"score":0-1,"percentile":0-100,"verdict":"like|mixed|unlike",
    #  "flags":[{"kind","message","span":[s,e]|None,"severity"}],
    #  "copy_leak":{"max_ratio","post_id"}, "metrics":{...}}
log_draft(data_root, record) -> str                # returns draft id
learn(tracker_path, data_root, draft_text=None, final_text=None) -> dict
profile(tracker_path) -> dict                      # card + registers + habit phrases
read_voice_file(data_root) -> dict                 # notes / never / learned
write_never(data_root, items) -> dict              # FAILSAFE-compliant write
evaluate(tracker_path, impostors=None, pairs=None) -> dict
```

All writes go through `scripts/_atomic.py` (backup, atomic rename, 5 backups).
Functions never raise on thin data; they return `confidence` and degrade.

### 3.4 CLI (`scripts/voice.py`)

`build`, `packet --brief … [--format] [--length] [--k] [--json]`,
`check --draft-file F [--json]`, `log-draft`, `learn [--draft-file A --final-file B]`,
`eval [--pairs P]`, `profile`. `--tracker` defaults to a Glob-style search of the
working directory. UTF-8 stdout on Windows (cp950-safe).

### 3.5 How `/draft` uses it

1. `voice.py packet --brief "<topic + angle + format>"` → exemplars + card + never + learned.
2. Write from the exemplars. The card is a checklist, not a generator.
3. Algorithm red-line gate (may change content).
4. `voice.py check` on the result; fix flagged spans only; at most two rounds.
5. `voice.py log-draft`. On the next `/review` or `/refresh`, `voice.py learn`
   pairs the draft with what was actually published.

Voice is checked by a script, not by model introspection, and it runs after the
algorithm gate without re-opening red lines.

## 4. Skill layer

- Sub-skill names stay (`setup, refresh, voice, topics, draft, analyze, predict,
  review, panel, update, optimize`) so installed commands keep working. One new
  orchestrator: `today` (stale-data check → yesterday vs baseline → pick idea →
  draft → check).
- The low/high-token question is removed. Depth is automatic: default `standard`
  (cards + targeted reads); go `deep` when the user says the post is important,
  asks for full rationale, or a red-line call is ambiguous. `runtime.depth` in
  `threads_booster_config.json` still overrides. Old `token_mode` is ignored.
- `knowledge/INDEX.md` maps each decision (hook, share motive, red line, AI tone,
  distribution, prediction…) to the card and the full-file section that answers
  it, so skills load by need.
- Each `SKILL.md`: purpose, inputs, steps, output shape, degradations. Target
  ≤ 90 lines. Shared rules live once in `runtime.md`.
- Shared working file `threads_workspace.json` (`ideas[]`, `drafts[]`, `queue[]`,
  `revision`) is read/written by both chat skills and the panel.
- Advisor principles, red-line-first ordering, data-confidence tiers, FAILSAFE
  writes, and "never invent evidence" are preserved.

## 5. Deterministic checks (`scripts/post_checks.py`)

Zero-token checks used by the panel's live rail and by `/analyze`:
character count against 500 (and 10,000 for a text attachment), fold line
position, link count (>5 fails at the API), topic-tag validity, thread splitting,
lexical red-line candidates (labelled "needs judgment", never a verdict), and the
voice check. API: `run_checks(text, tracker_path=None, data_root=None) -> dict`
with `{"counts":{...},"flags":[...],"voice":{...}|None}`.

## 6. Panel

### 6.1 Server (`scripts/panel_app/`, stdlib only)

Modules: `server.py` (HTTP, routing, security headers), `data.py` (tracker
normalisation, workspace), `agents.py` (registry, detection, run), `tasks.py`
(queue, persistence, cancel), `sync.py` (Threads API validate/sync, rebuild).

Security: loopback bind only; every non-GET requires a loopback `Origin`/`Host`
and header `x-akb-panel: 1`; strict CSP; `no-store`; 512 KB body cap; agent
commands are argv lists, never a shell string; tokens only via environment.

State under `<data-root>/.ak-panel/` (`config.json`, `agents.json`, `tasks/`).

HTTP contract (JSON; errors are `{"error":{"code","message","hint"}}`):

| Method · Path | Body → Result |
|---|---|
| GET `/api/status` | → `{version, data_root, tracker:{found,posts,last_updated,hash,handle}, voice:{built,stale,posts_used}, agents:[Agent], default_agent, sync:{state,…}}` |
| GET `/api/tracker` | → `{posts:[NormalizedPost], account, last_updated}` |
| GET/PUT `/api/workspace` | PUT `{revision, ideas, drafts, queue}` → 409 on stale revision |
| POST `/api/check` | `{text}` → `post_checks.run_checks` result |
| GET `/api/voice` | → profile card, registers, habit phrases, notes, never, learned, edits (latest 50), eval summary if cached |
| POST `/api/voice/build` | → manifest |
| POST `/api/voice/packet` | `{brief, format?, length?, k?}` → packet |
| PUT `/api/voice/never` | `{items:[str]}` |
| POST `/api/voice/learn` | `{draft, final}` → edit record |
| GET `/api/agents` · PUT `/api/agents` | list / save custom agents and default |
| POST `/api/agents/detect` | re-scan PATH |
| POST `/api/agents/test` | `{id}` → `{ok, output, ms}` (tiny prompt) |
| POST `/api/tasks` | `{action, input, agent?, model?, depth?, draft_id?}` → Task |
| GET `/api/tasks?limit&since` | summaries without logs |
| GET `/api/tasks/{id}` | full task with output |
| POST `/api/tasks/{id}/cancel` · `/follow-up` | |
| POST `/api/threads/validate` · `/api/threads/sync` · GET `/api/threads/sync` | token validate / sync job |
| POST `/api/rebuild` | rebuild compiled memory + voice |
| POST `/api/import/tracker` | upload a tracker JSON (backed up first) |

`NormalizedPost`: `{id, text, created_at, permalink, format, parts, content_type,
topics[], metrics:{views,likes,replies,reposts,quotes,shares}, comments_count,
snapshots[]}`.

`Agent`: `{id, label, argv:[…], prompt_via:"stdin"|"arg", model_flag?, models?[],
detected:bool, verified:bool, builtin:bool, version?}`. Built-in presets: Claude,
Codex, Pi, Grok, Gemini. A preset whose flags could not be confirmed against the
vendor's docs ships `verified:false` and the UI says so. Users add any CLI with an
argv template containing `{prompt}` (or stdin).

Task actions: `ideas, draft, analyze, predict, review, voice, today, free`. Each
builds a prompt that names the skill file to follow and the data root, and runs
the agent read-only where the CLI supports it.

### 6.2 Frontend (`panel/`, vanilla JS, no build)

Files: `index.html`, `styles.css`, `panel-config.js`, `engine.js` (pure maths:
baseline, deltas, best time, fold, counters — no DOM/network/storage), `core.js`
(store, i18n, formatting, SVG charts, HTML helpers), `local.js` (the only place
that calls `/api/*`), `demo.js` (explicitly labelled sample data), `views/*.js`
(one object per view: `load`, `render`, `actions`), `app.js` (shell, routing,
palette, event delegation), `locales/zh-Hant.js`, `locales/en.js`.

Views

1. **今天** — next planned slot, yesterday's post vs personal baseline, data
   freshness, one suggested next action, idea shortlist.
2. **寫作** — composer with a live check rail (counter, fold line, links, red-line
   candidates, voice score and flagged spans), exemplar peek, thread splitter,
   one-click agent actions with results in a side column (no forced navigation),
   copy, save draft, "I posted this" (feeds edit learning).
3. **靈感** — idea inbox: quick capture, triage to draft / archive.
4. **內容庫** — searchable history, sort and filter, per-post detail with delta vs
   baseline, "reuse as exemplar", evergreen rewrite suggestion.
5. **洞察** — baseline trend, topic / format / time-slot rankings, personal best
   time (from own history; shows sample size).
6. **聲音** — voice card, registers, habit phrases, never-list editor, learned
   preferences, recent edits, discrimination result of the checker.
7. **設定** — agents (detect, test, add custom, default), data source and sync,
   language, theme, rebuild.

Global: command palette (Ctrl/Cmd+K), keyboard hints (`?`), light / dark / auto.

Visual system (Apple-like): light default, `color-scheme: light dark`; system font
stack (`-apple-system, "SF Pro Text", "PingFang TC", "Microsoft JhengHei UI",
"Segoe UI", sans-serif`); neutral greys, hairline separators, generous spacing on
a 4 px scale, 12–16 px radii, one accent colour (system blue `#0071e3` light /
`#0a84ff` dark), translucent toolbar, inline SVG line icons, restrained motion
with `prefers-reduced-motion`. No gradients blobs, no grid overlay, no uppercase
kickers, no promo footer blocking content. WCAG AA contrast, visible focus rings,
Escape closes overlays.

Empty and demo states are explicit: demo data is never shown as the user's own.

## 7. Testing and proof

- `python -m unittest discover -s scripts/tests -t .` passes.
- `node scripts/tests/test_panel_engine.mjs` passes for `engine.js`.
- Voice: on the owner's real tracker (read-only, output to a temp dir) report
  corpus size, checker AUC vs impostors, and a blind comparison of drafts written
  from the old runtime pack vs the new packet for held-out posts.
- Panel: launch the server, load each view in a browser, inspect screenshots in
  light and dark, and exercise the API with real requests.
- No user post text is committed. Fixtures are synthetic.

## 8. Migration

Existing users keep their tracker and `brand_voice.md`. On first `voice build`,
the legacy file is backed up and reduced to the three-section form with Manual
Refinements preserved. Old `compiled/voice_*` files are ignored. Old panel state
in `.ak-panel/` is read where the fields still exist.
