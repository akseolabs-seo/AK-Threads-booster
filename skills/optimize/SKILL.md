---
name: optimize
description: "Compound loop: read threads_skill_learnings.log, cluster misses, propose concrete sub-skill rule edits, apply them only with the user's approval. 優化 skill、自我優化、閉環. Triggers: optimize, compound, 優化skill, 自我優化, 閉環."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob
---

# /optimize — skill-level compound loop

`/review` captures skill-level misses (the skill gave bad advice and the user proved it wrong) into `threads_skill_learnings.log`. This skill turns that log into rule changes inside the sub-skills. Ships with the skill; every edit needs the user's approval.

Read `knowledge/_shared/runtime.md` (principles, write policy) and `knowledge/_shared/compound-log-format.md` (log schema). Nothing else up front.

## Rules

1. **User signal is sacred.** A verbatim signal comes from the append-only log or the user's current request. Never turn maintainer inference into a user signal.
2. **Propose, do not auto-patch.** Every edit waits for an explicit yes on that proposal. Batch approval ("do them all") is fine; silent writes are not.
3. **Strip the log honestly.** After an approved edit append a `supersedes` line; never rewrite or delete prior entries.
4. **Stay inside the skill.** Editable: `skills/*/SKILL.md`, `skills/*/references/*.md`, `knowledge/**/*.md`, `knowledge/INDEX.md`, `templates/*.md`. Never touch the user's tracker, `brand_voice.md`, drafts or logs (other than appending to the learnings log).

## Inputs

`threads_skill_learnings.log` in the working directory; the sub-skill and shared-rule files above. If the log is missing or empty and the current request names no miss, stop cleanly ("nothing to optimize"). If the current request names a miss verbatim, treat it as a one-entry direct-signal cluster; do not fabricate a `run_id` or a supersedes record.

## Steps

1. **Load and cluster.** Read each JSON line, validate against the schema (skip and warn on malformed lines). Drop entries already `addressed` or superseded by a later entry. Cluster by `(sub_skill, category)` and report: total open, superseded, cluster sizes. If no cluster has 2 or more entries, say a one-off rarely justifies a rule change and mark it low priority.
2. **Draft proposals** for clusters with 2 or more entries, or any single entry the user picks. Each proposal: cluster and count; what the misses share (one sentence); 1 to 3 verbatim `user_signal` quotes with `run_id` or `current-turn`; exact file, section, before/after text; reason; a **strip-when** exit condition (no rule without one); priority (High repeating red-line miss, Medium upside gap, Low polish). List all proposals, then wait, unless the same request explicitly authorizes the named batch (for example "規劃完直接完成").
3. **User review.** Ask which to apply (number, `all`, `skip`; the user may edit the text, and the edited version wins). Append rejected proposals with the user's reason to `skills/optimize/references/rejected-proposals.md` (create if missing) so they are not re-proposed.
4. **Apply** each approved edit under `templates/FAILSAFE.md` (backup, temp, atomic rename, keep 5). If one file's backup fails, abort that proposal only. Bump the affected sub-skill's `version` by a patch increment (e.g. `3.0.0` to `3.0.1`); shared-file edits bump the main `SKILL.md` version.
5. **Supersede.** For each addressed entry append one line to the log: `{"ts":"<ISO>","run_id":"<new uuid4>","skill":"ak-threads-booster","sub_skill":"optimize","category":"other","summary":"addressed by /optimize","evidence_post_id":null,"evidence_quote":null,"user_signal":"<verbatim original>","suggested_fix":"<file:section edited>","status":"logged","supersedes":"<original run_id>"}`. Append-only.
6. **Report:** proposals drafted, applied (file, section, version bump), rejected (logged), entries superseded, open clusters worth watching. Remind the user that `CHANGELOG.md` needs a manual entry for any behavior-affecting change; `/optimize` never writes it.

## Boundaries

- No proposal without a verbatim `user_signal`. A run that guesses what went wrong is a regression.
- Do not bump the main `SKILL.md` version for sub-skill-only edits.
- Never run unprompted inside `/review`; `/review` only surfaces the threshold reminder.
- Success can be "nothing to do".
