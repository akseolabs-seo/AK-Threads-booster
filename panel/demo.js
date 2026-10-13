(function () {
  "use strict";

  /* Sample data for the panel when no server answers. Everything here is invented:
     the app shows a persistent banner whenever this file is in use. It answers the
     same routes as local.js, so the views cannot tell the difference. */

  const engine = window.AKBEngine;
  let seed = 20260712;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };

  const TEXTS = [
    "早上寫三行，比晚上硬擠三千字有用。\n\n今天只做一件事：把昨天的草稿刪掉一半。",
    "做一人工作室最容易忽略的不是行銷，是「今天到底先做哪一件」。\n\n我現在每天只留三件，剩下的都叫做之後。",
    "有人問我怎麼固定發文。\n\n我的答案很無聊：先寫，再決定要不要發。\n不發的那些，也算練習。",
    "工具買再多，不如把一個流程跑順。\n\n我只留四個：筆記、行事曆、草稿匣、數據頁。",
    "今天發現一件事：留言區問得最多的，往往就是下一篇的題目。\n\n先把問題收起來，不用急著回答。",
    "開會不要超過二十分鐘。\n超過的，通常是還沒想清楚。",
    "寫作卡住的時候，我會改問自己：這句話，我會對朋友說嗎？\n\n不會的，就刪。",
    "週末散步回來，突然知道上週那篇為什麼沒人看了。\n\n標題講的是我，不是讀的人。",
    "新手最常犯的錯：一篇想講完所有事。\n\n一篇只講一個重點，剩下的留給下一篇。",
    "咖啡涼了才開始寫，是我的壞習慣。\n也是我最誠實的時間。",
    "我把「要不要發」的標準改成一句話：三個月後的我，會不會想再讀一次？",
    "客戶問：你怎麼確定這樣做有效？\n\n我說：我不確定，但我知道怎麼量。這比確定更有用。",
    "今天整理了一年的紀錄。\n\n最有用的不是數字，是我當時寫下的「為什麼這樣做」。",
    "別把休息當成獎勵。\n它是工作流程的一部分，跟存檔一樣。",
    "寫了五年，我最大的進步是敢寫短。\n\n短不是偷懶，是知道哪句才是重點。",
    "有些文章發出去才知道自己想說什麼。\n所以草稿不用等到完美。",
    "排程工具很方便，但我會留一個空位給「當下想講的事」。",
    "今天的結論很小：把每週回顧固定在週五下午，比任何新工具都有效。",
    "一個小提醒：回留言不要超過兩句。\n兩句講不完的，寫成下一篇。",
    "我現在看數據只看三件事：多少人看到、多少人回、多少人存。\n其他先不管。",
    "很多人問我該不該換主題。\n我的建議：先把現在這個寫到有人討厭你，再說。",
    "讀者要的不是完整，是被理解。\n這句話我花了三年才懂。",
    "寫作習慣不是靠意志力，是靠把門檻降到很低。\n我的門檻：打開檔案，寫一個字。",
    "最近在學著說「我不知道」。\n意外地，這類貼文的回應比我整理的懶人包還多。",
    "週一的待辦清單我會刻意只放三項。\n剩下的，週三再看。",
    "花一小時修一篇舊文，常常比寫新文有效。\n標題、第一句、結尾，三個地方就夠。",
    "「為什麼」比「怎麼做」更容易被記住。\n下次寫教學前，先寫一句為什麼。",
    "今天有人說我的文章讀起來像在聊天。\n我當成最大的稱讚。",
    "收到一則私訊：「謝謝你把這件事說得不可怕。」\n這就是我繼續寫的理由。",
    "我把每篇貼文的最後一句都檢查一遍：是在收尾，還是在邀請對話？",
  ];
  const TOPICS = ["寫作習慣", "一人工作室", "工具與流程", "生活觀察", "數據與回顧"];
  const FORMATS = ["single", "single", "single", "thread"];

  function makePosts() {
    const now = new Date();
    const posts = [];
    let id = 0;
    for (let day = 92; day >= 0; day -= 1) {
      const count = day === 1 ? 2 : rand() < 0.62 ? 1 : rand() < 0.2 ? 2 : 0;
      for (let k = 0; k < count; k += 1) {
        const hours = [8, 9, 12, 13, 18, 20, 21, 22][Math.floor(rand() * 8)];
        const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() - day, hours, Math.floor(rand() * 60));
        if (d > now) continue;
        const text = TEXTS[id % TEXTS.length];
        const topic = TOPICS[(id * 7 + Math.floor(rand() * 2)) % TOPICS.length];
        const slotBoost = hours >= 20 ? 1.5 : hours <= 9 ? 0.85 : 1;
        const topicBoost = topic === "一人工作室" ? 1.4 : topic === "數據與回顧" ? 0.8 : 1;
        const views = Math.round(900 * slotBoost * topicBoost * Math.exp((rand() - 0.5) * 1.5) * (rand() < 0.06 ? 6 : 1) * (1 + (92 - day) / 400));
        const likes = Math.round(views * (0.025 + rand() * 0.03));
        posts.push({
          id: `demo_${id}`,
          text,
          created_at: d.toISOString(),
          permalink: "https://www.threads.net/",
          format: FORMATS[Math.floor(rand() * FORMATS.length)],
          parts: 1,
          content_type: "opinion",
          topics: id % 23 === 5 ? ["閱讀"] : [topic],
          metrics: { views, likes, replies: Math.round(likes * 0.18), reposts: Math.round(likes * 0.06), quotes: Math.round(likes * 0.02), shares: Math.round(likes * 0.05) },
          comments_count: Math.round(likes * 0.18),
          snapshots: [0.35, 0.7, 0.92, 1].map((f, i) => ({ at: new Date(d.getTime() + [1, 6, 24, 72][i] * 3600000).toISOString(), views: Math.round(views * f) })),
        });
        id += 1;
      }
    }
    return posts;
  }

  const posts = makePosts();
  const now = Date.now();
  const iso = (offsetHours) => new Date(now + offsetHours * 3600000).toISOString();

  const agents = [
    { id: "claude", label: "Claude", argv: ["claude", "-p"], prompt_via: "stdin", detected: true, verified: true, builtin: true, version: "sample" },
    { id: "codex", label: "Codex", argv: ["codex", "exec", "{prompt}"], prompt_via: "arg", detected: false, verified: true, builtin: true },
    { id: "pi", label: "Pi", argv: ["pi", "-p", "{prompt}"], prompt_via: "arg", detected: true, verified: false, builtin: true },
    { id: "grok", label: "Grok", argv: ["grok", "{prompt}"], prompt_via: "arg", detected: false, verified: false, builtin: true },
    { id: "gemini", label: "Gemini", argv: ["gemini", "-p", "{prompt}"], prompt_via: "arg", detected: false, verified: true, builtin: true },
  ];

  const workspace = {
    revision: 1,
    ideas: [
      { id: "i1", text: "為什麼我把待辦清單縮到三項", created_at: iso(-30), status: "open" },
      { id: "i2", text: "留言區最常被問的三個問題，各寫一篇", created_at: iso(-52), status: "open" },
      { id: "i3", text: "舊文翻新：標題、第一句、結尾三處就夠", created_at: iso(-80), status: "open" },
      { id: "i4", text: "寫短的好處，和一個反例", created_at: iso(-120), status: "open" },
      { id: "i5", text: "週五回顧的固定格式", created_at: iso(-200), status: "open" },
      { id: "i6", text: "一次講太多的人，其實是怕漏掉什麼", created_at: iso(-300), status: "archived" },
    ],
    drafts: [{ id: "d1", text: "每週五下午我只做一件事：把這週的紀錄讀一遍。\n\n不是為了檢討，是為了看見自己", updated_at: iso(-20), idea_id: null }],
    queue: [{ id: "q1", slot: iso(20), note: "晚上發布，主題：回顧" }],
  };

  const voice = {
    built: true,
    confidence: "medium",
    card: {
      summary: "短句、常換行，語氣像跟朋友聊天；結尾多半是一句收束的短話，很少用驚嘆號。",
      typical_length: "約 90 字",
      layout: "2 到 4 行，空一行再收尾",
      opener: "直接從一個觀察或一句結論開始",
      punctuation: "句號多、逗號少，幾乎不用驚嘆號",
    },
    registers: [
      { name: "single", n: 61, stats: { avg_chars: 92, avg_lines: 3.4, question_rate: 0.12 } },
      { name: "thread", n: 17, stats: { avg_chars: 188, avg_lines: 6.1, question_rate: 0.09 } },
    ],
    habit_phrases: [
      { phrase: "其實", count: 21 }, { phrase: "先不管", count: 14 }, { phrase: "我現在", count: 12 }, { phrase: "很無聊", count: 8 }, { phrase: "三件", count: 7 }, { phrase: "不是…是…", count: 6 },
    ],
    notes: "我不喜歡教訓人的口氣，也不想寫成清單文。",
    never: ["總之", "綜上所述", "值得一提的是", "讓我們一起"],
    learned: ["開頭少用「今天」，直接講結論", "結尾不加反問", "數字用阿拉伯數字"],
    edits: [
      { ts: iso(-26), draft_id: "d0", removed: ["總之"], added: [], replaced: [{ from: "非常重要", to: "很重要" }], similarity: 0.88, origin: "panel" },
      { ts: iso(-98), draft_id: "d9", removed: [], added: ["其實"], replaced: [], similarity: 0.93, origin: "panel" },
      { ts: iso(-240), draft_id: "d8", removed: ["讓我們一起來看看"], added: [], replaced: [{ from: "此外", to: "還有" }], similarity: 0.71, origin: "legacy" },
    ],
    eval: { auc: 0.91, n: 78, families: { layout: 0.84, rhythm: 0.77, punctuation: 0.72, endings: 0.8 } },
    habit_basis: "pairs",
    moves: (() => {
      const mk = (id, name, group, rate, example) => ({ id, name, group, rate, count: Math.round(rate * 78), example, example_post: "demo_3" });
      const overall = [
        mk("layout_spaced", "空行分段", "layout", 0.86, "早上寫三行，比晚上硬擠三千字有用。\n\n今天只做一件事"),
        mk("short_line", "獨立成行的短句", "body", 0.64, "不發的那些，也算練習。"),
        mk("open_claim", "開頭直接下判斷", "opener", 0.52, "工具買再多，不如把一個流程跑順。"),
        mk("close_verdict", "一句話下結論收尾", "closer", 0.41, "剩下的留給下一篇。"),
        mk("stance_early", "一開頭就表態（第一人稱）", "stance", 0.33, "我現在每天只留三件"),
        mk("open_question", "開頭用問句", "opener", 0.14, "有人問我怎麼固定發文。"),
        mk("quoted_term", "引號標出的詞", "body", 0.12, "是「今天到底先做哪一件」"),
        mk("numbered_list", "編號清單", "body", 0.04, null),
      ];
      return {
        n_posts: 78,
        overall: { key: "*|*|*", label: "全部貼文", n: 78, items: overall },
        registers: [
          { key: "single|short|airy", label: "單則 · 短 · 留白", n: 44, items: overall.slice(0, 6).map((i) => ({ ...i, rate: Math.min(0.95, i.rate + 0.04) })) },
          { key: "thread|long|dense", label: "串文 · 長 · 密集", n: 17, items: overall.slice(1, 7).map((i) => ({ ...i, rate: Math.max(0.05, i.rate - 0.1) })) },
        ],
      };
    })(),
    rules: [
      { name: "把結論拆成獨立一行", description: "平淡版會把結論接在前一句後面；你習慣單獨成行，讓它自己站著。", support: 9, tentative: false,
        examples: [{ post_id: "demo_3", neutral: "我的做法是先寫再決定是否發布，未發布的內容同樣是練習。", real: "先寫，再決定要不要發。\n不發的那些，也算練習。" },
                   { post_id: "demo_8", neutral: "每篇文章應該只談一個重點，其餘內容可以留到下一篇。", real: "一篇只講一個重點，剩下的留給下一篇。" }] },
      { name: "用「先不管」切掉次要的事", description: "平淡版會列出所有項目；你直接宣告哪些先不處理。", support: 6, tentative: true,
        examples: [{ post_id: "demo_19", neutral: "目前主要觀察三項指標，其他指標暫時不納入考量。", real: "我現在看數據只看三件事。其他先不管。" },
                   { post_id: "demo_21", neutral: "待辦事項建議控制在三項以內。", real: "週一的待辦清單我會刻意只放三項。" }] },
    ],
    mind: {
      beliefs: [
        { statement: "小而固定的流程，比新工具更有用", support: 7, tentative: false, evidence: [{ post_id: "demo_3", quote: "工具買再多，不如把一個流程跑順。" }, { post_id: "demo_17", quote: "比任何新工具都有效" }] },
        { statement: "寫短不是偷懶，是知道重點在哪", support: 4, tentative: false, evidence: [{ post_id: "demo_14", quote: "短不是偷懶，是知道哪句才是重點。" }, { post_id: "demo_5", quote: "一篇只講一個重點" }] },
      ],
      frames: [{ statement: "先看有沒有被量過，再談有沒有效", support: 3, tentative: false, evidence: [{ post_id: "demo_11", quote: "我不確定，但我知道怎麼量。" }, { post_id: "demo_19", quote: "多少人看到、多少人回、多少人存" }] }],
      tensions: [{ statement: "要固定發文，又不想為了發文而發文", support: 1, tentative: true, evidence: [{ post_id: "demo_2", quote: "先寫，再決定要不要發。" }] }],
      boundaries: [{ statement: "不用教訓人的口氣", support: 3, tentative: false, evidence: [{ post_id: "demo_21", quote: "讀者要的不是完整，是被理解。" }, { post_id: "demo_23", quote: "意外地，這類貼文的回應比我整理的懶人包還多。" }] }],
      recurring_targets: [],
    },
    pairs_status: { corpus_posts: 78, current: 61, stale: 0, orphaned: 0, coverage: 0.782, distinctiveness: "pairs", min_pairs_for_distinctiveness: 25 },
    holdout: { exists: true, count: 15, still_usable: 15 },
    judge: { answered: 20, validation_ok: true, by_type: { validation: { n: 8, correct: 7, accuracy: 0.875, wilson95: { lo: 0.529, hi: 0.978 }, meaning: "judge picked the real post over a paraphrase" } } },
  };

  const FOREIGN = ["總之", "綜上所述", "值得一提的是", "讓我們一起", "不容忽視"];
  const REDLINE = [
    ["限時", "含有催促用語，需要你判斷是否像促銷"],
    ["保證", "「保證」類字眼可能被視為誇大，需要你判斷"],
    ["點擊連結", "引導點擊的句型，需要你判斷"],
  ];

  function check(text) {
    const src = String(text || "");
    const counts = engine.liveCounts(src);
    const flags = [];
    for (const [word, message] of REDLINE) {
      const i = src.indexOf(word);
      if (i >= 0) flags.push({ kind: "redline_candidate", message, span: [i, i + word.length], severity: "judgment", text: word });
    }
    const vflags = [];
    for (const word of FOREIGN) {
      const i = src.indexOf(word);
      if (i >= 0) vflags.push({ kind: "foreign_phrase", message: `「${word}」從沒出現在你過去的貼文裡`, span: [i, i + word.length], severity: "warn" });
    }
    const bang = src.indexOf("！");
    if (bang >= 0) vflags.push({ kind: "punctuation", message: "你很少用驚嘆號", span: [bang, bang + 1], severity: "info" });
    const score = Math.max(0.2, 0.84 - vflags.length * 0.13);
    return {
      counts: { chars: counts.chars, links: counts.links, fold: counts.fold },
      flags,
      voice: src.trim()
        ? { score, percentile: Math.round(score * 100 - 14), verdict: score >= 0.7 ? "like" : score >= 0.5 ? "mixed" : "unlike", flags: vflags, copy_leak: { max_ratio: 0.12, post_id: posts[3].id }, metrics: {}, demo: true }
        : null,
    };
  }

  function packet(body) {
    const brief = String((body && body.brief) || "");
    const score = (p) => Array.from(new Set(brief)).filter((c) => p.text.includes(c)).length;
    const picked = posts.slice().sort((a, b) => score(b) - score(a)).slice(0, Math.min(6, (body && body.k) || 4));
    return {
      exemplars: picked.map((p, i) => ({ id: p.id, text: p.text, why: i === 0 ? "主題最接近" : i === 1 ? "長度和格式相近" : "近期、風格相近", created_at: p.created_at, format: p.format })),
      card: voice.card,
      never: voice.never,
      learned: voice.learned,
      confidence: "medium",
      markdown: "",
    };
  }

  // --- virtual audience (everything below is invented) ----------------------------------------------
  const roster = [
    { id: "builder", name: "想照著做的新手", who: "剛開始經營個人帳號，想要能直接照做的步驟。", basis: "data", weight: 0.24, weight_basis: "evidence_share",
      stop_triggers: ["標題裡有具體的數字或步驟", "一看就知道做完能得到什麼"], comment_triggers: ["某一步講得太快", "想知道工具細節"], save_forward_triggers: ["可以直接照抄的清單"], scroll_triggers: ["只有觀點，沒有做法"],
      evidence_bar: "要有一個可以今天就試的做法", typical_comments: [{ utterance_id: "demo:c1", text: "這個流程可以再拆細一點嗎？" }, { utterance_id: "demo:c2", text: "請問第一步要用什麼工具？" }], evidence: { labels: ["teach_me"], n_comments: 14, posts: ["demo_2", "demo_8", "demo_11", "demo_20", "demo_24"], share: 0.3 } },
    { id: "skeptic", name: "要證據的老手", who: "做了很多年，對一般性的建議很容易懷疑。", basis: "data", weight: 0.18, weight_basis: "evidence_share",
      stop_triggers: ["跟常識相反的主張"], comment_triggers: ["沒有說明資料來源", "把個案講成通則"], save_forward_triggers: [], scroll_triggers: ["口號式的結論"],
      evidence_bar: "要看到數字或實際的例子", typical_comments: [{ utterance_id: "demo:c3", text: "這是你自己的數據嗎？樣本有多少？" }], evidence: { labels: ["skepticism", "counterexample"], n_comments: 9, posts: ["demo_5", "demo_19", "demo_26"], share: 0.2 } },
    { id: "peer", name: "同行共鳴者", who: "同樣一個人做事的人，看到熟悉的處境會想接話。", basis: "data", weight: 0.16, weight_basis: "evidence_share",
      stop_triggers: ["講到一個人工作的真實煩惱"], comment_triggers: ["自己也有類似經驗"], save_forward_triggers: ["講出他說不出口的話"], scroll_triggers: ["太像在賣東西"],
      evidence_bar: "要像一個真的人在說話", typical_comments: [{ utterance_id: "demo:c4", text: "我也是這樣，上個月才刪掉一半的待辦。" }, { utterance_id: "demo:c5", text: "這句太真實了" }], evidence: { labels: ["agreement", "case_addition"], n_comments: 12, posts: ["demo_3", "demo_9", "demo_12", "demo_15"], share: 0.26 } },
    { id: "thanker", name: "默默感謝的人", who: "不常留言，但看完會留一句謝謝。", basis: "data", weight: 0.08, weight_basis: "evidence_share",
      stop_triggers: ["語氣溫和、不說教"], comment_triggers: [], save_forward_triggers: ["有幫到他的一句話"], scroll_triggers: ["太長太雜"],
      evidence_bar: "要覺得被理解", typical_comments: [{ utterance_id: "demo:c6", text: "謝謝你把這件事說得不可怕。" }], evidence: { labels: ["thanks"], n_comments: 6, posts: ["demo_29"], share: 0.13 } },
    { id: "friend", name: "我的老客戶", who: "你自己加的：認識你、會用你的標準看這篇。", basis: "user", weight: 0.12, weight_basis: "user",
      stop_triggers: ["有提到他做過的案子"], comment_triggers: [], save_forward_triggers: [], scroll_triggers: ["太多術語"], evidence_bar: "要和他的工作有關", typical_comments: [], evidence: { labels: [], n_comments: 0, posts: [] } },
    { id: "cold_start_stranger", name: "路過的陌生人", who: "從沒看過這個帳號，在動態裡剛好滑到。", basis: "inferred", weight: 0.1, weight_basis: "inferred_prior",
      stop_triggers: ["第一行就有結果或衝突，不需要背景"], comment_triggers: [], save_forward_triggers: [], scroll_triggers: ["要認識作者才看得懂", "鋪陳太久"], evidence_bar: "只看開頭，不欠作者任何耐心", typical_comments: [], evidence: { labels: [], n_comments: 0, posts: [] } },
    { id: "silent_saver", name: "默默收藏的人", who: "讀到最後，收藏或轉給同事，但不留言。", basis: "inferred", weight: 0.09, weight_basis: "inferred_prior",
      stop_triggers: ["有可以留著用的方法或清單"], comment_triggers: [], save_forward_triggers: ["可重複使用的步驟"], scroll_triggers: ["純觀點"], evidence_bar: "要有具體到能日後再用的東西", typical_comments: [], evidence: { labels: [], n_comments: 0, posts: [] } },
  ];
  const demoResult = {
    hook_gate: [
      { agent_id: "cold_start_stranger", stop: "yes", reason: "第一句就說出一個具體的做法，不用認識作者。", friction: "沒有數字，說服力普通" },
      { agent_id: "builder", stop: "yes", reason: "看起來能直接照做。", friction: "" },
      { agent_id: "skeptic", stop: "no", reason: "開頭是主張，沒有任何佐證。", friction: "像口號" },
      { agent_id: "peer", stop: "yes", reason: "一個人工作的處境，很熟悉。", friction: "" },
    ],
    agents: [
      { agent_id: "builder", abstain: false, stop: "yes", read_through: "yes", comment: "maybe", save_forward: "yes", first_reaction: "覺得可以直接試試看。", positive: "步驟很少，今天就能做。", negative: "沒說第一步用什麼工具。", change: "補上一個具體的工具或範例。" },
      { agent_id: "skeptic", abstain: false, stop: "no", read_through: "maybe", comment: "yes", save_forward: "no", first_reaction: "又是一個靠感覺的建議。", positive: "結論夠短，不囉嗦。", negative: "沒有任何數字或自己的案例支持。", change: "加上你實際做了幾週、結果怎麼變。" },
      { agent_id: "peer", abstain: false, stop: "yes", read_through: "yes", comment: "yes", save_forward: "maybe", first_reaction: "這就是我每天的狀況。", positive: "語氣像朋友，不說教。", negative: "結尾太快，沒有留下可以接話的問題。", change: "最後問一句：你的待辦現在有幾項？" },
      { agent_id: "thanker", abstain: false, stop: "maybe", read_through: "yes", comment: "no", save_forward: "maybe", first_reaction: "讀起來很舒服。", positive: "不會讓人有壓力。", negative: "太短，沒有可以記住的一句話。", change: "把最重要的一句獨立成行。" },
      { agent_id: "friend", abstain: true, abstain_reason: "這篇跟我無關：沒有提到我做過的案子。" },
      { agent_id: "silent_saver", abstain: false, stop: "maybe", read_through: "yes", comment: "no", save_forward: "yes", first_reaction: "可以存下來提醒自己。", positive: "規則簡單，容易記。", negative: "沒有編號或清單，日後不好找。", change: "把做法編成三個步驟。" },
      { agent_id: "cold_start_stranger", abstain: false, stop: "yes", read_through: "maybe", comment: "no", save_forward: "no", first_reaction: "還不錯，但我不知道這是誰。", positive: "開頭直接。", negative: "後半段需要認識作者才有感覺。", change: "多一句交代這個做法的來由。" },
    ],
    discourse: { type: "共鳴", why: "處境熟悉，會有人接「我也是」，但沒有爭議點，不太會吵起來。" },
    tiers: { stop: "mid", depth: "high", discourse: "mid", spread: "mid", fatigue_risk: "low", ai_slop_risk: "low" },
    verdict: "中高機率",
    counterfactuals: [
      { intervention: "第一句加上實際天數與結果", moves_tiers: { stop: "high" }, wins_agents: ["skeptic", "cold_start_stranger"] },
      { intervention: "結尾加一個可以回答的問題", moves_tiers: { discourse: "high" }, wins_agents: ["peer"] },
      { intervention: "把做法編成三個步驟", moves_tiers: { spread: "high", depth: "high" }, wins_agents: ["silent_saver", "builder"] },
    ],
    best_fix: "在第一句放進你實際做過的天數和結果，讓持懷疑態度的人也願意停下來。",
    three_edits: ["第一句加上「做了 30 天」之類的具體數字", "最重要的一句獨立成行", "結尾問一個讀者可以直接回答的問題"],
    confidence: "Directional",
    inference_notes: ["各觀眾對開頭的反應是依名單推測，沒有親眼看到。", "「默默收藏」的比例來自互動形狀，不是留言。"],
  };
  const demoRun = (id, ago, verdict, baseTier, review) => ({
    run_id: id, ts: iso(-ago), draft_text: TEXTS[ago % TEXTS.length], simulation: true,
    baseline_call: { tier: baseTier, n: 5, median_rel_views: baseTier === "high" ? 1.3 : baseTier === "low" ? 0.7 : 1.02, cutoffs: { low_below: 0.85, high_above: 1.15 }, basis: "median relative views of the nearest neighbours" },
    brief_summary: { confidence: "Directional", caps: [], neighbor_ids: [], fatigue_max_text_cosine: 0.22, baseline_n: 30 },
    result: { ...demoResult, verdict }, review,
  });
  const runsAll = [
    demoRun("demo-run-1", 30, "中高機率", "mid", { status: "scored", post_id: "demo_30", predicted_tier: "high", actual_tier: "mid", baseline_tier: "mid", rel_views: 1.04, error_type: "agent_overestimated" }),
    demoRun("demo-run-2", 120, "安全文", "mid", { status: "scored", post_id: "demo_24", predicted_tier: "mid", actual_tier: "mid", baseline_tier: "mid", rel_views: 0.97, error_type: "none" }),
    demoRun("demo-run-3", 260, "暫時不要發", "low", { status: "scored", post_id: "demo_12", predicted_tier: "low", actual_tier: "low", baseline_tier: "mid", rel_views: 0.62, error_type: "none" }),
    demoRun("demo-run-4", 3, "安全文", "high", { status: "pending", post_id: "demo_33", predicted_tier: "mid", actual_tier: null, baseline_tier: "high", rel_views: null, error_type: null }),
  ];
  const audienceGet = () => ({
    has_tracker: true,
    coverage: { reader_comments: 46, handles: 31, posts_total: posts.length, posts_with_reader_text: 14, share_posts_with_reader_text: 0.16, by_source: { my_replies: 46, comments: 0 }, author_own_excluded: 5, confidence: "Usable", labelled: 46 },
    labels: { labelled: 46, total: 46, pending: 0, stale: 0, counts: { teach_me: 14, agreement: 9, skepticism: 6, thanks: 6, case_addition: 3, counterexample: 3, other: 5 },
      mix_overall: { n_comments: 46, n_labelled: 46, counts: {}, share: { teach_me: 0.304, agreement: 0.196, skepticism: 0.13, thanks: 0.13, other: 0.109, case_addition: 0.065, counterexample: 0.065 } },
      mix_by_topic: [
        { topic: "一人工作室", posts: 6, n_comments: 19, n_labelled: 19, share: { teach_me: 0.42, agreement: 0.21, skepticism: 0.16 } },
        { topic: "寫作習慣", posts: 5, n_comments: 14, n_labelled: 14, share: { agreement: 0.36, teach_me: 0.29, thanks: 0.21 } },
        { topic: "數據與回顧", posts: 3, n_comments: 7, n_labelled: 7, share: { skepticism: 0.43, teach_me: 0.29, other: 0.14 } },
      ], custom_labels: [] },
    agents: roster, agents_updated_at: iso(-72), labelled_at_build: 46,
    shapes: { distribution: { balanced: 31, reply_heavy: 12, share_heavy: 14, fan_only: 9, view_only: 5, unknown: 8 }, measurable_posts: 71, silent_save_posts: 8 },
    runs: runsAll.map((r) => ({ run_id: r.run_id, ts: r.ts, excerpt: r.draft_text.replace(/\s+/g, " ").slice(0, 60), verdict: r.result.verdict, tiers: r.result.tiers, discourse: r.result.discourse.type, confidence: r.result.confidence, baseline_call: r.baseline_call, simulation: true, review: r.review })),
    runs_total: runsAll.length,
    review: { runs: 4, paired: 4, scored: 3, tercile_accuracy: { k: 2, n: 3, p: 0.6667, lo: 0.2077, hi: 0.9385 }, baseline_accuracy: { k: 1, n: 3, p: 0.3333, lo: 0.0615, hi: 0.7923 }, error_types: { none: 2, agent_overestimated: 1 }, note: "sample" },
    loo: { ok: true, n: 24, problems: [], chance_tercile: 0.333,
      tercile_accuracy: { agents: { k: 11, n: 24, p: 0.4583, lo: 0.2792, hi: 0.6487 }, nearest_neighbour: { k: 10, n: 24, p: 0.4167, lo: 0.2442, hi: 0.6112 }, account_median: { k: 8, n: 24, p: 0.3333, lo: 0.1798, hi: 0.5329 } },
      pairwise_ranking_accuracy: { agents: { k: 160, n: 276, p: 0.58, lo: 0.52, hi: 0.64 }, nearest_neighbour: { k: 152, n: 276, p: 0.55, lo: 0.49, hi: 0.61 } },
      conclusion: "No demonstrated advantage over the nearest-neighbour baseline: agents 46% [28%-65%] vs baseline 42% [24%-61%] (intervals overlap, n=24); do not trust the agents' call over the baseline yet." },
    skill_file: "skills/audience/SKILL.md",
  });
  function audienceBrief(body) {
    const text = String((body && body.text) || "");
    const score = (p) => Array.from(new Set(text)).filter((c) => c.trim() && p.text.includes(c)).length;
    const views = posts.map((p) => p.metrics.views).sort((a, b) => a - b);
    const med = views[Math.floor(views.length / 2)] || 1;
    const nn = posts.slice().sort((a, b) => score(b) - score(a)).slice(0, 5).map((p) => ({ id: p.id, date: p.created_at.slice(0, 10), excerpt: p.text.replace(/\s+/g, " ").slice(0, 40), format: p.format, similarity: Math.min(0.92, 0.2 + score(p) / Math.max(20, text.length)), has_metrics: true, views: p.metrics.views, rel_views: Math.round((p.metrics.views / med) * 100) / 100, shape: "balanced" }));
    const rels = nn.map((x) => x.rel_views).sort((a, b) => a - b);
    const m = rels[2];
    const tier = m >= 1.15 ? "high" : m <= 0.85 ? "low" : "mid";
    const hasNumber = /\d|[？?]|「/.test(text.slice(0, 60));
    return {
      draft: { hash: "demo", hook: { first_60: text.slice(0, 60) }, features: {}, topics: [] }, visible_posts: posts.length, baseline: { n: 30, median_views: med },
      nearest_neighbors: nn, top_quartile_analogs: [], recent_fatigue_set: { posts: posts.slice(-10), max_text_cosine: 0.31, n_similar: 0, threshold: 0.5 },
      reader_comment_mix: { pooled: { n_comments: 12, n_labelled: 12, counts: {}, share: {} }, per_post: {} },
      baseline_call: { tier, n: 5, median_rel_views: m, cutoffs: { low_below: 0.85, high_above: 1.15 } },
      caps: hasNumber ? [] : [{ rule: "C_STOP_NO_CONCRETE_HOOK", dimension: "stop", max: "mid", reason: "no concrete hook" }],
      caps_lifted_by_data: [], risk_floors: {}, confidence: { tier: "Directional", reasons: [] }, notes: [],
    };
  }

  const status = () => ({
    version: "3.0.0 (sample)",
    data_root: "(sample)",
    tracker: { found: true, posts: posts.length, last_updated: iso(-9), hash: "demo", handle: "sample_account" },
    voice: { built: true, stale: false, posts_used: voice.registers.reduce((a, r) => a + r.n, 0) },
    agents,
    default_agent: "claude",
    sync: { state: "idle", finished_at: iso(-9) },
  });

  async function request(method, rawPath, body) {
    await new Promise((r) => setTimeout(r, 60));
    const path = rawPath.split("?")[0];
    const key = `${method} ${path}`;
    switch (key) {
      case "GET /api/status": return status();
      case "GET /api/tracker": return { posts, account: { handle: "sample_account" }, last_updated: iso(-9) };
      case "GET /api/workspace": return JSON.parse(JSON.stringify(workspace));
      case "GET /api/voice": return JSON.parse(JSON.stringify(voice));
      case "GET /api/agents": return { agents, default_agent: "claude" };
      case "GET /api/tasks": return { tasks: [] };
      case "GET /api/threads/sync": return { state: "idle", finished_at: iso(-9) };
      case "POST /api/check": return check(body && body.text);
      case "POST /api/voice/packet": return packet(body);
      case "GET /api/audience": return audienceGet();
      case "POST /api/audience/brief": return audienceBrief(body);
      default: {
        const run = key.match(/^GET \/api\/audience\/runs\/(.+)$/);
        if (run) {
          const found = runsAll.find((r) => r.run_id === decodeURIComponent(run[1]));
          if (found) return JSON.parse(JSON.stringify(found));
        }
        const e = new Error("Not available in sample mode");
        e.code = "demo_unavailable";
        e.status = 404;
        throw e;
      }
    }
  }

  window.AKBDemo = { request };
})();
