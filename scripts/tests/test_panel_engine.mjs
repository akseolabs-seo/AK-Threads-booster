// Plain Node tests for panel/engine.js (no dependencies).
// Run: node scripts/tests/test_panel_engine.mjs
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const E = require(path.join(here, "..", "..", "panel", "engine.js"));

let passed = 0;
function test(name, fn) {
  try {
    fn();
    passed += 1;
    console.log(`ok   ${name}`);
  } catch (error) {
    console.error(`FAIL ${name}\n${error.stack}`);
    process.exitCode = 1;
  }
}

// helper: post published `daysAgo` days ago at local hour `hour`
const base = new Date(2026, 9, 12, 12, 0, 0);
function post(i, views, daysAgo, hour = 9, extra = {}) {
  const d = new Date(base.getFullYear(), base.getMonth(), base.getDate() - daysAgo, hour, 0, 0);
  return { id: `p${i}`, text: `post ${i}`, created_at: d.toISOString(), format: "single", topics: [], metrics: { views }, ...extra };
}

test("median handles odd, even, empty and non-numbers", () => {
  assert.equal(E.median([3, 1, 2]), 2);
  assert.equal(E.median([4, 1, 3, 2]), 2.5);
  assert.equal(E.median([]), null);
  assert.equal(E.median([null, undefined, NaN, 10]), 10);
});

test("baseline is the median of the previous 30 posts only", () => {
  const posts = [];
  for (let i = 0; i < 40; i += 1) posts.push(post(i, i < 10 ? 100000 : 100 + i, 60 - i));
  const sorted = E.sortedAsc(posts);
  const b = E.baselineBefore(sorted, 35);
  assert.equal(b.n, 30);
  // previous 30 of index 35 are indexes 5..34: five 100000 values + 25 values 110..134
  const expected = E.median(sorted.slice(5, 35).map(E.viewsOf));
  assert.equal(b.value, expected);
  assert.equal(E.baselineBefore(sorted, 0).value, null);
  assert.equal(E.baselineBefore(sorted, 2).reliable, false); // fewer than 3 posts
});

test("annotate gives each post a delta against its own earlier posts", () => {
  const posts = [post(1, 100, 10), post(2, 100, 9), post(3, 100, 8), post(4, 100, 7), post(5, 150, 1)];
  const a = E.annotate(posts);
  assert.equal(a.get("p5").baseline.value, 100);
  assert.equal(a.get("p5").baseline.n, 4);
  assert.ok(Math.abs(a.get("p5").delta.pct - 0.5) < 1e-9);
  assert.equal(a.get("p2").delta.pct, null); // baseline too thin
});

test("delta direction, flat zone and zero base", () => {
  assert.equal(E.delta(150, 100).dir, "up");
  assert.equal(E.delta(50, 100).pct, -0.5);
  assert.equal(E.delta(102, 100).dir, "flat");
  assert.equal(E.delta(10, 0).pct, null);
  assert.equal(E.delta(null, 5).dir, "none");
});

test("rankBy marks groups below the minimum sample as not reliable and sorts them last", () => {
  const posts = [
    post(1, 100, 9, 9, { topics: ["a"] }), post(2, 120, 8, 9, { topics: ["a"] }), post(3, 110, 7, 9, { topics: ["a"] }),
    post(4, 5000, 6, 9, { topics: ["b"] }), post(5, 4000, 5, 9, { topics: ["b"] }),
  ];
  const r = E.rankBy(posts, E.topicKeys);
  assert.equal(r.rows[0].key, "a");
  assert.equal(r.rows[0].reliable, true);
  assert.equal(r.rows[0].n, 3);
  const b = r.rows.find((x) => x.key === "b");
  assert.equal(b.reliable, false);
  assert.equal(b.n, 2);
});

