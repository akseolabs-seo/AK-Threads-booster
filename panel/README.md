# AK Threads OS — Local SaaS Panel

Local-first SaaS control plane for `threads_daily_tracker.json`, deterministic
account analytics, and allowlisted Codex CLI tasks.

## Open

Open `panel/index.html` for a static visual preview.

Or run a local server from the workspace root:

```bash
python scripts/panel_server.py --open
```

For a separate user data folder:

```bash
python scripts/panel_server.py --data-root "D:\SEO\threads data" --open
```

## Data

- Use `Tracker` to import `threads_daily_tracker.json`.
- Use `Folder` in Chromium browsers to read the workspace folder directly.
- The folder mode tries to read:
  - `threads_daily_tracker.json`
  - `compiled/next_move_queue.md`
  - `compiled/account_state.md`
- Server mode searches `--data-root` for:
  - `threads_daily_tracker.json`
  - `brand_voice.md`
  - `style_guide.md` / `寫作風格指南.md`
  - `posts_by_date.md` / `歷史貼文-按時間排序.md`
  - `posts_by_topic.md` / `歷史貼文-按主題分類.md`
  - `comments.md` / `留言記錄.md`

The panel binds to `127.0.0.1` and keeps data local. Dashboard aggregation uses
zero model tokens. A model is called only after the user explicitly submits an
allowlisted task in the Agent Workspace.

The header greeting is per user: a locally configured Threads name wins, then
`tracker.account.handle`, then the neutral `創作者` fallback. The leading `@`
is removed for display, and the name is never hard-coded to the skill author.

Every workspace ends with a non-blocking author promotion for AK / AKSEO Labs.
It identifies the skill author and links SEO, GEO, content architecture, and AI
search enquiries to `https://akseolabs.com/services` without covering controls.
The card uses the canonical AKSEO Labs SVG identity asset. A lightweight client
integrity check labels altered attribution as an unofficial build; it never
disables tasks, tracker access, or user data. The repository remains MIT-licensed.

## Topic radar

Topic radar is presented as `更新優化中` when Firehose is not configured. The panel does not
automatically fetch external trend sources while the feature is paused. The
previous adapters remain server-side research code only and are not exposed as
a user-facing product promise. The server endpoint enforces the same pause: no
working Firehose adapter means no hotspot results. This installation uses one
tap with separate body-content concept rules for AI Agent and SEO; it does not
require either phrase to appear in the page title. The panel opens a short,
bounded stream only when the user refreshes the radar. Free backups may take over
only after Firehose was configured and then becomes temporarily unavailable;
they never activate merely because a user has no Firehose.

## Coverage

The tracker-only layer always powers the main analysis blocks when `threads_daily_tracker.json` exists:

- account totals
- median views, recent average, and P90 high bar
- performance distribution
- posting time slots
- content type performance
- topic ranking
- top and low-performing posts
- conversation and reply signals
- filters for search, topic, content type, and date window
- recent momentum chart
- selected-post snapshot growth chart
- AI action prompts for `/analyze`, `/predict`, and `/review`

Companion files and compiled memory add context, but they are optional.

## Agent tasks

Server mode can enqueue these read-only Codex workflows:

- topic recommendations
- draft generation
- pre-publish analysis
- virtual-audience pre-publish validation
- 24-hour prediction
- post-publish review preview

Jobs run one at a time to prevent shared-state collisions. The panel shows
queued/running/completed/failed state, logs, and cancellation. User input is
sent over stdin and never interpolated into a shell command.

The Agent Workspace exposes two persistent execution depths:

- **Low Token** uses compiled memory first, compares at most three historical
  examples, and requests a brief result. Its cache can be rebuilt directly from
  the Studio with the latest tracker.
- **High Token** bypasses compiled memory as primary evidence, reads deeper
  history and relevant knowledge, and requests a full result.

The selected depth is frozen into each queued task, so changing the global mode
does not alter work that is already running. Agent Markdown output is escaped
and rendered as headings, lists, quotes, links, inline code, and code blocks.
The Studio also loads the local CLI model catalog and freezes the selected model
into each task. Economy models are the default (Codex Luna when present, Claude
Haiku for Claude Code); balanced and premium options remain explicit choices.
No paid model call is made just to populate the selector.

While a task is running, polling preserves the result pane scroll position. If
the reader is already at the bottom it follows new output; if they scroll up,
the panel keeps their reading position instead of jumping to the first line.

Every completed result has a continuation composer. A follow-up inherits the
original provider, model, and token mode, links back to its parent task, and is
stored as another read-only queued job. Low Token keeps up to three recent turns
with tighter context limits; High Token keeps up to six. This provides a real
conversation chain without enabling persistent CLI sessions or mixing unrelated
tasks together. Virtual-audience results expose the same conversation flow in
Audience Lab, so the user does not need to leave that workspace to challenge or
clarify a result.

Small interaction safeguards are shared across result surfaces: follow-up drafts
survive local navigation, Ctrl/Cmd+Enter submits, completed output can be copied,
and token/model usage stays visible. Cancelling a running task changes the UI
state immediately, then terminates the exact CLI process tree in the background;
the worker preserves the cancelled state even if process cleanup races completion.

Agent tasks do not modify the tracker in this release. Tracker-changing actions
need a separate preview/apply contract with source-hash validation.

## Deterministic actions

Server mode exposes a local-only rebuild action:

```text
POST /__action/rebuild-compiled
```

The action runs `scripts/build_compiled_memory.py` against the discovered tracker and writes `compiled/` beside that tracker.

## Design Direction

- AKSEO Labs palette: `#0a0a0a`, `#111111`, `#00E599`, `#9d72ff`.
- Generated AK Threads mark stored locally under `panel/assets/`; no remote asset dependency.
- Mature local SaaS information architecture rather than a long analytics page.
- Tracker data stays primary; compiled memory is optional display context.
- Interesting creator milestones remain deterministic and visibly labeled as estimates.
