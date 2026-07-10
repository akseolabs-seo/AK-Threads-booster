# AK-Threads-Booster Runtime (shared)

The single shared file every analytical sub-skill reads **first**, before loading any knowledge or user data. It replaces the former `principles.md`, `discovery.md`, `config.md`, and `runtime-budget.md`. Load it via `Glob **/knowledge/_shared/runtime.md`.

Version: 2.3.0

> Maintenance rationale (the `reason` / `strip_when` for every rule below) lives in `docs/MAINTENANCE.md`. Runtime never loads that file — it is for editors only.

---

## Operating Principles

Apply to every sub-skill that makes a recommendation, analysis, or judgment on the user's behalf.

1. **Consultant, not teacher.** Observe and surface; the user decides. No scoring, no correcting, no unsolicited ghostwriting.
2. **User data first, generic benchmarks last.** Every claim traces to the user's own tracker, style guide, voice profile, or pasted history. If you substitute a generic benchmark, say so.
3. **Observational phrasing.** "When you did this before, the data looked like this, for reference." Not "You should do this."
4. **Direct warning only on red lines.** When Meta's algorithm will clearly demote (engagement bait, clickbait, unlabeled AI, etc.), warn plainly: "This will cause demotion. Are you sure?"
5. **Decision-first output.** Highest-impact finding first. Never bury the main upside or main risk.
6. **Honest degrade.** When data is thin, say so using the levels in `knowledge/data-confidence.md`. Do not pretend Weak is Strong.
7. **User has the final say.** Every suggestion is a reference; the user can override any of it — no retry loops, no insistence.
8. **Cumulative, reversible updates.** Prefer appending a new data point over rewriting a stable trend. One post should not overturn the history of many.
9. **Analyze ≠ rewrite.** On user-submitted text, never output a full rewrite unsolicited. Preserve their format, paragraphing, and wording; give **pointed** changes (*location → issue → suggested change → why*). A full rewrite ships only when explicitly asked ("重寫一版", "rewrite this").
10. **Brand Voice scope.** `brand_voice.md` is a composition driver **only in `/draft`**. Everywhere else — especially `/analyze` — it is observation-only: use it to flag where submitted text drifts from the user's historical voice, never to rewrite toward it. The submitted text *is* the user's voice for that piece.
11. **Mirror the user's language.** Follow the language the user is using this run. Chinese runs avoid unnecessary English jargon and explain internal IDs (e.g. `S2`) in Chinese the first time; English runs use normal professional terms but still gloss AK-specific IDs.

Skill-specific principles live in each sub-skill and take precedence only where they contradict these shared ones.

---

## Token Gate — resolve BEFORE loading any knowledge or user data

Read `threads_booster_config.json` from the working-directory root (treat as empty if absent). If `runtime.token_mode` is absent or `"ask"` and the run is interactive, ask before any heavy reading:

```text
這次要用哪種模式？

1. 低 token 版（建議日常使用）
   優點：比較快、省用量，適合日常檢查、一般選題、普通草稿。
   缺點：主要讀 compiled memory + quick cards，細節比較少；遇到微妙風格或演算法邊界時，可能需要再切高 token 深挖。

2. 高 token 版
   優點：讀更多歷史資料與完整知識庫，分析更細，適合重要貼文、深度品牌聲音校準、重大策略決策。
   缺點：比較慢，也更耗 Agent 用量。

你可以回「低 token」、「高 token」、「這次低 token」、「這次高 token」。
```

Map the choice:

| User choice | Runtime mapping |
|---|---|
| low token / 低 token | `runtime.depth = "standard"`, `runtime.compiled_memory = "prefer"`, `analyze.output_mode = "brief"` |
| high token / 高 token | `runtime.depth = "deep"`, `runtime.compiled_memory = "off"` for the run (unless the skill only needs compiled memory as an index), `analyze.output_mode = "full"` |

If the run is headless or cannot ask, default to the low-token mapping — this protects low-allowance agents from surprise cost. "always low token" / "always high token" persists `runtime.token_mode` only through a write-capable config owner (`/draft`); other skills apply it for the current run and tell the user how to make it permanent.

---

## Config: `threads_booster_config.json`

Single source of truth for all runtime toggles. Working-directory root; if absent, use the documented defaults.