test("bestTime needs at least 3 posts in a slot", () => {
  const thin = [post(1, 900, 9, 20), post(2, 800, 8, 20), post(3, 100, 7, 9), post(4, 110, 6, 9), post(5, 120, 5, 9)];
  let best = E.bestTime(thin);
  assert.equal(best.block.key, 9); // 09:00-11:59 has 3 posts; the 20:00 slot has only 2
  assert.equal(best.block.n, 3);
  const none = E.bestTime([post(1, 100, 3, 9), post(2, 100, 2, 10)]);
  assert.equal(none.block, null);
  const rich = [];
  for (let i = 0; i < 4; i += 1) rich.push(post(i, 100, 20 - i, 9));
  for (let i = 4; i < 8; i += 1) rich.push(post(i, 900, 20 - i, 21));
  best = E.bestTime(rich);
  assert.equal(best.block.key, 21);
  assert.equal(best.block.n, 4);
});

test("character counting matches post_checks.py: CJK one each, emoji as UTF-8 bytes, URLs as written", () => {
  assert.equal(E.charCount(""), 0);
  assert.equal(E.charCount("今天天氣很好"), 6);
  assert.equal(E.charCount("a\r\nb"), 3); // CRLF counts as one newline
  assert.equal(E.charCount("😀😀"), 8); // emoji count as their UTF-8 bytes, same as post_checks.threads_length
  assert.equal(E.charCount("a好😀"), 6);
  const url = "https://example.com/a/very/long/path?with=query&and=more";
  assert.equal(E.charCount(url), url.length); // not shortened
  assert.equal(E.liveCounts("x".repeat(500)).over, false);
  assert.equal(E.liveCounts("x".repeat(501)).over, true);
  assert.equal(E.liveCounts("x".repeat(460)).level, "warn");
  assert.equal(E.liveCounts("x".repeat(100)).remaining, 400);
});

test("fold line is -1 for short text and lands inside long text", () => {
  assert.equal(E.foldIndex("短短的一句話"), -1);
  assert.equal(E.foldIndex("a\nb\nc\nd\ne"), -1); // exactly five lines fit
  const six = "a\nb\nc\nd\ne\nf";
  assert.equal(E.foldIndex(six), 9); // cut at the newline that opens line six
  const long = "字".repeat(300); // 34 wide chars per line -> line 6 starts at index 170
  assert.equal(E.foldIndex(long), 170);
  assert.equal(E.foldIndex("a".repeat(68 * 5)), -1);
  assert.equal(E.foldIndex("a".repeat(68 * 5 + 1)), 340);
});

test("link counting covers http, www and bare domains, ignores trailing punctuation", () => {
  assert.equal(E.linkCount("沒有連結"), 0);
  assert.equal(E.linkCount("看 https://a.com/x。還有 www.b.org，以及 c.io/path!"), 3);
  assert.equal(E.findLinks("看 https://a.com/x。")[0].url, "https://a.com/x");
  assert.equal(E.linkCount("version 1.5 is out"), 0);
  assert.equal(E.liveCounts("https://a.com https://b.com https://c.com https://d.com https://e.com https://f.com").linksOver, true);
});

test("thread splitting respects the limit, keeps order and content", () => {
  assert.deepEqual(E.splitThread("短文"), ["短文"]);
  assert.deepEqual(E.splitThread("   "), []);
  const para = (n) => `第${n}段。` + "這是一句完整的話。".repeat(14);
  const text = [1, 2, 3, 4, 5, 6].map(para).join("\n\n");
  const parts = E.splitThread(text, 200);
  assert.ok(parts.length >= 3);
  for (const p of parts) assert.ok(E.charCount(p) <= 200, `part too long: ${E.charCount(p)}`);
  assert.equal(parts.join("").replace(/\s/g, ""), text.replace(/\s/g, ""));
  assert.ok(parts[0].startsWith("第1段"));
  // one sentence longer than the limit is cut hard but nothing is lost
  const mono = "字".repeat(1230);
  const cut = E.splitThread(mono, 500);
  assert.deepEqual(cut.map(E.charCount), [500, 500, 230]);
  // latin sentences
  const latin = Array.from({ length: 30 }, (_, i) => `Sentence number ${i} is here.`).join(" ");
  for (const p of E.splitThread(latin, 120)) assert.ok(E.charCount(p) <= 120);
});

