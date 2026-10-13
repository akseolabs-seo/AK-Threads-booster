# Build the roster (`/audience` mode build)

## 1. Coverage

`python scripts/audience.py coverage` reports reader comments, handles, posts with reader text, `author_own_excluded` (with reasons), `bias_note`, and a confidence tier.

- 0 reader comments: tell the user which field is missing (reader comments belong in `comments[]` with `user` set to the commenter's handle, or in `my_replies[]` as `reply_to` plus `context`; see `skills/setup/references/tracker-schema.md`). Offer `/refresh`. Without comments only inferred agents can be built.
- Many excluded entries with no handle: the tracker likely stored the author's replies as anonymous comments. Say so; they are not reader text.
- Say plainly if the only source is replied-to comments (the `bias_note`).

## 2. Label reader comments

1. `python scripts/audience.py labels todo --limit 40 --json` returns `items[]` of `{utterance_id, post_id, handle, text, post_excerpt, post_topics}`, the `taxonomy`, and how many are pending.
2. Label each comment once with one function from the taxonomy (`teach_me`, `agreement`, `skepticism`, `counterexample`, `joke_affinity`, `case_addition`, `dm_intent`, `status_signal`, `thanks`, `other`). A new label is allowed with a `definition`. `quote` is a span copied verbatim from the comment text (not from the post).
3. Save and add:

```json
[{"utterance_id": "<id>", "label": "teach_me", "quote": "<verbatim span of the comment>"},
 {"utterance_id": "<id>", "label": "<new_label>", "quote": "<span>", "definition": "<one line>"}]
```

`python scripts/audience.py labels add --file <file>`. Rejections give the reason: copy the quote again; a new label needs a `definition`. Label what the comment does, not what the author hoped for.
4. Repeat until nothing is pending or the user stops. `python scripts/audience.py labels status` shows counts, stale labels (text changed) and custom labels. A tier below `Usable` means the roster will lean on inferred agents; say so.

## 3. Draft the agents

`python scripts/audience.py agents todo --json` returns coverage, `segment_mix`, `label_examples` (real comments with ids), `per_topic_mix`, `shape_distribution`, `silent_save_posts`, `existing_agents`, `blockers` and the input schema. Draft 6 to 12 agents:

```json
{"agents": [{"id": "lowercase_slug", "name": "short name", "who": "one line",
  "stop_triggers": ["..."], "comment_triggers": ["..."], "save_forward_triggers": ["..."],
  "scroll_triggers": ["..."], "evidence_bar": "what this reader needs before believing it",
  "typical_comments": [{"utterance_id": "<id from label_examples>", "text": "<verbatim span>"}],
  "evidence": {"labels": ["teach_me"]},
  "basis": "data"}]}
```

- One agent stands for one reader behaviour you can see in the labelled comments (a label or a small group of labels), not for a job title. Do not import agents from another account or from any note as defaults.
- Do not write weights; the script computes them.
- `basis: data` needs labelled comments for its labels and at least one real `typical_comments` entry labelled with one of the agent's labels.
- Traits without comment evidence: `basis: inferred`, empty `typical_comments`. `cold_start_stranger` and `silent_saver` are added automatically as inferred; keep them.
- A user's own audience note may supply names and triggers as priors. Anything the labels do not support is `inferred`; an agent the user defines or edits is `basis: user` (an explicit `weight` between 0 and 1 is kept).

## 4. Store and show

`python scripts/audience.py agents set --file <file>`. On `errors`, fix them (unknown label: define it via `labels add` first; quote not verbatim; data agent without evidence) and resubmit. Read the `warnings`.

Then `python scripts/audience.py agents show` and present a table: name, one-line who, weight and where it came from (`evidence_share`, `inferred_prior`, `user`), basis in plain words ("from N comments on M posts" or "inferred, no comment evidence"), strongest trigger. Ask the user what to add, edit or remove. Their agents are saved as `basis: user` and survive rebuilds; a non-user rebuild never overwrites them.
