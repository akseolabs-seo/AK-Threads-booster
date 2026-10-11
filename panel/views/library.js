(function () {
  "use strict";

  /* Library: searchable history with delta vs baseline and a side sheet per post. */

  const AKB = window.AKB;
  const { t, h, icon, data, engine, fmt, ui } = AKB;
  const $ = (id) => document.getElementById(id);
  const PAGE = 80;

  const view = (AKB.views.library = {
    ui: { query: "", sort: "newest", format: "", topic: "", limit: PAGE },
    async load() {
      const tracker = await data.tracker();
      const topics = [...new Set(tracker.posts.flatMap(engine.topicKeys))].sort();
      const formats = [...new Set(tracker.posts.map(engine.formatKey))].filter(Boolean).sort();
      return { tracker, topics, formats };
    },
    filtered(d) {
      const u = view.ui;
      const rows = engine.filterPosts(d.tracker.posts, { query: u.query, format: u.format, topic: u.topic });
      return engine.sortPosts(rows, u.sort, d.tracker.annotated);
    },
    render(d) {
      const u = view.ui;
      if (!d.tracker.posts.length) return h`<div class="page"><section class="card">${ui.empty(t("library.empty"), t("library.emptyBody"))}</section></div>`;
      const opt = (value, label, cur) => h`<option value="${value}" ${value === cur ? "selected" : ""}>${label}</option>`;
      return h`<div class="page">
        <div class="toolbar" role="search">
          <div class="search-field">${icon("search")}<input id="libSearch" type="search" class="input" data-bind="q" data-search value="${u.query}" placeholder="${t("library.search")}" aria-label="${t("library.search")}" autocomplete="off" /></div>
          <select class="input" data-bind="sort" aria-label="${t("library.sort")}">${["newest", "oldest", "views", "replies", "delta"].map((s) => opt(s, t("library.sort." + s), u.sort))}</select>
          <select class="input" data-bind="format" aria-label="${t("library.format")}">${opt("", t("library.allFormats"), u.format)}${d.formats.map((f) => opt(f, AKB.formatLabel(f), u.format))}</select>
          <select class="input" data-bind="topic" aria-label="${t("library.topic")}">${opt("", t("library.allTopics"), u.topic)}${d.topics.map((x) => opt(x, x, u.topic))}</select>
        </div>
        <section class="card flush" id="libList" aria-live="polite">${view.listHtml(d)}</section>
      </div>`;
    },
    listHtml(d) {
      const rows = view.filtered(d);
      const shown = rows.slice(0, view.ui.limit);
      if (!rows.length) return ui.empty(t("library.noMatch"), t("library.noMatchBody"));
      const ann = d.tracker.annotated;
      return h`<p class="list-count muted">${t("library.count", { shown: shown.length, total: rows.length })}</p>
        <ul class="posts">${shown.map((p) => {
          const a = ann.get(p.id);
          return h`<li><button type="button" class="post-row" data-action="peek" data-id="${p.id}">
            <span class="post-date muted">${fmt.date(p.created_at)}</span>
            <span class="post-main"><span class="post-text">${p.text}</span><span class="post-tags">${[AKB.formatLabel(engine.formatKey(p)), ...engine.topicKeys(p)].filter(Boolean).map((x) => h`<span class="tag">${x}</span>`)}</span></span>
            <span class="post-views">${fmt.num(engine.viewsOf(p))}</span>
            <span class="post-delta">${ui.delta(a && a.delta)}</span>
          </button></li>`;
        })}</ul>
        ${rows.length > shown.length ? h`<div class="more"><button type="button" class="btn btn-secondary" data-action="more">${t("library.more")}</button></div>` : ""}`;
    },
    repaintList() {
      const cur = AKB.app.view();
      if (cur && cur.id === "library") AKB.setHTML($("libList"), view.listHtml(cur.data));
    },
    onInput(el) {
      if (el.dataset.bind === "q") {
        view.ui.query = el.value;
        view.ui.limit = PAGE;
        view.repaintList();
      }
    },
    onChange(el) {
      const k = el.dataset.bind;
      if (k === "q") return;
      view.ui[k] = el.value;
      view.ui.limit = PAGE;
      view.repaintList();
    },
    sheet(post, d) {
      const a = d.tracker.annotated.get(post.id);
      const m = post.metrics || {};
      const b = a && a.baseline;
      const snaps = (post.snapshots || []).map((s) => (typeof s === "number" ? s : s && typeof s.views === "number" ? s.views : null)).filter((x) => x != null);
      const stats = ["views", "likes", "replies", "reposts", "quotes", "shares"];
      return h`<div class="sheet-head"><div><h2 id="sheetTitle">${fmt.day(post.created_at)}</h2><p class="muted">${[AKB.formatLabel(engine.formatKey(post)), ...engine.topicKeys(post)].join(" · ")}</p></div><button type="button" class="icon-btn" data-shell="close-dialog" aria-label="${t("common.close")}">${icon("x")}</button></div>
        <div class="sheet-scroll" data-host>
          <p class="sheet-text">${post.text}</p>
          <dl class="metrics">${stats.map((k) => h`<div><dt>${t("metric." + k)}</dt><dd>${fmt.num(m[k])}</dd></div>`)}</dl>
          <div class="sheet-block">
            <h3 class="sub-title">${t("library.vsTitle")}</h3>
            ${b && b.reliable && a.delta.pct != null
              ? h`<p>${ui.delta(a.delta)} <span class="muted">${t("library.vsBody", { base: fmt.num(b.value), n: b.n })}</span></p>`
              : h`<p class="muted">${t("library.vsNone", { n: b ? b.n : 0, min: engine.MIN_SAMPLE })}</p>`}
            ${snaps.length > 1 ? h`<div class="spark-wrap">${AKB.chart.spark(snaps, "spark-lg")}<span class="muted">${t("library.snapshots", { n: snaps.length })}</span></div>` : ""}
          </div>
          <div class="actions-row">
            <button type="button" class="btn" data-action="followUp" data-id="${post.id}">${icon("compose")}${t("library.followUp")}</button>
            <button type="button" class="btn btn-secondary" data-action="evergreen" data-id="${post.id}">${icon("refresh")}${t("library.evergreen")}</button>
          </div>
          <div class="actions-row">
            <button type="button" class="btn btn-quiet btn-sm" data-action="copyPost" data-id="${post.id}">${icon("copy")}${t("common.copy")}</button>
            ${post.permalink ? h`<a class="btn btn-quiet btn-sm" href="${post.permalink}" target="_blank" rel="noopener noreferrer">${icon("external")}${t("library.openOnThreads")}</a>` : ""}
          </div>
        </div>`;
    },
    postOf: (id) => AKB.app.view().data.tracker.posts.find((p) => p.id === id),
    actions: {
      peek(el) {
        const post = view.postOf(el.dataset.id);
        if (!post) return;
        AKB.setHTML($("sheetBody"), view.sheet(post, AKB.app.view().data));
        AKB.dialog.open($("sheet"));
      },
      more() {
        view.ui.limit += PAGE;
        view.repaintList();
      },
      copyPost: (el) => AKB.copy(view.postOf(el.dataset.id).text),
      followUp(el) {
        const post = view.postOf(el.dataset.id);
        AKB.compose.open({ brief: t("library.followBrief", { text: post.text.slice(0, 160) }), ref: { id: post.id, kind: "followup" } });
        AKB.dialog.close($("sheet"));
        AKB.app.go("compose");
      },
      evergreen(el) {
        const post = view.postOf(el.dataset.id);
        AKB.compose.open({ brief: t("library.evergreenBrief"), text: post.text, ref: { id: post.id, kind: "evergreen" } });
        AKB.dialog.close($("sheet"));
        AKB.app.go("compose");
      },
    },
  });
})();
