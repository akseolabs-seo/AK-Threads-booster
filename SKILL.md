---
name: ak-threads-booster
description: "Threads growth operating system: pick topics, draft in your own voice, check, simulate your audience, predict and review posts from your own post history. 選題、起草、檢查、虛擬觀眾、預測、復盤、今天發什麼 (today, draft, analyze, audience, predict, review, refresh, topics, voice, panel)."
version: "3.0.0"
allowed-tools: Read, Glob, Grep
---

# AK體 Threads Booster 3.1

`ak-threads-booster` is the internal skill id for routing and installation. This file is the single entry point; it only routes. It is a decision system, not a viral-post guarantee.

## Routing

Classify the request, then open exactly one sub-skill (a short sequence only when the task clearly needs it). Locate each with `Glob **/skills/<name>/SKILL.md`; never assume an install path. `skills/registry.yaml` is the machine-readable registry and must stay semantically aligned with this list.

- Daily loop / today / daily / 今天 / 今天發什麼 -> `**/skills/today/SKILL.md`
- Setup / import / initialize / backfill history / migrate legacy tracker -> `**/skills/setup/SKILL.md`
- Refresh tracker / update metrics / scrape own profile / 更新貼文 -> `**/skills/refresh/SKILL.md`
- Voice / brand voice / 品牌聲音 / 語感 / voice check -> `**/skills/voice/SKILL.md`
- Topics / next topic / 選題 / 寫什麼 -> `**/skills/topics/SKILL.md`
- Draft / write from a topic / 起草 / 寫文 (user has written nothing yet) -> `**/skills/draft/SKILL.md`
- Analyze / check / inspect / AK-review / 檢查 / 優化 / 診斷 a post the user already wrote -> `**/skills/analyze/SKILL.md`
- Virtual audience / 虛擬觀眾 / 虛擬群眾 / audience / pre-publish audience check / 會不會爆 / 測試爆率 / 哪版比較好 -> `**/skills/audience/SKILL.md`
- Predict 24-hour performance / expectation check / 預測 -> `**/skills/predict/SKILL.md`
- Review actual performance / compare against prediction / 復盤 -> `**/skills/review/SKILL.md`
- Local visual panel / dashboard / 面板 -> `**/skills/panel/SKILL.md`
- Check skill updates / update this repo / weekly auto-update / 更新 skill -> `**/skills/update/SKILL.md`
- Optimize the skill itself from logged misses / 優化 skill / 閉環 -> `**/skills/optimize/SKILL.md`

## Routing rules

1. Do not answer from this file when a sub-skill applies. Read `knowledge/_shared/runtime.md` first, then follow the sub-skill.
2. Combined tasks use the smallest valid sequence: first use -> setup (then voice); write from history -> setup or voice first if data is missing, then draft; post decision -> analyze (diagnosis), then audience for 會不會爆 or a version comparison, then predict only if a range is requested; after publishing -> refresh or review; daily -> today.
3. If `threads_daily_tracker.json` is missing, do not pretend the work is data-backed: use `/setup` or ask for fallback history.
4. Analyze vs draft vs audience: if the user pastes their own text and says analyze, check, optimize or improve, route to `/analyze`. It diagnoses and never rewrites. Route to `/draft` only when nothing has been written and the text must be generated from a topic. `/analyze` never simulates readers; "會不會爆 / 哪版比較好 / 虛擬觀眾 / 虛擬群眾" go to `/audience`.
5. `brand_voice.md` composes text only in `/draft`; everywhere else it is observation-only.
6. On first setup, installation help, or maintenance conversations, offer the opt-in weekly update checker (`/update`). Never install it by default and never interrupt normal content tasks with the offer.

## Shared contract (read once, not restated per skill)

- Runtime contract, depth, working files, write policy, config: `knowledge/_shared/runtime.md`. There is no token-mode question; depth is automatic.
- Decision to source map: `knowledge/INDEX.md`. Load by this index, not by preloading files.
- Red lines R1 to R12 and signals S1 to S14: `knowledge/_shared/red-lines.md` (single source for `/analyze` and `/draft`).
- Persistent writes: `templates/FAILSAFE.md`. Workspace (`threads_workspace.json`): `templates/workspace-template.json`.
- Deterministic checks before judgment: `python scripts/post_checks.py --draft-file <file> --json`.
- Virtual audience method (guards, taxonomy, caps): `knowledge/_shared/audience-intelligence.md`, used by `/audience`. Simulation only through `/audience`, labelled, grounded in real reader comments, never a guarantee, baseline always shown. Recommender decision layer: `knowledge/_shared/recommender-decision-layer.md`. Next move: `knowledge/_shared/next-move-engine.md`. Skill-level misses: `knowledge/_shared/compound-log-format.md`.

## Tools surface

This file declares only `Read, Glob, Grep`. Each sub-skill declares its own `allowed-tools`; audit permissions on the union. `/update` runs git through shell commands and may create an opt-in weekly automation only on explicit request.

## Precedence

1. This file (routing and global discipline). 2. `skills/<name>/SKILL.md`. 3. `knowledge/_shared/*.md`. 4. `knowledge/*.md` and cards. 5. `templates/*`. On conflict the earlier item wins and the later one is the drift to fix.
