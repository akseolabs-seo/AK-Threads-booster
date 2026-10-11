# AK-Threads-Booster — Maintenance Rationale

Editor-only companion to `knowledge/_shared/runtime.md`. It holds the `reason` / `strip_when` justification for every runtime rule so the runtime file stays lean. **Runtime never loads this file**: it tells a future maintainer why a rule exists and when to retire it.

Rewritten for 3.0.0. The former token-mode gate, voice runtime pack and exemplar generation feedback were removed with the old voice pipeline.

---

## Config toggles (`threads_booster_config.json`)

| Component | Reason | Strip when |
|---|---|---|
| `discussion_mode` toggle | Users differ: some want dialogue, some want fast output. | >95% of users keep one mode: remove the toggle, adopt that mode. |
| `research_angle_expansion` toggle | Surfaced angles sometimes derail users who already know what to say. | Accepted angles consistently lift performance: make it always-on and remove the toggle. |
| `ask` mode | Reduces friction for users who do not yet know which mode fits. | Logs show `ask` rarely persists: collapse to a default plus one setup question. |
| `runtime.depth` override | Depth is automatic (`standard`, or `deep` for important posts, full rationale or ambiguous red lines); the key lets a user pin it. | Automatic depth is never overridden in practice. |
| `runtime.compiled_memory` | Daily runs use source-linked summaries with tracker fallback. | The tracker moves to a queryable store with cheap filtered reads. |
| `analyze.output_mode` | Most users need the decision layer more than the full report. | Users consistently choose `full`, or the UI collapses sections for free. |
| `analyze.what_if` | What-If can be misread as causal proof, so it is gated. | Users reliably understand the historical-analogy boundary and evals show no causal-lift leaks. |

Legacy `token_mode` is ignored without error. It was removed because the question cost every run a turn and users could not judge the tradeoff in advance; the skill now decides depth from the request.

## Runtime components

| Component | Reason | Strip when |
|---|---|---|
| Automatic depth | Saves loading full knowledge on routine runs without asking. | Context cost stops mattering, or section-level retrieval makes full loads cheap. |
| `knowledge/INDEX.md` | Skills load the card and heading a decision needs instead of preloading files. | The platform offers reliable section-level retrieval with provenance. |
| Compiled memory preference | Comparison sets are mostly deterministic and can be precomputed with provenance. | Native retrieval over the tracker is cheap. |
| Brief analyze output | Output is part of the cost; many runs need only the decision layer. | Users consistently request full reports. |
| Audience Evidence gate | Keeps the layer from running on thin evidence. | The read becomes cheap enough to always run. |
| Adaptive rerun dispatch | Saves cost on small revisions. | The platform provides diff-aware rerun caching. |
| `scripts/post_checks.py` first | Counts, fold line, link limit and lexical red-line candidates are deterministic; scripts do them for free and with no drift. | Judgment is never needed on these items (never expected). |

## Voice model (3.0)

| Component | Reason | Strip when |
|---|---|---|
| Real posts as the generator (`voice.py packet`) | Complete verbatim posts carry layout, rhythm and openers that a descriptive profile loses. | A validated authorship model replaces retrieval. |
| Script checker (`voice.py check`) | Model self-assessment of "sounds like me" is unreliable; a script gives a repeatable, per-account calibrated score. | Blind user preference and correction cost become the primary gate. |
| Per-account `voice.py eval` | Discrimination differs by account and corpus size; the number must be measured, not assumed. | Never; keep per account. |
| Edit learning (`voice.py learn`) | The user's edits are the strongest, cheapest signal of "not me". | A consented learned retriever or native A/B system replaces it. |
| Three-section `brand_voice.md` | Only human-owned lists and one machine block remain, so nothing generated can overwrite the user's words. | Never; ownership boundary. |
| Check after the red-line gate | Voice fixes must not reintroduce a red line. | Both gates merge into one deterministic pass. |

## Workspace

`threads_workspace.json` is the shared hand-off between chat skills and the panel. Reason: ideas, drafts and the queue must survive across sessions and tools. Strip when the panel and chat share a database. Writes re-read and bump `revision` so neither side overwrites the other.

---

## Config conflict resolution

If a skill's documented behavior contradicts the config schema in `runtime.md`, the schema wins; update the skill to match.
