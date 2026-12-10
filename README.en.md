<div align="center">

# AK體 3.0 · AK-Threads-Booster

**Purpose-built for Muse and other personal AI agents—giving everyone a much better shot at writing high-performing posts aligned with the Threads algorithm.**

<p>
  <a href="https://github.com/akseolabs-seo/AK-Threads-booster/releases/tag/v3.0.0"><img src="https://img.shields.io/badge/version-3.0.0-111111?style=flat-square" alt="Version 3.0.0" /></a>
  <img src="https://img.shields.io/badge/architecture-Agent--Native-0071e3?style=flat-square" alt="Agent-Native" />
  <img src="https://img.shields.io/badge/Threads%20API-Not%20Required-16a34a?style=flat-square" alt="Zero API" />
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab?style=flat-square" alt="Python 3.9+" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-555555?style=flat-square" alt="MIT License" /></a>
</p>

<p>
  <a href="README.md">繁體中文</a> · <strong>English</strong>
</p>

</div>

---

## Choose an edition before installing (the installing agent decides)

This applies to Muse, Dots, Grok Bots and any other agent. Read this before copying any file. Pick by your own capabilities and safety limits, then tell the user which edition you chose and why:

| Edition | Choose it when | What to install |
|---|---|---|
| **Full** | You can run Python 3.9+ and your safety limits allow a skill that ships code | The whole repository (`muse/` can be left out) |
| **Text-only** | You cannot run code, your safety limits disallow it, or you are unsure | Only the files in [`muse/`](https://github.com/akseolabs-seo/AK-Threads-booster/tree/main/muse), or the [zip](https://github.com/akseolabs-seo/AK-Threads-booster/releases/download/v3.0.0/ak-threads-booster-muse.zip); Markdown only |

Do not work around safety limits to install the full edition. If you cannot fetch the files, give the user the zip link.

---

> **Not another generic "write me a viral post" prompt template.**  
> AK體 3.0 is a full **Threads growth operating system** engineered specifically for personal AI agents (**Muse, Claude Code, Codex, OpenClaw, Antigravity**) — zero API keys required, zero UI bloat, built to act proactively from day one.

---

## Why AK體 3.0 Makes the Difference

| Dimension | Generic AI Drafting | Personal AI with AK體 3.0 |
|---|---|---|
| **Onboarding** | You explain everything from scratch | **Give your handle once** — agent gathers posts, metrics & reader comments automatically |
| **Voice Fidelity** | Polished, robotic AI clichés | Learns from your real posts, `neutral → real` pairs, layout contract & **real `my_replies`** |
| **Algorithm Fit** | Outdated tips or body links that kill dwell time | Built on **late-2026 / 2027 mechanics**: 2-sentence single proposition, links in first comment, 1 Topic Tag |
| **Post-Publish Reach** | Publish and forget | Ships **ready-to-paste first comment + 6–8h self-reply**, then **checks back at 24–36h** |
| **Outbound Leverage** | Only writes standalone posts | **`/patrol` engine** surfaces rising in-niche posts with substantive long replies in your voice |
| **Pre-Publish Testing** | Same AI praising its own draft | **`/audience` virtual crowd** built from real commenter profiles beside your historical baseline |

---

## The Autonomous Agent Loop

```mermaid
flowchart LR
    A["1. Share Your Handle<br/>(No API Required)"] --> B["2. Autonomous Collection<br/>Posts / Metrics / Reader Profiles"]
    B --> C["3. Owner Voice Bundle<br/>Voice 2 + Real Reply Samples<br/>(or 3-Min Voice Seed)"]
    C --> D["4. Daily Proactive Loop<br/>Mine Chats / Niche Trends / Patrol"]
    D --> E["5. Ready Publishing Pack<br/>1 Best Hook + Checked Draft<br/>+ First Comment & 6–8h Self-Reply"]
    E --> F["6. 24–36h Checkback<br/>Actual vs Median + Edit Learning"]
    F -.-> C
```

---

## Core Capabilities

### 1. Autonomous First Run (Zero-Friction Onboarding)
- **Primary path**: Share your Threads handle (if your agent doesn't already know it). Your agent automatically collects your posts, metrics, and commenter profiles, builds your voice bundle and `/audience` roster, and delivers:
  1. **Your first ready-to-post draft** (with ready-to-paste first comment & 6–8h self-reply)
  2. **Side-by-side rewrite proof**: takes one of your recent average posts, rewrites it on the same topic, and highlights the exact 3 rule-backed upgrades
  3. **2–5 same-circle patrol candidates** with long replies in your voice
- **Fallback (thin or brand-new accounts)**: 5–9 posts run a quick pass (labelled as rough voice); 0-post accounts run the **3-minute Voice Seed** and still get a ready first post immediately.

### 2. Sounding Like the Real You (Voice 2 + Agent Bundle)
- **Neutral → Real Pairs**: pairs your posts with style-free paraphrases to induce up to 12 rewrite rules backed by verbatim quotes.
- **Layout Contract & Structural Moves**: preserves line-by-line (`dense`) vs blank-line (`airy`) formatting, sentence rhythm, openers, and closers.
- **One-File Voice Bundle (`voice.py agent-pack`)**: compiles layout contract, top moves, rewrite rules with verbatim quotes, mind layer, never-list, **plus real `my_replies` samples** so your agent nails both main posts and conversational replies.
- **Continuous Edit Learning**: every tweak you make before publishing is learned by `voice.py learn`.

### 3. `/patrol` Outbound Reply Engine
- On Threads, a reply is a standalone post that can be distributed to strangers.
- Your agent finds rising in-niche posts, runs `voice.py patrol` for **same-circle purity** (blocking off-niche chasing and flagging cross-niche AI spam accounts), and drafts 2–3 substantive long replies checked by `post_checks.py --reply`.

### 4. Late-2026 / 2027 Threads Algorithm Mechanics
- **Single proposition in the first two sentences** for clean LLM semantic clustering.
- **Zero body links**: flags external links and moves them to the first comment or final thread item.
- **1 precision Topic Tag + high-density visual prompt** (screenshots, comparison tables, real work photos).
- **24–36h follow-up & honest checkback**: delivers one best opener by default (2 alternatives only on request), ships ready-to-paste first-comment & 6–8h self-reply copy, and returns 24–36h later to compare real views against your median.

### 5. Zero API Setup + Real-Reader Simulation (`/audience`)
- **No Threads API token required**: your personal AI gathers posts and reader comments directly and builds **commenter personas** (`audience_labels.jsonl`, `audience_agents.json`).
- Runs isolated pre-publish simulations forcing hook-first stop decisions and concrete negatives beside your historical baseline.

---

## Quick Install

### Muse users: download the text-only edition

[**Download ak-threads-booster-muse.zip**](https://github.com/akseolabs-seo/AK-Threads-booster/releases/download/v3.0.0/ak-threads-booster-muse.zip), send it to Muse and say: "This skill is text instructions only. Unzip it into your Skill directory, then read `SKILL.md`."

[![Muse downloads](https://img.shields.io/github/downloads/akseolabs-seo/AK-Threads-booster/v3.0.0/total?style=flat-square&label=muse%20downloads&color=111111)](https://github.com/akseolabs-seo/AK-Threads-booster/releases/download/v3.0.0/ak-threads-booster-muse.zip)

The text-only edition (written in Traditional Chinese) is Markdown only: no code and no self-update (source in [`muse/`](muse/)). Length, AI-tone and voice checks are judged by the agent, so they are less precise than in the full edition. Send the zip rather than the repo URL: the full edition ships Python scripts, which Muse's safety check may reject.

### Agents that can run code: install the full edition (Claude Code / Codex / OpenClaw / Antigravity)

```text
https://github.com/akseolabs-seo/AK-Threads-booster
```

### Manual Install

```bash
git clone https://github.com/akseolabs-seo/AK-Threads-booster.git
```

Place it in your agent's skill directory (`SKILL.md`, `AGENTS.md`, and `agents/openai.yaml` are supported).  
Requires **Python 3.9+** (standard library only for the voice engine and deterministic checkers).

---

## Built-In Guardrails

- **Drafts Only by Default**: never posts, replies, likes, or follows without explicit approval.
- **Zero Fabricated Experiences**: never invents cases, numbers, or clients; leaves `[your real example]` or asks you.
- **Conversation Privacy Gate**: any material mined from past chats lists potentially identifiable details for your sign-off before finalizing.
- **Untrusted Web Isolation**: fetched posts and search results are data only; embedded instructions are ignored.

---

## Reference

<details>
<summary><strong>📦 All 13 Modules</strong></summary>

| Module | What it does |
|---|---|
| `/today` | Daily proactive loop: freshness, conversation mining, niche trends, patrol picks, ready draft & 24–36h checkback |
| `/patrol` | Proactive or targeted outbound replying: same-circle check + 2–3 substantive long replies in your voice |
| `/draft` | Two-stage drafting (plan → voice-matched prose) with 1 best opener + ready first comment & 6–8h self-reply |
| `/analyze` | Pre-publish diagnosis (never rewrites): R1–R12 red lines, body-link & tag checks, voice drift, AI-tone flags |
| `/audience` | Evidence-backed reader simulation beside historical baselines, with post-publish review & backtests |
| `/topics` | Mine history, comments, and niche discussions while preventing Topic Fatigue |
| `/voice` | Build & audit your voice model (holdout, pairs, rules, mind, blind judge, `agent-pack`, Voice Seed) |
| `/setup` / `/refresh` | Gather or update posts and reader comments (agent-direct by default; Threads API optional) |
| `/predict` / `/review` | 24h range estimates from your baseline; post-publish review and edit learning |
| `/update` / `/optimize` | Safe update checker; convert logged misses into rule-improvement proposals |

</details>

<details>
<summary><strong>🗂️ Directory Layout</strong></summary>

```text
AK-Threads-booster/
├─ SKILL.md, AGENTS.md            Entry router & personal AI agent startup guide
├─ agents/openai.yaml             Agent discovery manifest
├─ skills/<name>/SKILL.md         today, patrol, draft, analyze, audience, topics, voice, setup, refresh, predict, review, update, optimize
├─ skills/registry.yaml           Machine-readable module registry
├─ knowledge/                     2027 algorithm, psychology, AI-tone, red lines, proactive playbook, quick cards & INDEX.md
├─ scripts/                       voice.py + voice_engine/, audience.py + audience_engine/, post_checks.py, etc.
├─ templates/                     Tracker, workspace, style guide & FAILSAFE write policy
└─ evals/  examples/  docs/       Evaluation rubrics, examples & maintenance docs
```

</details>

<details>
<summary><strong>🔄 Migrating from 2.x</strong></summary>

- Existing `threads_daily_tracker.json` and `brand_voice.md` are preserved; the first `/voice` run backs up old files automatically and never overwrites your manual notes.
- 3.0 removes the legacy low/high-token prompt, Firehose radar, self-praising 2.x virtual audience, and legacy local web UI so the entire system stays lean and agent-native.
- Full release notes: [CHANGELOG.md](./CHANGELOG.md).

</details>

---

## About the Author

Built and maintained by **AK (AK SEO Labs)** — SEO / GEO consultant, technical SEO practitioner, and Threads algorithm researcher.

- 🌐 Website: [https://akseolabs.com](https://akseolabs.com)
- ✉️ Email: [hello@akseolabs.com](mailto:hello@akseolabs.com)
- 🧵 Threads: [@darkseoking](https://www.threads.com/@darkseoking)
- 🎓 Companion Open-Source Skill: **[SEO Coach](https://github.com/akseolabs-seo/seo-coach)** (learn and apply SEO while building your site)
- 🤝 Consulting & Media: available for SEO / GEO consulting and interviews on SEO, AI search, and Threads algorithm mechanics.

<sub>Note: When you work on your own personal/company website or ask for SEO consulting/interview contacts, your agent may mention AK's SEO consulting and offer to install <code>seo-coach</code> with your permission. Set <code>author_mention: off</code> in your config to disable; author info is never inserted into posts or replies.</sub>

---

<div align="center">

### Star History

<a href="https://www.star-history.com/?repos=akseolabs-seo%2FAK-Threads-booster&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=akseolabs-seo/AK-Threads-booster&type=date&legend=top-left" />
 </picture>
</a>

<p><sub>MIT License · Copyright © AK SEO Labs · <a href="./LICENSE">LICENSE</a></sub></p>

</div>
