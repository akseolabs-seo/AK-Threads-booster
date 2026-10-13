/* AK Threads Booster panel — pure maths. No DOM, no network, no storage.
   Loads in the browser (window.AKBEngine) and in Node (module.exports). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.AKBEngine = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const CHAR_LIMIT = 500; // Threads text post
  const LINK_LIMIT = 5; // more than this is rejected by the API
  const BASELINE_N = 30; // previous posts used for the personal baseline
  const MIN_SAMPLE = 3; // below this a ranking is never presented as a finding
  const STALE_DAYS = 2;
  // "See more" cutoff is an estimate: 5 visual lines, 68 half-width columns per line
  // (a CJK character takes 2 columns). The server's value wins when it supplies one.
  const FOLD_LINES = 5;
  const FOLD_COLUMNS = 68;
  const SLOT_HOURS = 3;

  const chars = (text) => Array.from(String(text == null ? "" : text));
  const normalize = (text) => String(text == null ? "" : text).replace(/\r\n?/g, "\n");

  // --- text ---------------------------------------------------------------
  // Same rule as scripts/post_checks.py `threads_length`: one per character, UTF-8 bytes for
  // emoji, newlines included, URLs counted exactly as written. Keep the two in step.
  const EMOJI_RANGES = [[0x1f000, 0x1faff], [0x2600, 0x27bf], [0x2300, 0x23ff], [0x2b00, 0x2bff], [0x2190, 0x21ff],
    [0xfe0f, 0xfe0f], [0x200d, 0x200d], [0x20e3, 0x20e3], [0xe0020, 0xe007f], [0x3030, 0x3030], [0x303d, 0x303d]];
  const utf8Len = (cp) => (cp < 0x80 ? 1 : cp < 0x800 ? 2 : cp < 0x10000 ? 3 : 4);
  function charCount(text) {
    let total = 0;
    for (const ch of chars(normalize(text))) {
      const cp = ch.codePointAt(0);
      total += EMOJI_RANGES.some(([a, b]) => cp >= a && cp <= b) ? utf8Len(cp) : 1;
    }
    return total;
  }

  const isWide = (cp) =>
    (cp >= 0x1100 && cp <= 0x115f) || (cp >= 0x2e80 && cp <= 0xa4cf) || (cp >= 0xac00 && cp <= 0xd7a3) ||
    (cp >= 0xf900 && cp <= 0xfaff) || (cp >= 0xfe30 && cp <= 0xfe6f) || (cp >= 0xff00 && cp <= 0xff60) ||
    (cp >= 0xffe0 && cp <= 0xffe6) || (cp >= 0x1f300 && cp <= 0x1faff) || (cp >= 0x20000 && cp <= 0x3fffd);

  // Index (in code points) where the "see more" cut falls, or -1 when the text fits.
  function foldIndex(text, opts) {
    const o = Object.assign({ lines: FOLD_LINES, columns: FOLD_COLUMNS }, opts || {});
    const list = chars(normalize(text));
    let line = 1;
    let col = 0;
    for (let i = 0; i < list.length; i += 1) {
      const ch = list[i];
      if (ch === "\n") {
        line += 1;
        col = 0;
        if (line > o.lines) return i + 1 < list.length && list.slice(i + 1).some((c) => c.trim()) ? i : -1;
        continue;
      }
      const w = isWide(ch.codePointAt(0)) ? 2 : 1;
      if (col + w > o.columns) {
        line += 1;
        col = 0;
        if (line > o.lines) return i;
      }
      col += w;
    }
    return -1;
  }

  const URL_RE = /https?:\/\/[^\s<>"'`]+|www\.[^\s<>"'`]+|\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:com|net|org|io|tw|co|dev|app|ai|me|info|tv|cc|xyz)\b(?:\/[^\s<>"'`]*)?/gi;
  const TRAIL_RE = /[.,;:!?)\]}"'」』）】》。，、；：！？]+$/;

  function findLinks(text) {
    const src = normalize(text);
    const out = [];
    let m;
    URL_RE.lastIndex = 0;
    while ((m = URL_RE.exec(src))) {
      const raw = m[0].replace(TRAIL_RE, "");
      if (raw) out.push({ url: raw, index: m.index });
    }
    return out;
  }
  const linkCount = (text) => findLinks(text).length;

  // Counters the rail shows instantly, before the server answers.
  function liveCounts(text) {
    const count = charCount(text);
    const links = linkCount(text);
    return {
      chars: count,
      remaining: CHAR_LIMIT - count,
      over: count > CHAR_LIMIT,
      ratio: Math.min(count / CHAR_LIMIT, 1.25),
      level: count > CHAR_LIMIT ? "over" : count >= CHAR_LIMIT * 0.9 ? "warn" : "ok",
      links,
      linksOver: links > LINK_LIMIT,
      fold: foldIndex(text),
      lines: normalize(text).split("\n").length,
    };
  }

  // Split a long text into posts of at most `limit` characters. Paragraphs are kept
  // together when possible, then sentences; only a single over-long sentence is cut hard.
  const PIECE_RE = /[^。！？!?；.\n]*(?:[。！？!?；]+|\.(?=\s|$))["'」』”）)]*\s*|[^。！？!?；.\n]+|\.|\n/g;

  function splitThread(text, limit) {
    const max = Math.max(20, Math.floor(limit || CHAR_LIMIT));
    const src = normalize(text).trim();
    if (!src) return [];
    if (charCount(src) <= max) return [src];
    const parts = [];
    let cur = "";
    let curLen = 0;
    const flush = () => {
      const s = cur.trim();
      if (s) parts.push(s);
      cur = "";
      curLen = 0;
    };
    const add = (piece, sep) => {
      const len = charCount(piece);
      const sepLen = cur ? charCount(sep) : 0;
      if (cur && curLen + sepLen + len > max) flush();
      if (cur) {
        cur += sep + piece;
        curLen += sepLen + len;
      } else {
        cur = piece;
        curLen = len;
      }
    };
    for (const para of src.split(/\n{2,}/)) {
      const p = para.trim();
      if (!p) continue;
      if (charCount(p) <= max) {
        add(p, "\n\n");
        continue;
      }
      flush();
      for (const piece of p.match(PIECE_RE) || [p]) {
        if (charCount(piece) <= max) {
          add(piece, "");
          continue;
        }
        flush();
        const list = chars(piece);
        for (let i = 0; i < list.length; i += max) parts.push(list.slice(i, i + max).join("").trim());
      }
      flush();
    }
    flush();
    return parts.filter(Boolean);
  }

  // --- statistics ---------------------------------------------------------
  function median(values) {
    const v = (values || []).filter((x) => typeof x === "number" && Number.isFinite(x)).sort((a, b) => a - b);
    if (!v.length) return null;
    const mid = v.length >> 1;
    return v.length % 2 ? v[mid] : (v[mid - 1] + v[mid]) / 2;
  }

  function viewsOf(post) {
    const v = post && post.metrics ? post.metrics.views : null;
    return typeof v === "number" && Number.isFinite(v) ? v : null;
  }
  const dateOf = (post) => {
    const d = new Date(post && post.created_at);
    return Number.isNaN(d.getTime()) ? null : d;
  };
  const sortedAsc = (posts) =>
    (posts || []).filter(dateOf).sort((a, b) => dateOf(a) - dateOf(b));

  // Baseline = median views of the (up to) n posts published before this one.
  function baselineBefore(sorted, index, n) {
    const size = n || BASELINE_N;
    const prev = sorted.slice(Math.max(0, index - size), index).map(viewsOf).filter((x) => x != null);
    return { value: median(prev), n: prev.length, reliable: prev.length >= MIN_SAMPLE };
  }

  function delta(value, base) {
    if (typeof value !== "number" || typeof base !== "number" || !Number.isFinite(value) || !Number.isFinite(base)) {
      return { abs: null, pct: null, dir: "none" };
    }
    const abs = value - base;
    const pct = base > 0 ? abs / base : null;
    const dir = pct == null ? "none" : Math.abs(pct) < 0.05 ? "flat" : pct > 0 ? "up" : "down";
    return { abs, pct, dir };
  }

  // id -> { baseline, delta, ratio } for every post, each against its own previous 30.
  function annotate(posts, n) {
    const sorted = sortedAsc(posts);
    const map = new Map();
    sorted.forEach((post, i) => {
      const baseline = baselineBefore(sorted, i, n);
      const views = viewsOf(post);
      const d = baseline.reliable && views != null ? delta(views, baseline.value) : { abs: null, pct: null, dir: "none" };
      map.set(post.id, { baseline, delta: d, ratio: d.pct == null ? null : 1 + d.pct });
    });
    return map;
  }

  function trendSeries(posts, annotated) {
    const map = annotated || annotate(posts);
    return sortedAsc(posts)
      .map((p) => ({ id: p.id, t: dateOf(p).getTime(), views: viewsOf(p), base: map.get(p.id) && map.get(p.id).baseline.reliable ? map.get(p.id).baseline.value : null }))
      .filter((r) => r.views != null);
  }

  // Group posts by key(s) and report median views with its sample size.
  function rankBy(posts, keyFn, opts) {
    const min = (opts && opts.min) || MIN_SAMPLE;
    const overall = median((posts || []).map(viewsOf));
    const groups = new Map();
    for (const post of posts || []) {
      const views = viewsOf(post);
      if (views == null) continue;
      const keys = [].concat(keyFn(post) == null ? [] : keyFn(post)).filter((k) => k !== "" && k != null);
      for (const key of new Set(keys)) {
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(views);
      }
    }
    const rows = [...groups].map(([key, list]) => {
      const m = median(list);
      return { key, n: list.length, median: m, reliable: list.length >= min, vsOverall: overall > 0 ? m / overall : null };
    });
    rows.sort((a, b) => (a.reliable === b.reliable ? (a.reliable ? b.median - a.median : b.n - a.n) : a.reliable ? -1 : 1));
    return { rows, overall, min };
  }

  const formatKey = (p) => p.format || p.content_type || "";
  const topicKeys = (p) => (Array.isArray(p.topics) ? p.topics : []);
  const blockKey = (p) => {
    const d = dateOf(p);
    return d ? Math.floor(d.getHours() / SLOT_HOURS) * SLOT_HOURS : null;
  };
  const weekdayKey = (p) => {
    const d = dateOf(p);
    return d ? (d.getDay() + 6) % 7 : null; // 0 = Monday
  };

  function insights(posts, opts) {
    const o = opts || {};
    return {
      total: (posts || []).length,
      topics: rankBy(posts, topicKeys, o),
      formats: rankBy(posts, formatKey, o),
      blocks: rankBy(posts, blockKey, o),
      weekdays: rankBy(posts, weekdayKey, o),
    };
  }

  // Best slot from own history; null unless a slot has at least `min` posts.
  function bestTime(posts, opts) {
    const r = insights(posts, opts);
    const top = (rank) => rank.rows.find((row) => row.reliable) || null;
    return { block: top(r.blocks), weekday: top(r.weekdays), overall: r.blocks.overall, min: r.blocks.min };
  }

  // --- listing ------------------------------------------------------------
  function filterPosts(posts, f) {
    const q = String((f && f.query) || "").trim().toLowerCase();
    return (posts || []).filter((p) => {
      if (f && f.format && formatKey(p) !== f.format) return false;
      if (f && f.topic && !topicKeys(p).includes(f.topic)) return false;
      if (q && !(String(p.text || "").toLowerCase().includes(q) || topicKeys(p).some((t) => String(t).toLowerCase().includes(q)))) return false;
      return true;
    });
  }

  function sortPosts(posts, by, annotated) {
    const list = (posts || []).slice();
    const m = (p, key) => (p.metrics && typeof p.metrics[key] === "number" ? p.metrics[key] : -1);
    const t = (p) => (dateOf(p) ? dateOf(p).getTime() : 0);
    const dl = (p) => {
      const a = annotated && annotated.get(p.id);
      return a && a.delta.pct != null ? a.delta.pct : -Infinity;
    };
    const cmp = {
      newest: (a, b) => t(b) - t(a),
      oldest: (a, b) => t(a) - t(b),
      views: (a, b) => m(b, "views") - m(a, "views"),
      replies: (a, b) => m(b, "replies") - m(a, "replies"),
      delta: (a, b) => dl(b) - dl(a),
    }[by] || ((a, b) => t(b) - t(a));
    return list.sort(cmp);
  }

  // --- dates / freshness --------------------------------------------------
  const dayKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

  function freshness(lastUpdated, now) {
    const d = new Date(lastUpdated);
    if (!lastUpdated || Number.isNaN(d.getTime())) return { known: false, days: null, stale: true };
    const ref = now || new Date();
    const days = Math.max(0, Math.floor((ref - d) / 86400000));
    return { known: true, days, stale: days >= STALE_DAYS };
  }

  // Yesterday's latest post; falls back to the most recent earlier post (isYesterday=false).
  function lastPublished(posts, now) {
    const ref = now || new Date();
    const y = new Date(ref.getFullYear(), ref.getMonth(), ref.getDate() - 1);
    const todayKey = dayKey(ref);
    const sorted = sortedAsc(posts);
    const earlier = sorted.filter((p) => dayKey(dateOf(p)) < todayKey);
    const yesterday = earlier.filter((p) => dayKey(dateOf(p)) === dayKey(y));
    const post = (yesterday.length ? yesterday : earlier).slice(-1)[0] || null;
    const todayCount = sorted.length - earlier.length;
    return { post, isYesterday: yesterday.length > 0, yesterdayCount: yesterday.length, todayCount };
  }

  // One deterministic suggestion for the Today screen.
  function nextAction(input) {
    const i = input || {};
    if (!i.hasTracker) return { kind: "connect" };
    if (i.fresh && i.fresh.stale) return { kind: "sync", days: i.fresh.days };
    const drafts = i.drafts || [];
    if (drafts.length) return { kind: "finishDraft", draft: drafts[0] };
    const ideas = i.ideas || [];
    if (ideas.length) return { kind: "startIdea", idea: ideas[0] };
    return { kind: "captureIdea" };
  }

  // --- agents -------------------------------------------------------------
  // Shell-like split: spaces separate arguments, quotes group them, backslash escapes inside quotes.
  function splitArgv(input) {
    const out = [];
    let cur = "";
    let quote = null;
    let has = false;
    const s = String(input || "");
    for (let i = 0; i < s.length; i += 1) {
      const c = s[i];
      if (quote) {
        if (c === "\\" && i + 1 < s.length && (s[i + 1] === quote || s[i + 1] === "\\")) {
          cur += s[i + 1];
          i += 1;
        } else if (c === quote) quote = null;
        else cur += c;
      } else if (c === '"' || c === "'") {
        quote = c;
        has = true;
      } else if (/\s/.test(c)) {
        if (cur || has) out.push(cur);
        cur = "";
        has = false;
      } else cur += c;
    }
    if (quote) return { argv: out, error: "unclosed_quote" };
    if (cur || has) out.push(cur);
    return { argv: out, error: null };
  }

  // The prompt must reach the CLI: either through stdin, or through a {prompt} argument.
  function validateAgentTemplate(argv, promptVia) {
    if (!argv || !argv.length) return "empty";
    if (promptVia === "arg" && !argv.some((a) => a.includes("{prompt}"))) return "no_prompt_slot";
    return null;
  }

  // --- voice --------------------------------------------------------------
  const arr = (x) => (Array.isArray(x) ? x : []);
  const strOf = (x) => (typeof x === "string" ? x : x && (x.text || x.phrase || x.value || x.label) ? String(x.text || x.phrase || x.value || x.label) : "");

  function normalizeVoice(raw) {
    const v = raw || {};
    const reg = v.registers;
    const registers = Array.isArray(reg)
      ? reg.map((r) => ({ name: String(r.name || r.register || r.key || ""), n: r.n != null ? r.n : r.count != null ? r.count : null, stats: r.stats || r.metrics || r }))
      : reg && typeof reg === "object"
        ? Object.entries(reg).map(([name, r]) => ({ name, n: r && (r.n != null ? r.n : r.count) != null ? (r.n != null ? r.n : r.count) : null, stats: (r && (r.stats || r.metrics)) || r || {} }))
        : [];
    const ev = v.eval || v.evaluation || null;
    return {
      built: v.built !== false,
      confidence: v.confidence || null,
      card: v.card && typeof v.card === "object" ? v.card : v.profile && v.profile.card ? v.profile.card : {},
      registers,
      habits: arr(v.habit_phrases || v.habits).map((h) => (typeof h === "string" ? { phrase: h, count: null } : { phrase: strOf(h), count: h.count != null ? h.count : h.n != null ? h.n : null })).filter((h) => h.phrase),
      notes: typeof v.notes === "string" ? v.notes : arr(v.notes).map(strOf).join("\n"),
      never: arr(v.never).map(strOf).filter(Boolean),
      learned: arr(v.learned).map(strOf).filter(Boolean),
      edits: arr(v.edits),
      eval: ev ? { auc: typeof ev.auc === "number" ? ev.auc : typeof ev.overall_auc === "number" ? ev.overall_auc : null, n: ev.n != null ? ev.n : ev.posts != null ? ev.posts : null, families: ev.families || ev.per_family || null } : null,
      habitBasis: v.habit_basis === "pairs" ? "pairs" : "generic",
      moves: normalizeMoves(v.moves),
      rules: arr(v.rules).filter((r) => r && r.name),
      mind: normalizeMind(v.mind),
      pairs: normalizePairs(v.pairs_status),
      holdout: v.holdout && typeof v.holdout === "object" ? { exists: Boolean(v.holdout.exists), count: v.holdout.count || 0, stillUsable: v.holdout.still_usable != null ? v.holdout.still_usable : null } : { exists: false, count: 0, stillUsable: null },
      judge: normalizeJudge(v.judge),
    };
  }

  // Moves with a base rate of at least 5% lead; the rest is a long tail the view folds away.
  function normalizeMoves(m) {
    if (!m || !m.overall) return null;
    const cut = (r) => ({ key: r.key, label: r.label, n: r.n || 0, items: arr(r.items).filter((i) => typeof i.rate === "number" && i.rate > 0) });
    const overall = cut(m.overall);
    return { nPosts: m.n_posts || overall.n, overall, lead: overall.items.filter((i) => i.rate >= 0.05).slice(0, 8), registers: arr(m.registers).map(cut) };
  }
  const MIND_KINDS = ["beliefs", "frames", "tensions", "boundaries", "recurring_targets"];
  function normalizeMind(mind) {
    const out = MIND_KINDS.map((kind) => ({ kind, items: arr(mind && mind[kind]).filter((i) => i && i.statement) }));
    return { groups: out.filter((g) => g.items.length), total: out.reduce((a, g) => a + g.items.length, 0) };
  }
  function normalizePairs(p) {
    if (!p) return { current: 0, corpus: 0, ratio: 0, stale: 0, approx: false, mode: "generic", min: null };
    const corpus = p.corpus_posts || 0;
    const current = p.current || 0;
    return { current, corpus, ratio: corpus ? Math.min(1, current / corpus) : 0, stale: p.stale || 0, approx: Boolean(p.approx), mode: p.distinctiveness || "generic", min: p.min_pairs_for_distinctiveness || null };
  }
  function normalizeJudge(j) {
    if (!j || typeof j !== "object") return null;
    const bt = j.by_type || {};
    const validation = Object.values(bt).find((x) => x && x.wilson95 && x.meaning && /real post over a paraphrase/.test(x.meaning));
    const w = validation && validation.wilson95;
    return {
      answered: j.answered || 0,
      validationOk: j.validation_ok === true ? true : j.validation_ok === false ? false : null,
      validation: validation ? { n: validation.n, accuracy: validation.accuracy, lo: Array.isArray(w) ? w[0] : w && w.lo, hi: Array.isArray(w) ? w[1] : w && w.hi } : null,
    };
  }

  // --- audience ------------------------------------------------------------
  const TIER_STEP = { low: 1, mid: 2, high: 3 };
  const VERDICT_TIER = { "真爆文候選": "high", "中高機率": "high", "安全文": "mid", "暫時不要發": "low" };
  const tierStep = (tier) => TIER_STEP[tier] || 0;
  const verdictTier = (verdict) => VERDICT_TIER[verdict] || null;
  const answerKind = (v) => (v === "yes" || v === "maybe" || v === "no" ? v : null);

  // Follow audience tasks through their single follow-up. `get(id)` returns a task or undefined.
  function auditionChain(get, id) {
    const seen = new Set();
    let task = get(id);
    let hops = 0;
    while (task && task.retry_task_id && !seen.has(task.id)) {
      seen.add(task.id);
      const next = get(task.retry_task_id);
      if (!next) return { tail: task, hops, waiting: true, first: get(id) };
      task = next;
      hops += 1;
    }
    return { tail: task || null, hops, waiting: false, first: get(id) || null };
  }

  // Compare two Wilson intervals: "a" when a is clearly higher, "b" when b is, "overlap" when neither is proven.
  function compareIntervals(a, b) {
    if (!a || !b || a.lo == null || b.lo == null || a.hi == null || b.hi == null) return null;
    if (a.lo > b.hi) return "a";
    if (b.lo > a.hi) return "b";
    return "overlap";
  }

  // Relative views of 1.0 is the account's usual; 1.4 reads "+40%".
  const relDelta = (rel) => (typeof rel === "number" && Number.isFinite(rel) ? rel - 1 : null);

  const splitLines = (text) => String(text == null ? "" : text).split(/\r?\n/).map((x) => x.trim()).filter(Boolean);

  // What the roster editor sends back: only the fields the validator reads, never the derived ones.
  function agentPayload(a, patch) {
    const base = Object.assign({}, a, patch || {});
    const out = {
      id: base.id, name: String(base.name || "").trim(), who: String(base.who || "").trim(),
      stop_triggers: arr(base.stop_triggers), comment_triggers: arr(base.comment_triggers),
      save_forward_triggers: arr(base.save_forward_triggers), scroll_triggers: arr(base.scroll_triggers),
      evidence_bar: String(base.evidence_bar || "").trim(),
      typical_comments: arr(base.typical_comments).map((c) => ({ utterance_id: c.utterance_id, text: c.text })),
      evidence: { labels: arr(base.evidence && base.evidence.labels) },
      basis: base.basis,
    };
    if (base.basis === "user" && typeof base.weight === "number" && Number.isFinite(base.weight)) out.weight = Math.max(0, Math.min(1, base.weight));
    return out;
  }

  return {
    CHAR_LIMIT, LINK_LIMIT, BASELINE_N, MIN_SAMPLE, STALE_DAYS, FOLD_LINES, FOLD_COLUMNS, SLOT_HOURS,
    charCount, foldIndex, findLinks, linkCount, liveCounts, splitThread,
    median, viewsOf, dateOf, sortedAsc, baselineBefore, delta, annotate, trendSeries,
    rankBy, insights, bestTime, filterPosts, sortPosts, formatKey, topicKeys, blockKey, weekdayKey,
    dayKey, freshness, lastPublished, nextAction, splitArgv, validateAgentTemplate, normalizeVoice,
    tierStep, verdictTier, answerKind, auditionChain, compareIntervals, relDelta, splitLines, agentPayload, MIND_KINDS,
  };
});
