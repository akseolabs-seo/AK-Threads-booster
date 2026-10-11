(function () {
  "use strict";

  /* Today: what to do next, how the last post did against the personal baseline,
     whether the data is stale, and the top three ideas. */

  const AKB = window.AKB;
  const { t, h, icon, data, engine, fmt, ui } = AKB;

  const view = (AKB.views.today = {
    ui: {},
    async load() {
      const status = await data.status(true);
      const found = !status.tracker || status.tracker.found !== false;
      const [tracker, ws] = await Promise.all([found ? data.tracker() : Promise.resolve(null), data.workspace()]);
      const posts = tracker ? tracker.posts : [];
      const now = new Date();
      const lastUpdated = (tracker && tracker.last_updated) || (status.tracker && status.tracker.last_updated);
      const fresh = engine.freshness(lastUpdated, now);
      const last = engine.lastPublished(posts, now);
      const ann = last.post && tracker ? tracker.annotated.get(last.post.id) : null;
      const openIdeas = ws.ideas.filter((i) => (i.status || "open") === "open");
      const upcoming = ws.queue.filter((q) => new Date(q.slot) > now).sort((a, b) => new Date(a.slot) - new Date(b.slot))[0] || null;
      const best = engine.bestTime(posts);
      const action = engine.nextAction({ hasTracker: found && posts.length > 0, fresh, drafts: ws.drafts, ideas: openIdeas });
      return { status, found, posts, fresh, lastUpdated, last, ann, openIdeas, upcoming, best, action, drafts: ws.drafts, sync: status.sync || {} };
    },
    render(d) {
      const a = d.action;
      const brief = (text) => ui.firstLine(text).slice(0, 40);
      const heroByKind = {
        connect: { title: t("today.connect"), body: t("today.connectBody"), btn: h`<a class="btn btn-primary" href="#settings">${t("today.toSettings")}</a>` },
        sync: { title: t("today.syncTitle", { n: a.days == null ? "?" : a.days }), body: t("today.syncBody"), btn: h`<button type="button" class="btn btn-primary" data-action="sync">${icon("refresh")}${t("today.syncNow")}</button>` },
        finishDraft: { title: t("today.finishDraft", { text: a.draft && brief(a.draft.text) }), body: t("today.finishDraftBody"), btn: h`<button type="button" class="btn btn-primary" data-action="resumeDraft">${icon("compose")}${t("today.continue")}</button>` },
        startIdea: { title: t("today.startIdea", { text: a.idea && a.idea.text.slice(0, 40) }), body: t("today.startIdeaBody"), btn: h`<button type="button" class="btn btn-primary" data-action="writeIdea" data-id="${a.idea && a.idea.id}">${icon("compose")}${t("today.startWriting")}</button>` },
        captureIdea: { title: t("today.capture"), body: t("today.captureBody"), btn: h`<button type="button" class="btn btn-primary" data-action="captureIdea">${icon("plus")}${t("today.addIdea")}</button>` },
      };
      const hero = heroByKind[a.kind];
      const todayLine = d.last.todayCount ? t("today.postedToday", { n: d.last.todayCount }) : t("today.notYetToday");

      return h`<div class="page today" data-host>
        <section class="hero card" aria-labelledby="heroTitle">
          <p class="muted">${todayLine}</p>
          <h2 id="heroTitle" class="hero-title">${hero.title}</h2>
          <p class="muted">${hero.body}</p>
          <div class="actions-row">${hero.btn}</div>
        </section>
        <div class="grid-2">
          ${view.lastCard(d)}
          ${view.slotCard(d)}
        </div>
        <div class="grid-2">
          ${view.freshCard(d)}
          ${view.ideasCard(d)}
        </div>
      </div>`;
    },
    lastCard(d) {
      const p = d.last.post;
      if (!p)
        return h`<section class="card"><h2 class="card-title">${t("today.lastTitle")}</h2>${ui.empty(t("today.noPosts"), t("today.noPostsBody"))}</section>`;
      const views = engine.viewsOf(p);
      const b = d.ann && d.ann.baseline;
      const m = p.metrics || {};
      return h`<section class="card" aria-labelledby="lastTitle">
        <div class="card-head"><h2 id="lastTitle" class="card-title">${d.last.isYesterday ? t("today.lastTitle") : t("today.latestTitle")}</h2><span class="muted">${fmt.day(p.created_at)}</span></div>
        <div class="stat-row"><span class="stat-big">${fmt.num(views)}</span><span class="muted">${t("common.views")}</span>${d.ann ? ui.delta(d.ann.delta) : ""}</div>
        ${b && b.reliable
          ? h`<p class="muted">${t("today.vsBaseline", { base: fmt.num(b.value) })} · ${t("common.sample", { n: b.n })}</p>`
          : h`<p class="muted">${t("today.noBaseline", { n: b ? b.n : 0 })}</p>`}
        <p class="quote">${p.text}</p>
        <p class="muted">${t("today.counts", { likes: fmt.num(m.likes), replies: fmt.num(m.replies), reposts: fmt.num(m.reposts) })}</p>
      </section>`;
    },
    slotCard(d) {
      let body;
      if (d.upcoming) {
        body = h`<p class="stat-mid">${fmt.dateTime(d.upcoming.slot)}</p><p class="muted">${d.upcoming.note || t("today.slotPlanned")}</p>`;
      } else if (d.best.block || d.best.weekday) {
        const parts = [];
        if (d.best.weekday) parts.push(t("today.bestWeekday", { day: fmt.weekday(d.best.weekday.key), n: d.best.weekday.n }));
        if (d.best.block) parts.push(t("today.bestBlock", { slot: fmt.slot(d.best.block.key), n: d.best.block.n }));
        body = h`<p class="stat-mid">${d.best.block ? fmt.slot(d.best.block.key) : fmt.weekday(d.best.weekday.key)}</p><p class="muted">${t("today.bestFrom")}</p><ul class="plain">${parts.map((x) => h`<li>${x}</li>`)}</ul>`;
      } else {
        body = h`<p class="muted">${t("today.slotNone", { min: engine.MIN_SAMPLE })}</p>`;
      }
      return h`<section class="card"><h2 class="card-title">${d.upcoming ? t("today.slotTitle") : t("today.bestTitle")}</h2>${body}</section>`;
    },
    freshCard(d) {
      const f = d.fresh;
      const running = d.sync && d.sync.state === "running";
      return h`<section class="card" data-host>
        <h2 class="card-title">${t("today.freshTitle")}</h2>
        <p class="stat-mid"><span class="chip ${f.stale ? "chip-warn" : "chip-done"}">${f.known ? (f.days === 0 ? t("today.freshToday") : t("today.freshDays", { n: f.days })) : t("today.freshUnknown")}</span></p>
        <p class="muted">${d.lastUpdated ? t("today.lastUpdate", { when: fmt.rel(d.lastUpdated) }) : t("today.noUpdate")} · ${t("today.postCount", { n: d.posts.length })}</p>
        <div class="actions-row"><button type="button" class="btn btn-secondary" data-action="sync" ${running ? "disabled" : ""}>${icon("refresh")}${running ? t("today.syncing") : t("today.syncNow")}</button></div>
      </section>`;
    },
    ideasCard(d) {
      const top = d.openIdeas.slice(0, 3);
      return h`<section class="card">
        <div class="card-head"><h2 class="card-title">${t("today.ideasTitle")}</h2><a class="link" href="#ideas">${t("today.allIdeas", { n: d.openIdeas.length })}</a></div>
        ${top.length
          ? h`<ul class="rows">${top.map((i) => h`<li class="row"><span class="row-main">${i.text}</span><button type="button" class="btn btn-sm btn-quiet" data-action="writeIdea" data-id="${i.id}">${t("today.startWriting")}</button></li>`)}</ul>`
          : ui.empty(t("today.noIdeas"), t("today.noIdeasBody"), h`<button type="button" class="btn btn-sm" data-action="captureIdea">${icon("plus")}${t("today.addIdea")}</button>`)}
      </section>`;
    },
    actions: {
      async sync(el) {
        el.disabled = true;
        try {
          await data.call("POST", "/api/threads/sync", {});
          data.invalidate("status", "tracker");
          AKB.toast(t("today.syncStarted"));
          setTimeout(() => AKB.app.reload(), 1500);
        } catch (e) {
          el.disabled = false;
          throw e;
        }
      },
      writeIdea(el) {
        const idea = AKB.app.view().data.openIdeas.find((i) => i.id === el.dataset.id);
        if (!idea) return;
        AKB.compose.open({ brief: idea.text, idea_id: idea.id });
        AKB.app.go("compose");
      },
      resumeDraft() {
        const dr = AKB.app.view().data.action.draft;
        AKB.compose.open({ text: dr.text || "", brief: dr.brief || "", draft_id: dr.id, idea_id: dr.idea_id || null });
        AKB.app.go("compose");
      },
      captureIdea() {
        AKB.ideasFocus = true;
        AKB.app.go("ideas");
      },
    },
  });
})();
