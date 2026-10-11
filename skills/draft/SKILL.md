---
name: draft
description: "Generate a Threads draft from a topic, written from the author's real posts, gated by algorithm red lines and a script voice check. 起草、寫文、幫我寫一篇. Triggers: draft, write, 起草, 寫文."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, WebSearch, WebFetch
---

# /draft — topic to draft

Turn a worthwhile topic into a draft that reads like the author and has a fair chance to travel. The draft is a starting point; the user edits it, and the edit teaches the voice model.

Scope: `/draft` is the only skill that composes from `brand_voice.md`. If the user pastes their own text and asks to improve it, route to `/analyze` (it never rewrites).

Read `knowledge/_shared/runtime.md` first. Load further knowledge through `knowledge/INDEX.md`, one step at a time. Apply `knowledge/data-confidence.md` Behavior Gates once user data is loaded: Weak or Directional data means no claim of account-specific calibration; say the draft rests on safety rules and the supplied topic.

## Inputs

`threads_daily_tracker.json` (required), `brand_voice.md`, `style_guide.md`, `concept_library.md`, `threads_workspace.json` (ideas), `compiled/` cache, topic from the user or the workspace. If the tracker is missing, run `/setup` first.

## Steps

1. **Topic.** Use the user's topic. Otherwise take workspace `ideas[]` with `status: new`, else apply `/topics` logic and offer 2 or 3 options. Fix the brief: topic + angle + format (`single` or `thread`).
2. **Freshness gate.** Follow `references/freshness-gate.md`; append the audit line to `threads_freshness.log`. Fail closed when search is unavailable.
3. **Decision sheet.** Fill the sheet from `knowledge/cards/recommender-card.md` (`## Decision sheet`): objective, target reader, one proposition, distribution hypothesis with evidence label, primary action, negative experience, stage, slate role, one test variable. Unknowns stay `unknown_not_proven`. Store under `decision_hypothesis` only if the user persists the plan.
4. **Research and fact-check.** Follow `references/research-fact-check.md` (personal-fact guardrails, online verification, mode-gated discussion). Never put an unverified claim or an unaccepted angle in the draft.
5. **Voice packet.** `python scripts/voice.py packet --brief "<topic + angle + format>" --format <single|thread>`. Note the exemplar ids. If the script fails, fall back to `style_guide.md` plus 3 to 5 verbatim tracker posts and say the voice check will be skipped.
6. **Write from the exemplars.** Compose the way those complete posts were written (layout, line breaks, openers, endings). The card and never-list are a checklist, not a generator. Choose the hook with `references/hook-selection.md`. Use the cards for psychology (`## Hook Mechanisms`, `## Share Motives`, `## Comment Depth Triggers`) and AI tone (`cards/ai-tone-card.md`, including its voice whitelist: habits that appear in the author's own posts are the author's voice). Apply `knowledge/_shared/next-move-engine.md` when the move is open: name it, the S signal it strengthens and the R risks it avoids; not a formula.
7. **Algorithm red-line gate.** Scan against `knowledge/_shared/red-lines.md`: Round 1 (R1 to R7, R10, R11) and the R12 stacking rule. A Round 1 hit means revise before delivery; never warn and ship. Round 2 risks are minimized and listed in the delivery note.
8. **Deterministic checks.** Save the draft to a temp file and run `python scripts/post_checks.py --draft-file <file> --tracker threads_daily_tracker.json --json` (counts, fold line, link limit, lexical red-line candidates; treat candidates as "needs judgment"). Fix hard failures (over length, more than 5 links).
9. **Voice check, after the gate.** `python scripts/voice.py check --draft-file <file> --json` (or read the `voice` block of step 8). Fix flagged spans only, at most two rounds, re-running the check each time. A voice fix must never re-open a red line: if a flag can only be fixed by violating one, keep the red-line-safe text and report the flag as unresolved. Do not rewrite unflagged lines.
10. **Deliver.** In the user's language, no unnecessary English or internal IDs: compact decision sheet, the draft verbatim, a short note on the writing logic, remaining flags (voice, Round 2 risks, `[confirm with user]` items), a reminder to edit, and "run `/analyze` after editing". For "會不會爆" point to `/analyze`. Voice confidence below `ok` must be stated.
11. **Persist.** `python scripts/voice.py log-draft --draft-file <file> --brief "<brief>" --format <single|thread> --exemplar-ids <id1,id2> --source draft`; keep the returned id. Append the delivered draft to `drafts[]` in `threads_workspace.json` (fields in `templates/workspace-template.json`; FAILSAFE; re-read, bump `revision`; set the source idea to `drafting`). Delete the temp file.
12. **Questions (mode-gated).** Per `references/research-fact-check.md` section 3c/6.

When the user says a line is unlike them and gives the preferred version, run `python scripts/voice.py learn --draft-file <rejected> --final-file <preferred>`; do not store one-sided pairs and do not generalize one pair into a rule.

## Output shape

Decision sheet, draft, short logic note, flags, edit reminder. Nothing else by default.

## Degradations

- Voice engine unavailable or fewer than 5 usable posts: skip steps 5 and 9, say the voice check did not run, rely on style guide and safety rules.
- `post_checks.py` unavailable: count characters, find the fold line, count links and scan red lines manually, and say so.
- Search unavailable: freshness gate fails closed (see reference). Personal facts you cannot verify from the tracker stay `[confirm with user]`.
- Thin data (under 10 posts): say style gaps and heavier editing are expected.

## Boundaries

Better rough and human than polished and synthetic. Keep the author's experience and chronology intact. Never state an audience reaction or score as evidence.
