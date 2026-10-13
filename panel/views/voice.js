(function () {
  "use strict";

  /* Voice: how you write (signature moves, wording, rewrite rules, how you think), what the checker
     measured, and what you can edit. The raw numbers sit behind one disclosure. */

  const AKB = window.AKB;
  const { t, h, icon, data, engine, fmt, ui } = AKB;
  const $ = (id) => document.getElementById(id);

  const labelFor = (prefix, key) => {
    const k = `${prefix}.${key}`;
    return AKB.has(k) ? t(k) : String(key).replace(/_/g, " ");
  };
  const showValue = (v, k) => (typeof v === "number" && /_rate$/.test(k || "") && v <= 1 ? fmt.pct(v) : typeof v === "number" ? (Number.isInteger(v) ? fmt.int(v) : fmt.one(v)) : Array.isArray(v) ? v.join("、") : String(v));
  const pct = (x) => `${Math.round(x * 100)}%`;
  let pollTimer = 0;

  function evalHtml(ev) {
    if (!ev || ev.auc == null)
      return h`<p class="muted">${t("voice.evalNone")}</p><p class="muted">${t("voice.evalExplain")}</p>`;
    const p = Math.round(ev.auc * 100);
    const read = p >= 85 ? "good" : p >= 70 ? "ok" : "weak";
    const fam = ev.families && typeof ev.families === "object" ? Object.entries(ev.families).filter(([, v]) => typeof v === "number") : [];
    return h`<div class="stat-row"><span class="stat-big">${p}%</span><span class="chip chip-${read === "good" ? "done" : read === "ok" ? "mixed" : "warn"}">${t("voice.eval." + read)}</span></div>
      <p>${t("voice.evalPlain", { pct: p })}</p>
      <p class="muted">${t("voice.evalExplain")}${ev.n ? " " + t("voice.evalN", { n: ev.n }) : ""}</p>
      ${fam.length ? h`<ul class="rank">${fam.map(([k, v]) => h`<li class="rank-row"><span class="rank-label">${labelFor("voice.fam", k)}</span><span class="bar"><span class="bar-fill" data-w="${Math.round(v * 100)}"></span></span><span class="rank-val">${Math.round(v * 100)}%</span></li>`)}</ul>` : ""}`;
  }

  function neverHtml() {
    const items = view.ui.never || [];
    return h`<div class="chips">${items.map((x, i) => h`<span class="chip-edit">${x}<button type="button" class="chip-x" data-action="delNever" data-i="${i}" aria-label="${t("voice.remove", { word: x })}">${icon("x")}</button></span>`)}${!items.length ? h`<span class="muted">${t("voice.neverEmpty")}</span>` : ""}</div>`;
  }

  // --- moves ----------------------------------------------------------------------------------------
  function movesBlock(v) {
    const m = v.moves;
    if (!m) return h`<p class="muted">${t("voice.moves.none")}</p>`;
    const sel = view.ui.reg || "*|*|*";
    const regs = [m.overall, ...m.registers.filter((r) => r.n >= 8)];
    const cur = regs.find((r) => r.key === sel) || m.overall;
    const lead = cur.items.filter((i) => i.rate >= 0.05).slice(0, 10);
    const rest = cur.items.filter((i) => !lead.includes(i));
    return h`<div class="toolbar"><label class="visually-hidden" for="movesReg">${t("voice.moves.scope")}</label>
      <select id="movesReg" class="input" data-bind="movesReg">${regs.map((r) => h`<option value="${r.key}" ${r.key === cur.key ? "selected" : ""}>${r.key === "*|*|*" ? t("voice.moves.all") : AKB.formatLabel(r.label)} · ${t("voice.moves.n", { n: r.n })}</option>`)}</select></div>
      ${lead.length
        ? h`<ul class="moves">${lead.map((i) => h`<li class="move"><div class="move-head"><span class="move-name">${i.name}</span><span class="bar" role="img" aria-label="${i.name} ${pct(i.rate)}"><span class="bar-fill" data-w="${Math.round(i.rate * 100)}"></span></span><span class="move-rate">${pct(i.rate)}</span></div>${i.example ? h`<blockquote class="real-quote"><q>${i.example}</q></blockquote>` : ""}</li>`)}</ul>`
        : h`<p class="muted">${t("voice.moves.thin")}</p>`}
      ${rest.length ? h`<details class="disclosure"><summary>${icon("chevron", "icon-sm")}${t("voice.moves.rest", { n: rest.length })}</summary><ul class="plain">${rest.map((i) => h`<li>${i.name} <span class="muted">${pct(i.rate)}</span></li>`)}</ul></details>` : ""}
      <p class="muted">${t("voice.moves.note")}</p>`;
  }

  function habitsBlock(v) {
    const pairs = v.habitBasis === "pairs";
    return h`<p class="muted"><span class="chip ${pairs ? "chip-done" : "chip-warn"}">${pairs ? t("voice.habits.pairs") : t("voice.habits.generic")}</span> ${pairs ? t("voice.habits.pairsNote") : t("voice.habits.genericNote")}</p>
      ${v.habits.length ? h`<div class="chips">${v.habits.map((x) => h`<span class="chip">${x.phrase}${x.count != null ? h` <span class="muted">×${x.count}</span>` : ""}</span>`)}</div>` : h`<p class="muted">${t("voice.noHabits")}</p>`}`;
  }

  function rulesBlock(v) {
    if (!v.rules.length) return h`<p class="muted">${t("voice.rules.none")}</p>`;
    return h`<ul class="rules">${v.rules.map((r) => h`<li class="rule"><div class="rule-head"><strong>${r.name}</strong>${r.tentative ? h`<span class="chip chip-warn">${t("voice.tentative")}</span>` : ""}<span class="muted">${t("voice.support", { n: r.support || 0 })}</span></div>
      <p>${r.description}</p>
      ${(r.examples || []).map((e) => h`<div class="frag"><span class="frag-neutral"><span class="frag-tag">${t("voice.rules.neutral")}</span>${e.neutral}</span><span class="frag-arrow" aria-hidden="true">→</span><span class="frag-real"><span class="frag-tag">${t("voice.rules.real")}</span>${e.real}</span></div>`)}</li>`)}</ul>`;
  }

  function mindBlock(v) {
    if (!v.mind.total) return h`<p class="muted">${t("voice.mind.none")}</p>`;
    return h`${v.mind.groups.map((g) => h`<h3 class="sub-title">${t("voice.mind." + g.kind)}</h3>
      <ul class="mind">${g.items.map((it) => h`<li class="mind-item"><div class="mind-head"><span>${it.statement}</span>${it.tentative ? h`<span class="chip chip-warn">${t("voice.tentative")}</span>` : ""}<span class="muted mind-sup">${t("voice.support", { n: it.support || 0 })}</span></div>
        ${(it.evidence || []).length ? h`<details class="disclosure"><summary>${icon("chevron", "icon-sm")}${t("voice.mind.quotes", { n: it.evidence.length })}</summary>${it.evidence.map((e) => h`<blockquote class="real-quote"><q>${e.quote}</q></blockquote>`)}</details>` : ""}</li>`)}</ul>`)}`;
  }

  function pairsBody(v) {
    const p = v.pairs;
    const run = AKB.tasks.all().find((x) => x.action === "voice_build" && AKB.tasks.isActive(x));
    const last = AKB.tasks.all().find((x) => x.action === "voice_build");
    const enough = p.mode === "pairs";
    const secs = run ? Math.max(0, Math.round((Date.now() - new Date(run.created_at).getTime()) / 1000)) : 0;
    return h`<div class="stat-row"><span class="stat-big">${pct(p.ratio)}</span><span class="muted">${t("voice.pairs.count", { n: fmt.int(p.current), total: fmt.int(p.corpus) })}</span></div>
      <div class="bar" role="img" aria-label="${t("voice.pairs.count", { n: p.current, total: p.corpus })}"><span class="bar-fill" data-w="${Math.round(p.ratio * 100)}"></span></div>
      <p class="muted">${enough ? t("voice.pairs.enough") : t("voice.pairs.notEnough", { min: p.min || 25 })}</p>
      ${p.stale ? h`<p class="muted">${t("voice.pairs.stale", { n: p.stale })}</p>` : ""}
      ${p.approx ? h`<p class="muted">${t("voice.pairs.approx")}</p>` : ""}
      ${run ? h`<div class="aud-running" role="status"><span class="chip chip-running"><span class="pulse" aria-hidden="true"></span>${t("task.running")}</span><span>${t("voice.pairs.running", { time: fmt.ms(secs * 1000) })}</span><button type="button" class="btn btn-sm btn-quiet" data-action="cancelBuild" data-id="${run.id}">${t("common.cancel")}</button></div>`
        : last && view.ui.lastBuild === last.id && last.status === "failed" ? h`<div class="notice notice-error" role="alert"><div class="notice-body"><p>${last.error || t("error.unknown")}</p></div></div>`
        : last && view.ui.lastBuild === last.id && last.status === "done" ? h`<p>${icon("check", "icon-sm")} ${t("voice.pairs.done")}</p>` : ""}
      <div class="actions-row"><button type="button" class="btn ${p.current ? "btn-secondary" : ""}" data-action="buildDeep" ${run ? "disabled" : ""}>${icon("refresh")}${t("voice.pairs.action")}</button></div>
      <p class="muted">${t("voice.pairs.slow")}</p>`;
  }
  function pairsCard(v) {
    return h`<section class="card" aria-labelledby="vpTitle" data-host>
      <h2 id="vpTitle" class="card-title">${t("voice.pairs.title")}</h2>
      <p class="muted">${t("voice.pairs.note")}</p>
      <div id="pairsBody">${pairsBody(v)}</div>
    </section>`;
  }

  function holdoutCard(v) {
    const j = v.judge;
    const ho = v.holdout;
    return h`<section class="card" aria-labelledby="vhoTitle">
      <h2 id="vhoTitle" class="card-title">${t("voice.test.title")}</h2>
      <p class="muted">${t("voice.test.note")}</p>
      <dl class="facts"><div><dt>${t("voice.test.holdout")}</dt><dd>${ho.exists ? t("voice.test.holdoutN", { n: ho.count }) : t("voice.test.holdoutNone")}</dd></div>
        <div><dt>${t("voice.test.judge")}</dt><dd>${j && j.validation ? h`${pct(j.validation.accuracy)} <span class="muted">${pct(j.validation.lo)}–${pct(j.validation.hi)} · n=${j.validation.n}</span>` : t("voice.test.judgeNone")}</dd></div></dl>
      ${j ? h`<p class="muted">${j.validationOk === true ? t("voice.test.judgeOk") : j.validationOk === false ? t("voice.test.judgeBad") : t("voice.test.judgeUnknown")}</p>` : h`<p class="muted">${t("voice.test.judgeHow")}</p>`}
      <h3 class="sub-title">${t("voice.test.likenessTitle")}</h3>
      ${evalHtml(v.eval)}
    </section>`;
  }

  const view = (AKB.views.voice = {
    ui: { reg: "*|*|*" },
    async load() {
      const raw = await data.call("GET", "/api/voice");
      const v = engine.normalizeVoice(raw);
      view.ui.never = v.never.slice();
      view.ui.dirty = false;
      if (!view.unsub) view.unsub = AKB.tasks.listen(view.onTasks);
      return { v };
    },
    leave() {
      clearTimeout(pollTimer);
      if (view.unsub) view.unsub();
      view.unsub = null;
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
            ${v.notes ? h`<h3 class="sub-title">${t("voice.notes")}</h3><p class="prose-plain">${v.notes}</p>` : ""}
          </section>
          ${pairsCard(v)}
        </div>
        <section class="card" aria-labelledby="vmTitle">
          <h2 id="vmTitle" class="card-title">${t("voice.moves.title")}</h2>
          <p class="muted">${t("voice.moves.lead")}</p>
          <div id="movesBody">${movesBlock(v)}</div>
        </section>
        <div class="grid-2">
          <section class="card" aria-labelledby="vhTitle">
            <h2 id="vhTitle" class="card-title">${t("voice.habits")}</h2>
            ${habitsBlock(v)}
          </section>
          <section class="card" aria-labelledby="vmindT">
            <h2 id="vmindT" class="card-title">${t("voice.mind.title")}</h2>
            <p class="muted">${t("voice.mind.lead")}</p>
            ${mindBlock(v)}
          </section>
        </div>
        <section class="card" aria-labelledby="vrulesT">
          <h2 id="vrulesT" class="card-title">${t("voice.rules.title")}</h2>
          <p class="muted">${t("voice.rules.lead")}</p>
          ${rulesBlock(v)}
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
          ${holdoutCard(v)}
          <section class="card" aria-labelledby="veTitle">
            <h2 id="veTitle" class="card-title">${t("voice.edits")}</h2>
            <p class="muted">${t("voice.editsNote")}</p>
            ${v.edits.length ? h`<ul class="edits">${v.edits.slice(0, 8).map(view.edit)}</ul>` : h`<p class="muted">${t("voice.editsNone")}</p>`}
          </section>
        </div>
        <section class="card" aria-labelledby="vdetT">
          <details class="disclosure disclosure-flat"><summary id="vdetT">${icon("chevron", "icon-sm")}${t("voice.detail.title")}</summary>
            <p class="muted">${t("voice.detail.note")}</p>
            ${cardEntries.length ? h`<dl class="facts">${cardEntries.map(([k, val]) => h`<div><dt>${labelFor("voice.card", k)}</dt><dd>${showValue(val, k)}</dd></div>`)}</dl>` : ""}
            <h3 class="sub-title">${t("voice.registers")}</h3>
            <p class="muted">${t("voice.registersNote")}</p>
            ${v.registers.length
              ? h`<div class="table-wrap"><table class="table"><thead><tr><th scope="col">${t("voice.register")}</th><th scope="col" class="num">${t("voice.posts")}</th>${statKeys.map((k) => h`<th scope="col" class="num">${labelFor("voice.stat", k)}</th>`)}</tr></thead>
                <tbody>${v.registers.map((r) => h`<tr><th scope="row">${AKB.formatLabel(r.name)}</th><td class="num">${r.n == null ? "—" : fmt.int(r.n)}</td>${statKeys.map((k) => h`<td class="num">${typeof r.stats[k] === "number" ? showValue(r.stats[k], k) : "—"}</td>`)}</tr>`)}</tbody></table></div>`
              : h`<p class="muted">${t("voice.noRegisters")}</p>`}
          </details>
        </section>
      </div>`;
    },
    after(root, d) {
      view.syncPoll();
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
    // while voice_build runs, re-read GET /api/voice every few seconds: pairs_status is the progress
    syncPoll() {
      clearTimeout(pollTimer);
      const running = AKB.tasks.all().some((x) => x.action === "voice_build" && AKB.tasks.isActive(x));
      if (!running) return;
      pollTimer = setTimeout(async () => {
        const cur = AKB.app.view();
        if (!cur || cur.id !== "voice") return;
        try {
          const raw = await data.call("GET", "/api/voice");
          cur.data.v = engine.normalizeVoice(raw);
        } catch (e) {
          /* keep the last numbers */
        }
        view.paintPairs();
        view.syncPoll();
      }, 5000);
    },
    paintPairs() {
      const cur = AKB.app.view();
      const body = $("pairsBody");
      if (cur && cur.id === "voice" && body) AKB.setHTML(body, pairsBody(cur.data.v));
    },
    onTasks() {
      const cur = AKB.app.view();
      if (!cur || cur.id !== "voice") return;
      view.paintPairs();
      const last = AKB.tasks.all().find((x) => x.action === "voice_build");
      if (last && last.status === "done" && view.ui.lastBuild === last.id && view.ui.reloaded !== last.id) {
        view.ui.reloaded = last.id;
        AKB.app.reload();
      }
    },
    onChange(el) {
      if (el.dataset.bind === "movesReg") {
        view.ui.reg = el.value;
        const cur = AKB.app.view();
        AKB.setHTML($("movesBody"), movesBlock(cur.data.v));
      }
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
      async buildDeep(el) {
        const agent = await AKB.currentAgent();
        if (!agent) return AKB.inline(el, "info", t("compose.noAgent"), t("compose.noAgentLink"));
        el.disabled = true;
        try {
          const task = await AKB.tasks.start({ action: "voice_build", input: "", agent });
          view.ui.lastBuild = task.id;
          view.paintPairs();
          view.syncPoll();
        } catch (e) {
          el.disabled = false;
          throw e;
        }
      },
      cancelBuild: (el) => AKB.tasks.cancel(el.dataset.id),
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
