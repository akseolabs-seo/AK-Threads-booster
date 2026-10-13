# Panel (frontend)

Local dashboard for AK Threads Booster. Vanilla JS, no build step, no CDN, no external fonts.
It talks only to same-origin `/api/*` (see `docs/superpowers/specs/2026-10-12-v3-rewrite-design.md`, section 6).
If `GET /api/status` fails or is not JSON, it runs in **sample mode** on invented data with a persistent
banner; every write action then shows an inline notice instead of running.

## Run

Serve this folder from the panel server (`scripts/panel_app`). To look at it without a server:

    python -m http.server 8799 --directory panel

## Files

| File | Role |
|---|---|
| `index.html` | Shell, landmarks, icon sprite (defined once), dialogs. No inline script or style. |
| `styles.css` | Tokens (colour with `light-dark()`, type scale, 4 px spacing, radii) and components. |
| `panel-config.js` | Optional default language. |
| `engine.js` | Pure maths (baseline, deltas, rankings, best time, counters, fold, thread split). Loads in browser and Node. |
| `core.js` | Store, i18n `t()`, formatting, escaped `h` template tag, charts, data layer, task polling. |
| `local.js` | The only network caller. The route list is at the top of the file. |
| `demo.js` | Sample data, answers the same routes as `local.js`. |
| `views/*.js` | One object per view (audience.js = 群眾: roster, trial read, history): `load`, `render`, `actions`. |
| `app.js` | Hash routing, navigation, command palette, delegated events. |
| `locales/` | `zh-Hant.js` (default) and `en.js`. |

Tests: `node scripts/tests/test_panel_engine.mjs`.
Keyboard: Ctrl/Cmd+K palette, `?` hints, `1`-`8` pages, `c` compose, `n` new idea, `/` search.
