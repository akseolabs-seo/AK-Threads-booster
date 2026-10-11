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
      default: {
        const e = new Error("Not available in sample mode");
        e.code = "demo_unavailable";
        e.status = 404;
        throw e;
      }
    }
  }

  window.AKBDemo = { request };
})();
