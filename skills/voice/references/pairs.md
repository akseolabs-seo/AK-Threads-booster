# Neutral pairs and rewrite rules (`/voice` steps 3 and 4)

## 1. Neutral pairs

Why: the engine learns what is distinctive about the author by comparing each post with a style-free version of the same content. The pair is the contrast. A paraphrase that keeps the author's wording, rhythm or layout removes the contrast and defeats the whole step.

Cost: one language pass over the usable corpus (holdout posts are never paired). After that only new or changed posts are paired. The work is mechanical and well specified, so a cheaper model or a subagent may do it.

### Loop (resumable)

1. `python scripts/voice.py pairs todo --limit 15 --json` returns `remaining` and `items[]` of `{post_id, text, text_hash, target_chars}`. Small batches are drawn across formats and lengths. Use 10 to 20 per batch.
2. Write one paraphrase per item, following the instruction below. Aim for about `target_chars` characters (whitespace ignored).
3. Save a JSON list to a temp file and run `python scripts/voice.py pairs add --file <file>`:

```json
[{"post_id": "<id>", "neutral": "<paraphrase>", "text_hash": "<text_hash from todo>"}]
```

4. Read the result. `accepted` pairs are stored. Fix each entry in `rejected` and resubmit only those:
   - `copy_of_original` (80% or more similar): redo from the meaning, not from the sentences.
   - `too_short` / `too_long` (outside 0.5x to 1.6x of the original length): restore dropped content or cut additions.
   - `hash_mismatch`: the post changed; run `pairs todo` again.
   - `unknown_post` / `holdout_post`: skip it.
5. Repeat until `remaining` is 0 or the user stops. A stopped run resumes where it left off, because `pairs todo` lists only posts without a current pair. `python scripts/voice.py pairs status` shows coverage per register; 15 current pairs unlock the pair-based wording ranking.

### The paraphrase instruction (use verbatim)

> Rewrite the post so it says exactly the same thing in plain textbook prose. Keep the content, facts, numbers, proper nouns and the order of the points, and keep a similar length. Remove everything that is the author's style: their openers and sign-offs, sentence-final and filler particles, slang and colloquial wording, punctuation habits (ellipses, repeated marks), emoji, line-break structure and lists (write ordinary paragraphs instead). Do not add information, do not comment, do not improve the argument. Write in the post's own language. For a multi-part thread, cover every part in one text.

## 2. Rewrite rules

A rule says how this author turns neutral prose into their own. Up to 12 rules.

1. Read the `neutral` side in `voice_pairs.jsonl` next to the matching posts in `threads_daily_tracker.json`. Look for transformations that repeat across at least 2 posts (an opener, a way of marking stance, how a list becomes a line, how a number is stated, how an ending is cut).
2. Write each rule as a transformation with 2 or 3 verbatim fragments, copied character for character with line breaks:

```json
{"rules": [{"name": "<short name>", "description": "<what the author does, one sentence>",
  "tentative": false,
  "examples": [{"post_id": "<id>", "neutral": "<fragment from that pair's neutral text>", "real": "<fragment from that post>"}]}]}
```

3. `python scripts/voice.py rules set --file <file>`. Accepted rules go to `voice_rules.json` and the `## 改寫規則` block. `python scripts/voice.py rules show` lists the active ones.
4. On `rejected`: `quote_not_found` means a fragment is not verbatim; copy the span again from the file. `too_few_examples` / `too_many_examples` need 2 to 3. `single_post_needs_tentative`: add an example from another post, or set `tentative: true` only if you cannot. Fix the quote, never loosen it: do not shorten a fragment to something generic, do not drop the line breaks, do not swap in a paraphrase. A rule that cannot be supported by verbatim fragments is dropped.
5. Describe habits, not virtues. No claim about the author's character; no rule from a single impression.
