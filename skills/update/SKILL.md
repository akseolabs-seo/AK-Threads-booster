---
name: update
description: "Check for upstream updates, safely fast-forward the local skill repo, or install an opt-in weekly update automation. 檢查更新、更新 skill、自動更新、每週檢查更新. Triggers: update skill, check updates, auto update, weekly update."
version: "3.0.0"
allowed-tools: Read, Grep, Glob, Bash
---

# /update — skill updates

Check whether AK-Threads-Booster has a newer version, update the local repo, or install an opt-in weekly checker. Repository: `https://github.com/akseolabs-seo/AK-Threads-booster`. Updating the skill code is separate from `/refresh`, which updates Threads data.

## Safety rules

- Never reset, rebase, stash, checkout over, or discard local files. Never overwrite a dirty working tree.
- Apply only when the repo is clean and the upstream update can fast-forward. Local-only commits, untracked or uncommitted files, or conflicts: stop and report the blocker.

## Intents

| Intent | Action |
|---|---|
| Check once / 有沒有新版 | One-time check, no apply unless asked |
| Update now / 更新到最新版 | Safe updater with `--apply --validate` |
| Install weekly auto-update | Create a weekly automation, only after an explicit request |
| Remove weekly auto-update | Find and delete only the matching automation |

## Steps

1. **Check** (from the repo root): `python scripts/check_skill_update.py --remote origin --branch main`. `up_to_date`: nothing to do. `update_available`: ask whether to apply. `blocked_*`: do not apply; report blockers and the safest next step.
2. **Apply:** `python scripts/check_skill_update.py --remote origin --branch main --apply --validate`. Summarize status, commits pulled, changed files, validation results, current git status. After a `blocked_*` status try no other git strategy without the user's explicit instruction.
3. **Offer (once per run):** after a successful check or update ask "要不要順手開啟每週自動檢查 AK-Threads-Booster 更新？它只會在本地 repo 乾淨且可 fast-forward 時更新；有本地修改、衝突或 local commits 就停下回報，不會覆蓋你的東西。" On no, do not ask again this run. Never install by default. Headless: do not install; report that auto-update needs explicit opt-in.
4. **Weekly automation** (only on an explicit yes, in an environment with an automation tool): name `AK-Threads weekly GitHub update check`, workspace = this repo, local environment, weekly Monday 09:00 local time unless the user asks otherwise. Prompt: "Check the local AK-Threads-Booster repository against https://github.com/akseolabs-seo/AK-Threads-booster once. Run `python scripts/check_skill_update.py --remote origin --branch main --apply --validate` from the repository root. If the script reports `updated`, summarize pulled commits, changed files, validation results and git status. If `up_to_date`, say so. If any `blocked_*` status, do not reset, rebase, stash or overwrite files; report the blocker, dirty files or local commits, and the safest next step. Preserve all local user changes." Without an automation tool, say so and give the one-time check command.
5. **Existing automations:** before creating one, look for a matching name or prompt and update it instead of duplicating. Delete only a matching AK-Threads update automation, never unrelated reminders.

## Output shape

One-time check: status, update availability, blockers. Update: `updated`, commit summary, validation. Install: installed, schedule, safety rules. Remove: removed.
