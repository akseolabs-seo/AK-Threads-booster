---
name: draft
description: "Generate a Threads draft from a topic in two stages (plan, then write), from the author's real posts, neutral-to-real pairs, rewrite rules and mind, gated by algorithm red lines and a script voice check. 起草、寫文、幫我寫一篇. Triggers: draft, write, 起草, 寫文."
version: "3.0.0"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, WebSearch, WebFetch
---

# /draft — topic to draft

Turn a worthwhile topic into a draft that reads like the author and has a fair chance to travel. The draft is a starting point; the user edits it, and the edit teaches the voice model.

Scope: `/draft` is the only skill that composes from `brand_voice.md`. If the user pastes their own text and asks to improve it, route to `/analyze` (it never rewrites).

Read `knowledge/_shared/runtime.md` first. Load further knowledge through `knowledge/INDEX.md`, one step at a time. Apply `knowledge/data-confidence.md` Behavior Gates once user data is loaded: Weak or Directional data means no claim of account-specific calibration.

## Inputs

`threads_daily_tracker.json` (required), `brand_voice.md`, `style_guide.md`, `concept_library.md`, `threads_workspace.json` (ideas), `compiled/` cache, topic from the user or the workspace. If the tracker is missing, run `/setup` first.

## Steps

1. **Topic.** Use the user's topic; else workspace `ideas[]` with `status: new`; else `/topics` logic with 2 or 3 options. Fix the brief: topic + angle + format (`single` or `thread`). Rotate the angle if recent posts share one.
2. **Freshness gate.** `references/freshness-gate.md`; append the audit line to `threads_freshness.log`. Fail closed when search is unavailable.
3. **Decision sheet.** From `knowledge/cards/recommender-card.md` (`## Decision sheet`): objective, target reader, one proposition, distribution hypothesis with evidence label, primary action, negative experience, stage, slate role, one test variable. Unknowns stay `unknown_not_proven`. Store under `decision_hypothesis` only if the user persists the plan.
4. **Research and fact-check.** `references/research-fact-check.md`. Never put an unverified claim or an unaccepted angle in the draft.
5. **Voice packet.** `python scripts/voice.py packet --brief "<topic + angle + format>" --format <single|thread> --json`. Keep: exemplar ids, `pairs` (`neutral → real`), `skeleton` (id and move ids), `move_plan`, `rules`, `mind`, never-list, learned. If the script fails, fall back to `style_guide.md` plus 3 to 5 verbatim tracker posts and say the voice check will be skipped.
6. **Plan (stage 1), written out before any prose.** (a) Stance: what this author would say on this topic, drawn from the `mind` items; what they would refuse to claim. Mind shapes the angle only; it never overrides facts or the user's stated angle. If the user's angle contradicts a recorded belief, follow the user and mention it once. (b) One line per paragraph: its point. (c) Moves: the skeleton's `move_plan`, in order. Choose the hook with `references/hook-selection.md`; the first two sentences lock one proposition.
7. **Write (stage 2).** Follow the skeleton's structure and the rewrite rules. Use the `平淡版 → 原文` pairs as the transformation to imitate: write the plain version of each point in mind, then turn it into the author's version the way the pairs and rules do. Do not copy exemplar wording. The card and never-list are a checklist, not a generator. Psychology: `cards/psychology-card.md` (`## Hook Mechanisms`, `## Share Motives`, `## Comment Depth Triggers`); AI tone: `cards/ai-tone-card.md` with its voice whitelist. Apply `knowledge/_shared/next-move-engine.md` when the move is open.
8. **Algorithm red-line gate.** Scan against `knowledge/_shared/red-lines.md`: Round 1 (R1 to R7, R10, R11) and the R12 stacking rule. A Round 1 hit means revise before delivery; never warn and ship. Round 2 risks are minimized and listed in the delivery note.
9. **Deterministic checks.** Save the draft to a temp file; `python scripts/post_checks.py --draft-file <file> --tracker threads_daily_tracker.json --json` (counts, fold line, link limit, lexical red-line candidates = "needs judgment", advisories: body link, more than one tag, opening too long). Fix hard failures; with a body link, move it to the first comment (`first_comment` in the output).
10. **Voice check with the plan, after the gate.** Save the planned move ids as a JSON list (`skeleton.moves`) and run `python scripts/voice.py check --draft-file <file> --plan-file <plan.json> --json` (or `--exemplar-id <skeleton id>`). Fix flagged spans only, plus any missing planned move, at most two rounds, re-running the check each time. A voice fix must never re-open a red line: if a flag can only be fixed by violating one, keep the red-line-safe text and report the flag as unresolved. Do not rewrite unflagged lines. A voice fix conserves information: it adds no name, number, date, quote or causal claim that was not already in the draft, and it does not drop hedges such as 可能、通常、大概.
11. **Deliver.** In the user's language, no unnecessary English or internal IDs: compact decision sheet, the draft verbatim, a short note on the writing logic (stance and moves used), remaining flags (voice, missing moves, Round 2 risks, `[confirm with user]`), edit reminder, "run `/analyze` after editing". For "會不會爆 / 哪版比較好 / 虛擬觀眾" point to `/audience`. State voice confidence when below `ok`.
12. **Persist.** `python scripts/voice.py log-draft --draft-file <file> --brief "<brief>" --format <single|thread> --exemplar-ids <id1,id2> --source draft`; keep the returned id. Append the draft to `drafts[]` in `threads_workspace.json` (fields in `templates/workspace-template.json`; FAILSAFE; re-read, bump `revision`; source idea to `drafting`). Delete the temp files.
13. **Questions (mode-gated).** `references/research-fact-check.md` sections 3c and 6.

When the user says a line is unlike them and gives the preferred version, run `python scripts/voice.py learn --draft-file <rejected> --final-file <preferred>`; do not store one-sided pairs and do not generalize one pair into a rule.

## Output shape

Decision sheet, draft (one best opener by default with a one-line rationale; only offer 2 alternative openers if the user asks to swap), ready-to-paste first comment (link or opening follow-up question), ready-to-paste 6–8h self-reply adding a new angle, short logic note, flags, edit reminder. Add the publishing pack from `knowledge/_shared/proactive-playbook.md` section 3: first two sentences, why it beats the neighbours, image suggestion, one topic tag or community, link placement, 24–36h follow-up & data-check reminder, and Account Status reminder.

## Degradations

- No pairs, rules or mind yet: the packet omits them; plan from the skeleton and exemplars only, and offer `/voice` to build them.
- Voice engine unavailable or fewer than 5 usable posts: skip steps 5 and 10, say the voice check did not run.
- `post_checks.py` unavailable: do the counts and red-line scan manually and say so.
- Search unavailable: freshness gate fails closed. Unverifiable personal facts stay `[confirm with user]`.
- Under 10 posts: expect style gaps and heavier editing.

## Boundaries

Better rough and human than polished and synthetic. Keep the author's experience and chronology intact. Never state an audience reaction or score as evidence; simulation exists only in `/audience`.
