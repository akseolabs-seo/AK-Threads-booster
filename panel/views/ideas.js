(function () {
  "use strict";

  /* Ideas: one-line capture that is always ready, single-key triage. */

  const AKB = window.AKB;
  const { t, h, icon, data, fmt, ui } = AKB;
  const $ = (id) => document.getElementById(id);
  const statusOf = (i) => i.status || "open";

  const view = (AKB.views.ideas = {
    ui: { filter: "open", sel: null },
    async load() {
      view.ui.fresh = true;
      return { ws: await data.workspace(true) };
    },
    list(d) {
      const items = d.ws.ideas.filter((i) => statusOf(i) === view.ui.filter).sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
      if (!items.find((i) => i.id === view.ui.sel)) view.ui.sel = items[0] ? items[0].id : null;
      return items;
    },
    render(d) {
      const count = (s) => d.ws.ideas.filter((i) => statusOf(i) === s).length;
      const items = view.list(d);
      const f = view.ui.filter;
      return h`<div class="page narrow">
        <form class="card capture" data-action="add" data-host autocomplete="off">
          <label class="visually-hidden" for="ideaInput">${t("ideas.captureLabel")}</label>
          <input id="ideaInput" class="input input-lg" maxlength="280" placeholder="${t("ideas.placeholder")}" />
          <button type="submit" class="btn btn-primary">${icon("plus")}${t("ideas.add")}</button>
        </form>
        <div class="seg" role="group" aria-label="${t("ideas.filter")}">
          ${["open", "drafted", "archived"].map((s) => h`<button type="button" class="seg-btn" aria-pressed="${f === s}" data-action="filter" data-value="${s}">${t("ideas.f." + s)} <span class="muted">${count(s)}</span></button>`)}
        </div>
        <section class="card flush" data-host>
          ${items.length
            ? h`<ul class="rows rows-select" id="ideaList">${items.map((i) => view.row(i, f))}</ul>`
            : ui.empty(t("ideas.empty." + f), f === "open" ? t("ideas.emptyBody") : "")}
        </section>
        ${f === "open" && items.length ? h`<p class="muted keys-note">${t("ideas.keys")}</p>` : ""}
      </div>`;
    },
    row(i, f) {
      return h`<li class="row ${i.id === view.ui.sel ? "is-selected" : ""}" data-id="${i.id}" data-action="select" tabindex="-1">
        <span class="row-main">${i.text}<span class="row-sub muted">${fmt.rel(i.created_at)}</span></span>
        <span class="row-actions">
          ${f === "open"
            ? h`<button type="button" class="btn btn-sm" data-action="toDraft" data-id="${i.id}" title="d">${icon("compose")}${t("ideas.toDraft")}</button><button type="button" class="btn btn-sm btn-quiet" data-action="archive" data-id="${i.id}" title="a">${icon("archive")}${t("ideas.archive")}</button>`
            : h`<button type="button" class="btn btn-sm btn-quiet" data-action="restore" data-id="${i.id}">${icon("undo")}${t("ideas.restore")}</button>`}
        </span>
      </li>`;
    },
    after() {
      if (view.ui.fresh) {
        view.ui.fresh = false;
        AKB.ideasFocus = false;
        $("ideaInput").focus({ preventScroll: true });
      }
    },
    async mutate(el, fn) {
      const ws = await data.saveWorkspace((w) => {
        fn(w);
        return w;
      });
      AKB.app.view().data.ws = ws;
      AKB.app.repaint();
    },
    onKey(event) {
      const cur = AKB.app.view();
      if (!cur || cur.id !== "ideas" || event.ctrlKey || event.metaKey || event.altKey) return false;
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)) return false;
      if (document.querySelector("dialog[open]")) return false;
      const items = view.list(cur.data);
      const i = items.findIndex((x) => x.id === view.ui.sel);
      if (event.key === "j" || event.key === "k") {
        const next = items[Math.min(items.length - 1, Math.max(0, i + (event.key === "j" ? 1 : -1)))];
        if (next) {
          view.ui.sel = next.id;
          AKB.app.repaint();
          const row = document.querySelector(`[data-id="${CSS.escape(next.id)}"]`);
          if (row) row.scrollIntoView({ block: "nearest" });
        }
        event.preventDefault();
        return true;
      }
      const sel = items[i];
      if (sel && view.ui.filter === "open" && (event.key === "d" || event.key === "a")) {
        event.preventDefault();
        const anchor = document.querySelector(`[data-id="${CSS.escape(sel.id)}"]`) || $("view");
        const run = event.key === "d" ? view.actions.toDraft : view.actions.archive;
        Promise.resolve(run({ dataset: { id: sel.id }, closest: (s) => anchor.closest(s) })).catch((e) => AKB.fail(anchor, e));
        return true;
      }
      return false;
    },
    actions: {
      async add(form) {
        const input = $("ideaInput");
        const text = input.value.trim();
        if (!text) return input.focus();
        await view.mutate(form, (ws) => ws.ideas.unshift({ id: AKB.uid("i"), text, created_at: new Date().toISOString(), status: "open" }));
        const again = $("ideaInput");
        if (again) again.focus();
      },
      filter(el) {
        view.ui.filter = el.dataset.value;
        AKB.app.repaint();
      },
      select(el, event) {
        if (event.target.closest("button")) return;
        view.ui.sel = el.dataset.id;
        AKB.app.repaint();
      },
      async toDraft(el) {
        const idea = AKB.app.view().data.ws.ideas.find((i) => i.id === el.dataset.id);
        if (!idea) return;
        await view.mutate(el, (ws) => {
          const it = ws.ideas.find((i) => i.id === idea.id);
          if (it) it.status = "drafted";
        });
        AKB.compose.open({ brief: idea.text, idea_id: idea.id });
        AKB.app.go("compose");
      },
      archive: (el) => view.mutate(el, (ws) => {
        const it = ws.ideas.find((i) => i.id === el.dataset.id);
        if (it) it.status = "archived";
      }),
      restore: (el) => view.mutate(el, (ws) => {
        const it = ws.ideas.find((i) => i.id === el.dataset.id);
        if (it) it.status = "open";
      }),
    },
  });
})();