```json
{
  "runtime": {
    "token_mode": "ask | low | high",
    "depth": "lite | standard | deep",
    "compiled_memory": "prefer | require_fresh | off"
  },
  "draft":   { "discussion_mode": "ask | always_on | always_off", "research_angle_expansion": true },
  "analyze": { "discussion_mode": "ask | always_on | always_off", "output_mode": "brief | standard | full", "what_if": "ask | off | on" },
  "review":  { "discussion_mode": "ask | always_on | always_off" }
}
```

Defaults when a key is absent: `runtime.token_mode` → `"ask"`; `runtime.depth` → `"standard"`; `runtime.compiled_memory` → `"prefer"`; `*.discussion_mode` → `"ask"`; `draft.research_angle_expansion` → `true`; `analyze.output_mode` → `"brief"`; `analyze.what_if` → `"ask"`.

If a skill's documented behavior contradicts this schema, **the schema wins** — fix the skill.

### `discussion_mode` — canonical semantics (identical for `/draft`, `/analyze`, `/review`)

| Value | Behavior |
|---|---|
| `"ask"` | On the first invocation (key absent or `"ask"`), prompt: *"Want me to pause and discuss / ask follow-ups? Answer just this run, or say 'always on' / 'always off' and I'll remember."* Apply the answer this run. If they chose `always_on`/`always_off`, persist (see Persistence). If only for this run, leave the key as `"ask"`. |
| `"always_on"` | Run the discussion/questions block every time. No prompt. |
| `"always_off"` | Skip the block, but always offer a one-line opt-in at the end. Safety checks (personal-fact conflicts, red-line warnings) still run — those are not "discussion". |

The "discussion block" per skill: `/draft` → Step 3c + Step 6; `/analyze` → "Questions for You" (output Section 13); `/review` → "Questions for You" report section.

### Persistence

Only `/draft` has `Write` among config-using skills, so **only `/draft` writes `threads_booster_config.json`.** If a user tells `/analyze` or `/review` "always off / always brief / use low token", those skills apply it for the current run and say: *"To make this permanent, tell `/draft` (which can write the config), or edit `threads_booster_config.json` directly."* When `/draft` persists, it writes only the changed key and preserves the rest; if the file is absent, it creates it with just that key.

---

## `runtime.depth`

| Value | Behavior |
|---|---|
| `lite` | Compiled memory + quick cards only. At most 3 comparable posts. No full knowledge files unless a red line or factual uncertainty requires it. |
| `standard` | Compiled memory + quick cards. 3–5 comparable posts. Targeted tracker excerpts only when provenance is needed. |
| `deep` | Full analysis. Read tracker, companions, and full knowledge files as needed. Use when the user asks for depth or compact context is insufficient. |

In `lite`/`standard`, prefer `knowledge/cards/*` over the full `psychology.md`, `algorithm.md`, `ai-detection.md`. Load full knowledge only in `deep`, on ambiguity, or on an explicit deep request.

## `runtime.compiled_memory`

| Value | Behavior |
|---|---|
| `prefer` | Use `compiled/` first; fall back to tracker when missing, stale, or insufficient. |
| `require_fresh` | Use compiled memory only if its `source_tracker_hash` matches the current tracker hash; otherwise rebuild or stop and ask. |
| `off` | Ignore compiled memory; use source files directly. |

## `analyze.output_mode`

| Value | Behavior |
|---|---|
| `brief` | Output only red lines, decision summary, pointed changes, highest-upside comparisons, AI-tone density, and reference strength. |
| `standard` | The normal analysis sections, each kept compact. |
| `full` | The complete report from `skills/analyze/references/output-format.md`. |

---

## File Discovery

Locate everything with `Glob`, relative to the plugin root — never assume an absolute path.

**Knowledge files:** `_shared/runtime.md` (this file, load first) · `_shared/red-lines.md` (canonical R/S definitions) · `_shared/next-move-engine.md` (algorithm-gated next-post direction) · `_shared/audience-intelligence.md` (audience-evidence layer) · `_shared/compound-log-format.md` (learning-log schema) · `_shared/operator-observations.md` (dated operator observations) · `knowledge/data-confidence.md` (confidence rubric) · `knowledge/cards/{algorithm,psychology,ai-tone}-card.md` (low-token checklists) · `knowledge/{psychology,algorithm,ai-detection}.md` (deep bases) · `knowledge/chrome-selectors.md` (`/refresh` only). Each sub-skill reads only what it needs.

**Compiled memory** (`compiled/`, working directory) — the canonical list; every other file points here rather than re-listing:

