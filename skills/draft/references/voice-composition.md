# Voice Composition — Brand Voice loading + exemplar-driven drafting (`/draft`)

Detailed mechanics for `/draft` Step 1 (load Brand Voice) and Step 4 (compose + voice fidelity). The SKILL.md keeps the compact flow; this file holds the priority orders, the exemplar procedure, and the fidelity axes.

---

## Brand Voice priority order (conflict resolution for stylistic instructions)

When instructions conflict, higher wins:

1. `brand_voice.md` → `## Manual Refinements (user-edited)` — highest priority, hard constraints. Never override with a generated-section signal; if they conflict, Manual Refinements win — mention the conflict to the user in Step 3c.
1.5. `voice_corrections.jsonl` — explicit user-rejected original → preferred pairs. Read at most the latest 20, prefer same-topic/format pairs, and use them as negative few-shot evidence. They do not become a general rule automatically.
2. `brand_voice.md` → `## Cognitive Core` — choose stance, judgment frame, argument shape.
3. `brand_voice.md` → `## /draft Quick-Reference Pack` — opening, ending, voice anchors, checklists.
4. `brand_voice.md` → `## Anti-Voice / Forbidden Zone` — do not cross hard rules; treat candidate rules as warnings.
5. `brand_voice.md` → supported Voice Core, matching Voice Register, confirmed form/casing preferences, endings and correction pairs. Raw repeated n-grams and domain terms are not composition rules.
6. `compiled/voice_runtime_pack.md` — first low-token deterministic packet: cross-topic voice core, matching register, corrections and exemplar IDs.
7. `compiled/voice_fingerprint.md` / `.json` — deep evidence only when the runtime pack is missing, stale, ambiguous, or needs provenance.
8. `style_guide.md` — baseline fallback.
9. Targeted recent high-performing posts from the tracker — only when compiled memory is missing, stale, or insufficient.

This list is the **conflict-resolution order for stylistic instructions**, not the source of writing texture. Verbatim exemplars are a separate, first-class input:

- `compiled/exemplar_bank.md` — **required composition material, not a low-priority fallback.** Complete, engagement-weighted verbatim posts. Step 4 loads 3–5 as few-shot exemplars and writes the new post the way they were written. Models imitate real text far better than adjective lists, so exemplars drive texture while the fingerprint lexicon acts as a checklist.
- `compiled/recent_window.md` — an ID/excerpt index used to verify that at least one selected full-text exemplar is recent. It is not itself a complete exemplar.
- Fallbacks when `exemplar_bank.md` is missing: use `source_excerpt_index` only to locate IDs, then resolve complete text from `posts_by_date.md` or the tracker. Never treat a truncated excerpt as a complete exemplar.

---

## Compose from exemplars, not adjectives (do this BEFORE generating)

Load 3–5 complete verbatim posts and hold them as few-shot models while writing:

- Source from `compiled/exemplar_bank.md`. Pick at least one recent post, one same-topic or same-format post, and one high-performing post; one post may satisfy two roles. Prefer current voice over a historical outlier.
- The bank already excludes truncated (headline-only) rows and posts marked AI-assisted in `voice_authorship.json`. When falling back to the tracker, apply the same filter yourself: an exemplar must be the author's own complete text.
- Use `compiled/exemplar_index.jsonl` to select IDs before loading full text. Style/register and format outrank topic similarity; keep topic diversity so the prompt learns the author rather than one subject cluster.
- Fallback if missing: `source_excerpt_index` in `brand_voice.md` / `voice_fingerprint.md`, then `posts_by_date.md` or targeted recent + high-performing tracker posts.
- Keep cost bounded: 3–5 posts, never the whole bank.
- **Write the new post the way these were written** — sentence length, sentence-final particles, line-break rhythm, opener style, closer style, emoji rate, register. Imitate the texture; do not copy their content or reuse their specific facts.
- The runtime voice core (supported functional phrases, endings, form/casing preferences) is a **checklist**, not the generator. Never force every habit into one draft. Exemplars drive texture; domain terms and unverified n-grams stay out.
- First apply the user's Cognitive Core (stance, judgment frame, belief boundaries) to decide *what* to argue; let the exemplars decide *how* it sounds.

**Calibration Pair Check** — when `brand_voice.md` includes `## Calibration Pairs`, compare the draft against those pairs. The draft should be closer to the source-backed good examples than to the generic bad examples. Do not copy source examples verbatim. This is a mid-sequence check; the Voice Fidelity Gate below is the last-line defense.

---

## Voice Fidelity Gate (final pass, after the algorithm/psychology/AI-tone rewrites)

The three generic rewrites can sand off the user's voice — especially particles and rhythm. Re-check the finished draft against 2–3 of the loaded exemplars on concrete fingerprint axes:

- average sentence length vs the exemplars' range
- sentence-final particle presence (did 啦/欸/吧/喔… disappear?)
- opener type (did it drift to a generic-influencer opener?)
- emoji rate
- layout: match the `## Layout Contract` in `brand_voice.md` (or `Layout` in `voice_runtime_pack.md`) — blank-gap rate, line length range, sentences per line. A `line_is_paragraph` author gets one paragraph per line with no blank lines; do not default to one-sentence-per-line + blank lines
- fading markers: none of the `fading` markers from the runtime pack used as a habit (a single natural use is fine; a checklist-driven insertion is not)
- supported voice-core fit (functional phrases, preferred forms/casing, endings); do not require topic words or every listed habit
- non-empty line count and line-length range (use the CJK-aware rhythm fields; do not treat a whole Chinese sentence as one word)

If the draft drifted (particles vanished, sentences went uniformly long, opener turned generic), **revise for voice as the last pass.** This gate has **equal rank with the algorithm red-line gate**: the red-line gate blocks delivery on safety/suppression grounds; this gate blocks on "doesn't sound like the user" grounds. The two never conflict — the voice revision must stay inside the red lines and must not re-introduce any Round 1 violation. If sounding like the user would require crossing a red line, keep the red line and note the tension in the delivery note.
