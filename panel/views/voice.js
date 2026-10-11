(function () {
  "use strict";

  /* Voice: what the checker has learned about how you write, and what you can edit. */

  const AKB = window.AKB;
  const { t, h, icon, data, engine, fmt, ui } = AKB;
  const $ = (id) => document.getElementById(id);

  const labelFor = (prefix, key) => {
    const k = `${prefix}.${key}`;
    return AKB.has(k) ? t(k) : String(key).replace(/_/g, " ");
  };
  const showValue = (v, k) => (typeof v === "number" && /_rate$/.test(k || "") && v <= 1 ? fmt.pct(v) : typeof v === "number" ? (Number.isInteger(v) ? fmt.int(v) : fmt.one(v)) : Array.isArray(v) ? v.join("、") : String(v));

  function evalHtml(ev) {
    if (!ev || ev.auc == null)
      return h`<p class="muted">${t("voice.evalNone")}</p><p class="muted">${t("voice.evalExplain")}</p>`;
    const pct = Math.round(ev.auc * 100);
    const read = pct >= 85 ? "good" : pct >= 70 ? "ok" : "weak";
    const fam = ev.families && typeof ev.families === "object" ? Object.entries(ev.families).filter(([, v]) => typeof v === "number") : [];
    return h`<div class="stat-row"><span class="stat-big">${pct}%</span><span class="chip chip-${read === "good" ? "done" : read === "ok" ? "mixed" : "warn"}">${t("voice.eval." + read)}</span></div>
      <p>${t("voice.evalPlain", { pct })}</p>
      <p class="muted">${t("voice.evalExplain")}${ev.n ? " " + t("voice.evalN", { n: ev.n }) : ""}</p>
      ${fam.length ? h`<ul class="rank">${fam.map(([k, v]) => h`<li class="rank-row"><span class="rank-label">${labelFor("voice.fam", k)}</span><span class="bar"><span class="bar-fill" data-w="${Math.round(v * 100)}"></span></span><span class="rank-val">${Math.round(v * 100)}%</span></li>`)}</ul>` : ""}`;
  }

  function neverHtml() {
    const items = view.ui.never || [];
    return h`<div class="chips">${items.map((x, i) => h`<span class="chip-edit">${x}<button type="button" class="chip-x" data-action="delNever" data-i="${i}" aria-label="${t("voice.remove", { word: x })}">${icon("x")}</button></span>`)}${!items.length ? h`<span class="muted">${t("voice.neverEmpty")}</span>` : ""}</div>`;
  }

  const view = (AKB.views.voice = {
    ui: {},
    async load() {
      const raw = await data.call("GET", "/api/voice");
      const v = engine.normalizeVoice(raw);
      view.ui.never = v.never.slice();
      view.ui.dirty = false;
      return { v };
    },
    render({ v }) {
      if (!v.built)
        return h`<div class="page narrow"><section class="card" data-host>${ui.empty(t("voice.notBuilt"), t("voice.notBuiltBody"), h`<button type="button" class="btn btn-primary" data-action="build">${t("voice.build")}</button>`)}</section></div>`;
      const cardEntries = Object.entries(v.card).filter(([k, val]) => k !== "summary" && k !== "text" && val != null && val !== "" && typeof val !== "object");
      const summary = v.card.summary || v.card.text || "";
      const statKeys = [...new Set(v.registers.flatMap((r) => Object.keys(r.stats || {}).filter((k) => typeof r.stats[k] === "number" && k !== "n" && k !== "count")))];
      return h`<div class="page">
        <div class="grid-2">
          <section class="card" aria-labelledby="vcTitle">
            <div class="card-head"><h2 id="vcTitle" class="card-title">${t("voice.cardTitle")}</h2>${v.confidence ? h`<span class="chip">${t("voice.confidence", { level: AKB.has("level." + v.confidence) ? t("level." + v.confidence) : v.confidence })}</span>` : ""}</div>
            ${summary ? h`<p class="lead">${summary}</p>` : ""}
            ${cardEntries.length ? h`<dl class="facts">${cardEntries.map(([k, val]) => h`<div><dt>${labelFor("voice.card", k)}</dt><dd>${showValue(val, k)}</dd></div>`)}</dl>` : ""}
            ${v.notes ? h`<h3 class="sub-title">${t("voice.notes")}</h3><p class="prose-plain">${v.notes}</p>` : ""}
          </section>
          <section class="card" aria-labelledby="vrTitle">
            <h2 id="vrTitle" class="card-title">${t("voice.registers")}</h2>
            <p class="muted">${t("voice.registersNote")}</p>
            ${v.registers.length
              ? h`<div class="table-wrap"><table class="table"><thead><tr><th scope="col">${t("voice.register")}</th><th scope="col" class="num">${t("voice.posts")}</th>${statKeys.map((k) => h`<th scope="col" class="num">${labelFor("voice.stat", k)}</th>`)}</tr></thead>
                <tbody>${v.registers.map((r) => h`<tr><th scope="row">${AKB.formatLabel(r.name)}</th><td class="num">${r.n == null ? "—" : fmt.int(r.n)}</td>${statKeys.map((k) => h`<td class="num">${typeof r.stats[k] === "number" ? showValue(r.stats[k], k) : "—"}</td>`)}</tr>`)}</tbody></table></div>`
              : h`<p class="muted">${t("voice.noRegisters")}</p>`}
          </section>
        </div>
        <section class="card" aria-labelledby="vhTitle">
          <h2 id="vhTitle" class="card-title">${t("voice.habits")}</h2>
          <p class="muted">${t("voice.habitsNote")}</p>
          ${v.habits.length ? h`<div class="chips">${v.habits.map((x) => h`<span class="chip">${x.phrase}${x.count != null ? h` <span class="muted">×${x.count}</span>` : ""}</span>`)}</div>` : h`<p class="muted">${t("voice.noHabits")}</p>`}
        </section>
        <div class="grid-2">
          <section class="card" aria-labelledby="vnTitle" data-host>
            <h2 id="vnTitle" class="card-title">${t("voice.never")}</h2>
            <p class="muted">${t("voice.neverNote")}</p>
            <div id="neverList">${neverHtml()}</div>
            <form class="inline-form" data-action="addNever" autocomplete="off">
              <label class="visually-hidden" for="neverInput">${t("voice.neverAdd")}</label>
              <input id="neverInput" class="input" maxlength="40" placeholder="${t("voice.neverAdd")}" />
              <button type="submit" class="btn btn-secondary">${t("voice.add")}</button>
            </form>
            <div class="actions-row"><button type="button" class="btn" id="neverSave" data-action="saveNever" ${view.ui.dirty ? "" : "disabled"}>${t("common.save")}</button></div>
          </section>
          <section class="card" aria-labelledby="vlTitle">
            <h2 id="vlTitle" class="card-title">${t("voice.learned")}</h2>
            <p class="muted">${t("voice.learnedNote")}</p>
            ${v.learned.length ? h`<ul class="plain">${v.learned.map((x) => h`<li>${x}</li>`)}</ul>` : h`<p class="muted">${t("voice.learnedNone")}</p>`}
          </section>
        </div>
        <div class="grid-2">
          <section class="card" aria-labelledby="veTitle">
            <h2 id="veTitle" class="card-title">${t("voice.edits")}</h2>
            <p class="muted">${t("voice.editsNote")}</p>
            ${v.edits.length ? h`<ul class="edits">${v.edits.slice(0, 8).map(view.edit)}</ul>` : h`<p class="muted">${t("voice.editsNone")}</p>`}
          </section>
          <section class="card" aria-labelledby="vdTitle">
            <h2 id="vdTitle" class="card-title">${t("voice.evalTitle")}</h2>
            ${evalHtml(v.eval)}
          </section>
        </div>
      </div>`;
    },
    edit(e) {
      const removed = (e.removed || []).map((x) => h`<del>${x}</del>`);
      const added = (e.added || []).map((x) => h`<ins>${x}</ins>`);
      const rep = (e.replaced || []).map((r) => h`<span><del>${r.from}</del> → <ins>${r.to}</ins></span>`);
      return h`<li class="edit"><div class="edit-head"><span class="muted">${e.ts ? fmt.dateTime(e.ts) : ""}</span>${typeof e.similarity === "number" ? h`<span class="muted">${t("voice.similar", { pct: Math.round(e.similarity * 100) })}</span>` : ""}</div>
        <p class="edit-body">${[...removed, ...added, ...rep].length ? [...removed, ...added, ...rep].flatMap((x, i) => [i ? " " : "", x]) : h`<span class="muted">${t("voice.noChange")}</span>`}</p></li>`;
    },
    paintNever() {
      AKB.setHTML($("neverList"), neverHtml());
      const b = $("neverSave");
      if (b) b.disabled = !view.ui.dirty;
    },
    actions: {
      async build(el) {
        el.disabled = true;
        try {
          await data.call("POST", "/api/voice/build", {});
          AKB.app.reload();
        } catch (e) {
          el.disabled = false;
          throw e;
        }
      },
      addNever() {
        const input = $("neverInput");
        const word = input.value.trim();
        if (!word) return input.focus();
        if (!view.ui.never.includes(word)) view.ui.never.push(word);
        view.ui.dirty = true;
        input.value = "";
        view.paintNever();
        input.focus();
      },
      delNever(el) {
        view.ui.never.splice(Number(el.dataset.i), 1);
        view.ui.dirty = true;
        view.paintNever();
      },
      async saveNever(el) {
        el.disabled = true;
        try {
          await data.call("PUT", "/api/voice/never", { items: view.ui.never });
          view.ui.dirty = false;
          AKB.toast(t("voice.neverSaved"));
          data.invalidate("status");
        } finally {
          el.disabled = !view.ui.dirty;
        }
      },
    },
  });
})();
