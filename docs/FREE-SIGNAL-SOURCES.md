# Free Signal Source Decision

Last checked: 2026-07-31

Goal: retain independently verifiable free signals as degraded-mode backups.
The product hotspot radar stays paused until Firehose is configured; these
sources do not silently replace a missing primary source.

## Runtime gate

- No working Firehose adapter: return `paused` and make no external feed calls.
- Firehose configured and healthy: use Firehose as the primary web signal.
- Firehose temporarily unavailable or over quota: fall back automatically to
  GDELT DOC 2.0, then Google News RSS and Bing News RSS.
- Talkwalker Alerts RSS is manual-only because each alert feed must be created
  by the user; Tavily is opt-in because every user needs an API key and its free
  monthly credits are a quota, not a firehose.
- If all eligible sources fail, remain degraded/paused. Never fill the panel
  with unrelated social results merely to avoid an empty state.

## Default adapters

These are implemented directly with short-lived local caching and independent
failure handling:

- Google Trends Taiwan RSS
- Google News RSS
- Bing News RSS
- Reddit public search RSS
- Hacker News Algolia search
- Bluesky public search (supplemental)
- Mastodon public trends (supplemental)

Reddit's anonymous JSON search returned HTTP 403 during verification. Public
search RSS returned HTTP 200, but can still return HTTP 429 after burst
requests, so the panel sends one compound Reddit query per refresh.

## GitHub projects reviewed

| Project | Useful part | Decision |
|---|---|---|
| [last30days-skill](https://github.com/mvanhorn/last30days-skill) | Mature keyless Reddit RSS fallback and Hacker News Algolia search; MIT | Reuse the architecture, not the full skill. Its X path depends on browser cookies, YouTube requires `yt-dlp`, and Threads requires an external provider key. |
| [DailyHotApi](https://github.com/imsyy/DailyHotApi) | Many Chinese hot-list routes; JSON/RSS; MIT | Optional future self-hosted adapter. Do not depend on its public demo: its documented demo host did not resolve during verification. |
| [newsnow](https://github.com/ourongxing/newsnow) | Many hot lists, a simple `/api/s?id=...` interface, MCP, MIT | Optional future self-hosted adapter. The public instance returned HTTP 403 during verification. |
| [TrendRadar](https://github.com/sansan0/TrendRadar) | Multi-platform history, keyword monitoring, rank trajectories, MCP | Keep as an optional external sidecar. It requires Python 3.12 and several services, and GPL-3.0 makes copying it into this skill a poor fit. |
| [RSSHub](https://github.com/DIYgod/RSSHub) | Very broad route catalogue | Optional user-configured RSS base URL only. Public routes and site-specific scrapers can break; AGPL-3.0 and its deployment size make it unsuitable as a bundled dependency. |
| [pulse-cn-mcp](https://github.com/wangtsiao/pulse-cn-mcp) | Small China hot-list MCP | Rejected as a default dependency: no detected license and little recent source activity. |

## Credentialed sources

Threads official keyword search, Instagram, TikTok, and X are not install-only
defaults. They require platform permission, a user token, a logged-in browser
session, or a third-party service. They may be offered as opt-in connectors,
but the panel must remain useful when none are configured.

## Acceptance rule

A default source must:

1. work without an API key or account;
2. allow a topic-specific query or expose a genuine ranked hot list;
3. identify its original URL and timestamp;
4. fail independently without blocking the panel;
5. pass a live canary and relevance regression before release.
