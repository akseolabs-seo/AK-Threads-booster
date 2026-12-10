# Topic Freshness Signals (`/topics` Steps 2.5 and 3.5)

Semantic (internal) and external freshness handling for topic candidates.

---

## Step 2.5 — Read Semantic Freshness (internal)

If compiled memory exists, use `compiled/cluster_wiki.json` and `compiled/recent_window.md` first. If `scripts/update_topic_freshness.py` has been run and tracker excerpts are needed, use:

- `algorithm_signals.topic_freshness.semantic_cluster`
- `algorithm_signals.topic_freshness.freshness_score`
- `algorithm_signals.topic_freshness.fatigue_risk`
- `algorithm_signals.topic_freshness.days_since_last_similar_post`
- `algorithm_signals.topic_freshness.recent_cluster_frequency`

Use these fields to:

1. map each candidate into a likely semantic cluster
2. suppress candidates with `fatigue_risk = high` unless the reframe is strong
3. boost candidates whose cluster has been untouched for 14 or more days and historically performs well

If those fields are null, tell the user they can run:

```bash
python scripts/update_topic_freshness.py --tracker ./threads_daily_tracker.json
python scripts/build_compiled_memory.py --tracker ./threads_daily_tracker.json
```

Continue with comment demand and historical performance if freshness fields are unavailable.

---

## Step 3.5 — External Freshness Filter

Before finalizing recommendations, check each candidate with WebSearch.

Before WebSearch, read `threads_freshness.log` when present. If the same `web_search_query` has a non-error result with `expires_at` still in the future, reuse it and mark the candidate as a cache hit in the output. Do not reuse entries without `expires_at`, with `status = "error"`, or with a different query.

Classify each candidate:

- **Green** — recommend as-is
- **Yellow** — recommend with a sharper angle or reframe
- **Red** — drop because the topic is too saturated and no fresh angle is clear

Replace Red candidates when possible so the user still gets 3-5 strong options. If WebSearch is unavailable, clearly mark every topic as `freshness_external: unverified`.

### Freshness Audit

Each `/topics` run must append one JSON line per checked candidate to `threads_freshness.log`:

```json
{"schema_version":"1.1.0","ts":"<ISO>","expires_at":"<ISO + 24h or null>","run_id":"<uuid4>","skill":"topics","candidate":"<topic slug>","status":"performed|unavailable|skipped_by_user|cache_hit|error","verdict":"green|yellow|red","web_search_query":"<query or null>","cache_hit":false}
```

Do not mark a search as `performed` if it did not run.
