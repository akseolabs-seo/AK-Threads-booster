# Mind: the cognitive layer (`/voice` step 5)

Purpose: record how the author thinks, so `/draft` can choose a stance. It is descriptive, not flattering, and never overrides facts or the user's stated angle.

## What to extract

From the usable posts (not holdout), with post-id evidence and verbatim quotes:

- `beliefs` (3 to 9): recurring claims about how the field works.
- `frames`: how the author judges, what evidence they demand, what they dismiss.
- `tensions`: two positions held at once.
- `boundaries`: what they do not claim or would not say.
- `recurring_targets`: who or what they argue against.

## File and command

```json
{"beliefs": [{"statement": "<one sentence>", "tentative": false,
  "evidence": [{"post_id": "<id>", "quote": "<verbatim span of that post>"}]}],
 "frames": [], "tensions": [], "boundaries": [], "recurring_targets": []}
```

`python scripts/voice.py mind set --file <file>` checks every quote against its post, computes `support` (distinct posts) and recency itself, and writes `voice_mind.json` plus the `## 我怎麼想` block. `python scripts/voice.py mind show` lists what is active.

## Rules

1. Descriptive, not flattering. State what the posts show, in neutral wording.
2. A claim found in one post is `tentative: true`; otherwise cite at least 2 posts. The script rejects single-post items that are not tentative.
3. Never infer biography, employer, income, family, health or any private fact. Only positions the author stated in the posts.
4. Quotes are copied verbatim, with line breaks. On `quote_not_found` copy the span again; never edit a quote to fit.
5. Show the result to the user in plain language and ask: what is wrong, what is missing, what would you never say? Corrections go to `## 我的補充` (quote the statement to strike an item); they win over the machine block and are never overwritten. Re-run `mind set` only to add or fix items.