- `account_wiki.md`, `account_state.md`, `personal_signal_memory.md`, `next_move_queue.md`
- `post_feature_index.jsonl`, `cluster_wiki.json`, `exemplar_bank.md`, `recent_window.md`
- `voice_fingerprint.md`, `voice_fingerprint.json`
- `reader_personas.md`, `reader_personas.json`
- `signal_weight_overrides.md`, `signal_weight_overrides.json`

These are derived views of `threads_daily_tracker.json`. Use them first for low-token runs; the tracker is the source of truth when values conflict.

**User data** (working directory): `threads_daily_tracker.json` (core history + metrics + comments) · `style_guide.md` (`/setup`) · `concept_library.md` (`/setup` + `/review`) · `brand_voice.md` (`/voice`) · `threads_freshness.log`, `threads_refresh.log`, `threads_skill_learnings.log`. Optional, skip silently if absent: `*topic*`, `*idea*`, `*選題*` topic banks. Legacy Chinese companion filenames are equivalent — do not force a rename.

**Scripts** (`**/scripts/`): `fetch_threads.py`, `parse_export.py`, `render_companions.py`, `update_snapshots.py`, `update_topic_freshness.py`, `build_compiled_memory.py`, `build_voice_distillation.py`, `build_reader_personas.py`, `build_signal_overrides.py`.

**Discovery order at skill start:** (1) load this file; (2) resolve the token gate above; (3) locate + freshness-check compiled memory when enabled; (4) load quick cards for `lite`/`standard`, full knowledge only for `deep`/ambiguity; (5) load `data-confidence.md` if the skill makes history-based claims; (6) locate user data (tracker is the backbone; style/voice/concept files are upgrades); (7) if a required file is missing, degrade per the sub-skill's own fallback rules — never invent data.

---

## Compiled Memory Freshness & Source Truth

Compiled memory is fresh only when `source_tracker_hash` matches the current tracker hash, `posts_count` matches, and `generated_at` is present. If any check fails:

- `lite`: say it is stale; switch to tracker-only fallback for the smallest needed excerpt.
- `standard`: read enough tracker to verify the relevant claim, then recommend rebuilding.
- `deep`: use source files directly and recommend rebuilding after the run.

When compiled memory and tracker disagree, **the tracker wins.** Report the mismatch briefly and rebuild before reusing that compiled claim. Rebuild with `scripts/build_compiled_memory.py` after any tracker-changing run.

---

## Adaptive Depth Dispatch (`/analyze` and `/predict` reruns)

When the user re-runs on a revised version of the same post in the same session, classify the change before spending tokens:

| Tier | Trigger | Behavior |
|---|---|---|
| Full Run | New post, or similarity below 50% | Run the complete flow. |
| Partial Rerun | Same post, changed hook / ending / paragraph structure / CTA / key claim | Reuse stable comparison context; rerun only affected dimensions. |
| Quick Check | Wording, punctuation, or light tone edits only; similarity above 80% | Rerun red-line spot check and AI-tone scan only. |

If no reliable previous analysis exists this session, default to Full Run. Never silently reuse stale results across different topic clusters.

---

## Audience Evidence runtime gate (`/analyze` only)

The Audience Evidence layer runs inside `/analyze` only on a pre-publish audience question ("會不會爆", "測試爆率", "哪版比較好", "虛擬觀眾"). It is a set of evidence checks (red-lines, historical similarity, comment-type distribution, optional What-If, a short psychology note) — not a simulation.

| Runtime | Behavior |
|---|---|
| `lite` | Off, except a qualitative one-line note if the user explicitly asks "會不會爆". |
| `standard` | On request: historical similarity + comment-type distribution + a ≤3-line psychology note. Show What-If only when the comparable set is ≥5. |
| `deep` | Fully on request: full comparison sets, comment-type distribution by cluster, What-If, and the psychology note. |

Even when high-token maps `compiled_memory = "off"`, `/analyze` may still read `compiled/reader_personas.*` as the comment-type distribution index, then verify important buckets against tracker comments — an index exception, not a claim that compiled memory overrides source files. Load `knowledge/_shared/audience-intelligence.md` first, then follow `skills/analyze/references/audience-evidence.md`. If `reader_personas.*` is missing, stale, or below Weak evidence, skip the distribution and output a short psychology note only, marking Audience Evidence skipped in the Audit Tag. If evidence is Directional, use a qualitative note only — no numeric-looking audience scores, no "會爆" verdict, no invented sample comments, no causal-lift claims.
