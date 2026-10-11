# AK-Threads-Booster — Maintenance Rationale

Editor-only companion to `knowledge/_shared/runtime.md`. It holds the `reason` / `strip_when` justification for every runtime rule so the runtime file stays lean. **Runtime never loads this file** — it exists to tell a future maintainer why a rule is here and the condition under which it should be retired.

Consolidated 2026-07-10 from the former `principles.md`, `discovery.md`, `config.md`, and `runtime-budget.md` when those four merged into `runtime.md`.

---

## Config toggles (`threads_booster_config.json`)

| Component | Reason | Strip when |
|---|---|---|
| `discussion_mode` toggle | Users differ: some want deep dialogue, some want fast output. A single default alienates one group. | Telemetry shows >95% of users keep the same mode → remove the toggle, adopt that mode as fixed. |
| `research_angle_expansion` toggle | Surfaced angles occasionally derail users who already know what to say. Opt-out exists for that case. | Post-publish data shows accepted angles consistently lift performance → flip default to always-on, remove the toggle. |
| `ask` mode | Reduces friction for new users who don't yet know which mode fits them. | Logs show `ask` rarely persists beyond N runs → collapse to a binary default + one setup question. |
| `runtime.token_mode` | Users should understand the cost/depth tradeoff before a run consumes quota. | One mode is overwhelmingly preferred, or the app UI exposes the choice outside the skill. |
| `runtime.depth` | Different agents have different token budgets; the skill needs a predictable way to trade depth for cost. | Low-allowance agents stop being a practical constraint, or compiled retrieval replaces manual depth selection. |
| `runtime.compiled_memory` | Lets daily runs use source-linked summaries while preserving tracker fallback. | Tracker moves to a queryable store with cheap filtered reads. |
| `analyze.output_mode` | Many users need the decision layer more than the full report; output tokens are part of the cost. | Users consistently choose `full`, or UI collapses unneeded sections without generation cost. |
| `analyze.what_if` | What-If is useful decision support but can be misread as causal proof, so gating prevents overuse. | Users reliably understand the historical-analogy boundary and evals show no causal-lift leaks. |

---

## Runtime budget components

| Component | Reason | Strip when |
|---|---|---|
| Runtime depth modes | Lets low-allowance agents avoid loading full history and deep knowledge on routine runs. | Agent pricing/context limits stop being a practical constraint, or telemetry shows users consistently choose `deep`. |
| Compiled memory preference | Historical comparison sets are mostly deterministic and can be precomputed with provenance. | Tracker moves to a queryable store with native retrieval and cheap filtered reads. |
| Brief analyze output | Output tokens are a meaningful part of total cost; many runs only need the decision layer. | Users consistently request full reports, or UI-level collapsible sections make output tokens cheap. |
| Audience Evidence runtime gate | Prevents the audience-evidence layer from running when evidence is thin or the user only needs a quick check. | The comment-type distribution + historical-similarity read become cheap enough to always run without a gate. |
| Adaptive depth dispatch | Saves token cost on small revisions and makes reruns faster. | The platform provides native diff-aware rerun caching, or user behavior shows rerun savings are not meaningful. |
| Voice runtime pack | Daily drafting needs a small voice core, one register, corrections and exemplar IDs; loading the full fingerprint wastes context and increases topic leakage. | Native structured retrieval can fetch the same bounded fields with provenance at lower cost. |
| Exemplar generation feedback | Topic similarity and engagement do not prove an exemplar helps generation; explicit accept/revise/reject outcomes provide a cautious utility proxy. | A consented learned retriever or native A/B system replaces the rule-based n>=3 proxy. |

## Brand Voice evidence boundaries

| Component | Reason | Strip when |
|---|---|---|
| `voice_core` vs `domain_term` | Cross-topic spread alone still promotes domain words; only functional frames/endings or explicit corrections should steer composition. | A validated authorship model can separate topic and style on consented Traditional-Chinese Threads data. |
| `voice_registers` | One author uses different voices for teaching, field notes, opinions and replies; averaging them creates a voice nobody uses. | Holdout tests show a single core profile matches or beats register routing across all supported formats. |
| Multi-family holdout diagnostic | Extractor-output tests do not prove author likeness; discourse, rhythm, endings, punctuation, code-switch and copy leakage need independent surfaces. | Blind user preference and correction-cost telemetry become the primary automated release gate. |

---

## File discovery

**Reason:** Discovery is the main token gate. Keeping compact runtime files and deep sources separate prevents accidental full-context loading.

**Strip when:** The platform offers reliable section-level retrieval with provenance and no meaningful token cost.

---

## Config conflict resolution

If a skill's documented behavior contradicts the config schema in `runtime.md`, the schema wins — update the skill to match, not the other way around. This one-directional rule keeps the config from drifting across sub-skills.
