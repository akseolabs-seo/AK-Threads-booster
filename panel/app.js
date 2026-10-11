const sampleTracker = {
  posts: [
    { id: "demo-01", text: "很多人以為內容做得越多，流量就會自然增加。\n\n真正拉開差距的，是你有沒有累積一套能被讀者認出的判斷方式。", created_at: "2026-04-02T09:15:00+08:00", content_type: "opinion", topics: ["內容策略", "個人品牌"], metrics: { views: 18400, likes: 612, replies: 88, reposts: 24, shares: 57 } },
    { id: "demo-02", text: "一篇文章沒有爆，不代表題目不對。\n\n先拆開看：讀者有沒有停下來、看完之後有沒有理由回覆、觀點能不能轉述給別人。", created_at: "2026-04-10T14:20:00+08:00", content_type: "analysis", topics: ["Threads", "內容分析"], metrics: { views: 24600, likes: 930, replies: 112, reposts: 45, shares: 83 } },
    { id: "demo-03", text: "我把過去三個月的貼文重新整理後，發現觀看最高的不是資訊最多的那篇，而是讓讀者立刻想起自己經驗的那篇。", created_at: "2026-04-18T19:30:00+08:00", content_type: "data-insight", topics: ["數據洞察", "讀者心理"], metrics: { views: 12900, likes: 381, replies: 61, reposts: 16, shares: 34 } },
    { id: "demo-04", text: "AI 味不是用了哪些詞，而是每一句都太正確、太完整、沒有一個真實的人會留下的摩擦。", created_at: "2026-04-25T11:40:00+08:00", content_type: "anti-ai", topics: ["AI內容", "寫作"], metrics: { views: 20100, likes: 714, replies: 96, reposts: 31, shares: 69 } },
    { id: "demo-05", text: "今天不談演算法，只談一件很實際的事：如果你的開頭拿掉名字後誰都能說，那個開頭就還不是你的。", created_at: "2026-05-03T08:10:00+08:00", content_type: "tutorial", topics: ["Hook", "Brand Voice"], metrics: { views: 15800, likes: 502, replies: 72, reposts: 18, shares: 48 } },
    { id: "demo-06", text: "我曾經連續寫了二十篇自己覺得很有料的內容，結果讀者只記得其中一句。後來才懂，記得住比塞得滿更重要。", created_at: "2026-05-11T21:00:00+08:00", content_type: "story", topics: ["創作經驗", "記憶點"], metrics: { views: 28700, likes: 1088, replies: 145, reposts: 52, shares: 102 } },
    { id: "demo-07", text: "如果下一篇不知道寫什麼，不要再看空白頁。去看留言裡讀者追問了什麼，那是已經付過注意力的題目。", created_at: "2026-05-19T10:30:00+08:00", content_type: "tutorial", topics: ["選題", "留言"], metrics: { views: 17600, likes: 584, replies: 104, reposts: 22, shares: 61 } },
    { id: "demo-08", text: "數據不是拿來證明自己很厲害，是拿來否定自己最捨不得放下的假設。", created_at: "2026-05-27T16:50:00+08:00", content_type: "opinion", topics: ["數據思維", "判斷"], metrics: { views: 22100, likes: 846, replies: 127, reposts: 39, shares: 79 } },
  ],
};

const fallbackActions = {
  topics: { label: "找下一個題目", description: "從歷史貼文與留言找出下一個值得發的方向。", placeholder: "可選：想避開或優先的主題", requires_input: false, route: "/topics" },
  draft: { label: "起草新貼文", description: "依你的 Brand Voice 與資料，把題目寫成可編輯初稿。", placeholder: "輸入主題、觀點或想講的故事", requires_input: true, route: "/draft" },
  analyze: { label: "發文前檢查", description: "保留原稿，找出紅線、卡點與最高價值的修改。", placeholder: "貼上準備發布的完整貼文", requires_input: true, route: "/analyze" },
  predict: { label: "預估 24 小時表現", description: "用歷史相似貼文建立合理區間，不做爆文保證。", placeholder: "貼上準備發布的完整貼文", requires_input: true, route: "/predict" },
  audience: { label: "虛擬群眾預檢", description: "用真實留言反應分布檢查貼文，不生成假留言。", placeholder: "貼上準備發布的完整貼文", requires_input: true, route: "/analyze" },
  review: { label: "回顧貼文（預覽）", description: "先產生復盤建議；不直接改動 tracker。", placeholder: "輸入貼文 ID、實際觀看／互動數與觀察", requires_input: true, route: "/review" },
};

const icons = { topics: "⌁", draft: "✎", analyze: "◎", predict: "↗", audience: "◉", review: "↻" };
const stateLabels = { queued: "排隊中", running: "執行中", completed: "已完成", failed: "失敗", cancelled: "已取消" };
const sourceLabels = {
  tracker: "Threads Tracker",
  "brand_voice.md": "Brand Voice",
  "style_guide.md": "寫作風格",
  "posts_by_date.md": "日期索引",
  "posts_by_topic.md": "主題索引",
  "comments.md": "留言記錄",
  "next_move_queue.md": "下一步佇列",
  "account_state.md": "帳號狀態",
};

const liveTranslationCacheKey = "ak-threads-live-translations-v1";

