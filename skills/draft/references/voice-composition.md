# Voice Composition — Brand Voice loading + exemplar-driven drafting (`/draft`)

Detailed mechanics for `/draft` Step 1 (load Brand Voice) and Step 4 (compose + voice fidelity). The SKILL.md keeps the compact flow; this file holds the priority orders, the exemplar procedure, and the fidelity axes.

---

## Brand Voice priority order (conflict resolution for stylistic instructions)

When instructions conflict, higher wins:

1. `brand_voice.md` → `## Manual Refinements (user-edited)` — highest priority, hard constraints. Never override with a generated-section signal; if they conflict, Manual Refinements win — mention the conflict to the user in Step 3c.
2. `brand_voice.md` → `## Cognitive Core` — choose stance, judgment frame, argument shape.
3. `brand_voice.md` → `## /draft Quick-Reference Pack` — opening, ending, voice anchors, checklists.
4. `brand_voice.md` → `## Anti-Voice / Forbidden Zone` — do not cross hard rules; treat candidate rules as warnings.
5. `brand_voice.md` → `## Voice Fingerprint` and lexicon (distinctive n-grams, sentence-final particles, embedded terms, verbatim openers/closers) and other generated sections — strong but not absolute.
6. `compiled/voice_fingerprint.md` / `.json` — low-token deterministic fallback when `brand_voice.md` lacks the new sections or looks stale.
7. `style_guide.md` — baseline fallback.
8. Targeted recent high-performing posts from the tracker — only when compiled memory is missing, stale, or insufficient.

This list is the **conflict-resolution order for stylistic instructions**, not the source of writing texture. Verbatim exemplars are a separate, first-class input:

- `compiled/exemplar_bank.md` — **required composition material, not a low-priority fallback.** Complete, engagement-weighted verbatim posts. Step 4 loads 3–5 as few-shot exemplars and writes the new post the way they were written. Models imitate real text far better than adjective lists, so exemplars drive texture while the fingerprint lexicon acts as a checklist.
- `compiled/recent_window.md` — supplies at least one recent verbatim post so exemplars reflect current, not stale, voice.
- Fallbacks when `exemplar_bank.md` is missing: `source_excerpt_index` in `brand_voice.md` / `voice_fingerprint`, then `posts_by_date.md` / targeted recent + high-performing tracker posts.

---

## Compose from exemplars, not adjectives (do this BEFORE generating)

Load 3–5 complete verbatim posts and hold them as few-shot models while writing:

- Source from `compiled/exemplar_bank.md`. Pick engagement-weighted posts, include at least one recent post (cross-check `compiled/recent_window.md`), prefer posts near this draft's topic/format.
- Fallback if missing: `source_excerpt_index` in `brand_voice.md` / `voice_fingerprint.md`, then `posts_by_date.md` or targeted recent + high-performing tracker posts.
- Keep cost bounded: 3–5 posts, never the whole bank.
- **Write the new post the way these were written** — sentence length, sentence-final particles, line-break rhythm, opener style, closer style, emoji rate, register. Imitate the texture; do not copy their content or reuse their specific facts.
- The fingerprint lexicon (distinctive n-grams, particles, embedded English terms, verbatim openers/closers) is a **checklist to verify against**, not the generator. Exemplars drive the writing; the lexicon confirms the signature features are present.
- First apply the user's Cognitive Core (stance, judgment frame, belief boundaries) to decide *what* to argue; let the exemplars decide *how* it sounds.

**Calibration Pair Check** — when `brand_voice.md` includes `## Calibration Pairs`, compare the draft against those pairs. The draft should be closer to the source-backed good examples than to the generic bad examples. Do not copy source examples verbatim. This is a mid-sequence check; the Voice Fidelity Gate below is the last-line defense.

---

## Voice Fidelity Gate (final pass, after the algorithm/psychology/AI-tone rewrites)

The three generic rewrites can sand off the user's voice — especially particles and rhythm. Re-check the finished draft against 2–3 of the loaded exemplars on concrete fingerprint axes:

- average sentence length vs the exemplars' range
- sentence-final particle presence (did 啦/欸/吧/喔… disappear?)
- opener type (did it drift to a generic-influencer opener?)
- emoji rate
- single-line-paragraph ratio
- lexicon hits (do the user's distinctive n-grams / embedded English terms appear?)

If the draft drifted (particles vanished, sentences went uniformly long, opener turned generic), **revise for voice as the last pass.** This gate has **equal rank with the algorithm red-line gate**: the red-line gate blocks delivery on safety/suppression grounds; this gate blocks on "doesn't sound like the user" grounds. The two never conflict — the voice revision must stay inside the red lines and must not re-introduce any Round 1 violation. If sounding like the user would require crossing a red line, keep the red line and note the tension in the delivery note.