test("freshness and last published post", () => {
  const now = new Date(2026, 9, 12, 12, 0, 0);
  assert.equal(E.freshness(new Date(2026, 9, 11, 9).toISOString(), now).stale, false);
  assert.equal(E.freshness(new Date(2026, 9, 8, 9).toISOString(), now).days, 4);
  assert.equal(E.freshness(null, now).known, false);
  const posts = [post(1, 10, 5), post(2, 20, 1, 8), post(3, 30, 1, 20), post(4, 40, 0, 7)];
  const last = E.lastPublished(posts, now);
  assert.equal(last.post.id, "p3");
  assert.equal(last.isYesterday, true);
  assert.equal(last.todayCount, 1);
  assert.equal(E.lastPublished([post(1, 10, 5)], now).isYesterday, false);
});

test("agent template parsing and validation", () => {
  assert.deepEqual(E.splitArgv('mycli --model "big one" -p {prompt}').argv, ["mycli", "--model", "big one", "-p", "{prompt}"]);
  assert.equal(E.splitArgv('mycli "oops').error, "unclosed_quote");
  assert.equal(E.validateAgentTemplate(["x"], "arg"), "no_prompt_slot");
  assert.equal(E.validateAgentTemplate(["x"], "stdin"), null);
  assert.equal(E.validateAgentTemplate([], "stdin"), "empty");
});

test("normalizeVoice tolerates missing and differently shaped fields", () => {
  const v = E.normalizeVoice({ never: ["總之"], habit_phrases: [{ phrase: "其實", count: 12 }, "對吧"], registers: { single: { n: 40 } }, eval: { auc: 0.91 } });
  assert.deepEqual(v.never, ["總之"]);
  assert.equal(v.habits[1].phrase, "對吧");
  assert.equal(v.registers[0].n, 40);
  assert.equal(v.eval.auc, 0.91);
  assert.equal(E.normalizeVoice(null).never.length, 0);
});

test("normalizeVoice reads moves, rules, mind, pairs, holdout and judge, and defaults them when absent", () => {
  const empty = E.normalizeVoice({});
  assert.equal(empty.moves, null);
  assert.deepEqual(empty.rules, []);
  assert.equal(empty.mind.total, 0);
  assert.equal(empty.pairs.ratio, 0);
  assert.equal(empty.holdout.exists, false);
  assert.equal(empty.judge, null);
  assert.equal(empty.habitBasis, "generic");
  const v = E.normalizeVoice({
    habit_basis: "pairs",
    moves: { n_posts: 40, overall: { key: "*|*|*", label: "all", n: 40, items: [{ id: "a", name: "A", rate: 0.5 }, { id: "b", name: "B", rate: 0.02 }, { id: "z", name: "Z", rate: 0 }] }, registers: [] },
    rules: [{ name: "r", description: "d", examples: [] }, null],
    mind: { beliefs: [{ statement: "x", support: 3 }], frames: [], tensions: [{ statement: "y", support: 1, tentative: true }] },
    pairs_status: { current: 30, corpus_posts: 60, stale: 2, distinctiveness: "pairs", min_pairs_for_distinctiveness: 25 },
    holdout: { exists: true, count: 8, still_usable: 8 },
    judge: { answered: 12, validation_ok: true, by_type: { validation: { n: 6, accuracy: 0.83, wilson95: { lo: 0.44, hi: 0.97 }, meaning: "judge picked the real post over a paraphrase" } } },
  });
  assert.equal(v.habitBasis, "pairs");
  assert.equal(v.moves.overall.items.length, 2); // zero-rate moves dropped
  assert.deepEqual(v.moves.lead.map((m) => m.id), ["a"]); // under 5% is not a signature move
  assert.equal(v.rules.length, 1);
  assert.deepEqual(v.mind.groups.map((g) => g.kind), ["beliefs", "tensions"]);
  assert.equal(v.mind.total, 2);
  assert.equal(v.pairs.ratio, 0.5);
  assert.equal(v.holdout.count, 8);
  assert.equal(v.judge.validationOk, true);
  assert.equal(v.judge.validation.lo, 0.44);
});

