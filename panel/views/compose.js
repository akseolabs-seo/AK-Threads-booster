(function () {
  "use strict";

  /* Compose: writing surface, live check rail, exemplar peek, agent actions with their
     results in the same view. Typing never re-renders the editor: only the rail and the
     preview are repainted. */

  const AKB = window.AKB;
  const { t, h, esc, icon, data, store, engine, fmt } = AKB;
  const $ = (id) => document.getElementById(id);

  // --- shared draft state (also used by Today, Ideas and Library to prefill) --------------
  const saved = store.get("compose", null) || {};
  const draft = { text: saved.text || "", brief: saved.brief || "", draft_id: saved.draft_id || null, idea_id: saved.idea_id || null, ref: saved.ref || null, skeleton_id: saved.skeleton_id || null };
  let persistTimer = 0;
  const persist = () => {
    clearTimeout(persistTimer);
    persistTimer = setTimeout(() => store.set("compose", draft), 300);
  };
  AKB.compose = {
    state: draft,
    reset() {
      Object.assign(draft, { text: "", brief: "", draft_id: null, idea_id: null, ref: null, skeleton_id: null });
      store.set("compose", draft);
      view.ui.runs = [];
      view.ui.check = null;
      view.ui.packet = null;
    },
    open(patch) {
      Object.assign(draft, { text: "", brief: "", draft_id: null, idea_id: null, ref: null, skeleton_id: null }, patch || {});
      store.set("compose", draft);
      view.ui.runs = [];
      view.ui.check = null;
      view.ui.packet = null;
    },
  };

  const slice = (text, a, b) => Array.from(text).slice(a, b).join("");
  const STATUS = { queued: "running", running: "running", done: "done", succeeded: "done", completed: "done", success: "done", failed: "failed", error: "failed", cancelled: "cancelled", canceled: "cancelled" };
  const statusKind = (task) => STATUS[task.status] || "running";
  const ACTIONS = ["draft", "analyze", "predict"];

  // --- the rail ------------------------------------------------------------------------------
  function railHtml() {
    const ui = view.ui;
    const c = engine.liveCounts(draft.text);
    const check = ui.check;
    const serverFold = check && check.counts && typeof check.counts.fold === "number" ? check.counts.fold : null;
    const fold = serverFold != null ? serverFold : c.fold;
    const flags = (check && check.flags) || [];
    const voice = check && check.voice;
    const textOf = (flag) => (flag.span && flag.span.length === 2 ? slice(draft.text, flag.span[0], flag.span[1]) : flag.text || "");

    const counter = h`<div class="rail-counter">
      <div class="ring-wrap">${AKB.chart.ring(c.ratio, c.level)}<span class="ring-num ring-num-${c.level}">${c.chars}</span></div>
      <div>
        <p class="rail-big ${c.over ? "is-bad" : ""}">${c.over ? t("compose.over", { n: -c.remaining }) : t("compose.left", { n: c.remaining })}</p>
        <p class="muted">${t("compose.charsOf", { n: c.chars, max: engine.CHAR_LIMIT })}</p>
      </div>
    </div>`;

    const facts = h`<dl class="facts">
      <div><dt>${t("compose.links")}</dt><dd class="${c.linksOver ? "is-bad" : ""}">${c.links} / ${engine.LINK_LIMIT}${c.linksOver ? h` <span class="muted">${t("compose.linksOver")}</span>` : ""}</dd></div>
      <div><dt>${t("compose.fold")}</dt><dd>${!draft.text.trim() ? "—" : fold >= 0 ? t("compose.foldAt", { n: fold }) : t("compose.foldNone")}</dd></div>
    </dl>`;

    let red;
    if (!draft.text.trim()) red = h`<p class="muted">${t("compose.emptyCheck")}</p>`;
    else if (ui.checkError) {
      const e = AKB.errorText(ui.checkError);
      red = h`<div class="notice notice-error" role="alert"><div class="notice-body"><p>${e.message}</p>${e.hint && h`<p class="notice-hint">${e.hint}</p>`}</div></div>`;
    } else if (!check) red = h`<p class="muted">${t("compose.checking")}</p>`;
    else if (!flags.length) red = h`<p class="muted">${icon("check", "icon-sm")} ${t("compose.noRedline")}</p>`;
    else
      red = h`<ul class="flag-list">${flags.map((f) => h`<li>${textOf(f) && h`<q class="flag-quote">${textOf(f)}</q>`}<span>${f.message}</span></li>`)}</ul>`;

    let voiceHtml;
    if (!draft.text.trim() || (!check && !ui.checkError)) voiceHtml = h`<p class="muted">${draft.text.trim() ? t("compose.checking") : t("compose.emptyCheck")}</p>`;
    else if (ui.checkError) voiceHtml = h``;
    else if (!voice) voiceHtml = h`<p class="muted">${t("compose.noVoice")} <a href="#settings">${t("compose.noVoiceLink")}</a></p>`;
    else {
      const vf = voice.flags || [];
      const leak = voice.copy_leak && voice.copy_leak.max_ratio >= 0.6 ? voice.copy_leak : null;
      voiceHtml = h`<div class="voice-score"><span class="score-num">${Math.round((voice.score || 0) * 100)}</span><div><span class="chip chip-${voice.verdict || "mixed"}">${t("verdict." + (voice.verdict || "mixed"))}</span><p class="muted">${t("compose.percentile", { n: Math.round(voice.percentile || 0) })}</p></div></div>
        ${vf.length ? h`<ul class="flag-list">${vf.map((f) => h`<li>${textOf(f) && h`<q class="flag-quote">${textOf(f)}</q>`}<span>${f.message}</span></li>`)}</ul>` : h`<p class="muted">${t("compose.noVoiceFlags")}</p>`}
        ${leak ? h`<p class="notice-inline">${icon("alert", "icon-sm")} ${t("compose.leak", { pct: Math.round(leak.max_ratio * 100) })}</p>` : ""}`;
    }

    return h`<h2 class="card-title">${t("compose.checkTitle")}</h2>
      ${counter}${facts}
      <h3 class="sub-title">${t("compose.redTitle")}</h3>${red}
      <h3 class="sub-title">${t("compose.voiceTitle")}</h3>${voiceHtml}${movesHtml(voice)}`;
  }

  // Planned structure moves (from the draft task's skeleton exemplar): present, missing, and moves this author rarely uses.
  function movesHtml(voice) {
    const mv = voice && voice.moves;
    if (!draft.skeleton_id || !draft.text.trim() || !mv) return h``;
    if (mv.plan_error) return h`<h3 class="sub-title">${t("compose.movesTitle")}</h3><p class="muted">${t("compose.movesLost")}</p>`;
    const planned = mv.planned || [];
    if (!planned.length) return h``;
    const have = new Set((mv.present || []).map((m) => m.id));
    const missing = planned.filter((m) => !have.has(m.id));
    const unusual = mv.unusual || [];
    return h`<h3 class="sub-title">${t("compose.movesTitle")}</h3>
      <p class="muted">${missing.length ? t("compose.movesMissing", { n: missing.length, total: planned.length }) : t("compose.movesAll", { total: planned.length })}</p>
      <ul class="move-check">${planned.map((m) => (have.has(m.id) ? h`<li class="is-present">${icon("check", "icon-sm")}<span>${m.name}</span></li>` : h`<li class="is-missing"><span class="move-miss" aria-hidden="true"></span><span>${m.text || m.name}<span class="visually-hidden"> ${t("compose.movesMissingTag")}</span></span></li>`))}</ul>
      ${unusual.length ? h`<p class="muted">${t("compose.movesUnusual", { list: unusual.map((m) => m.name).join("、") })}</p>` : ""}`;
  }

  function previewHtml() {
    const text = draft.text;
    if (!text.trim()) return h`<p class="muted">${t("compose.previewEmpty")}</p>`;
    const list = Array.from(text);
    const n = list.length;
    const fold = engine.foldIndex(text);
    const check = view.ui.check;
    const marks = [];
    const addMarks = (flags, kind) =>
      (flags || []).forEach((f) => {
        if (f.span && f.span.length === 2 && f.span[1] > f.span[0]) marks.push({ s: Math.max(0, f.span[0]), e: Math.min(n, f.span[1]), kind });
      });
    if (check) {
      addMarks(check.flags, "red");
      addMarks(check.voice && check.voice.flags, "voice");
    }
    const cuts = new Set([0, n]);
    if (fold >= 0) cuts.add(fold);
    if (n > engine.CHAR_LIMIT) cuts.add(engine.CHAR_LIMIT);
    marks.forEach((m) => {
      cuts.add(m.s);
      cuts.add(m.e);
    });
    const pts = [...cuts].filter((p) => p >= 0 && p <= n).sort((a, b) => a - b);
    const out = [];
    for (let i = 0; i < pts.length - 1; i += 1) {
      const a = pts[i];
      const b = pts[i + 1];
      if (fold >= 0 && a === fold) out.push(h`<span class="fold-line" role="separator">${t("compose.seeMore")}</span>`);
      const mark = marks.find((m) => m.s <= a && m.e >= b);
      const cls = [fold >= 0 && a >= fold ? "pv-after" : "", a >= engine.CHAR_LIMIT ? "pv-over" : "", mark ? "pv-" + mark.kind : ""].filter(Boolean).join(" ");
      out.push(h`<span class="${cls}">${slice(text, a, b)}</span>`);
    }
    return h`<div class="bubble">${out}</div>`;
  }

  function paintRail() {
    const rail = $("railCheck");
    if (rail) AKB.setHTML(rail, railHtml());
    const pv = $("previewBody");
    if (pv) AKB.setHTML(pv, previewHtml());
  }

  async function runCheck() {
    const ui = view.ui;
    const text = draft.text;
    const seq = (ui.seq = (ui.seq || 0) + 1);
    if (!text.trim()) {
      ui.check = null;
      ui.checkError = null;
      return paintRail();
    }
    const tok = AKB.app.token();
    try {
      const res = await data.call("POST", "/api/check", draft.skeleton_id ? { text, exemplar_id: draft.skeleton_id } : { text });
      if (seq !== ui.seq || !AKB.app.alive(tok)) return;
      ui.check = res;
      ui.checkError = null;
    } catch (error) {
      if (seq !== ui.seq || !AKB.app.alive(tok)) return;
      ui.checkError = error;
      ui.check = null;
    }
    paintRail();
  }

  // --- results ---------------------------------------------------------------------------------
  function resultsHtml() {
    const runs = (view.ui.runs || []).map((id) => AKB.tasks.get(id)).filter(Boolean);
    if (!runs.length) return h``;
    return runs.slice(0, 3).map((task) => {
      const kind = statusKind(task);
      const label = view.ui.agentLabels && view.ui.agentLabels[task.agent];
      return h`<section class="card result" aria-label="${t("action." + task.action)}" data-host>
        <div class="card-head">
          <h2 class="card-title">${AKB.t("action." + task.action)}</h2>
          <span class="chip chip-${kind}">${kind === "running" ? h`<span class="pulse" aria-hidden="true"></span>` : ""}${t("task." + kind)}</span>
        </div>
        <p class="muted">${[label || task.agent, task.ms ? fmt.ms(task.ms) : ""].filter(Boolean).join(" · ")}</p>
        ${task.output ? h`<div class="prose" aria-busy="${kind === "running"}">${AKB.md(task.output)}</div>` : kind === "running" ? h`<p class="muted">${t("compose.working")}</p>` : ""}
        ${task.error ? h`<div class="notice notice-error" role="alert"><div class="notice-body"><p>${task.error}</p></div></div>` : ""}
        ${task.poll_error ? h`<p class="muted">${t("compose.pollError", { msg: task.poll_error })}</p>` : ""}
        <div class="actions-row">
          ${task.output && task.action === "draft" ? h`<button type="button" class="btn btn-sm" data-action="useOutput" data-id="${task.id}">${t("compose.useOutput")}</button>` : ""}
          ${task.output ? h`<button type="button" class="btn btn-sm btn-quiet" data-action="copyOutput" data-id="${task.id}">${icon("copy")}${t("common.copy")}</button>` : ""}
          ${kind === "running" ? h`<button type="button" class="btn btn-sm btn-quiet" data-action="cancelTask" data-id="${task.id}">${t("common.cancel")}</button>` : ""}
        </div>
      </section>`;
    });
  }
  function paintResults() {
    const el = $("results");
    if (el) AKB.setHTML(el, resultsHtml());
  }

  function exemplarsHtml() {
    const p = view.ui.packet;
    if (!p) return h``;
    const ex = p.exemplars || [];
    return h`<section class="card" aria-label="${t("compose.exTitle")}" data-host>
      <div class="card-head"><h2 class="card-title">${t("compose.exTitle")}</h2><button type="button" class="btn btn-sm btn-quiet" data-action="closePacket">${t("common.close")}</button></div>
      ${p.confidence ? h`<p class="muted">${t("compose.exConfidence", { level: AKB.has("level." + p.confidence) ? t("level." + p.confidence) : p.confidence })}</p>` : ""}
      ${ex.length ? h`<ul class="ex-list">${ex.map((e, i) => h`<li class="ex">
          <p class="ex-text">${e.text}</p>
          <div class="ex-foot"><span class="muted">${[e.why, e.created_at ? fmt.date(e.created_at) : ""].filter(Boolean).join(" · ")}</span><button type="button" class="btn btn-sm btn-quiet" data-action="copyEx" data-i="${i}">${icon("copy")}${t("common.copy")}</button></div>
        </li>`)}</ul>` : h`<p class="muted">${t("compose.exNone")}</p>`}
      ${(p.never || []).length ? h`<p class="muted">${t("compose.exNever", { list: p.never.join("、") })}</p>` : ""}
    </section>`;
  }
  function paintExemplars() {
    const el = $("exemplars");
    if (el) AKB.setHTML(el, exemplarsHtml());
  }

  // --- agent card --------------------------------------------------------------------------------
  function agentHtml(d) {
    const detected = d.agents.filter((a) => a.detected);
    const busy = (action) => (view.ui.runs || []).some((id) => {
      const task = AKB.tasks.get(id);
      return task && task.action === action && statusKind(task) === "running";
    });
    if (!detected.length)
      return h`<h2 class="card-title">${t("compose.agentTitle")}</h2><div class="notice notice-info"><div class="notice-body"><p>${t("compose.noAgent")}</p><p class="notice-hint"><a href="#settings">${t("compose.noAgentLink")}</a></p></div></div>`;
    return h`<h2 class="card-title">${t("compose.agentTitle")}</h2>
      <label class="field-label" for="agentSel">${t("compose.agent")}</label>
      <select id="agentSel" class="input" data-bind="agent">${detected.map((a) => h`<option value="${a.id}" ${a.id === d.agent ? "selected" : ""}>${a.label}${a.verified ? "" : " · " + t("agent.unverifiedShort")}</option>`)}</select>
      <div class="stack">
        ${ACTIONS.map((a) => h`<button type="button" class="btn ${a === "draft" ? "" : "btn-secondary"} btn-block" data-action="run" data-task="${a}" ${busy(a) ? "disabled" : ""}>${icon(a === "draft" ? "sparkle" : a === "analyze" ? "search" : "insights")}${t("compose.run." + a)}</button>`)}
        <button type="button" class="btn btn-secondary btn-block" data-action="toAudience">${icon("audience")}${t("compose.run.audience")}</button>
        <button type="button" class="btn btn-quiet btn-block" data-action="packet">${icon("library")}${t("compose.peek")}</button>
      </div>`;
  }

  // --- view -----------------------------------------------------------------------------------------
  const view = (AKB.views.compose = {
    ui: {},
    async load() {
      const [agentsInfo, ws] = await Promise.all([data.agents(), data.workspace().catch(() => ({ drafts: [] }))]);
      const agent = await AKB.currentAgent();
      view.ui.agentLabels = Object.fromEntries(agentsInfo.agents.map((a) => [a.id, a.label]));
      if (!view.ui.unsub) {
        view.ui.unsub = AKB.tasks.listen(() => {
          paintResults();
          const d = AKB.app.view();
          if (d) {
            const card = $("railAgent");
            if (card) AKB.setHTML(card, agentHtml(d.data));
          }
        });
      }
      return { agents: agentsInfo.agents, agent, drafts: ws.drafts || [] };
    },
    render(d) {
      const drafts = d.drafts;
      return h`<div class="compose">
        <section class="card editor c-editor" data-host aria-label="${t("compose.editorTitle")}">
          <label class="field-label" for="brief">${t("compose.brief")}</label>
          <input id="brief" class="input" data-bind="brief" value="${draft.brief}" placeholder="${t("compose.briefPh")}" autocomplete="off" />
          ${draft.ref ? h`<p class="muted ref-note">${icon("info", "icon-sm")} ${t("compose.ref." + draft.ref.kind)}</p>` : ""}
          <label class="visually-hidden" for="editor">${t("compose.editorTitle")}</label>
          <textarea id="editor" class="editor-area" data-bind="text" rows="12" placeholder="${t("compose.editorPh")}" spellcheck="false">
${draft.text}</textarea>
          <div class="editor-foot">
            <div class="actions-row">
              <button type="button" class="btn btn-secondary" data-action="copyText">${icon("copy")}${t("common.copy")}</button>
              <button type="button" class="btn btn-secondary" data-action="saveDraft">${t("compose.save")}</button>
              <button type="button" class="btn btn-secondary" data-action="split">${icon("scissors")}${t("compose.split")}</button>
              ${drafts.length ? h`<select class="input input-sm" data-bind="loadDraft" aria-label="${t("compose.openDraft")}"><option value="">${t("compose.openDraft")}</option>${drafts.map((x) => h`<option value="${x.id}">${AKB.ui.firstLine(x.text).slice(0, 24) || t("compose.untitled")}</option>`)}</select>` : ""}
            </div>
            <button type="button" class="btn btn-primary" data-action="posted">${icon("send")}${t("compose.posted")}</button>
          </div>
        </section>
        <div class="c-extras">
          <section class="card preview" aria-label="${t("compose.previewTitle")}"><h2 class="card-title">${t("compose.previewTitle")}</h2><div id="previewBody">${previewHtml()}</div></section>
          <div id="results" aria-live="polite">${resultsHtml()}</div>
          <div id="exemplars">${exemplarsHtml()}</div>
        </div>
        <aside class="compose-rail c-rail" aria-label="${t("compose.checkTitle")}">
          <section class="card" id="railCheck" aria-live="polite">${railHtml()}</section>
          <section class="card" id="railAgent" data-host>${agentHtml(d)}</section>
        </aside>
      </div>`;
    },
    after(root, d) {
      if (!view.ui.focused) {
        view.ui.focused = true;
        $("editor").focus({ preventScroll: true });
      }
      if (draft.text.trim()) runCheck();
    },
    leave() {
      view.ui.focused = false;
      view.ui.seq = (view.ui.seq || 0) + 1;
      clearTimeout(view.ui.timer);
      if (view.ui.unsub) view.ui.unsub();
      view.ui.unsub = null;
      store.set("compose", draft);
    },
    onInput(el) {
      const key = el.dataset.bind;
      if (key === "text") {
        draft.text = el.value;
        persist();
        paintRail();
        clearTimeout(view.ui.timer);
        view.ui.timer = setTimeout(runCheck, 500);
      } else if (key === "brief") {
        draft.brief = el.value;
        persist();
      }
    },
    onChange(el) {
      const key = el.dataset.bind;
      if (key === "agent") {
        store.set("agent", el.value);
        AKB.app.view().data.agent = el.value;
      }
      if (key === "loadDraft" && el.value) {
        const dr = AKB.app.view().data.drafts.find((x) => x.id === el.value);
        if (dr) {
          AKB.compose.open({ text: dr.text || "", brief: dr.brief || "", draft_id: dr.id, idea_id: dr.idea_id || null });
          view.ui.focused = false;
          AKB.app.repaint();
        }
      }
    },
    onKey(event) {
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && AKB.app.view() && AKB.app.view().id === "compose" && event.target.id === "editor") {
        event.preventDefault();
        AKB.copy(draft.text);
        return true;
      }
      return false;
    },
    actions: {
      copyText: () => AKB.copy(draft.text),
      async saveDraft(el) {
        if (!draft.text.trim()) return AKB.inline(el, "info", t("compose.nothingToSave"));
        let id = draft.draft_id;
        await data.saveWorkspace((ws) => {
          const rec = { id: id || AKB.uid("d"), text: draft.text, brief: draft.brief, idea_id: draft.idea_id, updated_at: new Date().toISOString() };
          id = rec.id;
          const i = ws.drafts.findIndex((x) => x.id === rec.id);
          if (i >= 0) ws.drafts[i] = { ...ws.drafts[i], ...rec };
          else ws.drafts.unshift(rec);
          return ws;
        });
        draft.draft_id = id;
        persist();
        AKB.toast(t("compose.saved"));
      },
      split(el) {
        if (!draft.text.trim()) return AKB.inline(el, "info", t("compose.nothingToSplit"));
        const parts = engine.splitThread(draft.text, engine.CHAR_LIMIT);
        view.ui.parts = parts;
        AKB.setHTML(
          $("modalBody"),
          h`<div class="modal-head"><h2 id="modalTitle">${t("compose.splitTitle", { n: parts.length })}</h2><button type="button" class="icon-btn" data-shell="close-dialog" aria-label="${t("common.close")}">${icon("x")}</button></div>
          <p class="muted">${parts.length > 1 ? t("compose.splitNote") : t("compose.splitSingle")}</p>
          <ol class="parts">${parts.map((p, i) => h`<li class="part"><p class="part-text">${p}</p><div class="ex-foot"><span class="muted">${engine.charCount(p)} / ${engine.CHAR_LIMIT}</span><button type="button" class="btn btn-sm btn-quiet" data-action="copyPart" data-i="${i}">${icon("copy")}${t("common.copy")}</button></div></li>`)}</ol>`,
        );
        $("modal").setAttribute("aria-labelledby", "modalTitle");
        AKB.dialog.open($("modal"));
      },
      copyPart: (el) => AKB.copy(view.ui.parts[Number(el.dataset.i)]),
      posted(el) {
        if (!draft.text.trim()) return AKB.inline(el, "info", t("compose.nothingToSave"));
        view.ui.postedDraft = draft.text;
        AKB.setHTML(
          $("modalBody"),
          h`<div class="modal-head"><h2 id="modalTitle">${t("compose.postedTitle")}</h2><button type="button" class="icon-btn" data-shell="close-dialog" aria-label="${t("common.close")}">${icon("x")}</button></div>
          <div data-host><p class="muted">${t("compose.postedNote")}</p>
          <label class="field-label" for="finalText">${t("compose.finalLabel")}</label>
          <textarea id="finalText" class="editor-area" rows="9" data-bind="final">
${draft.text}</textarea>
          <div class="actions-row end"><button type="button" class="btn btn-quiet" data-shell="close-dialog">${t("common.cancel")}</button><button type="button" class="btn btn-primary" data-action="confirmPosted">${t("compose.postedConfirm")}</button></div></div>`,
        );
        $("modal").setAttribute("aria-labelledby", "modalTitle");
        AKB.dialog.open($("modal"));
        $("finalText").focus();
      },
      async confirmPosted(el) {
        const final = $("finalText").value;
        if (!final.trim()) return AKB.inline(el, "info", t("compose.nothingToSave"));
        el.disabled = true;
        try {
          const rec = await data.call("POST", "/api/voice/learn", { draft: view.ui.postedDraft, final });
          const host = el.closest("[data-host]");
          const sim = rec && typeof rec.similarity === "number" ? t("compose.learnedSim", { pct: Math.round(rec.similarity * 100) }) : "";
          AKB.setHTML(host, h`<p>${icon("check", "icon-sm")} ${t("compose.learned")} ${sim}</p><div class="actions-row end"><button type="button" class="btn" data-shell="close-dialog">${t("common.close")}</button></div>`);
          data.invalidate("tracker");
        } catch (error) {
          el.disabled = false;
          AKB.fail(el, error);
        }
      },
      async run(el) {
        const action = el.dataset.task;
        const agent = $("agentSel") && $("agentSel").value;
        const input = action === "draft" ? draft.brief.trim() || draft.text.trim() : draft.text.trim();
        if (!input) return AKB.inline(el, "info", t(action === "draft" ? "compose.needBrief" : "compose.needText"));
        const body = { action, input, agent };
        if (draft.draft_id) body.draft_id = draft.draft_id;
        const task = await AKB.tasks.start(body);
        view.ui.runs = [task.id, ...(view.ui.runs || [])];
        paintResults();
        const card = $("railAgent");
        if (card) AKB.setHTML(card, agentHtml(AKB.app.view().data));
      },
      cancelTask: (el) => AKB.tasks.cancel(el.dataset.id),
      // the draft goes with you; it stays in this view's store as well, so nothing is lost either way
      toAudience(el) {
        if (!draft.text.trim()) return AKB.inline(el, "info", t("compose.needText"));
        persist();
        store.set("compose", draft);
        AKB.audience.openWith(draft.text);
        AKB.app.go("audience");
      },
      useOutput(el) {
        const task = AKB.tasks.get(el.dataset.id);
        if (!task || !task.output) return;
        draft.skeleton_id = task.action === "draft" && task.skeleton_id ? task.skeleton_id : null;
        const area = $("editor");
        area.focus();
        area.select();
        // execCommand keeps the browser's own undo stack, so Ctrl+Z restores the old text.
        if (!document.execCommand || !document.execCommand("insertText", false, task.output.trim())) area.value = task.output.trim();
        draft.text = area.value;
        persist();
        paintRail();
        runCheck();
      },
      copyOutput(el) {
        const task = AKB.tasks.get(el.dataset.id);
        if (task && task.output) AKB.copy(task.output);
      },
      async packet(el) {
        const brief = draft.brief.trim() || draft.text.trim().slice(0, 200);
        if (!brief) return AKB.inline(el, "info", t("compose.needBrief"));
        el.disabled = true;
        try {
          view.ui.packet = await data.call("POST", "/api/voice/packet", { brief, k: 4 });
          paintExemplars();
          const node = $("exemplars");
          if (node) node.scrollIntoView({ block: "nearest", behavior: "smooth" });
        } finally {
          el.disabled = false;
        }
      },
      closePacket() {
        view.ui.packet = null;
        paintExemplars();
      },
      copyEx(el) {
        const p = view.ui.packet;
        if (p && p.exemplars[Number(el.dataset.i)]) AKB.copy(p.exemplars[Number(el.dataset.i)].text);
      },
    },
  });
})();
