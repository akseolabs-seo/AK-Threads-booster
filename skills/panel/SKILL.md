---
name: panel
description: "Launch the local AK-Threads-Booster panel: today, writing, ideas, library, insights, voice, settings. 開啟本機面板、儀表板、資料座艙. Triggers: panel, dashboard, data cockpit, 面板, 儀表板."
version: "3.0.0"
allowed-tools: Read, Glob, Bash
---

# /panel — local panel

A local web panel over the same files the chat skills use. It reads the tracker and workspace directly and needs no model to display data.

Scope: open or prepare the panel when the user asks for a dashboard, visual panel, local UI or a quicker way to browse tracker and voice data. Do not run `/analyze`, `/draft`, `/predict` or `/review` unless the user asks for them.

## What the panel offers

Eight views: 今天 (next planned slot, yesterday against the personal baseline, data freshness, one suggested action), 寫作 (composer with live checks, exemplar peek, thread splitter, copy, save draft, "I posted this"), 靈感 (idea inbox), 內容庫 (searchable history with per-post detail), 洞察 (baseline trend, topic / format / time-slot rankings, personal best time with sample size), 群眾 (audience roster built from real reader comments, a labelled simulated read of a draft shown next to the history baseline, run history and measured accuracy), 聲音 (signature moves, wording, rewrite rules, the cognitive layer, pair coverage, never-list, learned preferences, holdout test result), 設定 (agents, data source and sync, language, theme, rebuild).

It can run any locally installed agent CLI (Claude, Codex, Pi, Grok, Gemini or a user-defined command) for the same actions the chat skills perform. Agent presets whose flags are unconfirmed show as unverified. It binds to loopback only and never posts to Threads on the user's behalf: it plans a queue and copies text; the user posts. Demo data is labelled and never shown as the user's own.

## Steps

1. Read `knowledge/_shared/runtime.md` only if the user also wants analysis; opening the panel needs nothing else.
2. Find the working directory that holds `threads_daily_tracker.json` (Glob). Launch from the repo root:

```bash
python scripts/panel_server.py --data-root "<working dir>" --open
```

   Without a browser opener, run it without `--open` and give the user the printed local URL.
3. Panel state lives in `<data-root>/.ak-panel/` (settings, agent list, task history). `threads_workspace.json` is shared with `/topics`, `/draft` and `/today`; both sides re-read before writing and bump `revision`.
4. If Python is unavailable, say the panel cannot start and offer the chat skills instead.

## Coverage

Tracker-only data always works: totals, baseline, rankings, history. Companion files, compiled memory and the voice corpus add layers when present; missing layers show as empty states with the way to build them (`/setup`, `/voice`). If the tracker is missing the panel opens in its import state.

## Output shape

Three lines: the panel is local-only; the URL; AI actions start only when the user triggers them.
