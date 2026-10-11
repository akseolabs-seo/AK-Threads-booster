(function () {
  "use strict";

  /* Settings: assistants (agents), Threads data source, rebuild, language and theme. */

  const AKB = window.AKB;
  const { t, h, icon, data, engine, fmt, state, store, ui } = AKB;
  const $ = (id) => document.getElementById(id);

  const stateOf = (a) => (!a.detected ? "missing" : a.verified ? "ok" : "unverified");

  async function refresh() {
    const cur = AKB.app.view();
    cur.data.status = await data.status(true);
    AKB.app.repaint();
  }

  function agentRow(a, def) {
    const st = stateOf(a);
    const test = view.ui.tests[a.id];
    return h`<li class="agent" data-host>
      <div class="agent-main">
        <div class="agent-title"><strong>${a.label}</strong>
          <span class="chip chip-${st === "ok" ? "done" : st === "unverified" ? "warn" : "none"}">${t("agent.state." + st)}</span>
          ${a.id === def ? h`<span class="chip chip-accent">${t("agent.default")}</span>` : ""}
        </div>
        <code class="argv">${(a.argv || []).join(" ")}${a.prompt_via === "stdin" ? " ← stdin" : ""}</code>
        ${st === "unverified" ? h`<p class="muted">${t("agent.unverifiedNote")}</p>` : ""}
        ${st === "missing" ? h`<p class="muted">${t("agent.missingNote")}</p>` : ""}
        ${st === "missing" && !a.verified ? h`<p class="muted">${t("agent.unverifiedMissing")}</p>` : ""}
        ${a.sandbox === "none" ? h`<p class="muted"><span class="chip chip-warn">${t("agent.sandboxNone")}</span> ${t("agent.sandboxNoneNote")}</p>` : a.sandbox && AKB.has("agent.sandbox." + a.sandbox) ? h`<p class="muted">${t("agent.sandbox." + a.sandbox)}</p>` : ""}
        ${test && !test.busy ? h`<p class="test-result ${test.ok ? "is-ok" : "is-bad"}">${icon(test.ok ? "check" : "alert", "icon-sm")} ${test.ok ? t("agent.testOk", { ms: fmt.ms(test.ms || 0) }) : t("agent.testFail")}${test.output ? h`<span class="muted"> — ${String(test.output).slice(0, 160)}</span>` : ""}${!test.ok && test.hint ? h`<span class="muted"> ${test.hint}</span>` : ""}</p>` : ""}
      </div>
      <div class="agent-actions">
        <button type="button" class="btn btn-sm btn-secondary" data-action="testAgent" data-id="${a.id}" ${test && test.busy ? "disabled" : ""}>${test && test.busy ? t("agent.testing") : t("agent.test")}</button>
        ${a.detected && a.id !== def ? h`<button type="button" class="btn btn-sm btn-quiet" data-action="setDefault" data-id="${a.id}">${t("agent.makeDefault")}</button>` : ""}
        ${!a.builtin ? h`<button type="button" class="btn btn-sm btn-quiet" data-action="removeAgent" data-id="${a.id}" aria-label="${t("agent.remove", { name: a.label })}">${icon("trash")}</button>` : ""}
      </div>
    </li>`;
  }

  async function pollSync(tok) {
    for (let i = 0; i < 90; i += 1) {
      await new Promise((r) => setTimeout(r, 2000));
      if (!AKB.app.alive(tok)) return;
      const s = await data.call("GET", "/api/threads/sync");
      view.ui.sync = s;
      if (!AKB.app.alive(tok)) return;
      AKB.app.repaint();
      if (s.state !== "running") {
        data.invalidate("status", "tracker");
        return refresh();
      }
    }
  }

  const view = (AKB.views.settings = {
    // token and form values live in memory only (never localStorage), so a repaint cannot wipe them
    ui: { tests: {}, sync: null, validate: null, token: "", addOpen: false, form: { label: "", argv: "", via: "arg" } },
    async load() {
      return { status: await data.status(true) };
    },
    render({ status }) {
      const agents = status.agents || [];
      const def = status.default_agent;
      const tr = status.tracker || {};
      const sync = view.ui.sync || status.sync || {};
      const running = sync.state === "running";
      const vs = status.voice || {};
      const val = view.ui.validate;
      const seg = (name, cur, values) => h`<div class="seg" role="group" aria-label="${t("settings." + name)}">${values.map((v) => h`<button type="button" class="seg-btn" aria-pressed="${cur === v.value}" data-action="${name === "language" ? "setLang" : "setTheme"}" data-value="${v.value}">${v.label}</button>`)}</div>`;
      return h`<div class="page narrow">
        <section class="card" aria-labelledby="agTitle" data-host>
          <div class="card-head"><div><h2 id="agTitle" class="card-title">${t("settings.agents")}</h2><p class="muted">${t("settings.agentsNote")}</p></div>
            <button type="button" class="btn btn-sm btn-secondary" data-action="detect">${icon("refresh")}${t("agent.detect")}</button></div>
          <ul class="agents">${agents.map((a) => agentRow(a, def))}</ul>
          <details class="disclosure" ${view.ui.addOpen ? "open" : ""}>
            <summary data-action="toggleAdd">${icon("plus", "icon-sm")}${t("agent.addTitle")}</summary>
            <form class="form" data-action="addAgent" autocomplete="off">
              <label class="field-label" for="agLabel">${t("agent.label")}</label>
              <input id="agLabel" class="input" maxlength="40" required data-bind="agLabel" value="${view.ui.form.label}" />
              <label class="field-label" for="agArgv">${t("agent.argv")}</label>
              <input id="agArgv" class="input mono" placeholder="mycli --print {prompt}" required data-bind="agArgv" value="${view.ui.form.argv}" />
              <p class="muted">${t("agent.argvNote")}</p>
              <label class="field-label" for="agVia">${t("agent.via")}</label>
              <select id="agVia" class="input" data-bind="agVia"><option value="arg" ${view.ui.form.via === "arg" ? "selected" : ""}>${t("agent.via.arg")}</option><option value="stdin" ${view.ui.form.via === "stdin" ? "selected" : ""}>${t("agent.via.stdin")}</option></select>
              <div class="actions-row"><button type="submit" class="btn">${t("agent.add")}</button></div>
            </form>
          </details>
        </section>

        <section class="card" aria-labelledby="dsTitle" data-host>
          <h2 id="dsTitle" class="card-title">${t("settings.source")}</h2>
          <dl class="facts">
            <div><dt>${t("settings.account")}</dt><dd>${tr.handle ? "@" + String(tr.handle).replace(/^@/, "") : "—"}</dd></div>
            <div><dt>${t("settings.posts")}</dt><dd>${tr.found === false ? t("settings.noTracker") : fmt.int(tr.posts)}</dd></div>
            <div><dt>${t("settings.lastSync")}</dt><dd>${tr.last_updated ? h`${fmt.dateTime(tr.last_updated)} <span class="muted">(${fmt.rel(tr.last_updated)})</span>` : "—"}</dd></div>
            <div><dt>${t("settings.syncState")}</dt><dd>${running ? t("settings.syncRunning") : sync.state === "error" ? h`<span class="is-bad">${sync.message || t("settings.syncError")}</span>` : sync.message || t("settings.syncIdle")}</dd></div>
          </dl>
          <p class="muted">${t("settings.tokenNote")}</p>
          <label class="field-label" for="thToken">${t("settings.tokenLabel")}</label>
          <input id="thToken" class="input mono" type="password" autocomplete="off" spellcheck="false" maxlength="4096" data-bind="token" value="${view.ui.token}" placeholder="${t("settings.tokenPlaceholder")}" />
          <p class="muted">${t("settings.tokenMemory")}</p>
          ${val ? h`<p class="test-result ${val.ok ? "is-ok" : "is-bad"}">${icon(val.ok ? "check" : "alert", "icon-sm")} ${val.ok ? t("settings.tokenOk", { name: val.username || val.handle || "" }) : val.message || t("settings.tokenBad")}</p>` : ""}
          <div class="actions-row">
            <button type="button" class="btn btn-secondary" data-action="validate">${t("settings.validate")}</button>
            <button type="button" class="btn" data-action="sync" ${running ? "disabled" : ""}>${icon("refresh")}${running ? t("today.syncing") : t("settings.sync")}</button>
            <label class="btn btn-quiet file-btn">${t("settings.import")}<input type="file" class="visually-hidden" accept="application/json,.json" data-bind="import" /></label>
          </div>
        </section>

        <section class="card" aria-labelledby="rbTitle" data-host>
          <h2 id="rbTitle" class="card-title">${t("settings.memory")}</h2>
          <p class="muted">${vs.built ? t("settings.voiceBuilt", { n: vs.posts_used || 0 }) : t("settings.voiceNot")}${vs.stale ? " · " + t("settings.voiceStale") : ""}</p>
          <div class="actions-row"><button type="button" class="btn btn-secondary" data-action="rebuild">${t("settings.rebuild")}</button></div>
        </section>

        <section class="card" aria-labelledby="apTitle">
          <h2 id="apTitle" class="card-title">${t("settings.appearance")}</h2>
          <div class="setting-row"><span>${t("settings.language")}</span>${seg("language", state.locale, AKB.locales().map((l) => ({ value: l.tag, label: l.name })))}</div>
          <div class="setting-row"><span>${t("settings.theme")}</span>${seg("theme", state.theme, ["auto", "light", "dark"].map((v) => ({ value: v, label: t("theme." + v) })))}</div>
        </section>
      </div>`;
    },
    async saveAgents(el, mutate, defaultId) {
      const cur = AKB.app.view().data.status;
      const custom = (cur.agents || []).filter((a) => !a.builtin).map((a) => ({ id: a.id, label: a.label, argv: a.argv, prompt_via: a.prompt_via, model_flag: a.model_flag, models: a.models }));
      const next = mutate(custom);
      await data.call("PUT", "/api/agents", { agents: next, default_agent: defaultId === undefined ? cur.default_agent : defaultId });
      await refresh();
    },
    onInput(el) {
      const k = el.dataset.bind;
      if (k === "token") view.ui.token = el.value;
      else if (k === "agLabel") view.ui.form.label = el.value;
      else if (k === "agArgv") view.ui.form.argv = el.value;
    },
    onChange(el) {
      if (el.dataset.bind === "agVia") view.ui.form.via = el.value;
      if (el.dataset.bind !== "import" || !el.files[0]) return;
      const file = el.files[0];
      if (file.size > 30 * 1024 * 1024) return AKB.inline(el, "error", t("settings.importBig"), t("settings.importBigHint"));
      file.text().then(async (text) => {
        try {
          let parsed = JSON.parse(text);
          if (Array.isArray(parsed)) parsed = { posts: parsed };
          await data.call("POST", "/api/import/tracker", parsed);
          data.invalidate("status", "tracker");
          AKB.toast(t("settings.imported"));
          await refresh();
        } catch (e) {
          AKB.fail(el, e instanceof SyntaxError ? Object.assign(e, { message: t("settings.importBad") }) : e);
        }
      });
    },
    actions: {
      toggleAdd(el) {
        // runs before the browser flips <details>, so the new state is the inverse of the current one
        view.ui.addOpen = !el.parentElement.open;
      },
      async detect(el) {
        await data.call("POST", "/api/agents/detect", {});
        await refresh();
      },
      async testAgent(el) {
        const id = el.dataset.id;
        view.ui.tests[id] = { busy: true };
        AKB.app.repaint();
        try {
          view.ui.tests[id] = await data.call("POST", "/api/agents/test", { id });
        } catch (e) {
          delete view.ui.tests[id];
          AKB.app.repaint();
          throw e;
        }
        AKB.app.repaint();
      },
      async setDefault(el) {
        await view.saveAgents(el, (c) => c, el.dataset.id);
        store.set("agent", el.dataset.id);
      },
      removeAgent: (el) => view.saveAgents(el, (c) => c.filter((a) => a.id !== el.dataset.id)),
      async addAgent(form) {
        const label = $("agLabel").value.trim();
        const { argv, error } = engine.splitArgv($("agArgv").value);
        const via = $("agVia").value;
        const problem = error ? "unclosed" : engine.validateAgentTemplate(argv, via);
        if (!label || problem) return AKB.inline(form, "error", t("agent.invalid." + (problem || "label")), t("agent.invalidHint"));
        const id = label.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "agent";
        await view.saveAgents(form, (c) => [...c, { id: `${id}-${AKB.uid("").slice(-4)}`, label, argv, prompt_via: via }]);
        view.ui.addOpen = false;
        view.ui.form = { label: "", argv: "", via: "arg" };
        AKB.app.repaint();
      },
      async validate(el) {
        el.disabled = true;
        try {
          view.ui.validate = await data.call("POST", "/api/threads/validate", view.ui.token.trim() ? { access_token: view.ui.token.trim() } : {});
          if (view.ui.validate.ok) view.ui.token = ""; // the server keeps it in memory for this session
        } catch (e) {
          view.ui.validate = { ok: false, message: [e.message, e.hint].filter(Boolean).join(" ") };
        }
        AKB.app.repaint();
      },
      async sync(el) {
        el.disabled = true;
        try {
          view.ui.sync = await data.call("POST", "/api/threads/sync", view.ui.token.trim() ? { access_token: view.ui.token.trim() } : {});
          view.ui.token = "";
        } catch (e) {
          el.disabled = false;
          throw e;
        }
        if (!view.ui.sync || !view.ui.sync.state) view.ui.sync = { state: "running" };
        AKB.app.repaint();
        pollSync(AKB.app.token());
      },
      async rebuild(el) {
        el.disabled = true;
        try {
          await data.call("POST", "/api/rebuild", {});
          AKB.toast(t("settings.rebuilt"));
          data.invalidate();
          await refresh();
        } finally {
          el.disabled = false;
        }
      },
      setLang: (el) => AKB.app.setLanguage(el.dataset.value),
      setTheme(el) {
        AKB.app.setTheme(el.dataset.value);
        AKB.app.repaint();
      },
    },
  });
})();
