(function () {
  "use strict";

  /* Insights: baseline trend and rankings, all computed in engine.js from the user's own
     posts. A ranking row with fewer than 3 posts is shown greyed, never as a finding. */

  const AKB = window.AKB;
  const { t, h, icon, data, engine, fmt, ui } = AKB;

  function rankCard(title, rank, label, hint) {
    const reliable = rank.rows.filter((r) => r.reliable);
    const max = Math.max(1, ...reliable.map((r) => r.median));
    return h`<section class="card" aria-label="${title}">
      <h2 class="card-title">${title}</h2>
      ${hint && h`<p class="muted">${hint}</p>`}
      ${rank.rows.length
        ? h`<ul class="rank">${rank.rows.map((r) => h`<li class="rank-row ${r.reliable ? "" : "is-thin"}">
            <span class="rank-label">${label(r.key)}</span>
            ${r.reliable
              ? h`<span class="bar"><span class="bar-fill" data-w="${Math.max(3, (r.median / max) * 100).toFixed(1)}"></span></span><span class="rank-val">${fmt.num(r.median)}</span><span class="rank-n muted">${t("common.sample", { n: r.n })}</span>`
              : h`<span class="rank-thin muted">${t("insights.thin", { n: r.n, min: rank.min })}</span>`}
          </li>`)}</ul>`
        : ui.empty(t("insights.noRows"))}
    </section>`;
  }

  const view = (AKB.views.insights = {
    ui: {},
    async load() {
      const tracker = await data.tracker();
      const posts = tracker.posts;
      return { posts, ins: engine.insights(posts), best: engine.bestTime(posts), trend: engine.trendSeries(posts, tracker.annotated) };
    },
    render(d) {
      if (d.posts.length < engine.MIN_SAMPLE) return h`<div class="page"><section class="card">${ui.empty(t("insights.tooFew"), t("insights.tooFewBody", { min: engine.MIN_SAMPLE }))}</section></div>`;
      const overall = d.ins.formats.overall;
      const b = d.best;
      const chart = AKB.chart.trend(d.trend);
      const first = d.trend[0];
      const last = d.trend[d.trend.length - 1];
      const lastBase = [...d.trend].reverse().find((r) => r.base != null);
      return h`<div class="page">
        <p class="muted lead-line">${t("insights.intro", { n: d.posts.length, median: fmt.num(overall), min: engine.MIN_SAMPLE })}</p>
        <section class="card" aria-labelledby="trendTitle">
          <div class="card-head"><h2 id="trendTitle" class="card-title">${t("insights.trendTitle")}</h2>
            <span class="legend"><span class="legend-dot"></span>${t("insights.legendPost")}<span class="legend-line"></span>${t("insights.legendBase", { n: engine.BASELINE_N })}</span></div>
          ${chart ? h`<div class="chart"><span class="chart-y chart-y-top">${fmt.num(chart.ymax)}</span><span class="chart-y chart-y-bottom">0</span>${chart.svg}</div>
            <div class="chart-x"><span>${fmt.day(first.t)}</span><span>${fmt.day(last.t)}</span></div>
            ${lastBase ? h`<p class="muted">${t("insights.trendNow", { base: fmt.num(lastBase.base) })}</p>` : ""}` : ui.empty(t("insights.noRows"))}
        </section>
        <section class="card best" aria-labelledby="bestTitle">
          <h2 id="bestTitle" class="card-title">${t("insights.bestTitle")}</h2>
          ${b.block || b.weekday
            ? h`<div class="best-grid">
                ${b.block ? h`<div><p class="stat-big">${fmt.slot(b.block.key)}</p><p class="muted">${t("insights.bestBlock", { median: fmt.num(b.block.median), n: b.block.n })}${b.block.vsOverall ? " · " + t("insights.vsAll", { x: b.block.vsOverall.toFixed(1) }) : ""}</p></div>` : ""}
                ${b.weekday ? h`<div><p class="stat-big">${fmt.weekday(b.weekday.key)}</p><p class="muted">${t("insights.bestBlock", { median: fmt.num(b.weekday.median), n: b.weekday.n })}${b.weekday.vsOverall ? " · " + t("insights.vsAll", { x: b.weekday.vsOverall.toFixed(1) }) : ""}</p></div>` : ""}
              </div><p class="muted">${t("insights.bestNote")}</p>`
            : h`<p class="muted">${t("insights.bestNone", { min: b.min })}</p>`}
        </section>
        <div class="grid-2">
          ${rankCard(t("insights.topics"), d.ins.topics, (k) => k, t("insights.rankHint"))}
          ${rankCard(t("insights.formats"), d.ins.formats, (k) => AKB.formatLabel(k), t("insights.rankHint"))}
          ${rankCard(t("insights.slots"), d.ins.blocks, (k) => fmt.slot(k), t("insights.rankHint"))}
          ${rankCard(t("insights.weekdays"), d.ins.weekdays, (k) => fmt.weekday(k), t("insights.rankHint"))}
        </div>
      </div>`;
    },
    actions: {},
  });
})();
