# Prediction Snapshot Schema and Persistence (`/predict` Step 5)

After showing the prediction, offer to persist it so `/review` can later compare predicted vs actual. This file holds the exact snapshot shape and the persistence mechanics moved out of `SKILL.md`. No semantic change — the runtime behavior is identical.

---

## Step 5: Persist the Prediction

If the user confirms (or if a post ID is known), write the prediction into the tracker:

1. Locate the post in `threads_daily_tracker.json`:
   - If the post is already published and has an ID, match by `id`.
   - If the post is a pre-publish draft, create a placeholder entry with:
     - `id: "pending-<short-slug>"`
     - `created_at: null`
     - `pending_expires_at: <ISO now + 7 days>` — lets `/review` and `/refresh` sweep abandoned drafts
     - `source.import_path: "prediction-placeholder"`
     - the draft text in `text`
   - The entry will be rewritten when the post is actually published, or swept if `pending_expires_at` passes with no publish.
2. Set `posts[i].prediction_snapshot` to:

```json
{
  "predicted_at": "<ISO timestamp>",
  "data_path": "full tracker | tracker only | temporary fallback",
  "comparable_posts_used": 0,
  "confidence_level": "Directional | Weak | Usable | Strong | Deep",
  "method": "quantile | min-max | directional",
  "sample_size": 0,
  "bandwidth_pct": {
    "views": 0.35,
    "likes": 0.28
  },
  "momentum_factor": 0.12,
  "approximation_mode": "none | comparison_set_shift",
  "ranges": {
    "views":    { "conservative": 0, "baseline": 0, "optimistic": 0 },
    "likes":    { "conservative": 0, "baseline": 0, "optimistic": 0 },
    "replies":  { "conservative": 0, "baseline": 0, "optimistic": 0 },
    "reposts":  { "conservative": 0, "baseline": 0, "optimistic": 0 },
    "shares":   { "conservative": 0, "baseline": 0, "optimistic": 0 }
  },
  "upside_drivers": ["..."],
  "uncertainty_factors": ["..."]
}
```

3. Update `last_updated` to the current ISO timestamp.
4. Preserve all other fields on the post.

If the draft already has a `decision_hypothesis`, preserve it on the post or
pending placeholder so `/review` can compare the planned stage and primary action
with the actual result. Do not put a Threads ranking score or an X model weight in
that object; it stores a labelled hypothesis only.

**Why `quotes` is excluded from `ranges`:** `metrics.quotes` exists in the tracker schema but is intentionally not predicted here. Quote volume is too sparse and too topic-dependent to yield a stable prediction band. Do not add a `quotes` key to `ranges` without explicit user confirmation.

**Note for `/review` (calibration loop):** `ranges.views.baseline` is the value `/review` and `scripts/build_compiled_memory.py` compare against actual views to build Calibration Memory. Keep it a real number, not a placeholder, whenever a snapshot is persisted.

---

## Step 5.1: Overwrite Confirmation

If `posts[i].prediction_snapshot` already exists, do not silently replace it. Show the user a side-by-side summary:

```text
## Existing prediction found
- predicted_at: <old ISO>
- confidence: <old level>
- baseline views: <old X> → proposed <new X>

Replace the stored prediction? (yes / no / keep-both)
```

- `yes` → overwrite.
- `no` → abort persistence; leave the tracker untouched; the new prediction stays in the conversation only.
- `keep-both` → move the existing snapshot to `posts[i].prediction_snapshot_history[]` (create the array if missing) before writing the new one.

In headless or non-interactive contexts, default to `no` — never overwrite without explicit confirmation.

---

## Step 5.2: Backup Before Write

Before writing the mutated tracker back to disk, copy the current file to `threads_daily_tracker.json.bak-<ISO>` in the same directory (ISO timestamp compact form, e.g., `20260418T143012Z`). Keep only the 5 most recent backups — delete older ones. This follows `templates/FAILSAFE.md`.

Reason: prediction writes mutate a user-owned data file. A stale backup is recoverable; a silently corrupted tracker is not.

If the backup write fails, abort the tracker write and tell the user which error occurred. Do not proceed with a risky write when rollback is not possible.

If the tracker cannot be located or is read-only, skip persistence and tell the user the prediction exists only in the conversation. They can paste it back into `/review` manually.

---

## Step 5.3: Rebuild Compiled Memory After Persistence

If `/predict` writes a pending placeholder or updates `prediction_snapshot`, rebuild compiled memory with `scripts/build_compiled_memory.py --tracker ./threads_daily_tracker.json`. If rebuild fails, keep the tracker write and report that low-token runtime is stale until compiled memory is rebuilt.
