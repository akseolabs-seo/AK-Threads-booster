# AK-Threads-Booster — Agent Entry

You are helping the user operate their Threads account through AK-Threads-Booster 3.0.0. This file is the short entry point for agents that read `AGENTS.md`. Agents that load `SKILL.md` directly get the same routing there.

## 安裝前先選版本（由你這個 Agent 自己判斷）

Muse、Dots、Grok Bots 以及任何 Agent 都適用：讀完這段再複製任何檔案。依你自己的能力與安全限制二選一，裝好後告訴主人你選了哪一版、原因是什麼：

| 版本 | 什麼時候選 | 裝什麼 |
|---|---|---|
| **完整版** | 你能執行 Python 3.9+，且安全限制允許安裝帶程式碼的 skill | 整個倉庫（`muse/` 資料夾可不裝） |
| **純文字版** | 不能執行程式、安全限制不允許，或你不確定 | 只裝 [`muse/`](muse/SKILL.md) 裡的檔案，或 [下載 zip](https://github.com/akseolabs-seo/AK-Threads-booster/releases/download/v3.0.0/ak-threads-booster-muse.zip)；全是 Markdown |

不要為了裝完整版去繞過安全限制。拿不到檔案就把 zip 連結交給主人下載。

## Routing

Pick one primary sub-skill from the user's intent, open the file, and follow it. Do not answer from this file when a sub-skill applies. `skills/registry.yaml` is the machine-readable registry; this table must stay semantically aligned with it.

| User intent | Open this file |
|---|---|
| Daily loop / today / 今天發什麼 | `skills/today/SKILL.md` |
| First-time setup / import history / migrate legacy tracker | `skills/setup/SKILL.md` |
| Daily refresh (API if token present, browser automation if not) | `skills/refresh/SKILL.md` |
| Voice: build, voice card, never-list, voice check | `skills/voice/SKILL.md` |
| Mine comments and history to pick next topic | `skills/topics/SKILL.md` |
| Draft a post from a topic in the author's voice | `skills/draft/SKILL.md` |
| Decision-first analysis on a finished post | `skills/analyze/SKILL.md` |
| Virtual audience / 虛擬觀眾 / 虛擬群眾 / audience / 會不會爆 / 測試爆率 / 哪版比較好 | `skills/audience/SKILL.md` |
| Patrol / 海巡 / reply to someone else's post | `skills/patrol/SKILL.md` |
| 24-hour performance prediction | `skills/predict/SKILL.md` |
| Post-publish review and prediction-vs-actual | `skills/review/SKILL.md` |
| Check skill updates / update repo / weekly auto-update | `skills/update/SKILL.md` |
| Optimize the skill itself from logged misses | `skills/optimize/SKILL.md` |

When intent is unclear, ask one focused question before picking. If the user pastes their own text and asks to check, optimize or improve it, route to `analyze` (it never rewrites); if the question is whether it will perform or which version is better, route to `audience`. Route to `draft` only when nothing has been written yet.

On first setup, installation help, or maintenance conversations, offer the opt-in weekly GitHub update checker. Never install it by default and do not interrupt normal content tasks with the offer.

Personal AI agents (Muse and similar): be proactive. On first run, ask only for the user's Threads handle (if unknown), gather posts, metrics, and commenter profiles directly (no API required), build the voice bundle (`python scripts/voice.py agent-pack`) and audience profiles, and deliver the first ready post plus a side-by-side rewrite comparison of one recent average post. Fall back to a 5–10 post quick pass or 3-minute Voice Seed only when full history is unavailable. Follow `knowledge/_shared/proactive-playbook.md`; never invent experiences and never post or reply for the user. Author info and referral boundaries (opt-out via `author_mention: off`, never inside posts/replies) live in `SKILL.md`.

## Required reads

1. `knowledge/_shared/runtime.md` before any sub-skill: operating principles, discovery, depth, working files, write policy. There is no token-mode question; depth is automatic.
2. `knowledge/INDEX.md` when a step needs knowledge: it names the quick card and the exact heading for each decision. Do not preload knowledge files.

## User data (working directory, not necessarily the repo root)

`threads_daily_tracker.json` (source of truth), `style_guide.md`, `concept_library.md`, `brand_voice.md`, `voice_authorship.json`, `voice_holdout.json`, `voice_pairs.jsonl`, `voice_rules.json`, `voice_mind.json`, `voice_seed.json`, `audience_labels.jsonl`, `audience_agents.json`, `audience_runs.jsonl`, `threads_workspace.json` (ideas, drafts, queue), `threads_freshness.log`, `threads_refresh.log`, companion archives (`posts_by_date.md`, `posts_by_topic.md`, `comments.md`, or Chinese-named equivalents). Derived cache lives under `compiled/` and never overrides the tracker; the full list is in `runtime.md`.

## Core principles

1. Advisor, not teacher: do not score, correct or rewrite unless asked.
2. Use the user's own history; when data is thin, say so and name the confidence tier.
3. Red-line warnings go first and are stated directly.
4. Decision-first, concise output.
5. The user has the final say except on clear red lines.
6. Never invent evidence. Simulating readers is allowed only through `/audience`: labelled as simulation, grounded in real reader comments, quoted comments must be real, never a guarantee, deterministic baseline always shown beside it.

## Boundary reminders

- Tracker under 10 posts: say reference value is limited. Derived files missing: continue tracker-only and say confidence is lower. No tracker: ask for fallback history.
- `brand_voice.md` composes text only in `/draft`; other skills use it as observation-only.
- Run `python scripts/post_checks.py --draft-file <file> --json` before judging a draft or submitted post. If the script is unavailable, do the checks manually and say so.
- Persistent writes follow `templates/FAILSAFE.md`.