function loadLiveTranslationCache() {
  try {
    const parsed = JSON.parse(localStorage.getItem(liveTranslationCacheKey) || "{}");
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function saveLiveTranslationCache(translations) {
  try {
    const trimmed = Object.fromEntries(Object.entries(translations).slice(-200));
    localStorage.setItem(liveTranslationCacheKey, JSON.stringify(trimmed));
  } catch {
    // Browser storage is optional; the current session still keeps translations.
  }
}

const state = {
  tracker: sampleTracker,
  isSample: true,
  manifest: null,
  capabilities: { available: false, actions: fallbackActions, cli: "codex" },
  onboarding: null,
  audience: { lenses: [] },
  threadsSync: { status: "idle" },
  inspirationStatus: { status: "paused", topics: [] },
  ideas: [],
  liveInspiration: { sources: [], errors: [], fetched_at: "", boundary: "" },
  liveIdeasLoading: false,
  liveTranslations: loadLiveTranslationCache(),
  translationTaskId: null,
  translationLoading: false,
  topicLock: [],
  topicLockTouched: false,
  globalProvider: "auto",
  selectedProvider: "auto",
  selectedModel: "",
  tokenMode: "low",
  audienceProvider: "auto",
  audienceModel: "",
  audienceTaskId: null,
  audienceTab: "validate",
  tasks: [],
  selectedTaskId: null,
  selectedAction: "topics",
  selectedPostId: "demo-08",
  period: "all",
  search: "",
  sort: "date",
  pollTimer: null,
};

const el = {};
document.querySelectorAll("[id]").forEach((node) => { el[node.id] = node; });

const pageTitles = {
  overview: "總覽",
  studio: "創作工作室",
  inspiration: "題材雷達",
  audience: "虛擬群眾",
  tasks: "任務中心",
  library: "內容庫",
  insights: "數據洞察",
  sources: "連線中心",
  settings: "系統設定",
};

function currentRoute() {
  const raw = location.hash.replace(/^#\/?/, "") || "overview";
  const [page, subpage] = raw.split("/");
  return {
    page: Object.hasOwn(pageTitles, page) ? page : "overview",
    subpage: page === "audience" && ["validate", "personas", "history"].includes(subpage)
      ? subpage
      : (page === "audience" ? "validate" : ""),
  };
}

function cleanAccountName(value) {
  return String(value || "").trim().replace(/^@+/, "").slice(0, 80);
}

function preferredAccountName() {
  const configured = cleanAccountName(state.onboarding?.config?.account_handle);
  if (configured) return configured;
  const trackerHandle = cleanAccountName(state.tracker?.account?.handle);
  return trackerHandle || "創作者";
}

function renderGreeting() {
  el.greetingName.textContent = preferredAccountName();
}

function verifyOfficialAttribution() {
  const footer = document.querySelector('[data-official-attribution="akseo-labs-v1"]');
  const logo = footer?.querySelector('img[src="./assets/akseo-labs-logo.svg"]');
  const serviceLink = footer?.querySelector('a[href="https://akseolabs.com/services"]');
  const valid = Boolean(footer && logo && serviceLink);
  document.body.classList.toggle("unofficial-build", !valid);
  let notice = document.getElementById("attributionIntegrityNotice");
  if (!valid && !notice) {
    notice = document.createElement("aside");
    notice.id = "attributionIntegrityNotice";
    notice.className = "integrity-notice";
    notice.setAttribute("role", "status");
    notice.textContent = "AKSEO Labs 官方署名已被修改；目前是非官方修改版。核心功能仍可正常使用。";
    document.body.appendChild(notice);
  } else if (valid && notice) {
    notice.remove();
  }
  return valid;
}

function navigate(page, subpage = "") {
  const target = `#${page}${subpage ? `/${subpage}` : ""}`;
  if (location.hash === target) renderRoute();
  else location.hash = target;
}

function renderRoute() {
  const route = currentRoute();
  document.querySelectorAll(".view-section").forEach((section) => {
    const active = section.id === route.page;
    section.classList.toggle("is-current", active);
    section.hidden = !active;
    section.setAttribute("aria-hidden", String(!active));
  });
  document.querySelectorAll(".nav-link").forEach((link) => {
    const active = link.dataset.section === route.page;
    link.classList.toggle("is-active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  el.pageName.textContent = pageTitles[route.page];
  document.title = `${pageTitles[route.page]} · AK Threads OS`;
  el.sidebar.classList.remove("is-open");
  if (route.page === "audience") switchAudienceTab(route.subpage || "validate", false);
  window.scrollTo({ top: 0, behavior: "instant" });
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" })[char]);
}

function renderMarkdownInline(value) {
  let safe = escapeHtml(value);
  safe = safe.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_match, label, encodedUrl) => {
    const url = safeExternalUrl(encodedUrl.replaceAll("&amp;", "&"));
    return url === "#"
      ? label
      : `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
  });
  safe = safe.replace(/`([^`]+)`/g, "<code>$1</code>");
  safe = safe.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  return safe;
}

function renderMarkdown(value) {
  const lines = String(value || "").replace(/\r\n?/g, "\n").split("\n");
  const html = [];
  let listType = "";
  let inCode = false;
  let codeLines = [];
  const closeList = () => {
    if (!listType) return;
    html.push(`</${listType}>`);
    listType = "";
  };
  lines.forEach((line) => {
    if (/^\s*```/.test(line)) {
      closeList();
      if (inCode) {
        html.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
        codeLines = [];
        inCode = false;
      } else {
        inCode = true;
      }
      return;
    }
    if (inCode) {
      codeLines.push(line);
      return;
    }
    if (!line.trim()) {
      closeList();
      return;
    }
    const heading = line.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      closeList();
      const level = Math.min(4, heading[1].length + 1);
      html.push(`<h${level}>${renderMarkdownInline(heading[2])}</h${level}>`);
      return;
    }
    const unordered = line.match(/^\s*[-*+]\s+(.+)$/);
    const ordered = line.match(/^\s*\d+[.)]\s+(.+)$/);
    if (unordered || ordered) {
      const nextType = unordered ? "ul" : "ol";
      if (listType && listType !== nextType) closeList();
      if (!listType) {
        listType = nextType;
        html.push(`<${listType}>`);
      }
      html.push(`<li>${renderMarkdownInline((unordered || ordered)[1])}</li>`);
      return;
    }
    closeList();
    const quote = line.match(/^\s*>\s?(.+)$/);
    if (quote) {
      html.push(`<blockquote>${renderMarkdownInline(quote[1])}</blockquote>`);
      return;
    }
    if (/^\s*([-*_])\1\1+\s*$/.test(line)) {
      html.push("<hr>");
      return;
    }
    html.push(`<p>${renderMarkdownInline(line)}</p>`);
  });
  closeList();
  if (inCode) html.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
  return html.join("");
}

function metrics(post) {
  const raw = post.metrics || {};
  return {
    views: Number(raw.views ?? post.views ?? 0) || 0,
    likes: Number(raw.likes ?? post.likes ?? 0) || 0,
    replies: Number(raw.replies ?? post.replies ?? 0) || 0,
    reposts: Number(raw.reposts ?? post.reposts ?? 0) || 0,
    shares: Number(raw.shares ?? post.shares ?? 0) || 0,
  };
}

function normalizePosts(tracker) {
  const rawPosts = tracker?.posts || [];
  const posts = Array.isArray(rawPosts)
    ? rawPosts
    : (rawPosts && typeof rawPosts === "object" ? Object.values(rawPosts) : []);
  return posts.filter(Boolean).map((post, index) => ({
    ...post,
    id: String(post.id || `post-${index + 1}`),
    text: String(post.text || post.content || post.caption || ""),
    topics: Array.isArray(post.topics) ? post.topics.map(String) : [],
    content_type: String(post.content_type || "未分類"),
    created_at: post.created_at || post.timestamp || post.date || "",
    _metrics: metrics(post),
  }));
}

function compactNumber(value) {
  const number = Number(value || 0);
  return new Intl.NumberFormat("zh-Hant", { notation: number >= 10000 ? "compact" : "standard", maximumFractionDigits: 1 }).format(number);
}

function fullNumber(value) {
  return new Intl.NumberFormat("zh-Hant").format(Math.round(Number(value || 0)));
}

function median(values) {
  const clean = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!clean.length) return 0;
  const middle = Math.floor(clean.length / 2);
  return clean.length % 2 ? clean[middle] : (clean[middle - 1] + clean[middle]) / 2;
}

function visibleCharacterCount(text) {
  return (String(text).match(/[\p{L}\p{N}]/gu) || []).length;
}

function engagement(post) {
  const m = post._metrics;
  return m.likes + m.replies + m.reposts + m.shares;
}

function selectedPosts() {
  const posts = normalizePosts(state.tracker);
  if (state.period === "all" || !posts.length) return posts;
  const dates = posts.map((post) => new Date(post.created_at).getTime()).filter(Number.isFinite);
  const anchor = dates.length ? Math.max(...dates) : Date.now();
  const cutoff = anchor - Number(state.period) * 86400000;
  return posts.filter((post) => new Date(post.created_at).getTime() >= cutoff);
}

function svgSpark(values, color = "#00e599") {
  if (!values.length) return "";
  const max = Math.max(...values, 1);
  const min = Math.min(...values, 0);
  const span = Math.max(max - min, 1);
  const points = values.map((value, index) => {
    const x = values.length === 1 ? 50 : (index / (values.length - 1)) * 100;
    const y = 24 - ((value - min) / span) * 20;
    return `${x},${y}`;
  }).join(" ");
  return `<svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points="${points}" fill="none" stroke="${color}" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`;
}

function renderMetrics(posts) {
  const totals = posts.reduce((acc, post) => {
    acc.views += post._metrics.views;
    acc.engagements += engagement(post);
    acc.chars += visibleCharacterCount(post.text);
    return acc;
  }, { views: 0, engagements: 0, chars: 0 });
  const viewSeries = posts.map((post) => post._metrics.views);
  const engagementSeries = posts.map(engagement);
  const charSeries = posts.map((post) => visibleCharacterCount(post.text));
  el.metricPosts.textContent = fullNumber(posts.length);
  el.metricViews.textContent = compactNumber(totals.views);
  el.metricEngagements.textContent = compactNumber(totals.engagements);
  el.metricChars.textContent = compactNumber(totals.chars);
  el.metricPostsSub.textContent = posts.length < 10 ? "少於 10 篇，歷史判斷仍有限" : `平均每篇 ${fullNumber(totals.views / Math.max(posts.length, 1))} 次觀看`;
  el.metricViewsSub.textContent = `中位數 ${fullNumber(median(viewSeries))} / 篇`;
  el.metricEngagementsSub.textContent = totals.views ? `互動／觀看 ${(totals.engagements / totals.views * 100).toFixed(1)}%` : "尚無觀看資料";
  el.metricCharsSub.textContent = `平均每篇 ${fullNumber(totals.chars / Math.max(posts.length, 1))} 字`;
  el.sparkPosts.innerHTML = svgSpark(posts.map((_, index) => index + 1));
  el.sparkViews.innerHTML = svgSpark(viewSeries);
  el.sparkEngagements.innerHTML = svgSpark(engagementSeries, "#9d72ff");
  el.sparkChars.innerHTML = svgSpark(charSeries, "#9d72ff");
  el.accountNarrative.textContent = state.isSample
    ? "目前顯示示範資料；匯入 tracker 後，所有指標會切換成你的真實累積。"
    : `已讀取 ${posts.length} 篇貼文，所有數字都直接由 tracker 聚合。`;
}

function renderGrowth(posts) {
  const ordered = [...posts].sort((a, b) => new Date(a.created_at) - new Date(b.created_at));
  let cumulative = 0;
  const points = ordered.map((post) => ({ label: post.created_at, value: cumulative += post._metrics.views }));
  if (!points.length) {
    el.growthChart.innerHTML = '<div class="empty-copy">目前沒有可繪製的資料</div>';
    el.growthSummary.innerHTML = "";
    return;
  }
  const width = 760;
  const height = 220;
  const max = Math.max(...points.map((point) => point.value), 1);
  const coords = points.map((point, index) => ({
    x: points.length === 1 ? width / 2 : 28 + index / (points.length - 1) * (width - 56),
    y: height - 28 - point.value / max * (height - 56),
  }));
  const line = coords.map((point) => `${point.x},${point.y}`).join(" ");
  const area = `28,${height - 28} ${line} ${width - 28},${height - 28}`;
  const grids = [0, .25, .5, .75, 1].map((ratio) => {
    const y = 18 + ratio * (height - 46);
    const label = compactNumber(max * (1 - ratio));
    return `<line class="grid-line" x1="28" y1="${y}" x2="${width - 28}" y2="${y}"/><text class="axis-label" x="0" y="${y + 3}">${label}</text>`;
  }).join("");
  const dots = coords.map((point) => `<circle class="chart-dot" cx="${point.x}" cy="${point.y}" r="3"/>`).join("");
  el.growthChart.innerHTML = `<svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="累積瀏覽量">
    <defs><linearGradient id="areaGradient" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#00e599" stop-opacity=".22"/><stop offset="1" stop-color="#00e599" stop-opacity="0"/></linearGradient></defs>
    ${grids}<polygon class="area-fill" points="${area}"/><polyline class="chart-line" points="${line}"/>${dots}
  </svg>`;
  const recent = ordered.slice(-Math.min(5, ordered.length));
  const earlier = ordered.slice(-Math.min(10, ordered.length), -Math.min(5, ordered.length));
  const recentMedian = median(recent.map((post) => post._metrics.views));
  const earlierMedian = median(earlier.map((post) => post._metrics.views));
  const delta = earlierMedian ? (recentMedian - earlierMedian) / earlierMedian * 100 : 0;
  el.growthSummary.innerHTML = `<span>最新 ${recent.length} 篇中位數 <strong>${fullNumber(recentMedian)}</strong></span><span>${earlier.length ? `相較前期 ${delta >= 0 ? "+" : ""}${delta.toFixed(1)}%` : "需要更多歷史資料"}</span>`;
}

function renderNextAction(posts) {
  if (posts.length < 10) {
    el.nextAction.innerHTML = `<div class="action-number">01</div><h4 class="next-action-title">先補齊歷史資料</h4><p class="next-action-copy">目前只有 ${posts.length} 篇可分析。先同步或匯入更多貼文，Agent 才能建立可靠的相似貼文與主題判斷。</p>`;
    return;
  }
  const recent = posts.slice(-5);
  const baseline = median(posts.map((post) => post._metrics.views));
  const recentMedian = median(recent.map((post) => post._metrics.views));
  const action = recentMedian < baseline
    ? ["找出最近五篇的共同卡點", "近期觀看中位數低於帳號基準，先做分析再加量，比盲目提高發文頻率更有價值。"]
    : ["把正在上升的訊號變成下一題", "近期表現高於帳號基準，現在適合從留言與高表現主題延伸，而不是立刻換跑道。"];
  el.nextAction.innerHTML = `<div class="action-number">01</div><h4 class="next-action-title">${action[0]}</h4><p class="next-action-copy">${action[1]}</p>`;
}

function renderBookStory(posts) {
  const chars = posts.reduce((sum, post) => sum + visibleCharacterCount(post.text), 0);
  const pages = chars ? Math.ceil(chars / 500) : 0;
  const books = pages / 300;
  const heightCm = books * 2;
  const comparisons = [
    { max: .2, unit: "張信用卡厚度", size: .076 },
    { max: 20, unit: "枝鉛筆", size: 19 },
    { max: 170, unit: "位成年人", size: 170 },
    { max: 50800, unit: "座台北 101", size: 50800 },
  ];
  const comparison = comparisons.find((item) => heightCm <= item.max) || comparisons.at(-1);
  const ratio = heightCm / comparison.size;
  el.bookPages.textContent = fullNumber(pages);
  el.bookCount.textContent = books < 1 ? books.toFixed(2) : books.toFixed(1);
  el.bookHeight.textContent = heightCm < 100 ? `${heightCm.toFixed(1)} cm` : `${(heightCm / 100).toFixed(2)} m`;
  el.bookHeadline.textContent = pages
    ? `你的 ${fullNumber(chars)} 字，已經可以排成約 ${fullNumber(pages)} 頁。`
    : "你正在寫一本只有你能寫的書。";
  el.bookStory.textContent = pages
    ? `如果把它們裝訂成 300 頁一本並往上疊，現在約有 ${heightCm.toFixed(1)} 公分，等於 ${ratio.toFixed(ratio < .1 ? 2 : 1)} ${comparison.unit}。`
    : "載入 tracker 後，這裡會把貼文換算成書本與高度里程碑。";
  el.heightLabel.textContent = heightCm < 100 ? `${heightCm.toFixed(1)} cm` : `${(heightCm / 100).toFixed(2)} m`;
  const stackCount = Math.max(1, Math.min(24, Math.ceil(books)));
  el.bookStack.innerHTML = Array.from({ length: stackCount }, () => "<i></i>").join("");
  el.bookStack.style.height = `${Math.max(8, Math.min(210, heightCm * 3))}px`;
}

function renderActionPicker() {
  const actions = state.capabilities.actions || fallbackActions;
  el.actionPicker.innerHTML = Object.entries(actions).map(([key, spec]) => `
    <button class="action-option ${key === state.selectedAction ? "is-active" : ""}" data-action="${escapeHtml(key)}">
      <span>${icons[key] || "✦"}</span>
      <span><strong>${escapeHtml(spec.label)}</strong><small>${escapeHtml(spec.description)}</small></span>
      <em>${escapeHtml(spec.route || `/${key}`)}</em>
    </button>`).join("");
  document.querySelectorAll("[data-action]").forEach((button) => button.addEventListener("click", () => {
    state.selectedAction = button.dataset.action;
    renderActionPicker();
    renderComposer();
  }));
}

function renderComposer() {
  const spec = (state.capabilities.actions || fallbackActions)[state.selectedAction] || fallbackActions.topics;
  el.composerTitle.textContent = spec.label;
  el.composerDescription.textContent = spec.description;
  el.taskInput.placeholder = spec.placeholder || "提供任務內容";
  const available = state.capabilities.available;
  const hasRequiredInput = !spec.requires_input || el.taskInput.value.trim().length > 0;
  el.submitTask.disabled = !available || !hasRequiredInput;
  el.submitTask.title = available ? "" : "請用 panel_server.py 啟動，並確認 Agent CLI 已安裝";
  renderTokenModeControls();
  renderProviderSelect();
}

function renderTokenModeControls() {
  document.querySelectorAll("[data-token-mode]").forEach((button) => {
    const active = button.dataset.tokenMode === state.tokenMode;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  el.tokenModeDescription.textContent = state.tokenMode === "high"
    ? "高 Token：讀取較深歷史與完整知識，適合重要任務。"
    : "低 Token：優先使用 Compiled Memory 快取，快速輸出精簡結果。";
  el.refreshTokenCache.hidden = state.tokenMode !== "low";
}

async function saveTokenMode(mode) {
  if (!["low", "high"].includes(mode) || mode === state.tokenMode) return;
  el.tokenModeNotice.hidden = false;
  el.tokenModeNotice.className = "notice token-mode-notice";
  el.tokenModeNotice.textContent = "正在儲存執行深度…";
  try {
    const config = await fetchJson("/__onboarding/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token_mode: mode }),
    });
    state.tokenMode = config.token_mode === "high" ? "high" : "low";
    if (state.onboarding) state.onboarding.config = config;
    renderTokenModeControls();
    el.tokenModeNotice.className = "notice token-mode-notice success";
    el.tokenModeNotice.textContent = state.tokenMode === "high"
      ? "已切換高 Token；新任務會使用完整深度。"
      : "已切換低 Token；新任務會優先使用快取。";
    toast(state.tokenMode === "high" ? "已開啟高 Token 模式" : "已開啟低 Token 模式");
  } catch (error) {
    el.tokenModeNotice.className = "notice token-mode-notice error";
    el.tokenModeNotice.textContent = `切換失敗：${error.message}`;
    renderTokenModeControls();
  }
}

async function refreshTokenCache() {
  if (state.tokenMode !== "low") return;
  el.refreshTokenCache.disabled = true;
  el.tokenModeNotice.hidden = false;
  el.tokenModeNotice.className = "notice token-mode-notice";
  el.tokenModeNotice.textContent = "正在用最新 tracker 刷新 Compiled Memory…";
  try {
    await fetchJson("/__action/rebuild-compiled", { method: "POST" });
    state.manifest = await fetchJson("/__data/manifest.json");
    renderSources();
    el.tokenModeNotice.className = "notice token-mode-notice success";
    el.tokenModeNotice.textContent = "低 Token 快取已刷新，下一個任務會讀取最新 Compiled Memory。";
    toast("低 Token 快取已刷新");
  } catch (error) {
    el.tokenModeNotice.className = "notice token-mode-notice error";
    el.tokenModeNotice.textContent = `快取刷新失敗：${error.message}`;
  } finally {
    el.refreshTokenCache.disabled = false;
  }
}

function renderProviderSelect() {
  const providers = state.capabilities.providers || [
    { id: state.capabilities.cli || "codex", label: state.capabilities.cli || "Codex", available: state.capabilities.available, status: "ready_strict" },
  ];
  const taskOptions = [
    `<option value="auto">沿用全域（${escapeHtml(state.capabilities.default_provider || "auto")}）</option>`,
    ...providers.map((provider) => `
    <option value="${escapeHtml(provider.id)}" ${provider.available ? "" : "disabled"}>
      ${escapeHtml(provider.label)} · ${provider.available ? "可執行" : provider.status}
    </option>`),
  ].join("");
  el.providerSelect.innerHTML = taskOptions;
  el.audienceProviderSelect.innerHTML = taskOptions;
  el.providerSelect.value = state.selectedProvider;
  el.audienceProviderSelect.value = state.audienceProvider;
  renderModelSelects();
  renderGlobalProviderControls();
}

function providerForChoice(choice) {
  const providerId = choice === "auto" ? state.capabilities.default_provider : choice;
  return (state.capabilities.providers || []).find((provider) => provider.id === providerId) || null;
}

function modelTierLabel(tier) {
  return { economy: "省 Token", balanced: "平衡", premium: "高品質／較高成本" }[tier] || "模型";
}

function renderModelSelects() {
  const renderOne = (select, hint, providerChoice, stateKey) => {
    const provider = providerForChoice(providerChoice);
    const models = provider?.models || [];
    if (!models.length) {
      select.innerHTML = '<option value="">目前 CLI 沒有可讀取的模型</option>';
      select.disabled = true;
      if (hint) hint.textContent = "";
      state[stateKey] = "";
      return;
    }
    select.disabled = false;
    select.innerHTML = models.map((model) => `
      <option value="${escapeHtml(model.id)}">${escapeHtml(model.label)} · ${escapeHtml(modelTierLabel(model.tier))}</option>`).join("");
    const available = new Set(models.map((model) => model.id));
    if (!available.has(state[stateKey])) state[stateKey] = provider.default_model || models[0].id;
    select.value = state[stateKey];
    const selected = models.find((model) => model.id === state[stateKey]);
    if (hint) hint.textContent = selected
      ? `${modelTierLabel(selected.tier)} · ${selected.description || selected.id}`
      : "";
  };
  renderOne(el.modelSelect, el.modelCostHint, state.selectedProvider, "selectedModel");
  renderOne(el.audienceModelSelect, null, state.audienceProvider, "audienceModel");
}

function renderGlobalProviderControls() {
  const providers = state.capabilities.providers || [];
  const configured = state.globalProvider || "auto";
  el.globalProviderSelect.innerHTML = [
    `<option value="auto">自動 · ${escapeHtml(state.capabilities.default_provider || "未選")}</option>`,
    ...providers.map((provider) => `<option value="${escapeHtml(provider.id)}" ${provider.available ? "" : "disabled"}>${escapeHtml(provider.label)} · ${provider.available ? "就緒" : provider.status}</option>`),
  ].join("");
  el.globalProviderSelect.value = configured;
  el.settingsProviderGrid.innerHTML = [
    `<label class="settings-provider"><input type="radio" name="globalProvider" value="auto" ${configured === "auto" ? "checked" : ""}/><span><strong>自動選擇</strong><small>使用目前健康且安全的 CLI</small></span><em class="provider-health">推薦</em></label>`,
    ...providers.map((provider) => `
      <label class="settings-provider ${provider.available ? "" : "is-disabled"}">
        <input type="radio" name="globalProvider" value="${escapeHtml(provider.id)}" ${provider.id === configured ? "checked" : ""} ${provider.available ? "" : "disabled"}/>
        <span><strong>${escapeHtml(provider.label)}</strong><small>${escapeHtml(provider.description || provider.safety || "")}</small></span>
        <em class="provider-health ${provider.available ? "" : "bad"}">${escapeHtml(provider.available ? provider.status : provider.status)}</em>
      </label>`),
  ].join("");
  document.querySelectorAll('input[name="globalProvider"]').forEach((radio) => {
    radio.addEventListener("change", () => saveGlobalProvider(radio.value));
  });
}

async function saveGlobalProvider(provider) {
  el.providerSaveNotice.hidden = false;
  el.providerSaveNotice.className = "notice";
  el.providerSaveNotice.textContent = "正在切換全域 CLI…";
  try {
    const payload = await fetchJson("/__agent/provider", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider }),
    });
    state.globalProvider = provider;
    state.capabilities = { ...state.capabilities, ...payload.capabilities };
    if (state.onboarding) state.onboarding.config = payload.config;
    el.providerSaveNotice.className = "notice success";
    el.providerSaveNotice.textContent = `已切換：${payload.selected_provider}`;
    renderProviderSelect();
    updateAgentStatus();
    toast(`全域 CLI 已切換為 ${payload.selected_provider}`);
  } catch (error) {
    el.providerSaveNotice.className = "notice error";
    el.providerSaveNotice.textContent = error.message;
    renderGlobalProviderControls();
  }
}

async function refreshProviders() {
  el.refreshProviders.disabled = true;
  try {
    const payload = await fetchJson("/__agent/refresh", { method: "POST" });
    state.capabilities = { ...state.capabilities, ...payload };
    renderProviderSelect();
    updateAgentStatus();
    toast("已重新偵測本機 CLI");
  } catch (error) {
    toast(`偵測失敗：${error.message}`);
  } finally {
    el.refreshProviders.disabled = false;
  }
}

function updateAgentStatus() {
  const capabilities = state.capabilities;
  el.agentDot.className = `status-dot ${capabilities.available ? "ok" : "bad"}`;
  el.agentStatus.textContent = capabilities.available
    ? `${capabilities.default_provider || capabilities.cli} CLI 已就緒`
    : (capabilities.reason || "Agent CLI 未就緒");
}

function commentRecords(posts) {
  const records = [];
  const seen = new Set();
  posts.forEach((post) => {
    const candidates = [];
    ["comments", "comment_list", "replies", "comment_replies"].forEach((field) => {
      if (Array.isArray(post[field])) candidates.push(...post[field]);
    });
    if (Array.isArray(post.my_replies)) {
      post.my_replies.forEach((reply) => candidates.push({ text: reply.context, likes: 0, source: "你曾回覆" }));
    }
    candidates.forEach((comment) => {
      const text = String(typeof comment === "string" ? comment : (comment?.text || comment?.comment || comment?.body || ""));
      const key = text.trim().toLocaleLowerCase();
      if (!key || seen.has(key)) return;
      seen.add(key);
      records.push({
        text: text.trim(),
        likes: Number(comment?.likes || 0),
        postId: post.id,
        topics: post.topics,
        source: comment?.source || "真實留言",
      });
    });
  });
  return records;
}

function buildIdeas(posts) {
  const comments = commentRecords(posts);
  const questions = comments
    .filter((item) => /[?？]|請問|怎麼|如何|為什麼|哪一個|有沒有/.test(item.text) && item.text.length >= 8)
    .sort((a, b) => b.likes - a.likes || b.text.length - a.text.length)
    .slice(0, 3)
    .map((item, index) => ({
      id: `question-${index}`,
      source: item.source,
      title: item.text.replace(/\s+/g, " ").slice(0, 86),
      description: "這是讀者已經付過注意力的問題，適合直接回答或拆成案例型貼文。",
      evidence: `來源貼文 ${item.postId} · 留言讚 ${item.likes}`,
      score: Math.min(98, 72 + item.likes),
      prompt: `請把這個真實讀者問題發展成 3 個可發的 Threads 題目：${item.text}`,
    }));
  const topics = groupedRanks(posts, (post) => post.topics.length ? post.topics : ["未分類"]);
  const lastByTopic = new Map();
  posts.forEach((post) => post.topics.forEach((topic) => {
    const date = new Date(post.created_at).getTime();
    lastByTopic.set(topic, Math.max(lastByTopic.get(topic) || 0, Number.isFinite(date) ? date : 0));
  }));
  const anchor = Math.max(...posts.map((post) => new Date(post.created_at).getTime()).filter(Number.isFinite), Date.now());
  const topicIdeas = topics.slice(0, 4).map((topic, index) => {
    const days = Math.max(0, Math.round((anchor - (lastByTopic.get(topic.key) || anchor)) / 86400000));
    return {
      id: `topic-${index}`,
      source: days >= 14 ? "久未觸碰的強勢主題" : "歷史高表現主題",
      title: `重新切入「${topic.key}」`,
      description: days >= 14
        ? `這個主題已 ${days} 天沒有出現，仍有歷史表現基礎，適合找新的相鄰角度。`
        : "這個主題有歷史觀看基礎；下一步應換機制、案例或反方，而不是重複舊結論。",
      evidence: `${topic.count} 篇 · 平均 ${fullNumber(topic.avg)} 觀看 · 外部新鮮度待 Agent 查證`,
      score: Math.max(55, Math.min(95, 65 + days)),
      prompt: `請針對「${topic.key}」找 3 個不重複舊貼文、且通過外部新鮮度檢查的新角度。`,
    };
  });
  return [...questions, ...topicIdeas].sort((a, b) => b.score - a.score).slice(0, 6);
}

function renderIdeas() {
  const posts = normalizePosts(state.tracker);
  state.ideas = buildIdeas(posts);
  const comments = commentRecords(posts);
  const questionCount = comments.filter((item) => /[?？]|請問|怎麼|如何|為什麼|有沒有/.test(item.text)).length;
  el.ideaSummary.innerHTML = `
    <div><strong>${fullNumber(comments.length)}</strong><span>可用真實留言線索</span></div>
    <div><strong>${fullNumber(questionCount)}</strong><span>明確提問／追問</span></div>
    <div><strong>${fullNumber(new Set(posts.flatMap((post) => post.topics)).size)}</strong><span>歷史主題群</span></div>`;
  el.ideaGrid.innerHTML = state.ideas.length ? state.ideas.map((idea) => `
    <article class="idea-card">
      <div class="idea-card-top"><span class="idea-source">${escapeHtml(idea.source)}</span><span class="idea-score">${idea.score} SIGNAL</span></div>
      <h3>${escapeHtml(idea.title)}</h3>
      <p>${escapeHtml(idea.description)}</p>
      <div class="idea-evidence">${escapeHtml(idea.evidence)}</div>
      <button class="button secondary" data-idea-id="${escapeHtml(idea.id)}">用這個靈感建立任務</button>
    </article>`).join("") : '<div class="empty-copy">目前沒有足夠資料建立靈感卡。</div>';
  document.querySelectorAll("[data-idea-id]").forEach((button) => button.addEventListener("click", () => {
    const idea = state.ideas.find((item) => item.id === button.dataset.ideaId);
    if (!idea) return;
    state.selectedAction = "topics";
    el.taskInput.value = idea.prompt;
    updateInputCount();
    renderActionPicker();
    location.hash = "#studio";
  }));
}

function safeExternalUrl(value) {
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? url.href : "#";
  } catch {
    return "#";
  }
}

function liveIdeaItems() {
  const sources = (state.liveInspiration?.sources || []).filter((source) => source.ok);
  const rows = [];
  const maxPerSource = Math.min(8, Math.max(3, ...sources.map((source) => source.items?.length || 0)));
  for (let index = 0; index < maxPerSource; index += 1) {
    sources.forEach((source) => {
      const item = source.items?.[index];
      if (item) rows.push(item);
    });
  }
  return rows.slice(0, 12);
}

function splitTopicLock(value) {
  return String(value || "")
    .split(/\s+(?:OR|or)\s+|[|｜,，、;；]+/)
    .map((item) => item.trim())
    .filter(Boolean)
    .slice(0, 8);
}

function trackerTopicLock(posts, limit = 5) {
  const baseline = median(posts.map((post) => post._metrics.views).filter((value) => value > 0)) || 1;
  const groups = new Map();
  posts.forEach((post) => (post.topics || []).forEach((topic) => {
    const clean = String(topic || "").trim();
    if (!clean || clean === "未分類") return;
    const current = groups.get(clean) || { topic: clean, count: 0, views: 0, engagements: 0, latest: 0 };
    current.count += 1;
    current.views += post._metrics.views;
    current.engagements += post._metrics.likes + post._metrics.replies + post._metrics.reposts + post._metrics.shares;
    current.latest = Math.max(current.latest, new Date(post.created_at).getTime() || 0);
    groups.set(clean, current);
  }));
  const now = Date.now();
  return [...groups.values()]
    .map((group) => {
      const stabilizedViews = (group.views + baseline * 3) / (group.count + 3);
      const support = Math.log2(group.count + 1) * 34;
      const performance = Math.min(60, stabilizedViews / baseline * 34);
      const engagement = group.views ? Math.min(12, group.engagements / group.views * 120) : 0;
      const ageDays = group.latest ? Math.max(0, (now - group.latest) / 86400000) : 365;
      const recency = Math.max(0, 10 - ageDays / 18);
      return { ...group, score: support + performance + engagement + recency };
    })
    .sort((a, b) => b.score - a.score || b.count - a.count || a.topic.localeCompare(b.topic, "zh-Hant"))
    .slice(0, limit)
    .map((group) => group.topic);
}

function renderTopicLock() {
  const confirmed = state.liveInspiration?.topic_lock || [];
  const topics = confirmed.length ? confirmed : state.topicLock;
  el.topicLockSource.textContent = state.isSample ? "示範題材" : "已鎖定你的 Tracker 核心題材";
  el.topicLockChips.innerHTML = topics.length
    ? topics.map((topic) => `<span>${escapeHtml(topic)}</span>`).join("")
    : "<span>尚未設定題材</span>";
}

function needsTraditionalChinese(value) {
  const text = String(value || "").replace(/\s+/g, "");
  if (!text) return false;
  const hanCount = (text.match(/[\u3400-\u9fff]/g) || []).length;
  return hanCount / text.length < 0.18;
}

function liveTranslationFor(item) {
  const cached = state.liveTranslations[item.id];
  if (!cached || cached.original !== item.title || !cached.title_zh) return null;
  return cached;
}

function parseTranslationResult(log) {
  const raw = String(log || "").trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/i, "");
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start < 0 || end <= start) throw new Error("Agent 沒有回傳可讀取的翻譯 JSON");
  const payload = JSON.parse(raw.slice(start, end + 1));
  if (!Array.isArray(payload.translations)) throw new Error("翻譯結果缺少 translations");
  return payload.translations;
}

function renderLiveIdeas() {
  const payload = state.liveInspiration || { sources: [], errors: [] };
  const items = liveIdeaItems();
  const healthySources = (payload.sources || []).filter((source) => source.ok).length;
  const acceptedCount = (payload.sources || []).reduce(
    (sum, source) => sum + Number(source.accepted_count ?? source.items?.length ?? 0),
    0,
  );
  const contributingSources = (payload.sources || []).filter((source) => source.ok && source.items?.length).length;
  const candidateCount = (payload.sources || []).reduce((sum, source) => sum + Number(source.candidate_count || 0), 0);
  const filteredOut = (payload.sources || []).reduce((sum, source) => sum + Number(source.filtered_out || 0), 0);
  const untranslatedCount = items.filter((item) => needsTraditionalChinese(item.title) && !liveTranslationFor(item)).length;
  el.liveIdeaState.classList.toggle("is-live", healthySources > 0 && !state.liveIdeasLoading);
  el.liveIdeaState.classList.toggle("is-loading", state.liveIdeasLoading);
  el.liveIdeaState.querySelector("span").textContent = state.liveIdeasLoading
    ? "正在讀取Firehose即時訊號…"
    : (healthySources
      ? `${items.length} 個新網頁訊號 · ${healthySources} 個概念來源在線`
      : (state.inspirationStatus?.status === "ready" ? "Firehose已連線 · 等待刷新" : "即時來源尚未連接"));
  el.liveIdeaBoundary.textContent = payload.boundary || "即時熱門只代表注意力集中；至少交叉一個歷史讀者訊號，再決定是否建立任務。";
  el.liveIdeaMeta.textContent = payload.fetched_at
    ? `${payload.cached ? "快取" : "即時"} · ${dateLabel(payload.fetched_at)} ${formatTime(payload.fetched_at)} · ${fullNumber(contributingSources)} 個來源有命中 · 顯示 ${fullNumber(items.length)} / ${fullNumber(acceptedCount)} 個通過訊號 · 已排除 ${fullNumber(filteredOut)} 個雜訊`
    : (state.inspirationStatus?.status === "ready" ? "Firehose · 使用帳號額度" : "暫停中");
  el.translateLiveIdeas.disabled = state.translationLoading || untranslatedCount === 0 || !items.length;
  el.translateLiveIdeas.textContent = state.translationLoading
    ? "正在翻譯…"
    : (untranslatedCount ? `翻譯本頁 · ${untranslatedCount}` : "已顯示繁中");
  renderTopicLock();

  if (state.liveIdeasLoading && !items.length) {
    el.liveIdeaGrid.innerHTML = '<div class="signal-skeleton"></div><div class="signal-skeleton"></div><div class="signal-skeleton"></div>';
    return;
  }
  if (!items.length) {
    const errors = (payload.errors || []).map((item) => item.source).join("、");
    const emptyMessage = state.inspirationStatus?.status === "ready"
      ? "Firehose已就緒；點擊刷新後才會開啟短串流並使用match額度。"
      : "尚未取得即時訊號。";
    el.liveIdeaGrid.innerHTML = `<div class="empty-copy">${errors ? `目前無法讀取：${escapeHtml(errors)}。` : emptyMessage}你仍可使用下方帳號歷史靈感。</div>`;
    return;
  }

  el.liveIdeaGrid.innerHTML = items.map((item) => {
    const translation = liveTranslationFor(item);
    const displayTitle = translation?.title_zh || item.title;
    return `
    <article class="live-idea-card" data-kind="${escapeHtml(item.source_kind || "signal")}">
      <div class="live-idea-top">
        <span class="live-source"><i></i>${escapeHtml(item.source)}</span>
        <span class="live-signal">${escapeHtml(item.signal || "Rising")}</span>
      </div>
      <h3>${escapeHtml(displayTitle)}</h3>
      <div class="live-relevance">
        <strong>${Number(item.relevance_score || 0) >= 90 ? "高度相關" : "題材相關"} · ${fullNumber(item.relevance_score || 0)}</strong>
        <span>${escapeHtml((item.matched_topics || []).join("／") || "鎖定題材")}</span>
      </div>
      ${translation ? `<details class="translation-original"><summary>查看原文</summary><p>${escapeHtml(item.title)}</p></details>` : ""}
      <p>${escapeHtml(item.description || "")}</p>
      <div class="live-context"><span>${escapeHtml(item.context || "即時訊號")}</span><time>${escapeHtml(typeof item.published_at === "number" ? dateLabel(item.published_at * 1000) : dateLabel(item.published_at))}</time></div>
      <div class="live-idea-actions">
        <a href="${escapeHtml(safeExternalUrl(item.url))}" target="_blank" rel="noopener noreferrer">查看來源 ↗</a>
        <button data-live-idea="${escapeHtml(item.id)}">變成題目 <span>→</span></button>
      </div>
    </article>`;
  }).join("");

  document.querySelectorAll("[data-live-idea]").forEach((button) => button.addEventListener("click", () => {
    const item = items.find((candidate) => candidate.id === button.dataset.liveIdea);
    if (!item) return;
    state.selectedAction = "topics";
    el.taskInput.value = [
      `即時訊號：${item.title}`,
      `來源：${item.source}（${item.signal || "正在升溫"}）`,
      `題材命中：${(item.matched_topics || []).join("、") || "鎖定題材"}；相關度 ${item.relevance_score || "已通過門檻"}；${item.relevance_reason || "中心主題吻合"}`,
      `請先交叉我的歷史貼文、留言與專業適配度，再提出 3 個不追熱點硬蹭、能提供新觀點的 Threads 題目。`,
      `保留來源連結供查證：${safeExternalUrl(item.url)}`,
    ].join("\n");
    updateInputCount();
    renderActionPicker();
    navigate("studio");
  }));
}

async function translateLiveIdeas() {
  const items = liveIdeaItems().filter((item) => needsTraditionalChinese(item.title) && !liveTranslationFor(item));
  if (!items.length) {
    toast("本頁題材已顯示為繁體中文");
    return;
  }
  if (!state.capabilities.available) {
    toast("請先在系統設定連接 Codex 或 Claude Code，才能使用一致的繁中翻譯");
    return;
  }
  state.translationLoading = true;
  renderLiveIdeas();
  try {
    const task = await fetchJson("/__agent/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: "translate",
        input: JSON.stringify(items.map((item) => ({ id: item.id, title: item.title }))),
        token_mode: state.tokenMode,
        model: state.selectedModel,
      }),
    });
    state.translationTaskId = task.id;
    toast(`已交給 ${task.provider_label || task.provider || "Agent"} 批次翻譯`);
    pollLiveTranslation(task.id);
  } catch (error) {
    state.translationLoading = false;
    renderLiveIdeas();
    toast(`翻譯無法開始：${error.message}`);
  }
}

async function pollLiveTranslation(taskId) {
  try {
    const task = await fetchJson(`/__agent/tasks/${encodeURIComponent(taskId)}`);
    if (["queued", "running"].includes(task.status)) {
      setTimeout(() => pollLiveTranslation(taskId), 1800);
      return;
    }
    if (task.status !== "completed") throw new Error(task.summary || "翻譯任務失敗");
    const translations = parseTranslationResult(task.log);
    const items = liveIdeaItems();
    const byId = new Map(items.map((item) => [item.id, item]));
    translations.forEach((entry) => {
      const item = byId.get(String(entry.id || ""));
      const titleZh = String(entry.title_zh || "").trim();
      if (!item || !titleZh) return;
      state.liveTranslations[item.id] = {
        original: item.title,
        title_zh: titleZh,
        updated_at: new Date().toISOString(),
      };
    });
    saveLiveTranslationCache(state.liveTranslations);
    state.translationLoading = false;
    state.translationTaskId = null;
    renderLiveIdeas();
    toast(`已翻譯 ${translations.length} 個題材，原文可展開查看`);
  } catch (error) {
    state.translationLoading = false;
    state.translationTaskId = null;
    renderLiveIdeas();
    toast(`翻譯失敗：${error.message}`);
  }
}

async function loadLiveIdeas(refresh = false) {
  state.liveIdeasLoading = true;
  renderLiveIdeas();
  el.refreshLiveIdeas.disabled = true;
  try {
    const query = el.inspirationQuery.value.trim() || state.topicLock.join("｜");
    const params = new URLSearchParams({ query });
    if (refresh) params.set("refresh", "1");
    state.liveInspiration = await fetchJson(`/__inspiration/live?${params}`);
    renderLiveIdeas();
    if (refresh) toast(state.liveInspiration.status === "degraded" ? "Firehose暫時失敗，已顯示免費備援" : "Firehose即時訊號已刷新");
  } catch (error) {
    state.liveInspiration = {
      ...state.liveInspiration,
      errors: [{ source: "即時雷達", error: error.message }],
    };
    renderLiveIdeas();
    if (refresh) toast(`即時靈感刷新失敗：${error.message}`);
  } finally {
    state.liveIdeasLoading = false;
    el.refreshLiveIdeas.disabled = false;
    renderLiveIdeas();
  }
}

function applyInspirationAvailability() {
  const ready = state.inspirationStatus?.status === "ready";
  el.hotspotMaintenance.hidden = ready;
  el.hotspotWorkspace.hidden = !ready;
  el.hotspotWorkspace.setAttribute("aria-hidden", String(!ready));
  el.inspirationNavState.textContent = ready ? "已連線" : "優化中";
  el.inspirationHeaderState.classList.toggle("is-live", ready);
  el.inspirationHeaderState.querySelector("span").textContent = ready ? "Firehose已連線" : "更新優化中";
  if (ready) {
    state.topicLock = state.inspirationStatus.topics || ["AI Agent", "SEO"];
    el.inspirationQuery.value = state.topicLock.join("｜");
    renderTopicLock();
  }
}

function renderAudience() {
  const payload = state.audience || { lenses: [] };
  el.audienceBoundary.textContent = `${payload.boundary || "群眾視角只描述歷史反應，不生成假留言。"} · ${fullNumber(payload.comments_count || 0)} 則留言 · ${payload.confidence_level || "Directional"}`;
  el.audienceGrid.innerHTML = payload.lenses?.length ? payload.lenses.map((lens) => `
    <article class="audience-card ${lens.enabled ? "" : "is-disabled"}" data-lens="${escapeHtml(lens.response_type)}">
      <div class="audience-card-head">
        <span class="audience-evidence">${escapeHtml(lens.confidence)} · ${fullNumber(lens.source_count)} 筆證據${lens.source_share_pct == null ? "" : ` · ${lens.source_share_pct}%`}</span>
        <label class="audience-toggle"><input type="checkbox" data-field="enabled" ${lens.enabled ? "checked" : ""}/><span></span></label>
      </div>
      <input type="text" data-field="name" value="${escapeHtml(lens.name)}" aria-label="群眾名稱" />
      <textarea data-field="description" aria-label="群眾描述">${escapeHtml(lens.description)}</textarea>
      <label class="priority-row"><span>優先度</span><input type="range" min="0" max="100" value="${Number(lens.priority || 0)}" data-field="priority"/><output>${Number(lens.priority || 0)}</output></label>
    </article>`).join("") : '<div class="empty-copy">連接含留言的 tracker 後，系統會自動建立反應視角。</div>';
  document.querySelectorAll(".audience-card").forEach((card) => {
    const toggle = card.querySelector('[data-field="enabled"]');
    toggle?.addEventListener("change", () => card.classList.toggle("is-disabled", !toggle.checked));
    const range = card.querySelector('[data-field="priority"]');
    range?.addEventListener("input", () => { card.querySelector("output").textContent = range.value; });
  });
  renderAudienceHistory();
  renderAudienceResult();
}

function switchAudienceTab(tab, updateHash = true) {
  const selected = ["validate", "personas", "history"].includes(tab) ? tab : "validate";
  state.audienceTab = selected;
  document.querySelectorAll("[data-audience-tab]").forEach((button) => {
    const active = button.dataset.audienceTab === selected;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-selected", String(active));
    button.setAttribute("role", "tab");
  });
  document.querySelectorAll("[data-audience-panel]").forEach((panel) => {
    const active = panel.dataset.audiencePanel === selected;
    panel.classList.toggle("is-active", active);
    panel.hidden = !active;
    panel.setAttribute("role", "tabpanel");
  });
  if (updateHash && currentRoute().page === "audience") navigate("audience", selected);
}

function updateAudienceInput() {
  const length = el.audiencePostInput.value.length;
  el.audienceInputCount.textContent = `${fullNumber(length)} / 50,000`;
  const available = state.capabilities.available;
  el.runAudienceValidation.disabled = !available || !el.audiencePostInput.value.trim();
}

async function runAudienceValidation() {
  const input = el.audiencePostInput.value.trim();
  if (!input) return;
  el.runAudienceValidation.disabled = true;
  el.audienceRunNotice.hidden = false;
  el.audienceRunNotice.className = "notice";
  el.audienceRunNotice.textContent = "正在建立虛擬群眾驗證任務…";
  try {
    const task = await fetchJson("/__agent/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: "audience",
        input,
        provider: state.audienceProvider === "auto" ? null : state.audienceProvider,
        token_mode: state.tokenMode,
        model: state.audienceModel,
      }),
    });
    state.audienceTaskId = task.id;
    state.selectedTaskId = task.id;
    el.audienceRunNotice.className = "notice success";
    el.audienceRunNotice.textContent = `驗證 ${task.id} 已開始；可以留在此頁查看進度。`;
    await loadTasks();
    renderAudienceResult();
    toast("虛擬群眾驗證已送出");
  } catch (error) {
    el.audienceRunNotice.className = "notice error";
    el.audienceRunNotice.textContent = error.message;
    updateAudienceInput();
  }
}

function audienceAxisSummary(log, axis) {
  if (!log) return "";
  const headings = ["STOP", "KEEP", "TRUST", "PASS-ON"];
  const nextHeadings = headings.filter((item) => item !== axis).join("|");
  const pattern = new RegExp(
    `(?:^|\\n)(?:\\d+\\.\\s*)?${axis}[^\\n]*\\n+([\\s\\S]*?)(?=\\n+(?:\\d+\\.\\s*)?(?:${nextHeadings}|各啟用|最高價值)|$)`,
    "i",
  );
  const match = log.match(pattern);
  if (!match) return "";
  const firstParagraph = match[1]
    .split(/\n\s*\n/)
    .map((item) => item.replace(/\s+/g, " ").trim())
    .find(Boolean) || "";
  return firstParagraph.length > 54 ? `${firstParagraph.slice(0, 54)}…` : firstParagraph;
}

function taskUsageHtml(task) {
  const usage = task?.usage || {};
  const input = Number(usage.input_tokens || 0);
  const cached = Number(usage.cached_input_tokens || 0);
  const output = Number(usage.output_tokens || 0);
  const total = Number(usage.total_tokens || input + output || 0);
  const cost = Number(usage.total_cost_usd || 0);
  if (!input && !output && !total && !cost) return "";
  return [
    `<span><b>${escapeHtml(usage.model || task.model || "AI")}</b> 模型</span>`,
    input ? `<span><b>${fullNumber(input)}</b> 輸入 Token</span>` : "",
    cached ? `<span><b>${fullNumber(cached)}</b> 快取 Token</span>` : "",
    output ? `<span><b>${fullNumber(output)}</b> 輸出 Token</span>` : "",
    total ? `<span><b>${fullNumber(total)}</b> 總 Token</span>` : "",
    cost ? `<span><b>US$${cost.toFixed(4)}</b> CLI 回報成本</span>` : "",
  ].filter(Boolean).join("");
}

function followUpDraftKey(taskId) {
  return `ak-follow-up-draft:${taskId}`;
}

function readFollowUpDraft(taskId) {
  try { return localStorage.getItem(followUpDraftKey(taskId)) || ""; } catch { return ""; }
}

function saveFollowUpDraft(taskId, value) {
  try {
    if (value) localStorage.setItem(followUpDraftKey(taskId), value);
    else localStorage.removeItem(followUpDraftKey(taskId));
  } catch {
    // Draft persistence is optional when browser storage is unavailable.
  }
}

async function copyTaskResult(taskId) {
  const task = state.tasks.find((item) => item.id === taskId);
  if (!task?.log) return;
  try {
    await navigator.clipboard.writeText(task.log);
    toast("結果已複製");
  } catch {
    toast("瀏覽器拒絕剪貼簿權限，請手動選取結果");
  }
}

function renderAudienceResult() {
  const task = state.tasks.find((item) => item.id === state.audienceTaskId)
    || state.tasks.find((item) => item.action === "audience");
  if (!task) {
    el.audienceResultTitle.textContent = "等待一篇草稿";
    el.audienceResultStatus.textContent = "尚未執行";
    el.audienceResultStatus.className = "status-chip";
    el.validationAxis.className = "validation-axis";
    el.validationAxis.hidden = false;
    el.validationAxis.querySelectorAll("i").forEach((item) => { item.textContent = "等待驗證"; });
    el.audienceResultCopy.textContent = "完成驗證後，證據、風險與最高價值修改會顯示在這裡。";
    el.audienceUsage.hidden = true;
    el.audienceUsage.innerHTML = "";
    el.copyAudienceResult.disabled = true;
    el.audienceFollowUp.hidden = true;
    return;
  }
  state.audienceTaskId = task.id;
  el.audienceResultTitle.textContent = task.action === "follow_up"
    ? (task.status === "completed" ? "群眾驗證 · 接續回覆" : "群眾驗證 · 接續討論中")
    : (task.status === "completed" ? "群眾驗證完成" : (task.label || "群眾驗證"));
  el.audienceResultStatus.textContent = stateLabels[task.status] || task.status;
  el.audienceResultStatus.className = `status-chip ${escapeHtml(task.status)}`;
  const isFollowUp = task.action === "follow_up";
  el.validationAxis.hidden = isFollowUp;
  el.validationAxis.className = `validation-axis ${task.status === "completed" ? "is-complete" : (task.status === "running" ? "is-running" : "")}`;
  el.validationAxis.querySelectorAll("div").forEach((axisCard) => {
    const item = axisCard.querySelector("i");
    if (!item) return;
    const axis = axisCard.querySelector("span")?.textContent?.trim() || "";
    const summary = audienceAxisSummary(task.log || "", axis);
    item.textContent = task.status === "completed"
      ? (summary || "結果已回傳")
      : (task.status === "failed" ? "驗證失敗" : "Agent 分析中");
  });
  el.audienceResultCopy.innerHTML = renderMarkdown(task.log || task.summary || "等待 Agent 輸出…");
  const usageHtml = taskUsageHtml(task);
  el.audienceUsage.innerHTML = usageHtml;
  el.audienceUsage.hidden = !usageHtml;
  el.copyAudienceResult.disabled = !task.log;
  el.copyAudienceResult.dataset.taskId = task.id;
  el.audienceFollowUp.hidden = task.status !== "completed";
  if (task.status === "completed") {
    const draft = readFollowUpDraft(task.id);
    el.audienceFollowUpInput.value = draft;
    el.audienceFollowUpCount.textContent = `${fullNumber(draft.length)} / 20,000`;
    el.sendAudienceFollowUp.disabled = !draft.trim();
    el.audienceFollowUpMeta.textContent = `沿用 ${task.provider_label || task.provider || "Agent"} · ${task.model || "預設模型"} · ${task.token_mode === "high" ? "高 Token" : "低 Token"}。`;
  }
}

function renderAudienceHistory() {
  const tasks = state.tasks.filter((task) => task.action === "audience" || task.conversation_root_action === "audience");
  el.audienceHistory.innerHTML = tasks.length ? tasks.map((task) => `
    <article class="audience-history-item">
      <i class="${escapeHtml(task.status)}"></i>
      <span><strong>${task.parent_task_id ? "↳ " : ""}${escapeHtml(task.input_preview || "虛擬群眾驗證")}</strong><small>${escapeHtml(task.provider_label || task.provider || "Agent")} · ${escapeHtml(task.model || "預設模型")} · ${escapeHtml(stateLabels[task.status] || task.status)} · ${escapeHtml(task.created_at || "")}</small></span>
      <button data-audience-task="${escapeHtml(task.id)}">查看結果</button>
    </article>`).join("") : '<div class="empty-copy">還沒有虛擬群眾驗證。到「驗證貼文」建立第一筆。</div>';
  document.querySelectorAll("[data-audience-task]").forEach((button) => {
    button.addEventListener("click", () => {
      state.audienceTaskId = button.dataset.audienceTask;
      switchAudienceTab("validate");
      renderAudienceResult();
    });
  });
}

async function saveAudience() {
  const lenses = [...document.querySelectorAll(".audience-card")].map((card) => ({
    response_type: card.dataset.lens,
    name: card.querySelector('[data-field="name"]').value,
    description: card.querySelector('[data-field="description"]').value,
    priority: Number(card.querySelector('[data-field="priority"]').value),
    enabled: card.querySelector('[data-field="enabled"]').checked,
  }));
  try {
    state.audience = await fetchJson("/__audience/lenses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lenses }),
    });
    renderAudience();
    toast("虛擬群眾設定已保存");
  } catch (error) {
    toast(`儲存失敗：${error.message}`);
  }
}

async function rebuildAudience() {
  try {
    state.audience = await fetchJson("/__audience/rebuild", { method: "POST" });
    renderAudience();
    toast("已依最新留言重建群眾視角");
  } catch (error) {
    toast(`重建失敗：${error.message}`);
  }
}

function renderOnboarding() {
  const onboarding = state.onboarding;
  if (!onboarding) return;
  const steps = onboarding.steps || {};
  el.setupProgress.innerHTML = ["agent", "data", "audience", "complete"].map((step) => `<i class="${steps[step] ? "done" : ""}"></i>`).join("");
  const providers = onboarding.agent?.providers || state.capabilities.providers || [];
  const configured = onboarding.config?.provider === "auto"
    ? (onboarding.agent?.default_provider || "codex")
    : onboarding.config?.provider;
  el.providerGrid.innerHTML = providers.map((provider) => `
    <label class="provider-option ${provider.available ? "" : "is-disabled"}">
      <input type="radio" name="provider" value="${escapeHtml(provider.id)}" ${provider.id === configured ? "checked" : ""} ${provider.available ? "" : "disabled"}/>
      <span><strong>${escapeHtml(provider.label)}</strong><small>${escapeHtml(provider.description)}</small></span>
      ${provider.recommended ? '<em class="provider-badge">推薦</em>' : ""}
    </label>`).join("");
  const dataMode = onboarding.config?.data_mode === "auto"
    ? (onboarding.tracker_found ? "file_import" : "official_api")
    : onboarding.config?.data_mode;
  document.querySelectorAll('input[name="dataMode"]').forEach((radio) => { radio.checked = radio.value === dataMode; });
  if (document.activeElement !== el.accountHandle) {
    el.accountHandle.value = onboarding.config?.account_handle || state.tracker?.account?.handle || "";
  }
  el.onboardingAudienceText.textContent = onboarding.audience_ready
    ? `已從真實資料建立群眾視角，信心層級：${onboarding.audience_confidence}。`
    : "連接 tracker 後，會自動用真實留言建立可編輯反應視角。";
  if (!onboarding.config?.onboarding_completed) el.onboarding.hidden = false;
}

async function finishOnboarding() {
  const provider = document.querySelector('input[name="provider"]:checked')?.value || state.selectedProvider;
  const dataMode = document.querySelector('input[name="dataMode"]:checked')?.value || "official_api";
  const accountHandle = el.accountHandle.value.trim();
  try {
    const config = await fetchJson("/__onboarding/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, data_mode: dataMode, token_mode: state.tokenMode, account_handle: accountHandle, onboarding_completed: true }),
    });
    state.globalProvider = provider;
    state.selectedProvider = "auto";
    state.audienceProvider = "auto";
    state.onboarding.config = config;
    state.onboarding.steps.complete = true;
    el.onboarding.hidden = true;
    renderProviderSelect();
    renderGreeting();
    toast("新手設定已完成");
  } catch (error) {
    el.onboardingHint.textContent = `設定失敗：${error.message}`;
  }
}

function renderThreadsSync() {
  if (!el.threadsSyncStatus) return;
  const sync = state.threadsSync || { status: "idle" };
  const labels = {
    idle: "Token 只存在這次請求與同步程序，不寫入設定檔或任務日誌。",
    running: sync.summary || "正在從 Threads API 同步資料…",
    completed: sync.summary || "Threads 資料同步完成。",
    failed: sync.summary || "Threads 資料同步失敗。",
    needs_review: sync.summary || "偵測到 tracker 變動，新資料已另外保留。",
  };
  el.threadsSyncStatus.textContent = labels[sync.status] || sync.summary || "";
  el.threadsSyncStatus.className = `sync-status ${escapeHtml(sync.status || "idle")}`;
  const running = sync.status === "running";
  el.validateThreadsToken.disabled = running;
  el.syncThreadsData.disabled = running;
  if (running) {
    clearTimeout(renderThreadsSync.timer);
    renderThreadsSync.timer = setTimeout(pollThreadsSync, 2500);
  }
}

async function validateThreadsToken() {
  const token = el.threadsToken.value.trim();
  if (!token) {
    el.threadsSyncStatus.textContent = "請先貼上 Threads API token。";
    return;
  }
  el.validateThreadsToken.disabled = true;
  el.threadsSyncStatus.textContent = "正在向 Meta 驗證…";
  try {
    const result = await fetchJson("/__threads/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    });
    const username = result.profile?.username ? `@${result.profile.username}` : result.profile?.id;
    el.threadsSyncStatus.textContent = `連線成功：${username}。Token 尚未保存。`;
  } catch (error) {
    el.threadsSyncStatus.textContent = error.message;
  } finally {
    el.validateThreadsToken.disabled = false;
  }
}

async function startThreadsSync() {
  const token = el.threadsToken.value.trim();
  if (!token) {
    el.threadsSyncStatus.textContent = "請先貼上 Threads API token。";
    return;
  }
  try {
    state.threadsSync = await fetchJson("/__threads/sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token, app_secret: el.threadsAppSecret.value.trim() }),
    });
    el.threadsToken.value = "";
    el.threadsAppSecret.value = "";
    renderThreadsSync();
  } catch (error) {
    state.threadsSync = { status: "failed", summary: error.message };
    renderThreadsSync();
  }
}

async function pollThreadsSync() {
  try {
    state.threadsSync = await fetchJson("/__threads/sync");
    renderThreadsSync();
    if (state.threadsSync.status === "completed") {
      await loadServerState();
      toast("Threads 資料已同步");
    }
  } catch {
    clearTimeout(renderThreadsSync.timer);
  }
}

function renderTasks() {
  const active = state.tasks.filter((task) => ["queued", "running"].includes(task.status)).length;
  el.runningBadge.textContent = String(active);
  el.taskList.innerHTML = state.tasks.length ? state.tasks.map((task) => `
    <button class="task-item ${task.id === state.selectedTaskId ? "is-active" : ""} ${task.parent_task_id ? "is-follow-up" : ""}" data-task-id="${escapeHtml(task.id)}">
      <i class="task-state ${escapeHtml(task.status)}"></i>
      <span><strong>${escapeHtml(task.label || task.action)}</strong><small>${escapeHtml(task.provider_label || task.provider || "Agent")} · ${escapeHtml(task.model || "預設模型")} · ${task.token_mode === "high" ? "高 Token" : "低 Token"} · ${escapeHtml(stateLabels[task.status] || task.status)} · ${escapeHtml(task.summary || "")}</small></span>
      <time>${formatTime(task.created_at)}</time>
    </button>`).join("") : '<div class="empty-copy">還沒有任務。從創作工作室建立第一個。</div>';
  document.querySelectorAll("[data-task-id]").forEach((button) => button.addEventListener("click", () => {
    state.selectedTaskId = button.dataset.taskId;
    renderTasks();
    renderTaskDetail();
  }));
}

function renderTaskDetail() {
  const task = state.tasks.find((item) => item.id === state.selectedTaskId);
  if (!task) {
    el.taskDetail.innerHTML = '<div class="empty-state"><span>⌁</span><h3>選擇一個任務</h3><p>執行日誌和 Agent 最終結果會顯示在這裡。</p></div>';
    el.taskDetail.removeAttribute("data-task-id");
    el.taskDetail.removeAttribute("data-task-signature");
    return;
  }
  const taskSignature = [task.id, task.status, task.log || "", task.summary || "", task.provider_note || "", JSON.stringify(task.usage || {})].join("\u0000");
  if (el.taskDetail.dataset.taskSignature === taskSignature) return;
  const previousTaskId = el.taskDetail.dataset.taskId;
  const previousLog = el.taskDetail.querySelector(".task-log");
  const sameTask = previousTaskId === task.id;
  const previousScrollTop = previousLog?.scrollTop || 0;
  const wasFollowingLatest = Boolean(previousLog)
    && previousLog.scrollHeight - previousLog.clientHeight - previousLog.scrollTop <= 24;
  const previousWindowScroll = window.scrollY;
  const canCancel = ["queued", "running"].includes(task.status);
  const usageHtml = taskUsageHtml(task);
  el.taskDetail.innerHTML = `
    <div class="task-detail-head">
      <div><p class="kicker">TASK ${escapeHtml(task.id)} · ${escapeHtml(task.provider_label || task.provider || "Agent")} · ${escapeHtml(task.model || "DEFAULT MODEL")} · ${task.token_mode === "high" ? "HIGH TOKEN" : "LOW TOKEN"}</p><h3>${escapeHtml(task.label || task.action)}</h3><small>${escapeHtml(task.created_at || "")}</small></div>
      <div class="result-head-actions"><button class="copy-result-button" id="copyTaskResult" ${task.log ? "" : "disabled"}>複製結果</button><span class="status-chip ${escapeHtml(task.status)}">${escapeHtml(stateLabels[task.status] || task.status)}</span></div>
    </div>
    ${task.parent_task_id ? `<button class="conversation-parent" id="openParentTask" data-parent-task="${escapeHtml(task.parent_task_id)}">← 查看上一輪</button>` : ""}
    ${task.provider_note ? `<div class="provider-note">${escapeHtml(task.provider_note)}</div>` : ""}
    ${usageHtml ? `<div class="task-usage">${usageHtml}</div>` : ""}
    <div class="task-log markdown-output">${renderMarkdown(task.log || "等待 Agent 輸出…")}</div>
    ${task.status === "completed" ? `
      <div class="follow-up-composer">
        <div><p class="kicker">CONTINUE CONVERSATION</p><h4>接續討論這個結果</h4><small>沿用 ${escapeHtml(task.provider_label || task.provider || "Agent")} · ${escapeHtml(task.model || "預設模型")} · ${task.token_mode === "high" ? "高 Token" : "低 Token"}，不必重新貼上內容。</small></div>
        <textarea id="followUpInput" rows="3" maxlength="20000" placeholder="例如：那如果保留原本開頭，應該只改哪一段？"></textarea>
        <div class="follow-up-actions"><span id="followUpCount">0 / 20,000</span><button class="button primary" id="sendFollowUp" disabled>接續討論 <span>→</span></button></div>
        <div class="notice" id="followUpNotice" hidden></div>
      </div>` : ""}
    ${canCancel ? '<div class="task-detail-actions"><button class="button secondary" id="cancelTask">立即取消任務</button></div>' : ""}`;
  el.taskDetail.dataset.taskId = task.id;
  el.taskDetail.dataset.taskSignature = taskSignature;
  const nextLog = el.taskDetail.querySelector(".task-log");
  if (sameTask && nextLog) {
    nextLog.scrollTop = wasFollowingLatest ? nextLog.scrollHeight : previousScrollTop;
    window.scrollTo({ top: previousWindowScroll, behavior: "instant" });
  }
  const cancel = document.querySelector("#cancelTask");
  if (cancel) cancel.addEventListener("click", () => cancelTask(task.id));
  const copyResult = document.querySelector("#copyTaskResult");
  if (copyResult) copyResult.addEventListener("click", () => copyTaskResult(task.id));
  const openParent = document.querySelector("#openParentTask");
  if (openParent) openParent.addEventListener("click", () => {
    state.selectedTaskId = openParent.dataset.parentTask;
    renderTasks();
    renderTaskDetail();
  });
  const followUpInput = document.querySelector("#followUpInput");
  const sendFollowUp = document.querySelector("#sendFollowUp");
  if (followUpInput && sendFollowUp) {
    const draft = readFollowUpDraft(task.id);
    followUpInput.value = draft;
    document.querySelector("#followUpCount").textContent = `${fullNumber(draft.length)} / 20,000`;
    sendFollowUp.disabled = !draft.trim();
    followUpInput.addEventListener("input", () => {
      document.querySelector("#followUpCount").textContent = `${fullNumber(followUpInput.value.length)} / 20,000`;
      sendFollowUp.disabled = !followUpInput.value.trim();
      saveFollowUpDraft(task.id, followUpInput.value);
    });
    followUpInput.addEventListener("keydown", (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !sendFollowUp.disabled) {
        event.preventDefault();
        sendFollowUp.click();
      }
    });
    sendFollowUp.addEventListener("click", () => submitFollowUp(task.id));
  }
}

function renderLibrary() {
  let posts = normalizePosts(state.tracker);
  const query = state.search.trim().toLocaleLowerCase();
  if (query) posts = posts.filter((post) => `${post.text} ${post.topics.join(" ")} ${post.content_type}`.toLocaleLowerCase().includes(query));
  posts.sort((a, b) => {
    if (state.sort === "views") return b._metrics.views - a._metrics.views;
    if (state.sort === "engagement") return engagement(b) - engagement(a);
    return new Date(b.created_at) - new Date(a.created_at);
  });
  el.postTable.innerHTML = `<div class="post-row header"><span>貼文</span><span>觀看</span><span>回覆</span><span>互動</span></div>${posts.map((post) => `
    <button class="post-row ${post.id === state.selectedPostId ? "is-active" : ""}" data-post-id="${escapeHtml(post.id)}">
      <span class="post-main"><strong>${escapeHtml(post.text.replace(/\s+/g, " ").slice(0, 72) || "無文字")}</strong><small>${escapeHtml(dateLabel(post.created_at))} · ${escapeHtml(post.content_type)}</small></span>
      <span class="post-value">${compactNumber(post._metrics.views)}</span>
      <span class="post-value">${compactNumber(post._metrics.replies)}</span>
      <span class="post-value">${compactNumber(engagement(post))}</span>
    </button>`).join("")}`;
  document.querySelectorAll("[data-post-id]").forEach((button) => button.addEventListener("click", () => {
    state.selectedPostId = button.dataset.postId;
    renderLibrary();
    renderPostDetail();
  }));
  renderPostDetail();
}

function renderPostDetail() {
  const post = normalizePosts(state.tracker).find((item) => item.id === state.selectedPostId) || normalizePosts(state.tracker)[0];
  if (!post) {
    el.postDetail.innerHTML = '<div class="empty-copy">沒有貼文可顯示</div>';
    return;
  }
  state.selectedPostId = post.id;
  el.postDetail.innerHTML = `
    <p class="kicker">SELECTED POST</p>
    <h3>${escapeHtml(post.text.replace(/\s+/g, " ").slice(0, 55) || post.id)}</h3>
    <div class="detail-metrics">
      <div><strong>${compactNumber(post._metrics.views)}</strong><span>觀看</span></div>
      <div><strong>${compactNumber(post._metrics.replies)}</strong><span>回覆</span></div>
      <div><strong>${compactNumber(engagement(post))}</strong><span>互動</span></div>
    </div>
    <p class="post-detail-text">${escapeHtml(post.text)}</p>
    <div class="post-actions">
      <button class="button secondary" data-post-action="analyze">發文檢查</button>
      <button class="button secondary" data-post-action="predict">表現預估</button>
      <button class="button secondary" data-post-action="review">發布回顧</button>
    </div>`;
  document.querySelectorAll("[data-post-action]").forEach((button) => button.addEventListener("click", () => {
    state.selectedAction = button.dataset.postAction;
    el.taskInput.value = button.dataset.postAction === "review" ? `貼文 ID：${post.id}\n請先根據 tracker 內現有指標做回顧預覽。` : post.text;
    updateInputCount();
    renderActionPicker();
    renderComposer();
    location.hash = "#studio";
  }));
}

function groupedRanks(posts, getter) {
  const groups = new Map();
  posts.forEach((post) => {
    const keys = getter(post);
    (Array.isArray(keys) ? keys : [keys]).filter(Boolean).forEach((key) => {
      const current = groups.get(key) || { key, views: 0, count: 0 };
      current.views += post._metrics.views;
      current.count += 1;
      groups.set(key, current);
    });
  });
  return [...groups.values()].map((item) => ({ ...item, avg: item.views / item.count })).sort((a, b) => b.avg - a.avg).slice(0, 7);
}

function renderRanks(node, rows) {
  const max = Math.max(...rows.map((row) => row.avg), 1);
  node.innerHTML = rows.length ? rows.map((row) => `
    <div class="rank-row"><span class="rank-label">${escapeHtml(row.key)}</span><span class="rank-track"><i class="rank-fill" style="width:${Math.max(3, row.avg / max * 100)}%"></i></span><span class="rank-value">${compactNumber(row.avg)}</span></div>`).join("") : '<div class="empty-copy">資料不足</div>';
}

function renderInsights(posts) {
  renderRanks(el.topicRanks, groupedRanks(posts, (post) => post.topics.length ? post.topics : ["未分類"]));
  renderRanks(el.typeRanks, groupedRanks(posts, (post) => post.content_type));
  renderRanks(el.timeRanks, groupedRanks(posts, (post) => {
    const date = new Date(post.created_at);
    if (!Number.isFinite(date.getTime())) return "未知";
    const hour = date.getHours();
    if (hour < 6) return "深夜 00–05";
    if (hour < 12) return "上午 06–11";
    if (hour < 18) return "下午 12–17";
    return "晚上 18–23";
  }));
}

function renderSources() {
  const files = state.manifest?.files || Object.fromEntries(Object.keys(sourceLabels).map((key) => [key, { found: key === "tracker" && !state.isSample, bytes: 0 }]));
  const found = Object.values(files).filter((item) => item.found).length;
  el.coverageCount.textContent = `${found} / ${Object.keys(sourceLabels).length}`;
  el.sourceList.innerHTML = Object.entries(sourceLabels).map(([key, label]) => {
    const item = files[key] || { found: false, bytes: 0 };
    return `<div class="source-item ${item.found ? "found" : ""}"><i></i><span><strong>${escapeHtml(label)}</strong><small>${item.found ? `${fullNumber(item.bytes)} bytes · 已連接` : "尚未找到"}</small></span></div>`;
  }).join("");
}

function renderAll() {
  const posts = selectedPosts();
  verifyOfficialAttribution();
  renderGreeting();
  renderMetrics(posts);
  renderGrowth(posts);
  renderNextAction(posts);
  renderBookStory(posts);
  renderActionPicker();
  renderComposer();
  renderTasks();
  renderTaskDetail();
  renderLibrary();
  renderInsights(posts);
  renderSources();
  renderIdeas();
  renderLiveIdeas();
  renderAudience();
  renderOnboarding();
  renderThreadsSync();
  const sourceText = state.isSample ? "示範資料" : `${normalizePosts(state.tracker).length} 篇真實貼文`;
  el.dataState.textContent = sourceText;
  el.sourceMini.textContent = state.manifest?.data_root || sourceText;
  el.dataState.parentElement.classList.toggle("is-live", !state.isSample);
  renderRoute();
}

function dateLabel(value) {
  const date = new Date(value);
  return Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat("zh-Hant", { year: "numeric", month: "short", day: "numeric" }).format(date) : "日期未知";
}

function formatTime(value) {
  const date = new Date(value);
  return Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat("zh-Hant", { hour: "2-digit", minute: "2-digit" }).format(date) : "";
}

function updateInputCount() {
  el.inputCount.textContent = `${fullNumber(el.taskInput.value.length)} / 50,000`;
  renderComposer();
}

function toast(message) {
  el.toast.textContent = message;
  el.toast.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.toast.classList.remove("show"), 2800);
}

async function fetchJson(url, options) {
  const response = await fetch(url, { cache: "no-store", ...options });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || `HTTP ${response.status}`);
  return body;
}

async function loadServerState() {
  try {
    const [manifest, capabilities, onboarding, audience, threadsSync, inspirationStatus] = await Promise.all([
      fetchJson("/__data/manifest.json"),
      fetchJson("/__agent/capabilities"),
      fetchJson("/__onboarding/status"),
      fetchJson("/__audience/lenses"),
      fetchJson("/__threads/sync"),
      fetchJson("/__inspiration/status"),
    ]);
    state.manifest = manifest;
    state.capabilities = { ...state.capabilities, ...capabilities };
    state.onboarding = onboarding;
    state.audience = audience;
    state.threadsSync = threadsSync;
    state.inspirationStatus = inspirationStatus;
    state.globalProvider = onboarding.config?.provider || "auto";
    state.tokenMode = onboarding.config?.token_mode === "high" ? "high" : "low";
    state.selectedProvider = "auto";
    state.audienceProvider = "auto";
    if (manifest.files?.tracker?.found) {
      state.tracker = await fetchJson("/__data/tracker.json");
      state.isSample = false;
      state.selectedPostId = normalizePosts(state.tracker)[0]?.id || null;
      if (!state.topicLockTouched) {
        state.topicLock = trackerTopicLock(normalizePosts(state.tracker));
        el.inspirationQuery.value = state.topicLock.join("｜");
      }
    }
    updateAgentStatus();
    applyInspirationAvailability();
    if (state.inspirationStatus?.status === "ready") await loadLiveIdeas(false);
    await loadTasks();
  } catch {
    el.agentDot.className = "status-dot bad";
    el.agentStatus.textContent = "靜態預覽模式";
  }
}

async function loadTasks() {
  try {
    const [payload, audiencePayload] = await Promise.all([
      fetchJson("/__agent/tasks"),
      fetchJson("/__agent/tasks?action=audience&limit=100"),
    ]);
    const merged = [...(payload.tasks || []), ...(audiencePayload.tasks || [])];
    state.tasks = [...new Map(merged.map((task) => [task.id, task])).values()]
      .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
    if (!state.selectedTaskId && state.tasks.length) state.selectedTaskId = state.tasks[0].id;
    renderTasks();
    renderTaskDetail();
    renderAudienceHistory();
    renderAudienceResult();
    scheduleTaskPoll();
  } catch {
    state.tasks = [];
  }
}

function scheduleTaskPoll() {
  clearTimeout(state.pollTimer);
  const active = state.tasks.some((task) => ["queued", "running"].includes(task.status));
  if (active) state.pollTimer = setTimeout(loadTasks, 2500);
}

async function submitTask() {
  const action = state.selectedAction;
  const input = el.taskInput.value.trim();
  el.submitTask.disabled = true;
  el.taskNotice.hidden = false;
  el.taskNotice.className = "notice";
  el.taskNotice.textContent = "正在建立本機任務…";
  try {
    const task = await fetchJson("/__agent/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action,
        input,
        provider: state.selectedProvider === "auto" ? null : state.selectedProvider,
        token_mode: state.tokenMode,
        model: state.selectedModel,
      }),
    });
    state.selectedTaskId = task.id;
    el.taskNotice.className = "notice success";
    el.taskNotice.textContent = `任務 ${task.id} 已排入佇列。`;
    await loadTasks();
    location.hash = "#tasks";
    toast("任務已送給 Agent");
  } catch (error) {
    el.taskNotice.className = "notice error";
    el.taskNotice.textContent = error.message;
  } finally {
    renderComposer();
  }
}

async function cancelTask(taskId) {
  const button = document.querySelector("#cancelTask");
  if (button) {
    button.disabled = true;
    button.textContent = "正在立即取消…";
  }
  try {
    await fetchJson(`/__agent/tasks/${encodeURIComponent(taskId)}/cancel`, { method: "POST" });
    toast("任務已取消，正在清理 Agent 程序");
    await loadTasks();
  } catch (error) {
    toast(`取消失敗：${error.message}`);
    if (button) {
      button.disabled = false;
      button.textContent = "立即取消任務";
    }
  }
}

async function submitFollowUp(parentTaskId, surface = "task") {
  const ids = surface === "audience"
    ? { input: "#audienceFollowUpInput", button: "#sendAudienceFollowUp", notice: "#audienceFollowUpNotice" }
    : { input: "#followUpInput", button: "#sendFollowUp", notice: "#followUpNotice" };
  const input = document.querySelector(ids.input);
  const button = document.querySelector(ids.button);
  const notice = document.querySelector(ids.notice);
  const question = input?.value.trim() || "";
  if (!question || !button || !notice) return;
  button.disabled = true;
  notice.hidden = false;
  notice.className = "notice";
  notice.textContent = "正在接續這段討論…";
  try {
    const task = await fetchJson(`/__agent/tasks/${encodeURIComponent(parentTaskId)}/follow-up`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    saveFollowUpDraft(parentTaskId, "");
    state.selectedTaskId = task.id;
    if (surface === "audience") state.audienceTaskId = task.id;
    await loadTasks();
    toast("已建立接續討論");
  } catch (error) {
    notice.className = "notice error";
    notice.textContent = error.message;
    button.disabled = false;
  }
}

async function rebuildCompiled() {
  el.rebuildButton.disabled = true;
  el.rebuildNotice.hidden = false;
  el.rebuildNotice.className = "notice";
  el.rebuildNotice.textContent = "正在重建…";
  try {
    await fetchJson("/__action/rebuild-compiled", { method: "POST" });
    el.rebuildNotice.className = "notice success";
    el.rebuildNotice.textContent = "Compiled Memory 已重建。";
    state.manifest = await fetchJson("/__data/manifest.json");
    renderSources();
  } catch (error) {
    el.rebuildNotice.className = "notice error";
    el.rebuildNotice.textContent = error.message;
  } finally {
    el.rebuildButton.disabled = false;
  }
}

el.trackerInput.addEventListener("change", async (event) => {
  const file = event.target.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    if (!parsed.posts || (typeof parsed.posts !== "object" && !Array.isArray(parsed.posts))) throw new Error("找不到 posts 資料");
    state.tracker = parsed;
    state.isSample = false;
    state.selectedPostId = normalizePosts(parsed)[0]?.id || null;
    renderAll();
    toast(`已匯入 ${normalizePosts(parsed).length} 篇貼文`);
  } catch (error) {
    toast(`匯入失敗：${error.message}`);
  }
  event.target.value = "";
});

document.querySelectorAll("[data-period]").forEach((button) => button.addEventListener("click", () => {
  state.period = button.dataset.period;
  document.querySelectorAll("[data-period]").forEach((item) => item.classList.toggle("is-active", item === button));
  renderAll();
}));
el.taskInput.addEventListener("input", updateInputCount);
el.taskInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !el.submitTask.disabled) {
    event.preventDefault();
    el.submitTask.click();
  }
});
el.clearTask.addEventListener("click", () => { el.taskInput.value = ""; updateInputCount(); });
el.submitTask.addEventListener("click", submitTask);
document.querySelectorAll("[data-token-mode]").forEach((button) => {
  button.addEventListener("click", () => saveTokenMode(button.dataset.tokenMode));
});
el.refreshTokenCache.addEventListener("click", refreshTokenCache);
el.refreshTasks.addEventListener("click", loadTasks);
el.rebuildButton.addEventListener("click", rebuildCompiled);
el.refreshIdeas.addEventListener("click", () => { renderIdeas(); toast("已依目前資料重新整理靈感"); });
el.refreshLiveIdeas.addEventListener("click", () => loadLiveIdeas(true));
el.translateLiveIdeas.addEventListener("click", translateLiveIdeas);
el.inspirationQuery.addEventListener("keydown", (event) => {
  if (event.key === "Enter") loadLiveIdeas(true);
});
el.inspirationQuery.addEventListener("input", () => {
  state.topicLockTouched = true;
  state.topicLock = splitTopicLock(el.inspirationQuery.value);
  renderTopicLock();
});
el.saveAudience.addEventListener("click", saveAudience);
el.rebuildAudience.addEventListener("click", rebuildAudience);
el.providerSelect.addEventListener("change", () => { state.selectedProvider = el.providerSelect.value; state.selectedModel = ""; renderModelSelects(); });
el.modelSelect.addEventListener("change", () => { state.selectedModel = el.modelSelect.value; renderModelSelects(); });
el.audienceProviderSelect.addEventListener("change", () => { state.audienceProvider = el.audienceProviderSelect.value; state.audienceModel = ""; renderModelSelects(); });
el.audienceModelSelect.addEventListener("change", () => { state.audienceModel = el.audienceModelSelect.value; });
el.globalProviderSelect.addEventListener("change", () => saveGlobalProvider(el.globalProviderSelect.value));
el.refreshProviders.addEventListener("click", refreshProviders);
el.audiencePostInput.addEventListener("input", updateAudienceInput);
el.audiencePostInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !el.runAudienceValidation.disabled) {
    event.preventDefault();
    el.runAudienceValidation.click();
  }
});
el.clearAudiencePost.addEventListener("click", () => { el.audiencePostInput.value = ""; updateAudienceInput(); });
el.runAudienceValidation.addEventListener("click", runAudienceValidation);
el.audienceFollowUpInput.addEventListener("input", () => {
  const taskId = state.audienceTaskId;
  el.audienceFollowUpCount.textContent = `${fullNumber(el.audienceFollowUpInput.value.length)} / 20,000`;
  el.sendAudienceFollowUp.disabled = !el.audienceFollowUpInput.value.trim();
  if (taskId) saveFollowUpDraft(taskId, el.audienceFollowUpInput.value);
});
el.audienceFollowUpInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !el.sendAudienceFollowUp.disabled) {
    event.preventDefault();
    el.sendAudienceFollowUp.click();
  }
});
el.sendAudienceFollowUp.addEventListener("click", () => {
  if (state.audienceTaskId) submitFollowUp(state.audienceTaskId, "audience");
});
el.copyAudienceResult.addEventListener("click", () => {
  const taskId = el.copyAudienceResult.dataset.taskId;
  if (taskId) copyTaskResult(taskId);
});
document.querySelectorAll("[data-audience-tab]").forEach((button) => {
  button.addEventListener("click", () => switchAudienceTab(button.dataset.audienceTab));
});
el.openOnboarding.addEventListener("click", () => { el.onboarding.hidden = false; renderOnboarding(); });
el.closeOnboarding.addEventListener("click", () => { el.onboarding.hidden = true; });
el.finishOnboarding.addEventListener("click", finishOnboarding);
el.validateThreadsToken.addEventListener("click", validateThreadsToken);
el.syncThreadsData.addEventListener("click", startThreadsSync);
el.searchInput.addEventListener("input", () => { state.search = el.searchInput.value; renderLibrary(); });
el.sortSelect.addEventListener("change", () => { state.sort = el.sortSelect.value; renderLibrary(); });
el.menuButton.addEventListener("click", () => el.sidebar.classList.toggle("is-open"));
document.querySelectorAll(".nav-link").forEach((link) => link.addEventListener("click", () => {
  el.sidebar.classList.remove("is-open");
}));
window.addEventListener("hashchange", renderRoute);

async function init() {
  state.topicLock = trackerTopicLock(normalizePosts(state.tracker));
  el.inspirationQuery.value = state.topicLock.join("｜");
  renderRoute();
  renderAll();
  await loadServerState();
  renderAll();
  updateAudienceInput();
}

init();
