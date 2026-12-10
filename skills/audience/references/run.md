# Pre-publish run (`/audience` mode run)

## 1. Brief (deterministic)

Save the draft verbatim to a temp file. `python scripts/audience.py brief --draft-file <file> --json` (add `--topics a,b` when you know the draft's topics). The brief holds: `draft.hook` (`sentences`, `first_60`, `hook_text`), `draft.features`, `nearest_neighbors`, `nearest_without_metrics`, `top_quartile_analogs`, `recent_fatigue_set`, `reader_comment_mix`, `agent_weights` (`pooled`, `per_post`, source `label_mix`, `shape` or `prior`), `baseline_call` (`tier`, `n`, `median_rel_views`, `why_null`), `caps`, `caps_lifted_by_data`, `risk_floors`, `confidence` (`tier`, `reasons`), `coverage`, `notes`. If `agent_weights.roster_missing` is true, run build first.

## 2. Isolation

Dispatch the layers to a subagent that receives only: the draft text, the brief JSON, the output of `python scripts/audience.py agents show`, and `knowledge/_shared/audience-intelligence.md`. It must not receive the drafting conversation, the user's hopes for the post, or earlier versions' verdicts. Best: two calls. Call 1 gets only `draft.hook.hook_text` and the roster and returns `hook_gate`; call 2 gets the full draft plus that stored `hook_gate`. If only one call is possible, require `hook_gate` to be written first and note it in `inference_notes`.

No subagent: run it yourself, say "same-context run" in the output, put it in `inference_notes`, and set `confidence` one tier below `brief.confidence.tier`.

## 3. The six layers, in order

1. **Historical similarity.** From the brief: neighbours, top-quartile analogs, recent set, with real metrics relative to the account baseline. No analog is invented; say which set could not be built.
2. **Hook-only gate.** For `cold_start_stranger` and each agent that reads hooks: stop yes or no, reason, friction, from the hook alone. State which sentence carries the payoff.
3. **Comment-type inference.** Use `agent_weights.per_post` and `pooled`. Say which weights come from `label_mix`, which from `shape`, which are `prior` (inferred).
4. **Agents.** Only relevant agents, using their `stop_triggers`, `scroll_triggers`, `evidence_bar`. Each answers stop, read_through, comment, save_forward as `yes|maybe|no`, with one first reaction, one positive, one concrete negative, one change that would win them. An agent that is not the audience for this post abstains with a reason.
5. **Discourse.** One of 求教, 抬槓, 共鳴, 冷場, 質疑, and why. An example comment must be a real past comment (id and verbatim text) of that type, or omitted.
6. **Counterfactuals.** At least three interventions; if the hook gate failed, test hook changes first (result first, tension first, proof first, personal scene with an early payoff). Each names the tiers it moves and the agents it wins. Pick one `best_fix` and exactly three pointed `three_edits` (location, change, what it affects).

## 4. Result JSON

```json
{"hook_gate": [{"agent_id": "cold_start_stranger", "stop": "yes|no", "reason": "...", "friction": "..."}],
 "agents": [{"agent_id": "<id>", "stop": "yes|maybe|no", "read_through": "yes|maybe|no", "comment": "yes|maybe|no", "save_forward": "yes|maybe|no",
             "first_reaction": "...", "positive": "...", "negative": "<concrete>", "change": "..."},
            {"agent_id": "<id>", "abstain": true, "abstain_reason": "..."}],
 "discourse": {"type": "求教|抬槓|共鳴|冷場|質疑", "why": "...",
               "typical_comment": {"utterance_id": "<real id>", "text": "<verbatim>"}},
 "tiers": {"stop": "low|mid|high", "depth": "...", "discourse": "...", "spread": "...",
           "fatigue_risk": "...", "ai_slop_risk": "..."},
 "verdict": "真爆文候選|中高機率|安全文|暫時不要發",
 "counterfactuals": [{"intervention": "...", "moves_tiers": {"stop": "high"}, "wins_agents": ["<id>"]}],
 "best_fix": "...", "three_edits": ["...", "...", "..."],
 "confidence": "Weak|Directional|Usable|Strong",
 "inference_notes": ["what was inferred rather than observed"]}
```

`discourse.typical_comment` and `quotes` (list of `{utterance_id, text}`) are optional. Do not put text in quotation marks (「」, “”, "") in the free-text fields unless it is copied from the draft or from a real comment; paraphrase instead.

## 5. Record

Save the result to a file and run `python scripts/audience.py record --draft-file <file> --result <file>` (same `--topics` as the brief). `ok: true` stores the run in `audience_runs.jsonl` with the baseline call and `simulation: true`.

On `ok: false`, `errors[]` lists `rule` and `message`. Typical rules and the honest fix:

- `TIER_CAP`, `RISK_FLOOR`: the tier exceeds the cap or is below the floor; move it, or change the draft.
- `HOOK_GATE_NO_STRANGER`, `UNKNOWN_AGENT`, `SHAPE`: add the missing entry or use roster ids.
- `NO_NEGATIVE`: write a real concrete negative or abstain with a reason.
- `ALL_POSITIVE`: re-run each agent against its own `scroll_triggers` and `evidence_bar`; do not add token negatives.
- `STOP_TIER_STRANGER_NO`, `TOP_VERDICT_STRANGER_NO`: the stranger said no on the hook; lower Stop and the verdict.
- `COUNTERFACTUALS`: at least three, each with tiers and known agent ids.
- `CONFIDENCE_CAP`: confidence is above `allowed_confidence`.
- `FABRICATED_COMMENT`: remove the invented quote.

At most two repair rounds; then show the user the errors and say the run was rejected. Never reword a claim to slip past a validator.
