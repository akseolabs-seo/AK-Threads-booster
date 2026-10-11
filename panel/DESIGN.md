# AK Threads OS Panel Design

## Decisions

- Start mode: Surprise me, based on the user's request to build a polished local panel.
- Asset mode: generated transparent brand mark plus code-native UI and icons.
- Image placeholders: no.
- Page scope: nine routed SaaS workspaces with dedicated audience and inspiration subflows.
- Mood: premium dark editorial lab, focused, mature SaaS, operational rather than decorative.
- Brand tokens: AKSEO Labs black surfaces, green primary, purple secondary.
- Language: Traditional Chinese.

## Structure

1. Overview: account pulse, momentum, deterministic next action, creator milestone.
2. Agent Workspace: form-based action picker and task composer.
3. Topic Radar: Firehose-backed web-topic signals with per-user concept rules and explicit source boundaries.
4. Audience Lab: pre-publish validation, editable evidence lenses, and run history.
5. Task Center: queue, lifecycle, logs, cancel.
6. Content Library: searchable post table, detail, contextual task launch.
7. Insights: topic, format, and time rankings.
8. Data & Integrations: source coverage and compiled-memory maintenance.
9. Settings: global and per-task CLI provider control.

The workspace greeting is identity-aware without requiring an API call. Resolve
the locally configured Threads name first, then the tracker account handle, and
use `創作者` when neither exists.

A shared author promotion sits after the active workspace content, never as a
blocking overlay. It credits AK, explains the relevant SEO/GEO service scope,
and provides one direct AKSEO Labs website CTA. It uses the canonical flask
logo rather than a synthetic text badge. Attribution integrity can label an
altered build but must never sabotage the core skill or user data.

## Token Boundary

The overview and all statistics are zero-token. Agent work starts only after an
explicit submit. Agent actions are allowlisted and read-only in this release.

The Studio makes execution depth explicit:

- Low Token is the daily path: compiled-first, brief, and manually refreshable
  from the latest tracker.
- High Token is the deliberate deep path: raw history and relevant knowledge,
  full output, no compiled-cache dependency as primary evidence.

Every task records the mode selected when it was submitted. Returned Markdown
is converted into native panel typography after HTML escaping; raw Agent HTML
is never trusted.

Model choice is separate from depth. The panel reads the local Codex model cache
and exposes Claude CLI aliases, marks economy/balanced/premium tiers, and defaults
to an economy model. Provider, model, and depth are all frozen per task.

Streaming task refreshes preserve the reader's scroll position. Bottom-follow
is enabled only when the reader was already near the latest line.

Completed tasks become bounded conversation threads. Follow-ups inherit the
task runtime contract and carry explicit parent/root IDs. Context is rebuilt
from the original task plus recent turns, with stricter limits in Low Token
mode, instead of relying on opaque persistent CLI sessions.

Audience Lab is also a conversation surface. Completed virtual-audience checks
can be followed up in place, reuse the same bounded context contract, preserve a
local draft, show model/token usage, and support copy plus Ctrl/Cmd+Enter.

Cancellation is optimistic in the interface and structural underneath: mark the
task cancelled immediately, terminate only its exact OS process tree in a
background cleanup, record the cleanup receipt, and prevent late worker output
from restoring a completed state.

## Implementation Notes

- Static HTML/CSS/JS plus a dependency-free Python control server.
- Reads tracker by file import.
- Server mode can read a separate user data root with `--data-root`.
- Server mode can rebuild compiled memory beside the discovered tracker.
- Uses File System Access API when the browser supports it.
- No external fonts, frontend packages, or CDN dependencies.
- Topic Radar does not fetch external sources while the feature is paused. No Firehose means paused; free backups are outage fallbacks, not a silent replacement for missing setup.
- CLI tasks are serialized because tracker-adjacent workflows share state.
- Task dispatch is localhost-only and never uses `shell=True`.
