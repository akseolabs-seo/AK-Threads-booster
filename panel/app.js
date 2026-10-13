(function () {
  "use strict";

  /* Shell: boot, hash routing, navigation, command palette, shortcuts hints,
     delegated events. Only the active view is ever rendered. */

  const AKB = window.AKB;
  const { t, h, esc, icon, data, state, store } = AKB;

  const VIEWS = ["today", "compose", "ideas", "library", "insights", "audience", "voice", "settings"];
  const ICONS = { today: "today", compose: "compose", ideas: "ideas", library: "library", insights: "insights", audience: "audience", voice: "voice", settings: "settings" };
  const els = {};
  let token = 0;
  let current = null; // { id, view, data }
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || "");

  const ctx = () => ({ demo: state.mode === "demo", now: new Date() });

  // --- shell chrome ----------------------------------------------------------------------
  function renderNav() {
    AKB.setHTML(
      els.nav,
      VIEWS.map(
        (id, i) =>
          h`<a class="nav-item ${id === state.view ? "is-active" : ""}" href="#${id}" ${id === state.view ? "aria-current=page" : ""}>${icon(ICONS[id])}<span>${t("nav." + id)}</span><kbd class="nav-key" aria-hidden="true">${i + 1}</kbd></a>`,
      ),
    );
  }

  async function renderBadge() {
    els.demoBanner.hidden = state.mode !== "demo";
    els.badge.className = `badge badge-${state.mode}`;
    if (state.mode === "demo") els.badge.textContent = t("mode.demo");
    else if (state.mode === "live") {
      let handle = "";
      try {
        const s = await data.status();
        handle = s.tracker && s.tracker.handle ? ` · @${String(s.tracker.handle).replace(/^@/, "")}` : "";
      } catch (e) {
        /* the view shows the error */
      }
      els.badge.textContent = t("mode.live") + handle;
    } else els.badge.textContent = t("mode.checking");
  }

  function renderTheme() {
    const name = t("theme." + state.theme);
    els.themeLabel.textContent = t("theme.label", { name });
    const use = els.themeBtn.querySelector("use");
    use.setAttribute("href", AKB.isDark() ? "#i-moon" : "#i-sun");
  }

  function renderChrome() {
    renderNav();
    renderTheme();
    els.title.textContent = t("nav." + state.view);
    document.title = `${t("nav." + state.view)} · ${t("app.title")}`;
    els.paletteKey.textContent = isMac ? "⌘ K" : "Ctrl K";
    renderBadge();
  }

  const loadingHtml = () => h`<div class="loading" role="status"><span class="loading-dot"></span><p>${t("common.loading")}</p></div>`;

  function errorHtml(error) {
    const e = AKB.errorText(error);
    return h`<section class="card empty" data-host>
      <div class="notice notice-error" role="alert"><div class="notice-body"><p>${e.message}</p>${e.hint && h`<p class="notice-hint">${e.hint}</p>`}</div></div>
      <button type="button" class="btn" data-shell="retry">${t("common.retry")}</button>
    </section>`;
  }

  // --- routing / rendering -----------------------------------------------------------------
  const routeId = () => {
    const id = (location.hash || "").replace(/^#/, "").split(/[?/]/)[0];
    return VIEWS.includes(id) ? id : "today";
  };

  function paint() {
    if (!current) return;
    const active = document.activeElement;
    const keep = active && els.view.contains(active) && active.id ? { id: active.id, start: active.selectionStart, end: active.selectionEnd } : null;
    AKB.setHTML(els.view, current.view.render(current.data, ctx()));
    if (current.view.after) current.view.after(els.view, current.data, ctx());
    if (keep) {
      const node = document.getElementById(keep.id);
      if (node) {
        node.focus({ preventScroll: true });
        try {
          node.setSelectionRange(keep.start, keep.end);
        } catch (e) {
          /* not a text control */
        }
      }
    }
  }

  async function show() {
    const mine = (token += 1);
    if (current && current.view.leave) current.view.leave();
    current = null;
    state.view = routeId();
    renderChrome();
    AKB.clearInline(document);
    const view = AKB.views[state.view];
    view.ui = view.ui || {};
    AKB.setHTML(els.view, loadingHtml());
    try {
      const loaded = await view.load(ctx());
      if (mine !== token) return; // a newer navigation owns the screen
      current = { id: state.view, view, data: loaded };
      paint();
      window.scrollTo(0, 0);
    } catch (error) {
      if (mine !== token) return;
      AKB.setHTML(els.view, errorHtml(error));
    }
  }

  AKB.app = {
    go(id) {
      if (location.hash === `#${id}`) show();
      else location.hash = id;
    },
    repaint: paint,
    reload: show,
    token: () => token,
    alive: (tok) => tok === token,
    view: () => current,
    ctx,
  };

  // --- dialogs owned by the shell ---------------------------------------------------------------
  function openHints() {
    const rows = [
      [isMac ? "⌘ K" : "Ctrl K", "hints.palette"], ["?", "hints.help"], ["1 – 8", "hints.nav"], ["c", "hints.compose"], ["n", "hints.idea"], ["/", "hints.search"],
      [isMac ? "⌘ ↵" : "Ctrl ↵", "hints.copy"], ["j / k", "hints.move"], ["d / a", "hints.triage"], ["Esc", "hints.close"],
    ];
    AKB.setHTML(
      els.hintsBody,
      h`<div class="modal-head"><h2 id="hintsTitle">${t("hints.title")}</h2><button type="button" class="icon-btn" data-shell="close-dialog" aria-label="${t("common.close")}">${icon("x")}</button></div>
      <dl class="hints">${rows.map(([k, key]) => h`<div><dt><kbd>${k}</kbd></dt><dd>${t(key)}</dd></div>`)}</dl>`,
    );
    els.hints.setAttribute("aria-labelledby", "hintsTitle");
    AKB.dialog.open(els.hints);
  }

  // --- command palette -----------------------------------------------------------------------------
  let paletteAll = [];
  let paletteItems = [];
  let paletteIndex = 0;

  async function paletteCommands() {
    const cmds = VIEWS.map((id, i) => ({ label: t("palette.go", { name: t("nav." + id) }), icon: ICONS[id], key: String(i + 1), run: () => AKB.app.go(id) }));
    cmds.push({ label: t("palette.newDraft"), icon: "compose", run: () => { AKB.compose.reset(); AKB.app.go("compose"); } });
    cmds.push({ label: t("palette.newIdea"), icon: "ideas", run: () => { AKB.ideasFocus = true; AKB.app.go("ideas"); } });
    try {
      const { agents } = await data.agents();
      agents.filter((a) => a.detected).forEach((a) => cmds.push({ label: t("palette.agent", { name: a.label }), icon: "sparkle", run: () => { store.set("agent", a.id); AKB.toast(t("palette.agentSet", { name: a.label })); if (state.view === "compose" || state.view === "settings") AKB.app.reload(); } }));
    } catch (e) {
      /* agents are optional here */
    }
    cmds.push({ label: t("palette.theme"), icon: "sun", run: cycleTheme });
    cmds.push({ label: t("palette.language"), icon: "settings", run: () => setLanguage(state.locale === "en" ? "zh-Hant" : "en") });
    cmds.push({ label: t("palette.hints"), icon: "command", key: "?", run: openHints });
    return cmds;
  }

  function paintPalette(filter) {
    const q = (filter || "").trim().toLowerCase();
    paletteItems = paletteAll.filter((c) => !q || c.label.toLowerCase().includes(q));
    paletteIndex = Math.min(paletteIndex, Math.max(0, paletteItems.length - 1));
    AKB.setHTML(
      els.paletteList,
      paletteItems.length
        ? paletteItems.map((c, i) => h`<li id="pal-${i}" role="option" class="palette-item ${i === paletteIndex ? "is-active" : ""}" aria-selected="${i === paletteIndex}" data-pal="${i}">${icon(c.icon)}<span>${c.label}</span>${c.key && h`<kbd>${c.key}</kbd>`}</li>`)
        : h`<li class="palette-empty" role="presentation">${t("palette.none")}</li>`,
    );
    els.paletteInput.setAttribute("aria-activedescendant", paletteItems.length ? `pal-${paletteIndex}` : "");
    const active = els.paletteList.querySelector(".is-active");
    if (active) active.scrollIntoView({ block: "nearest" });
  }

  async function openPalette() {
    if (els.palette.open) return;
    paletteAll = await paletteCommands();
    paletteIndex = 0;
    els.paletteInput.value = "";
    paintPalette("");
    AKB.dialog.open(els.palette);
    els.paletteInput.focus();
  }

  function runPalette(index) {
    const cmd = paletteItems[index];
    if (!cmd) return;
    AKB.dialog.close(els.palette);
    cmd.run();
  }

  // --- theme / language ----------------------------------------------------------------------------
  function cycleTheme() {
    const order = ["auto", "light", "dark"];
    AKB.setTheme(order[(order.indexOf(state.theme) + 1) % 3], true);
    renderTheme();
    if (state.view === "settings") paint();
  }
  function setLanguage(tag) {
    AKB.setLocale(tag, true);
    renderChrome();
    show();
  }
  AKB.app.setTheme = (v) => {
    AKB.setTheme(v, true);
    renderTheme();
  };
  AKB.app.setLanguage = setLanguage;
  AKB.app.refreshChrome = renderChrome;

  // --- delegated events -------------------------------------------------------------------------------
  const editable = (el) => el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));

  function runAction(el, event) {
    const view = current && current.view;
    const name = el.dataset.action;
    const fn = view && view.actions && view.actions[name];
    if (!fn) return;
    try {
      const out = fn(el, event, ctx());
      if (out && typeof out.then === "function") out.catch((error) => AKB.fail(el, error));
    } catch (error) {
      AKB.fail(el, error);
    }
  }

  document.addEventListener("click", (event) => {
    const target = event.target;
    if (target.tagName === "DIALOG" && target.open) {
      // click on the backdrop closes
      AKB.dialog.close(target);
      return;
    }
    const pal = target.closest("[data-pal]");
    if (pal) return runPalette(Number(pal.dataset.pal));
    const shell = target.closest("[data-shell]");
    if (shell) {
      const act = shell.dataset.shell;
      if (act === "dismiss") shell.closest(".notice").remove();
      else if (act === "retry") show();
      else if (act === "close-dialog") AKB.dialog.close(shell.closest("dialog"));
      return;
    }
    const act = target.closest("[data-action]");
    // a <form data-action> is run by its submit event; a click on its submit button must not run it a second time
    if (act && act.tagName !== "FORM") {
      if (act.tagName === "A" && !act.getAttribute("href")) event.preventDefault();
      runAction(act, event);
    }
  });

  document.addEventListener("input", (event) => {
    const el = event.target;
    if (el === els.paletteInput) {
      paletteIndex = 0;
      return paintPalette(el.value);
    }
    const view = current && current.view;
    if (el.dataset && el.dataset.bind && view && view.onInput) view.onInput(el, event, ctx());
  });
  document.addEventListener("change", (event) => {
    const el = event.target;
    const view = current && current.view;
    if (el.dataset && el.dataset.bind && view && view.onChange) view.onChange(el, event, ctx());
  });
  document.addEventListener("submit", (event) => {
    const form = event.target.closest("form[data-action]");
    if (!form) return;
    event.preventDefault();
    runAction(form, event);
  });

  document.addEventListener("keydown", (event) => {
    const target = event.target;
    if (target === els.paletteInput) {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const n = paletteItems.length || 1;
        paletteIndex = (paletteIndex + (event.key === "ArrowDown" ? 1 : n - 1)) % n;
        paintPalette(els.paletteInput.value);
      } else if (event.key === "Enter") {
        event.preventDefault();
        runPalette(paletteIndex);
      }
      return;
    }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (els.palette.open) AKB.dialog.close(els.palette);
      else openPalette();
      return;
    }
    const view = current && current.view;
    if (view && view.onKey && view.onKey(event, ctx()) === true) return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (editable(target) || document.querySelector("dialog[open]")) return;
    if (event.key === "?") {
      event.preventDefault();
      openHints();
    } else if (/^[1-8]$/.test(event.key)) AKB.app.go(VIEWS[Number(event.key) - 1]);
    else if (event.key === "c") AKB.app.go("compose");
    else if (event.key === "n") {
      AKB.ideasFocus = true;
      AKB.app.go("ideas");
    } else if (event.key === "/") {
      const s = document.querySelector("[data-search]");
      if (s) {
        event.preventDefault();
        s.focus();
      }
    }
  });

  // --- boot ---------------------------------------------------------------------------------------------
  function boot() {
    Object.assign(els, {
      nav: document.getElementById("nav"),
      view: document.getElementById("view"),
      title: document.getElementById("pageTitle"),
      badge: document.getElementById("modeBadge"),
      demoBanner: document.getElementById("demoBanner"),
      themeBtn: document.getElementById("themeBtn"),
      themeLabel: document.getElementById("themeLabel"),
      paletteBtn: document.getElementById("paletteBtn"),
      paletteKey: document.getElementById("paletteKey"),
      palette: document.getElementById("palette"),
      paletteInput: document.getElementById("paletteInput"),
      paletteList: document.getElementById("paletteList"),
      hints: document.getElementById("hints"),
      hintsBody: document.getElementById("hintsBody"),
    });
    AKB.boot();
    els.themeBtn.addEventListener("click", cycleTheme);
    els.paletteBtn.addEventListener("click", openPalette);
    if (window.matchMedia) window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", renderTheme);
    window.addEventListener("hashchange", show);
    renderChrome();
    AKB.setHTML(els.view, loadingHtml());
    data.init().then(() => {
      renderChrome();
      show();
    });
  }
  boot();
})();
