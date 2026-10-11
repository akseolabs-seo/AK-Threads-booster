# Voice Fidelity Loop (`/voice` Steps 1.2, 2.5, 4.5)

Why this file exists: a Brand Voice can be accurate on paper and still produce drafts that do not sound like the author. The four failure modes seen in real accounts:

1. **Contaminated corpus.** Headline-only thread rows (the scraper kept only the first line) and AI-assisted posts are analysed as if they were the author's writing. The profile then learns a headline rhythm, or the model's own polish.
2. **Layout blindness.** Paragraphs are counted by blank lines. An author who writes one paragraph per line with no blank lines looks like "1 paragraph per post", and `/draft` falls back to generic one-sentence-per-line + blank-line formatting.
3. **Frozen catchphrases.** Words the author used a lot a year ago (and has since dropped) stay in the signature list and checklist, so every draft sounds like the old account.
4. **Contradicting rules.** Accumulated manual rules and generated sections disagree (a phrase is both a "signature" and "banned"), and the model picks whichever it read last.

The steps below close each gap. They are deterministic where possible and ask the user only where the answer cannot be inferred.

---

## Step 1.2 — Corpus hygiene (after loading the fingerprint)

Read `corpus_hygiene` in `compiled/voice_fingerprint.json` and report it in one line:
`voice corpus N/M posts · excluded truncated: X · excluded AI-assisted: Y (source: voice_authorship.json | none)`.

- Truncated rows are detected automatically (`text_complete: false`, or a multi-part thread whose stored text is shorter than 60 chars per part). They still count for topics and metrics.
- AI-assisted posts cannot be detected reliably from text. If `voice_authorship.json` does not exist, **ask once**:
  "有沒有哪段時間或哪幾篇是 AI 代寫／逐字稿改寫、不是你自己手寫的？這些會從語感學習裡排除，但數據照算。"
  Suggest candidates only as questions, never as conclusions (e.g. a series written from transcripts, a sudden run of unusually polished posts).
- Write the answer beside the tracker as `voice_authorship.json`, then rebuild the fingerprint:

```json
{
  "assisted_ids": ["DZtlzQ6E4f4"],
  "assisted_ranges": [["2026-06-14", "2026-06-30"]],
  "self_ids": [],
  "note": "30-day series Day2-15 were rewritten from transcripts"
}
```

Per-post `"authorship": "self" | "assisted"` in the tracker overrides the sidecar. If the user says "all mine" or does not know, proceed without the sidecar and say so.

---

## Step 2 additions — layout and drift are mandatory evidence

**Layout contract (2.1 / 2.10).** Use `voice_fingerprint.all_posts.layout`, `high_engagement_posts.layout` and `recent_layout`, not blank-line paragraph counts. Report:

- dominant style: `line_is_paragraph` (each line is a paragraph, no blank lines) / `blank_line_paragraphs` / `mixed`
- blank-gap rate median
- line length p25/p50/p75 (CJK-aware units)
- sentences-per-line shares

When recent and historical layout differ, **recent wins** for `/draft` and the difference goes into the "Current vs Historical" table. Write the layout as an explicit contract in the Quick-Reference Pack, e.g. "一段一行、段與段不空行；一行 30～85 字、多半 1～2 句".

**Marker drift (2.12).** Read `marker_drift.markers`:

- `fading` → label `Historical-only`. It may be described as past voice, but it must not appear in the signature list, the voice-anchor list, or any `/draft` checklist.
- `rising` → label `Recent-stable` and prefer it in anchors.
- Check fading markers against Manual Refinements: if the user explicitly kept one, keep it and note the drift.
- Punctuation and emoji drift count too (for example question marks falling from ~3 to ~1 per 1k units means rhetorical question chains are no longer the voice).

---

## Step 2.5 — Rule consistency audit (before writing the file)

Build a list of every rule-like line in the existing `brand_voice.md` (signature phrases, checklists, taboo lists, Manual Refinements) plus the new analysis, then check three kinds of conflict:

1. **Rule vs rule**: the same phrase or pattern is both required and forbidden, or two numeric limits disagree.
2. **Rule vs recent evidence**: a taboo phrase the author still uses in recent self-written posts, or a "signature" the author has stopped using (`fading`).
3. **Rule vs sibling files**: limits that other workspace rule files state differently (for example a length cap in a rewrite checklist). Report these; do not edit sibling files without the user's approval.

Resolve by precedence: Manual Refinements > recent self-written evidence > high-engagement evidence > historical. Where Manual Refinements conflict with recent evidence, do not override; show both and ask. Record resolutions in a short `## Rule Consistency Notes` section so the next run does not re-litigate them. A narrowed rule beats a deleted one (e.g. "老實說 only mid-paragraph as a real confession, never as an opening filler").

---

## Step 4.5 — Blind reconstruction check (after writing the file)

The only direct test of "does a draft sound like me" is to regenerate posts the author already wrote.

1. Pick 2 holdout posts: recent, complete, self-written, different registers (for example one tool post, one teaching post). Do **not** use them as exemplars in this check.
2. Extract a content brief from each: topic, facts, numbers, the one proposition. No sentences copied.
3. Draft each brief using only the new `brand_voice.md` + 3 other exemplars, following `/draft` Step 4 composition.
4. Score with `scripts/evaluate_voice_fidelity.py` (profile = the exemplars, candidates = draft and the real holdout). Report family scores side by side and copy leakage. The real post is the ceiling; a big gap in `rhythm` (line length, blank-gap rate) or `discourse` names what the profile still misses.
5. Show the user the two draft/original pairs. Ask which lines "不像我" and why. Save each correction as a rejected→preferred pair in `voice_corrections.jsonl`; repeated corrections become Manual Refinements only after user confirmation.

Skip this step in low-token mode or when fewer than 5 complete self-written recent posts exist; say that it was skipped.

---

## Required output sections (add to the template)

- `## Current vs Historical` — table of layout and marker changes with rates; this is the first section after the header.
- `## Layout Contract` — the explicit line-break rule for `/draft`.
- `## Exemplar Excerpts` — 3–5 short verbatim excerpts (≤2 sentences each) from recent self-written posts, one per register, with a one-line note on what to imitate.
- `## Rule Consistency Notes` — resolutions from Step 2.5.
- `## Data Gaps` — corpus hygiene numbers, reply coverage window, anything skipped.
