---
name: refresh
description: "Refresh threads_daily_tracker.json from the Threads API when a token exists, otherwise by scraping the user's own profile through an authenticated browser; then pair drafts with published posts. 更新貼文、抓最新數據. Triggers: refresh, update tracker, scrape profile, 更新貼文, 抓最新數據."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /refresh — update the tracker

Pull the user's latest posts, metrics and comments and merge them into `threads_daily_tracker.json` without losing data. **No Threads API is required**: personal AI agents (such as Muse) gather posts, metrics, reader comments, and commenter traits directly through their own browser/reading tools on the user's profile and organize them for `/voice` and `/audience` simulation. The Threads API path (`references/api-path.md`) remains an optional fallback only if the user explicitly configured a token and asked to use it.

Read `knowledge/_shared/runtime.md` first, then `knowledge/data-confidence.md`. Never hard-code selectors here; `knowledge/chrome-selectors.md` is the source of truth.

## Inputs

`threads_daily_tracker.json` (created as a skeleton if absent), `THREADS_API_TOKEN` or `--token`, the handle (from the tracker or the user), a logged-in browser session for the fallback.

## Steps

0. **Pick the source** per `references/api-path.md`. If the API path applies, run its commands (`scripts/update_snapshots.py`, then companions, compiled memory, voice learn) and stop. An explicit request for browser refresh is honored even with a token; note the override in the report.
1. **Mode.** Interactive (direct invocation: may ask, may pause) or headless (scheduler, another skill, or `--headless`: never ask or pause). Preconditions, arguments and log schema: `references/headless-contract.md`; each headless failure maps to a `reason` in `threads_refresh.log`.
2. **Browser flow** per `references/chrome-flow.md`: load or create the tracker, open `https://www.threads.com/@<handle>`, confirm the header handle, run the mandatory selector health check (abort with `login_wall` or `selector_health_failed`), scroll until nothing new / `--max-posts` / `--max-minutes`, extract posts, extract replies only for new posts or changed reply counts, sweep expired `pending-` placeholders, merge, persist.
3. **Text fidelity (required).** Preserve line breaks in every post's text. Read each post's rendered `innerText` after expanding "See more", never a collapsed `textContent` and never a space-joined list of spans; join separate blocks with `\n`; strip only leading and trailing whitespace; never normalize whitespace. Flattened text weakens voice analysis. The merge rule in the reference restores line breaks on stored posts when the words are identical.
3.5. **Reader comments (required).** For each post whose reply count is new or changed, capture each reader's handle and text. A reader's comment goes to `comments[]` with `user` set to the commenter's handle, never to an anonymous entry. The author's own replies never go to `comments[]`: they go to `my_replies[]` as `{reply_to: <reader handle>, context: <the reader's comment>, my_reply: <the author's reply>, time}`. Field shapes: `skills/setup/references/tracker-schema.md`. A comment without a handle is reported, not stored as reader text.
4. **Persist** under `templates/FAILSAFE.md`: backup, prune to 5, temp file, atomic rename; regenerate companions (`scripts/render_companions.py`); rebuild compiled memory (`scripts/build_compiled_memory.py`); if new posts arrived run `python scripts/voice.py learn`; if `audience_runs.jsonl` exists run `python scripts/audience.py review --json` and offer to label new reader comments (`/audience`, mode build). Companion, compiled and voice failures are non-fatal; the refreshed tracker stays.
5. **Report** in the shape given in `references/output-and-failures.md`; consult its failure table before giving up on a partial refresh.

## Degradations

- No token and no browser automation: report the unavailable source and offer `/setup` Path B (account export) or pasted history.
- Partial refresh: list failed post ids or the failed stage. A metric token that fails to parse keeps its last-known tracker value.
- Stored posts flattened and the API path in use: the API returns line breaks for new posts only; say existing stored text is unchanged and offer a one-time browser refresh to restore it.

## Boundaries

- This skill may write the tracker, backups, refresh log and companions; those writes are its contract.
- Never modify `prediction_snapshot`, `review_state` or enriched analysis fields outside the merge rules; keep `decision_hypothesis` untouched.
- A post no longer visible is reported, never deleted.
- Browser actions stay inside `threads.com`.
