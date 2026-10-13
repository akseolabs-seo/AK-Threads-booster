(function () {
  "use strict";

  /* Shared runtime: store, i18n, formatting, safe HTML, charts, data layer, tasks.
     Views live in views/*.js and the shell in app.js. */

  const engine = window.AKBEngine;
  const AKB = (window.AKB = { engine, views: {} });
  const PREFIX = "akb-panel:";
  const registry = (window.AKBLocales = window.AKBLocales || {});
  const query = new URLSearchParams(window.location.search);

  // --- storage ---------------------------------------------------------------
  AKB.store = {
    get(key, fallback) {
      try {
        const raw = localStorage.getItem(PREFIX + key);
        return raw == null ? fallback : JSON.parse(raw);
      } catch (e) {
        return fallback;
      }
    },
    set(key, value) {
      try {
        localStorage.setItem(PREFIX + key, JSON.stringify(value));
        return true;
      } catch (e) {
        return false;
      }
    },
    remove(key) {
      try {
        localStorage.removeItem(PREFIX + key);
      } catch (e) {
        /* storage unavailable */
      }
    },
  };
  const store = AKB.store;

  AKB.state = {
    locale: "zh-Hant",
    theme: "auto",
    view: "today",
    mode: "checking", // checking | live | demo
  };
  const state = AKB.state;

  // --- safe html ---------------------------------------------------------------
  class Safe {
    constructor(s) {
      this.s = s;
    }
    toString() {
      return this.s;
    }
  }
  const esc = (v) =>
    String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const raw = (s) => new Safe(String(s));
  function part(v) {
    if (v == null || v === false) return "";
    if (v instanceof Safe) return v.s;
    if (Array.isArray(v)) return v.map(part).join("");
    return esc(v);
  }
  // Tagged template: every interpolation is escaped unless it is already Safe.
  const h = (strings, ...vals) => new Safe(strings.reduce((acc, s, i) => acc + s + (i < vals.length ? part(vals[i]) : ""), ""));
  AKB.esc = esc;
  AKB.raw = raw;
  AKB.h = h;
  AKB.Safe = Safe;

  // Elements carry data-w="0..100" / data-var="--name:value"; applied through the CSSOM
  // (inline style attributes are blocked by the CSP).
  function applyDynamic(root) {
    root.querySelectorAll("[data-w]").forEach((el) => el.style.setProperty("--w", `${el.dataset.w}%`));
    root.querySelectorAll("[data-x]").forEach((el) => el.style.setProperty("--x", `${el.dataset.x}%`));
  }
  AKB.setHTML = function setHTML(el, html) {
    el.innerHTML = part(html);
    applyDynamic(el);
    AKB.applyI18n(el);
  };

  const icon = (name, cls) => raw(`<svg class="icon ${cls || ""}" aria-hidden="true" focusable="false"><use href="#i-${esc(name)}"></use></svg>`);
  AKB.icon = icon;

  // --- i18n ---------------------------------------------------------------------
  const intlTag = () => (state.locale === "en" ? "en" : "zh-TW");
  function t(key, params) {
    const dict = (registry[state.locale] && registry[state.locale].strings) || {};
    let text = dict[key];
    if (text == null) text = registry.en && registry.en.strings[key];
    if (text == null) {
      if (window.console) console.warn("[akb] missing string:", key);
      return key;
    }
    return params ? text.replace(/\{(\w+)\}/g, (m, k) => (params[k] != null ? String(params[k]) : m)) : text;
  }
  AKB.t = t;
  AKB.has = (key) => Boolean((registry[state.locale] && registry[state.locale].strings[key] != null) || (registry.en && registry.en.strings[key] != null));

  AKB.applyI18n = function applyI18n(scope) {
    const root = scope || document;
    root.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
    root.querySelectorAll("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria)));
    root.querySelectorAll("[data-i18n-title]").forEach((el) => el.setAttribute("title", t(el.dataset.i18nTitle)));
    root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => el.setAttribute("placeholder", t(el.dataset.i18nPlaceholder)));
  };

  AKB.locales = () => Object.keys(registry).map((tag) => ({ tag, name: registry[tag].name }));
  AKB.setLocale = function setLocale(tag, remember) {
    if (!registry[tag]) return;
    state.locale = tag;
    document.documentElement.lang = tag === "en" ? "en" : "zh-Hant";
    document.title = t("app.title");
    if (remember) store.set("locale", tag);
    AKB.applyI18n(document);
    nf = null;
  };

  // --- theme --------------------------------------------------------------------
  AKB.setTheme = function setTheme(value, remember) {
    state.theme = ["light", "dark"].includes(value) ? value : "auto";
    if (state.theme === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", state.theme);
    if (remember) store.set("theme", state.theme);
  };
  AKB.isDark = () => state.theme === "dark" || (state.theme === "auto" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);

  // --- formatting -----------------------------------------------------------------
  let nf = null;
  const numberFormats = () =>
    nf || (nf = { full: new Intl.NumberFormat(intlTag()), compact: new Intl.NumberFormat(intlTag(), { notation: "compact", maximumFractionDigits: 1 }), one: new Intl.NumberFormat(intlTag(), { maximumFractionDigits: 1 }) });
  const fmt = (AKB.fmt = {
    num(n) {
      if (typeof n !== "number" || !Number.isFinite(n)) return "—";
      return Math.abs(n) >= 10000 ? numberFormats().compact.format(n) : numberFormats().full.format(Math.round(n));
    },
    int: (n) => (typeof n === "number" && Number.isFinite(n) ? numberFormats().full.format(Math.round(n)) : "—"),
    one: (n) => (typeof n === "number" && Number.isFinite(n) ? numberFormats().one.format(n) : "—"),
    pct(p, signed) {
      if (typeof p !== "number" || !Number.isFinite(p)) return "—";
      const v = Math.round(p * 100);
      return `${signed && v > 0 ? "+" : ""}${v}%`;
    },
    date(value, opts) {
      const d = value instanceof Date ? value : new Date(value);
      if (Number.isNaN(d.getTime())) return "";
      return new Intl.DateTimeFormat(intlTag(), opts || { month: "numeric", day: "numeric" }).format(d);
    },
    dateTime: (value) => fmt.date(value, { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }),
    day: (value) => fmt.date(value, { year: "numeric", month: "numeric", day: "numeric" }),
    rel(value) {
      const d = value instanceof Date ? value : new Date(value);
      if (Number.isNaN(d.getTime())) return "";
      const diff = (d.getTime() - Date.now()) / 1000;
      const rtf = new Intl.RelativeTimeFormat(intlTag(), { numeric: "auto" });
      const abs = Math.abs(diff);
      if (abs < 60) return rtf.format(0, "second");
      if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute");
      if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour");
      return rtf.format(Math.round(diff / 86400), "day");
    },
    weekday: (i) => t(`weekday.${i}`),
    slot: (startHour) => t("slot.range", { from: String(startHour).padStart(2, "0"), to: String(startHour + engine.SLOT_HOURS).padStart(2, "0") }),
    ms: (n) => (n >= 1000 ? `${(n / 1000).toFixed(1)} s` : `${Math.round(n)} ms`),
  });

  AKB.uid = (prefix) => `${prefix || "id"}_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;
  AKB.formatLabel = (key) => (key ? (AKB.has(`format.${key}`) ? t(`format.${key}`) : key) : t("format.unknown"));

  // --- tiny markdown for agent output (escaped first) ------------------------------
  AKB.md = function md(text) {
    const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
    const inline = (s) => esc(s).replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/`([^`]+)`/g, "<code>$1</code>");
    const out = [];
    let list = null;
    let para = [];
    const endPara = () => {
      if (para.length) out.push(`<p>${para.map(inline).join("<br>")}</p>`);
      para = [];
    };
    const endList = () => {
      if (list) out.push(`</${list}>`);
      list = null;
    };
    for (const line of lines) {
      let m;
      if (!line.trim()) {
        endPara();
        endList();
      } else if ((m = line.match(/^#{1,4}\s+(.*)$/))) {
        endPara();
        endList();
        out.push(`<h4>${inline(m[1])}</h4>`);
      } else if ((m = line.match(/^\s*(?:[-*•]|(\d+)[.)])\s+(.*)$/))) {
        endPara();
        const kind = m[1] ? "ol" : "ul";
        if (list !== kind) {
          endList();
          out.push(`<${kind}>`);
          list = kind;
        }
        out.push(`<li>${inline(m[2])}</li>`);
      } else {
        endList();
        para.push(line);
      }
    }
    endPara();
    endList();
    return raw(out.join(""));
  };

  // --- charts (inline SVG, labels live in HTML so they never get squashed) ------------
  AKB.chart = {
    ring(ratio, level) {
      const r = 15;
      const c = 2 * Math.PI * r;
      const filled = Math.min(Math.max(ratio, 0), 1) * c;
      return raw(
        `<svg class="ring ring-${esc(level)}" viewBox="0 0 36 36" aria-hidden="true"><circle class="ring-track" cx="18" cy="18" r="${r}" fill="none"/><circle class="ring-fill" cx="18" cy="18" r="${r}" fill="none" stroke-dasharray="${filled.toFixed(2)} ${(c - filled + 0.01).toFixed(2)}" transform="rotate(-90 18 18)"/></svg>`,
      );
    },
    spark(values, cls) {
      const v = (values || []).filter((x) => typeof x === "number" && Number.isFinite(x));
      if (v.length < 2) return raw("");
      const min = Math.min(...v);
      const max = Math.max(...v);
      const span = max - min || 1;
      const pts = v.map((x, i) => `${((i / (v.length - 1)) * 100).toFixed(2)},${(26 - ((x - min) / span) * 24).toFixed(2)}`);
      return raw(`<svg class="spark ${esc(cls || "")}" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts.join(" ")}" fill="none"/></svg>`);
    },
    // posts as dots, personal baseline as a line. Rows: {t, views, base}.
    trend(rows) {
      if (!rows.length) return raw("");
      const W = 1000;
      const H = 300;
      const padT = 12;
      const padB = 8;
      const sortedViews = rows.map((r) => r.views).sort((a, b) => a - b);
      const top = sortedViews[Math.floor(sortedViews.length * 0.95)] || sortedViews[sortedViews.length - 1] || 1;
      const baseMax = Math.max(0, ...rows.map((r) => r.base || 0));
      const ymax = Math.max(top, baseMax, 1) * 1.1;
      const t0 = rows[0].t;
      const span = rows[rows.length - 1].t - t0 || 1;
      const X = (time) => 6 + ((time - t0) / span) * (W - 12);
      const Y = (v) => padT + (1 - Math.min(v, ymax) / ymax) * (H - padT - padB);
      const dots = rows.map((r) => `M${X(r.t).toFixed(1)} ${Y(r.views).toFixed(1)}h0`).join("");
      const basePts = rows.filter((r) => r.base != null);
      const line = basePts.map((r, i) => `${i ? "L" : "M"}${X(r.t).toFixed(1)} ${Y(r.base).toFixed(1)}`).join("");
      return {
        ymax,
        svg: raw(
          `<svg class="trend" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${esc(t("insights.trendAria"))}"><path class="trend-grid" d="M0 ${H / 2}H${W}M0 ${H - padB}H${W}"/><path class="trend-dots" d="${dots}"/>${line ? `<path class="trend-line" d="${line}"/>` : ""}</svg>`,
        ),
      };
    },
  };

  // --- errors / notices -----------------------------------------------------------------
  AKB.errorText = (e) => ({ message: (e && e.message) || t("error.unknown"), hint: (e && e.hint) || "" });

  // An inline, polite notice placed inside the closest [data-host] (or #notice).
  AKB.inline = function inline(from, kind, message, hint) {
    const host = (from && from.closest && from.closest("[data-host]")) || document.getElementById("notice");
    if (!host) return;
    host.querySelectorAll(":scope > .notice[data-inline]").forEach((n) => n.remove());
    const box = document.createElement("div");
    box.className = `notice notice-${kind}`;
    box.dataset.inline = "1";
    box.setAttribute("role", kind === "error" ? "alert" : "status");
    box.innerHTML = `<div class="notice-body"><p>${esc(message)}</p>${hint ? `<p class="notice-hint">${esc(hint)}</p>` : ""}</div><button type="button" class="icon-btn" data-shell="dismiss" aria-label="${esc(t("common.dismiss"))}">${icon("x").s}</button>`;
    host.appendChild(box);
  };
  AKB.fail = function fail(from, error) {
    const demo = error && error.code === "demo_readonly";
    const e = AKB.errorText(error);
    AKB.inline(from, demo ? "info" : "error", e.message, e.hint);
  };
  AKB.clearInline = (root) => (root || document).querySelectorAll(".notice[data-inline]").forEach((n) => n.remove());

  let toastTimer = 0;
  AKB.toast = function toast(message) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = message;
    el.classList.add("is-on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("is-on"), 2200);
  };

  AKB.copy = async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch (e) {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.className = "visually-hidden";
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand("copy");
      } finally {
        ta.remove();
      }
    }
    AKB.toast(t("common.copied"));
  };

  // --- dialogs (native <dialog>: focus trap + Escape; we restore focus) -----------------
  AKB.dialog = {
    open(dlg) {
      if (dlg.open) return;
      const opener = document.activeElement;
      dlg.showModal();
      dlg.addEventListener(
        "close",
        () => {
          if (opener && opener.isConnected && typeof opener.focus === "function") opener.focus();
        },
        { once: true },
      );
    },
    close(dlg) {
      if (dlg.open) dlg.close();
    },
  };

  // --- data layer ----------------------------------------------------------------------------
  function apiError(code, message, hint, status) {
    const e = new Error(message);
    e.code = code;
    e.hint = hint || "";
    e.status = status || 0;
    return e;
  }
  const DEMO_ALLOWED_POSTS = new Set(["/api/check", "/api/voice/packet", "/api/audience/brief"]);
  const cache = {};

  const data = (AKB.data = {
    async init() {
      const status = await window.AKBLocal.probe();
      if (status) {
        state.mode = "live";
        cache.status = Promise.resolve(status);
      } else {
        state.mode = "demo";
      }
      return state.mode;
    },
    call(method, path, body) {
      if (state.mode === "demo") {
        if (method !== "GET" && !DEMO_ALLOWED_POSTS.has(path.split("?")[0])) {
          return Promise.reject(apiError("demo_readonly", t("demo.readonly"), t("demo.readonlyHint")));
        }
        return window.AKBDemo.request(method, path, body);
      }
      return window.AKBLocal.request(method, path, body);
    },
    status(force) {
      if (force || !cache.status) cache.status = data.call("GET", "/api/status");
      cache.status.catch(() => delete cache.status);
      return cache.status;
    },
    tracker(force) {
      if (force || !cache.tracker) {
        cache.tracker = data.call("GET", "/api/tracker").then((r) => {
          const posts = Array.isArray(r.posts) ? r.posts : [];
          return { posts, account: r.account || null, last_updated: r.last_updated || null, annotated: engine.annotate(posts) };
        });
      }
      cache.tracker.catch(() => delete cache.tracker);
      return cache.tracker;
    },
    workspace(force) {
      if (force || !cache.workspace) {
        cache.workspace = data.call("GET", "/api/workspace").then((w) => ({
          revision: w.revision || 0,
          ideas: Array.isArray(w.ideas) ? w.ideas : [],
          drafts: Array.isArray(w.drafts) ? w.drafts : [],
          queue: Array.isArray(w.queue) ? w.queue : [],
        }));
      }
      cache.workspace.catch(() => delete cache.workspace);
      return cache.workspace;
    },
    // Read-modify-write against the live revision; one retry after a 409 (stale revision).
    async saveWorkspace(mutator) {
      let ws = await data.workspace();
      for (let attempt = 0; attempt < 2; attempt += 1) {
        const next = mutator(JSON.parse(JSON.stringify(ws)));
        try {
          await data.call("PUT", "/api/workspace", { revision: ws.revision, ideas: next.ideas, drafts: next.drafts, queue: next.queue });
          delete cache.workspace;
          return await data.workspace();
        } catch (e) {
          if (e.status === 409 && attempt === 0) {
            ws = await data.workspace(true);
            continue;
          }
          throw e;
        }
      }
      return ws;
    },
    invalidate(...names) {
      (names.length ? names : Object.keys(cache)).forEach((n) => delete cache[n]);
    },
    agents: async () => {
      const s = await data.status();
      return { agents: s.agents || [], default_agent: s.default_agent || null };
    },
  });

  // The agent used for one-click actions: this browser's pick, else the server default.
  AKB.currentAgent = async function currentAgent() {
    const { agents, default_agent } = await data.agents();
    const picked = store.get("agent", null);
    const usable = (id) => agents.find((a) => a.id === id && a.detected);
    return usable(picked) ? picked : usable(default_agent) ? default_agent : (agents.find((a) => a.detected) || {}).id || null;
  };

  // --- tasks: start, poll summaries only while something runs --------------------------------
  const ACTIVE = new Set(["queued", "running"]);
  const taskStore = new Map();
  const listeners = new Set();
  let pollTimer = 0;
  let cursor = null;

  const tasks = (AKB.tasks = {
    get: (id) => taskStore.get(id),
    all: () => [...taskStore.values()].sort((a, b) => String(b.created_at).localeCompare(String(a.created_at))),
    isActive: (task) => ACTIVE.has(task && task.status),
    anyActive: () => [...taskStore.values()].some((x) => ACTIVE.has(x.status)),
    listen(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    emit() {
      listeners.forEach((fn) => fn());
    },
    async start(body) {
      const task = await data.call("POST", "/api/tasks", body);
      taskStore.set(task.id, task);
      tasks.emit();
      tasks.schedule();
      return task;
    },
    // Pick up a task the server created itself (the audience validator's single follow-up) or one that was running before a reload.
    async adopt(id) {
      if (taskStore.has(id)) return taskStore.get(id);
      const task = await data.call("GET", `/api/tasks/${encodeURIComponent(id)}`);
      taskStore.set(task.id, task);
      tasks.emit();
      tasks.schedule();
      return task;
    },
    async cancel(id) {
      const task = await data.call("POST", `/api/tasks/${encodeURIComponent(id)}/cancel`, {});
      if (task && task.id) taskStore.set(task.id, { ...taskStore.get(id), ...task });
      tasks.emit();
    },
    schedule() {
      clearTimeout(pollTimer);
      if (!tasks.anyActive()) return;
      pollTimer = setTimeout(tasks.poll, 1500);
    },
    async poll() {
      if (!tasks.anyActive()) return;
      try {
        const path = `/api/tasks?limit=20${cursor ? `&since=${encodeURIComponent(cursor)}` : ""}`;
        const res = await data.call("GET", path);
        const list = Array.isArray(res) ? res : res.tasks || [];
        for (const summary of list) {
          const known = taskStore.get(summary.id);
          if (summary.updated_at && (!cursor || String(summary.updated_at) > cursor)) cursor = String(summary.updated_at);
          if (!known) continue;
          const changed = summary.status !== known.status || summary.updated_at !== known.updated_at;
          taskStore.set(summary.id, { ...known, ...summary, output: known.output });
          if (changed) {
            try {
              taskStore.set(summary.id, await data.call("GET", `/api/tasks/${encodeURIComponent(summary.id)}`));
            } catch (e) {
              taskStore.set(summary.id, { ...taskStore.get(summary.id), error: e.message });
            }
          }
        }
        tasks.emit();
      } catch (e) {
        // surface once, keep polling quietly afterwards
        for (const [id, task] of taskStore) if (ACTIVE.has(task.status)) taskStore.set(id, { ...task, poll_error: e.message });
        tasks.emit();
      }
      tasks.schedule();
    },
  });

  // --- small shared view pieces -----------------------------------------------------------------
  AKB.ui = {
    delta(d) {
      if (!d || d.pct == null) return h`<span class="delta delta-none">—</span>`;
      const arrow = d.dir === "up" ? "▲" : d.dir === "down" ? "▼" : "•";
      return h`<span class="delta delta-${d.dir}"><span aria-hidden="true">${arrow}</span> ${fmt.pct(d.pct, true)}<span class="visually-hidden"> ${t("common.vsBaseline")}</span></span>`;
    },
    empty(title, body, action) {
      return h`<div class="empty"><p class="empty-title">${title}</p>${body && h`<p class="muted">${body}</p>`}${action || ""}</div>`;
    },
    sampleNote(n) {
      return h`<span class="muted">${t("common.sample", { n })}</span>`;
    },
    firstLine(text) {
      return String(text || "").split("\n").find((l) => l.trim()) || "";
    },
  };

  // --- boot helpers --------------------------------------------------------------------------
  AKB.boot = function boot() {
    const wantLang = query.get("lang") || store.get("locale", null) || (window.AKBPanelConfig && window.AKBPanelConfig.locale) || "zh-Hant";
    AKB.setLocale(registry[wantLang] ? wantLang : "zh-Hant");
    AKB.setTheme(query.get("theme") || store.get("theme", "auto"));
  };
})();