test("tier steps, verdict tiers and answer dots", () => {
  assert.equal(E.tierStep("low"), 1);
  assert.equal(E.tierStep("high"), 3);
  assert.equal(E.tierStep("nope"), 0);
  assert.equal(E.verdictTier("安全文"), "mid");
  assert.equal(E.verdictTier("真爆文候選"), "high");
  assert.equal(E.verdictTier("暫時不要發"), "low");
  assert.equal(E.verdictTier("?"), null);
  assert.equal(E.answerKind("maybe"), "maybe");
  assert.equal(E.answerKind("sure"), null);
});

test("audience task chain follows exactly the follow-up and reports a missing one", () => {
  const tasks = { a: { id: "a", retry_task_id: "b" }, b: { id: "b" }, c: { id: "c", retry_task_id: "d" } };
  const get = (id) => tasks[id];
  const done = E.auditionChain(get, "a");
  assert.equal(done.tail.id, "b");
  assert.equal(done.hops, 1);
  assert.equal(done.waiting, false);
  assert.equal(E.auditionChain(get, "b").hops, 0);
  const waiting = E.auditionChain(get, "c");
  assert.equal(waiting.tail.id, "c");
  assert.equal(waiting.waiting, true);
  assert.equal(E.auditionChain(get, "missing").tail, null);
  const loop = { x: { id: "x", retry_task_id: "x" } };
  assert.equal(E.auditionChain((id) => loop[id], "x").tail.id, "x"); // never loops forever
});

test("interval comparison only claims a winner when intervals do not overlap", () => {
  assert.equal(E.compareIntervals({ lo: 0.6, hi: 0.8 }, { lo: 0.2, hi: 0.4 }), "a");
  assert.equal(E.compareIntervals({ lo: 0.2, hi: 0.4 }, { lo: 0.6, hi: 0.8 }), "b");
  assert.equal(E.compareIntervals({ lo: 0.3, hi: 0.6 }, { lo: 0.5, hi: 0.8 }), "overlap");
  assert.equal(E.compareIntervals({ lo: null, hi: null }, { lo: 0.5, hi: 0.8 }), null);
  assert.equal(E.compareIntervals(null, null), null);
});

test("relative views read as a change from the account's usual", () => {
  assert.ok(Math.abs(E.relDelta(1.4) - 0.4) < 1e-9);
  assert.equal(E.relDelta(null), null);
  assert.deepEqual(E.splitLines(" a \r\n\n b\n"), ["a", "b"]);
});

test("agent payload keeps only validator fields and the user's own weight", () => {
  const stored = { id: "builder", name: " Builder ", who: "w", stop_triggers: ["s"], comment_triggers: [], save_forward_triggers: [], scroll_triggers: ["x"],
    evidence_bar: "bar", typical_comments: [{ utterance_id: "u1", text: "t", extra: 1 }], evidence: { labels: ["teach_me"], n_comments: 9, posts: ["p1"], share: 0.4 },
    basis: "data", weight: 0.31, weight_basis: "evidence_share" };
  const p = E.agentPayload(stored);
  assert.equal(p.name, "Builder");
  assert.equal(p.weight, undefined); // computed weights are not sent back
  assert.deepEqual(p.evidence, { labels: ["teach_me"] });
  assert.deepEqual(p.typical_comments, [{ utterance_id: "u1", text: "t" }]);
  assert.equal("weight_basis" in p, false);
  const mine = E.agentPayload(stored, { basis: "user", weight: 1.7, who: "edited" });
  assert.equal(mine.basis, "user");
  assert.equal(mine.weight, 1);
  assert.equal(mine.who, "edited");
});

console.log(`\n${passed} tests passed`);
