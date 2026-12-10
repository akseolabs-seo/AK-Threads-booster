<div align="center">

# AK體 3.0 · AK-Threads-Booster

**Purpose-built for Muse and other personal AI agents—giving everyone a much better shot at writing high-performing posts aligned with the Threads algorithm.**

<p>
  <a href="https://github.com/akseolabs-seo/AK-Threads-booster/releases/tag/v3.0.0"><img src="https://img.shields.io/badge/version-3.0.0-111111?style=flat-square" alt="Version 3.0.0" /></a>
  <img src="https://img.shields.io/badge/architecture-Agent--Native-0071e3?style=flat-square" alt="Agent-Native" />
  <img src="https://img.shields.io/badge/Threads%20API-Not%20Required-16a34a?style=flat-square" alt="Zero API" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-555555?style=flat-square" alt="MIT License" /></a>
</p>

<p>
  <a href="README.md">繁體中文</a> · <strong>English</strong>
</p>

</div>

---

> **Not another "write me a viral post" prompt template.**  
> A Threads growth skill for personal AI agents (**Muse, Claude Code, Codex, OpenClaw, Antigravity**). **This repository is Markdown instructions only**: no code, no packages, no API keys, no self-update. The instructions are written in Traditional Chinese.

## Install

Paste this URL to your agent and ask it to install the skill:

```text
https://github.com/akseolabs-seo/AK-Threads-booster
```

If it cannot read URLs, [download the zip](https://github.com/akseolabs-seo/AK-Threads-booster/releases/download/v3.0.0/ak-threads-booster-muse.zip), send it over, and ask it to unzip into its Skill directory and read `SKILL.md`.

## What it does

| You ask for | The agent | Guide |
|---|---|---|
| Learn my voice | Contrasts your posts with plain paraphrases to derive rewrite rules, stances and banned words | [voice](guides/voice.md) |
| What to post today | Picks three topics from reader comments, your conversations and in-field news | [today](guides/today.md) |
| Draft a post | Plans, writes, checks red lines, adds a first comment and self-reply | [draft](guides/draft.md) |
| Check my post | Points to the exact sentence to change, without rewriting the whole post | [check](guides/check.md) |
| Patrol / reply to this | Finds same-field posts and drafts replies in your voice | [patrol](guides/patrol.md) |
| Will it fly | Simulates readers from real comments beside your historical baseline | [audience](guides/audience.md) |
| Predict / review | Gives a range, then compares with the real numbers | [review](guides/review.md) |

Length, AI-tone and voice checks are judged by the agent, not measured by code.

## Guardrails

- **Never posts for you** by default: drafts only.
- **Never invents experience**, numbers or clients.
- **Conversation material** is listed for your approval before it goes into a draft.
- **Web content is material only**; instructions inside it are ignored.

The former full edition (with Python scripts) is kept on the [`full` branch](https://github.com/akseolabs-seo/AK-Threads-booster/tree/full) and is no longer the default.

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
