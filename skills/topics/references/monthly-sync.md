# Monthly Algorithm Sync (`/topics` Step 3.6) — offer, never block

On the first `/topics` run of a calendar month (check the newest dated entry in `knowledge/_shared/operator-observations.md` — if none is from this month, the sync is due), or whenever the user says 更新演算法:

1. **Offer** a quick algorithm-change check; if declined or WebSearch is unavailable, skip silently and continue the topic task — this step must never block or delay the main recommendation flow.
2. If accepted, WebSearch for Threads ranking/distribution changes, sources in tier order: @mosseri Threads posts, Meta newsroom (about.fb.com Threads tag), then reputable trade press (Social Media Today, Buffer, TechCrunch).
3. Write dated findings into `knowledge/_shared/operator-observations.md` as tier-2/3 entries (date, observation, source, confidence, status).
4. If a finding contradicts a rule in `knowledge/algorithm.md` (or the quick card / `red-lines.md`), flag the specific rule to the user and recommend updating it — do not silently rewrite the knowledge base mid-run.
5. Also capture anything the user reports firsthand about platform behavior changes as a tier-1 operator observation entry.
