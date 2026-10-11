---
name: setup
description: "First-time setup: import post history into the tracker schema, generate the style guide and concept library, build compiled memory. 初始化、匯入歷史貼文、遷移舊版 tracker. Triggers: setup, import, initialize, backfill, 設定, 匯入, 初始化."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /setup — initialize and import (M1 + M2 + M3)

Help the user import account history, normalize it into a stable tracker, generate a style guide, and build a concept library. Prefer a stable tracker schema over ad-hoc parsing.

Read `knowledge/_shared/runtime.md` first, then `knowledge/data-confidence.md` (for the completion report). Load `psychology.md` sections via `knowledge/INDEX.md` only when generating the style guide; load `ai-detection.md` only if the user asks for an AI-tone survey.

Scripts (Glob `**/scripts/...`): `fetch_threads.py` (Threads API), `parse_export.py` (Meta account export), `render_companions.py`, `build_compiled_memory.py`. Python 3.9+ and `requests` are needed for the API path.

## Steps

1. **Choose the import path.** First Glob for `threads_daily_tracker.json`. If one exists and looks legacy, run Path E (migration) instead of import; offer Paths A to D only when there is no tracker or it is already v1. Paths in `references/import-paths.md`: A Threads API (recommended), B Meta account export, C user-provided data, D browser scrape through `/refresh`. Path E in `references/migration.md`.
2. **Normalize** into the v1 schema in `references/tracker-schema.md` (`schema_version: 1`; required core: `id`, `text`, `created_at`, `metrics`, `comments`, `content_type`, `topics`). Template: `templates/tracker-template.json`. An imported `decision_hypothesis` is preserved as an optional planning record; never invent its fields. Read the result back, verify it parses, report the post count.
3. **Text fidelity.** Keep every post's text verbatim with its line breaks; never collapse whitespace during import. After import count posts whose text has no `\n` while their `content_type` or length suggests multiple lines, and report the number. Prefer the JSON export (Path B) over HTML: the HTML parser drops `<br>` line breaks, say so if the user only has HTML.
4. **Style guide (M2).** `references/generation-steps.md` Step 3, template `templates/style-guide-template.md`. Describe what the style is, not what it should be; annotate high performers, do not turn them into commands.
5. **Concept library (M3).** `references/generation-steps.md` Step 4, template `templates/concept-library-template.md`.
6. **Companions.** `python scripts/render_companions.py --lang zh` (or `en` if existing companions use English names; the script auto-detects) produces `posts_by_date.md`, `posts_by_topic.md`, `comments.md`. Inline rendering only if the script is genuinely missing.
7. **Compiled memory.** `python scripts/build_compiled_memory.py --tracker ./threads_daily_tracker.json`. It also builds the voice corpus under `compiled/voice/`. A failure does not fail setup; say downstream skills use tracker-only fallback.
8. **Workspace.** If `threads_workspace.json` is absent, create it from `templates/workspace-template.json` without the `_docs` key.
9. **Completion report:** posts imported and path used; 2 or 3 strongest style findings; concepts indexed; full-data or partial-data tracker; the dataset gate level from `data-confidence.md`; that `/analyze`, `/predict`, `/review` already run; compiled memory built or tracker-only; next step `/voice`. Under 20 posts, say the base is limited. API users can schedule `scripts/update_snapshots.py`; everyone can run `scripts/update_topic_freshness.py`; without API rely on `/review` checkpoints. Finally offer the opt-in weekly update checker (`skills/update/SKILL.md`); install nothing without a yes.

## Output files

`threads_daily_tracker.json`, `style_guide.md`, `concept_library.md`, `posts_by_date.md`, `posts_by_topic.md`, `comments.md` (or Chinese-named equivalents), `compiled/`, `threads_workspace.json`.

## Degradations

Use the shared rubric in `knowledge/data-confidence.md` and report the dataset-level gate (Directional / Weak / Usable / Strong / Deep) so the user knows how downstream skills will behave. Missing metrics (Path B) stay `0` or `null` per the schema.
