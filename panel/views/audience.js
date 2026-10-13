(function () {
  "use strict";

  /* Audience (群眾): a simulation of who stops, reads on, comments and saves, built from the account's
     real reader comments. Three tabs: roster (觀眾), trial read (試讀), history (紀錄).
     The simulation is always shown next to the deterministic baseline and labelled as a simulation. */

  const AKB = window.AKB;
  const { t, h, esc, icon, data, store, engine, fmt, state, ui } = AKB;
  const $ = (id) => document.getElementById(id);
  const TABS = ["roster", "run", "history"];
  const DIMS = ["stop", "depth", "discourse", "spread"];
  const RISKS = ["fatigue_risk", "ai_slop_risk"];
  const ANSWERS = [["stop", "aud.col.stop"], ["read_through", "aud.col.read"], ["comment", "aud.col.comment"], ["save_forward", "aud.col.save"]];
  const WORD_TIER = { low: "aud.tier.low", mid: "aud.tier.mid", high: "aud.tier.high" };
  const pctOf = (x) => `${Math.round(x * 100)}%`;
  const label = (prefix, key) => (AKB.has(`${prefix}.${key}`) ? t(`${prefix}.${key}`) : String(key == null ? "" : key).replace(/_/g, " "));

  const saved = store.get("audience-draft", "");
  let briefTimer = 0;

  // --- small pieces -------------------------------------------------------------------------
  const dot = (kind, what) => {
    const k = engine.answerKind(kind) || "no";
    const word = t(`aud.answer.${k}`);
    return h`<span class="adot adot-${k}" role="img" aria-label="${what}：${word}" title="${word}"></span>`;
  };
  const meter = (tier, name, risk) => {
    const step = engine.tierStep(tier);
    const word = t(WORD_TIER[tier] || "aud.tier.none");
    return h`<span class="meter meter-${step} ${risk ? "meter-risk" : ""}" role="img" aria-label="${name}：${word}"><i></i><i></i><i></i></span>`;
  };
  const tierWord = (tier) => (WORD_TIER[tier] ? t(WORD_TIER[tier]) : t("aud.tier.none"));
  const baseWord = (tier) => (tier ? t(`aud.btier.${tier}`) : t("aud.btier.none"));
  const confWord = (c) => (AKB.has(`aud.conf.${c}`) ? t(`aud.conf.${c}`) : c || "—");
  const dimName = (d) => t(`aud.dim.${d}`);
  const nameOf = (d, id) => {
    const a = (d.agents || []).find((x) => x.id === id);
    return a ? localized(a).name : id;
  };
  const basisChip = (b) => h`<span class="chip chip-${b === "data" ? "done" : b === "user" ? "accent" : "warn"}">${t(`aud.basis.${b}`)}</span>`;
  const ci = (w, name) => {
    if (!w || w.p == null) return h`<span class="muted">${t("aud.noScore")}</span>`;
    const lo = Math.round(w.lo * 100);
    const hi = Math.round(w.hi * 100);
    return h`<span class="ci-row"><span class="ci" role="img" aria-label="${name}：${pctOf(w.p)}（${lo}–${hi}%）"><span class="ci-range" data-x="${lo}" data-w="${Math.max(1, hi - lo)}"></span><span class="ci-dot" data-x="${Math.round(w.p * 100)}"></span></span><span class="ci-val">${pctOf(w.p)} <span class="muted">${lo}–${hi}% · n=${w.n}</span></span></span>`;
  };

  // --- header strip --------------------------------------------------------------------------
  function activeBuild() {
    return AKB.tasks.all().find((x) => x.action === "audience_build" && AKB.tasks.isActive(x));
  }
  function headHtml(d) {
    const c = d.coverage;
    if (!d.has_tracker) return h`<section class="card aud-head" data-host><p class="muted">${t("aud.noTracker")} <a href="#settings">${t("aud.noTrackerLink")}</a></p></section>`;
    const lab = d.labels || { labelled: 0, total: 0, mix_overall: null };
    const share = lab.total ? lab.labelled / lab.total : 0;
    const mix = lab.mix_overall && lab.mix_overall.share ? Object.entries(lab.mix_overall.share).slice(0, 5) : [];
    const bs = c.by_source || {};
    let bias = "";
    if (!c.reader_comments) bias = t("aud.noReaderText");
    else if (!bs.comments && bs.my_replies) bias = t("aud.biasReplied");
    else if (bs.my_replies && bs.comments) bias = t("aud.biasMixed");
    const build = activeBuild();
    return h`<section class="card aud-head" data-host aria-label="${t("aud.headTitle")}">
      <div class="aud-head-main">
        <div>
          <p class="aud-big">${c.reader_comments ? t("aud.coverage", { n: fmt.int(c.reader_comments), posts: c.posts_with_reader_text, total: c.posts_total }) : t("aud.coverageNone")}</p>
          ${bias ? h`<p class="muted aud-bias">${icon("info", "icon-sm")} ${bias}</p>` : ""}
          ${c.author_own_excluded ? h`<p class="muted">${t("aud.excluded", { n: c.author_own_excluded })}</p>` : ""}
        </div>
        <div class="aud-head-act">
          <button type="button" class="btn ${d.agents.length ? "btn-secondary" : ""}" data-action="build" ${build ? "disabled" : ""}>${icon("refresh")}${d.agents.length ? t("aud.rebuild") : t("aud.build")}</button>
          <span class="muted">${t("aud.buildNote")}</span>
        </div>
      </div>
      <div class="aud-head-row">
        <div class="aud-label-status">
          <p><strong>${t("aud.labelStatus", { done: fmt.int(lab.labelled), total: fmt.int(lab.total) })}</strong>${c.confidence ? h` <span class="chip">${t("aud.coverageConf", { level: confWord(c.confidence) })}</span>` : ""}</p>
          <div class="bar" role="img" aria-label="${t("aud.labelStatus", { done: lab.labelled, total: lab.total })}"><span class="bar-fill" data-w="${Math.round(share * 100)}"></span></div>
        </div>
        ${mix.length ? h`<div class="aud-mix"><span class="muted">${t("aud.mixTitle")}</span><div class="chips">${mix.map(([k, v]) => h`<span class="chip">${label("aud.label", k)} ${pctOf(v)}</span>`)}</div><span class="muted">${t("aud.sampleComments", { n: lab.mix_overall.n_labelled })}</span></div>` : ""}
      </div>
      ${build ? buildRunHtml(build) : buildEndHtml()}
    </section>`;
  }
  function buildRunHtml(task) {
    const secs = Math.max(0, Math.round((Date.now() - new Date(task.created_at).getTime()) / 1000));
    return h`<div class="aud-running" role="status"><span class="chip chip-running"><span class="pulse" aria-hidden="true"></span>${t("task.running")}</span><span>${t("aud.buildRunning", { time: fmt.ms(secs * 1000) })}</span><button type="button" class="btn btn-sm btn-quiet" data-action="cancelBuild" data-id="${task.id}">${t("common.cancel")}</button></div>`;
  }
  function buildEndHtml() {
    const last = AKB.tasks.all().find((x) => x.action === "audience_build");
    if (!last || AKB.tasks.isActive(last) || view.ui.lastBuild !== last.id) return "";
    if (last.status === "failed") return h`<div class="notice notice-error" role="alert"><div class="notice-body"><p>${last.error || t("error.unknown")}</p></div></div>`;
    if (last.status === "done") return h`<div class="notice notice-info" role="status"><div class="notice-body"><p>${icon("check", "icon-sm")} ${t("aud.buildDone")}</p></div></div>`;
    return "";
  }

  // --- roster tab ----------------------------------------------------------------------------
  function triggerList(a, key) {
    const items = a[key] || [];
    return items.length ? h`<div class="aud-trig"><h4>${t(`aud.trig.${key}`)}</h4><ul class="plain">${items.map((x) => h`<li>${x}</li>`)}</ul></div>` : "";
  }
  // The two always-present assumed readers are stored with English text by the engine; show them in the panel language.
  const MANDATORY = { cold_start_stranger: ["stop_triggers", "scroll_triggers"], silent_saver: ["stop_triggers", "save_forward_triggers", "scroll_triggers"] };
  function localized(agent) {
    const lists = MANDATORY[agent.id];
    if (!lists || agent.basis !== "inferred" || /[㐀-鿿]/.test(agent.who || "")) return agent;
    const k = (f) => `aud.m.${agent.id}.${f}`;
    const out = { ...agent, name: t(k("name")), who: t(k("who")), evidence_bar: t(k("bar")) };
    lists.forEach((f) => (out[f] = [t(k(f))]));
    ["stop_triggers", "comment_triggers", "save_forward_triggers", "scroll_triggers"].forEach((f) => { if (!lists.includes(f)) out[f] = []; });
    return out;
  }
  function agentCard(raw) {
    const a = localized(raw);
    const ev = a.evidence || {};
    const w = typeof a.weight === "number" ? a.weight : 0;
    const quotes = (a.typical_comments || []).slice(0, 3);
    return h`<article class="card aud-card" aria-labelledby="ag-${a.id}">
      <div class="card-head"><div><h3 id="ag-${a.id}" class="card-title">${a.name}</h3><p class="muted">${a.who}</p></div>${basisChip(a.basis)}</div>
      <div class="aud-weight"><span class="muted">${t("aud.weight")}</span><span class="bar" role="img" aria-label="${t("aud.weight")} ${pctOf(w)}"><span class="bar-fill" data-w="${Math.round(w * 100)}"></span></span><span class="aud-weight-val">${pctOf(w)}</span></div>
      <p class="muted aud-ev">${a.basis === "inferred" ? t("aud.evInferred") : t("aud.evidence", { n: fmt.int(ev.n_comments || 0), posts: (ev.posts || []).length })}${ev.labels && ev.labels.length ? " · " + ev.labels.map((l) => label("aud.label", l)).join("、") : ""}</p>
      ${a.evidence_bar ? h`<p class="aud-bar-line"><span class="muted">${t("aud.evidenceBar")}</span> ${a.evidence_bar}</p>` : ""}
      <div class="aud-trigs">${["stop_triggers", "comment_triggers", "save_forward_triggers", "scroll_triggers"].map((k) => triggerList(a, k))}</div>
      ${quotes.length ? h`<div class="aud-quotes"><h4>${t("aud.typical")}</h4>${quotes.map((q) => h`<blockquote class="real-quote"><q>${q.text}</q></blockquote>`)}<p class="muted">${t("aud.typicalNote")}</p></div>` : a.basis === "inferred" ? h`<p class="muted">${t("aud.noQuotes")}</p>` : ""}
      <div class="actions-row"><button type="button" class="btn btn-sm btn-secondary" data-action="editAgent" data-id="${a.id}">${t("aud.edit")}</button></div>
    </article>`;
  }
  function topicTable(d) {
    const rows = (d.labels && d.labels.mix_by_topic) || [];
    if (!rows.length) return "";
    return h`<section class="card" aria-labelledby="atTitle"><h2 id="atTitle" class="card-title">${t("aud.topicTitle")}</h2><p class="muted">${t("aud.topicNote")}</p>
      <div class="table-wrap"><table class="table"><thead><tr><th scope="col">${t("aud.topic")}</th><th scope="col" class="num">${t("aud.comments")}</th><th scope="col" class="num">${t("aud.labelled")}</th><th scope="col">${t("aud.topLabels")}</th></tr></thead>
      <tbody>${rows.slice(0, 8).map((r) => h`<tr><th scope="row">${r.topic}</th><td class="num">${fmt.int(r.n_comments)}</td><td class="num">${fmt.int(r.n_labelled)}</td><td>${Object.entries(r.share || {}).slice(0, 3).map(([k, v]) => `${label("aud.label", k)} ${pctOf(v)}`).join("、") || "—"}</td></tr>`)}</tbody></table></div></section>`;
  }
  function shapeCard(d) {
    const dist = (d.shapes && d.shapes.distribution) || {};
    const entries = Object.entries(dist).filter(([, n]) => n);
    if (!entries.length) return "";
    return h`<section class="card" aria-labelledby="asTitle"><h2 id="asTitle" class="card-title">${t("aud.shapeTitle")}</h2><p class="muted">${t("aud.shapeNote")}</p>
      <div class="chips">${entries.sort((a, b) => b[1] - a[1]).map(([k, n]) => h`<span class="chip">${label("aud.shape", k)} ${n}</span>`)}</div>
      ${d.shapes.silent_save_posts ? h`<p class="muted">${t("aud.silentSave", { n: d.shapes.silent_save_posts })}</p>` : ""}</section>`;
  }
  function rosterHtml(d) {
    if (!d.has_tracker) return "";
    if (!d.agents.length) {
      const c = d.coverage;
      return h`<section class="card aud-empty" data-host>
        <h2 class="card-title">${t("aud.emptyTitle")}</h2>
        <p>${t("aud.emptyBody")}</p>
        <ol class="aud-steps">
          <li>${c.reader_comments ? t("aud.step1", { n: fmt.int(c.reader_comments) }) : t("aud.step1None")}</li>
          <li>${t("aud.step2")}</li>
          <li>${t("aud.step3")}</li>
        </ol>
        <div class="actions-row"><button type="button" class="btn btn-primary" data-action="build" ${activeBuild() ? "disabled" : ""}>${icon("sparkle")}${t("aud.build")}</button></div>
        <p class="muted">${t("aud.emptyNote")}</p>
      </section>`;
    }
    return h`<div class="aud-cards">${d.agents.map(agentCard)}</div>
      <div class="actions-row"><button type="button" class="btn btn-secondary" data-action="addAgent">${icon("plus")}${t("aud.add")}</button><span class="muted">${t("aud.addNote")}</span></div>
      ${topicTable(d)}${shapeCard(d)}`;
  }

  // --- trial read: deterministic panel ---------------------------------------------------------
  function baselineWhy(b) {
    if (!b || b.tier) return "";
    return /cutoffs/.test(b.why_null || "") ? t("aud.baseline.noCutoffs") : t("aud.baseline.fewNeighbors");
  }
  function relText(rel) {
    const d = engine.relDelta(rel);
    if (d == null) return "—";
    const v = Math.round(d * 100);
    return v === 0 ? t("aud.rel.same") : v > 0 ? t("aud.rel.up", { n: v }) : t("aud.rel.down", { n: -v });
  }
  function baselineCard(bc, sub) {
    return h`<div class="vb-card"><p class="vb-label">${t("aud.baselineLabel")}</p>
      <p class="vb-big vb-${bc && bc.tier ? bc.tier : "none"}">${baseWord(bc && bc.tier)}</p>
      <p class="muted">${bc && bc.tier ? t("aud.baselineSub", { n: bc.n, rel: relText(bc.median_rel_views) }) : baselineWhy(bc)}</p>${sub || ""}</div>`;
  }
  function briefHtml(b) {
    const bc = b.baseline_call || {};
    const nn = b.nearest_neighbors || [];
    const fat = b.recent_fatigue_set || {};
    const caps = b.caps || [];
    const lifted = b.caps_lifted_by_data || [];
    const conf = b.confidence || {};
    const labelled = ((b.reader_comment_mix || {}).pooled || {}).n_labelled || 0;
    return h`<section class="card" aria-labelledby="abTitle" data-host>
      <div class="card-head"><h2 id="abTitle" class="card-title">${t("aud.briefTitle")}</h2><span class="chip">${t("aud.instant")}</span></div>
      <p class="muted">${t("aud.briefNote")}</p>
      <div class="aud-brief-top">
        ${baselineCard(bc)}
        <div class="vb-card"><p class="vb-label">${t("aud.confLabel")}</p><p class="vb-big vb-conf">${confWord(conf.tier)}</p>
          <p class="muted">${t("aud.confBasis", { nn: nn.filter((x) => x.rel_views != null).length, base: (b.baseline || {}).n || 0, labelled })}</p></div>
        <div class="vb-card"><p class="vb-label">${t("aud.fatigueLabel")}</p><p class="vb-big">${fat.n_similar ? t("aud.fatigueSome", { n: fat.n_similar, total: (fat.posts || []).length }) : t("aud.fatigueNone")}</p>
          <p class="muted">${t("aud.fatigueSub", { pct: Math.round((fat.max_text_cosine || 0) * 100) })}</p></div>
      </div>
      <h3 class="sub-title">${t("aud.nnTitle")}</h3>
      ${nn.length
        ? h`<div class="table-wrap"><table class="table"><thead><tr><th scope="col">${t("aud.nn.date")}</th><th scope="col">${t("aud.nn.post")}</th><th scope="col" class="num">${t("aud.nn.sim")}</th><th scope="col" class="num">${t("aud.nn.perf")}</th><th scope="col">${t("aud.nn.shape")}</th></tr></thead>
          <tbody>${nn.map((x) => h`<tr><td class="muted">${x.date}</td><td class="aud-excerpt">${x.excerpt}</td><td class="num">${Math.round((x.similarity || 0) * 100)}%</td><td class="num">${x.rel_views == null ? h`<span class="muted">${t("aud.nn.noMetrics")}</span>` : relText(x.rel_views)}</td><td>${x.shape && x.shape !== "unknown" ? label("aud.shape", x.shape) : "—"}</td></tr>`)}</tbody></table></div>`
        : h`<p class="muted">${t("aud.nnNone")}</p>`}
      <h3 class="sub-title">${t("aud.capsTitle")}</h3>
      ${caps.length ? h`<ul class="plain">${caps.map((c) => h`<li>${t("aud.capLine", { dim: dimName(c.dimension), max: tierWord(c.max) })}${AKB.has(`aud.cap.${c.rule}`) ? t(`aud.cap.${c.rule}`) : c.reason}</li>`)}</ul>` : h`<p class="muted">${t("aud.capsNone")}</p>`}
      ${lifted.length ? h`<p class="muted">${t("aud.capsLifted", { n: lifted.length })}</p>` : ""}
      ${(b.notes || []).some((n) => /roster|audience_agents/i.test(n)) ? h`<p class="notice-inline">${icon("alert", "icon-sm")} ${t("aud.noRosterNote")}</p>` : ""}
    </section>`;
  }

  // --- result renderer (live run and stored run) -------------------------------------------------
  function resultHtml(res, baselineCall, agents, meta) {
    const d = { agents };
    const tier = engine.verdictTier(res.verdict);
    const bt = baselineCall && baselineCall.tier;
    const agree = tier && bt ? (tier === bt ? "same" : "differ") : "unknown";
    const hook = res.hook_gate || [];
    const disc = res.discourse || {};
    const tiers = res.tiers || {};
    const cfs = res.counterfactuals || [];
    const notes = Array.isArray(res.inference_notes) ? res.inference_notes : res.inference_notes ? [res.inference_notes] : [];
    return h`<div class="aud-result">
      <p class="aud-caption" role="note">${icon("info", "icon-sm")} ${t("aud.caption", { n: fmt.int(meta.readerComments || 0) })}</p>
      <section class="card" aria-labelledby="arVerdict">
        <h2 id="arVerdict" class="visually-hidden">${t("aud.vbTitle")}</h2>
        <div class="vb">
          <div class="vb-card"><p class="vb-label">${t("aud.verdictLabel")}</p><p class="vb-big vb-${tier || "none"}">${res.verdict}</p>
            <p class="muted">${t("aud.verdictSub", { conf: confWord(res.confidence) })}</p></div>
          ${baselineCard(baselineCall)}
        </div>
        <p class="vb-agree vb-agree-${agree}">${t(`aud.agree.${agree}`)}</p>
      </section>
      <section class="card" aria-labelledby="arHook"><h2 id="arHook" class="card-title">${t("aud.hookTitle")}</h2><p class="muted">${t("aud.hookNote")}</p>
        <div class="table-wrap"><table class="table"><thead><tr><th scope="col">${t("aud.col.agent")}</th><th scope="col">${t("aud.col.stopHook")}</th><th scope="col">${t("aud.col.reason")}</th><th scope="col">${t("aud.col.friction")}</th></tr></thead>
        <tbody>${hook.map((g) => h`<tr><th scope="row">${nameOf(d, g.agent_id)}</th><td class="aud-nowrap">${dot(g.stop, t("aud.col.stopHook"))} ${t(`aud.answer.${g.stop}`)}</td><td>${g.reason}</td><td class="muted">${g.friction || "—"}</td></tr>`)}</tbody></table></div>
      </section>
      <section class="card" aria-labelledby="arAgents"><h2 id="arAgents" class="card-title">${t("aud.agentsTitle")}</h2>
        <div class="aud-legend" aria-hidden="true">${dot("yes", "")} ${t("aud.answer.yes")} ${dot("maybe", "")} ${t("aud.answer.maybe")} ${dot("no", "")} ${t("aud.answer.no")}</div>
        <ul class="aud-agents">${(res.agents || []).map((a) => agentRow(d, a))}</ul>
      </section>
      <div class="grid-2">
        <section class="card" aria-labelledby="arDisc"><h2 id="arDisc" class="card-title">${t("aud.discTitle")}</h2>
          <p class="stat-mid">${disc.type || "—"}</p><p>${disc.why || ""}</p>
          ${disc.typical_comment && disc.typical_comment.text ? h`<blockquote class="real-quote"><q>${disc.typical_comment.text}</q></blockquote><p class="muted">${t("aud.typicalNote")}</p>` : ""}
        </section>
        <section class="card" aria-labelledby="arTiers"><h2 id="arTiers" class="card-title">${t("aud.tiersTitle")}</h2>
          <ul class="aud-tiers">${DIMS.map((k) => h`<li><span>${dimName(k)}</span>${meter(tiers[k], dimName(k))}<span class="aud-tier-word">${tierWord(tiers[k])}</span></li>`)}</ul>
          <h3 class="sub-title">${t("aud.risksTitle")}</h3>
          <ul class="aud-tiers">${RISKS.map((k) => h`<li><span>${dimName(k)}</span>${meter(tiers[k], dimName(k), true)}<span class="aud-tier-word">${tierWord(tiers[k])}</span></li>`)}</ul>
        </section>
      </div>
      <section class="card" aria-labelledby="arCf"><h2 id="arCf" class="card-title">${t("aud.cfTitle")}</h2><p class="muted">${t("aud.cfNote")}</p>
        <div class="table-wrap"><table class="table"><thead><tr><th scope="col">${t("aud.cf.change")}</th><th scope="col">${t("aud.cf.moves")}</th><th scope="col">${t("aud.cf.wins")}</th></tr></thead>
        <tbody>${cfs.map((c) => h`<tr><td>${c.intervention}</td><td>${Object.entries(c.moves_tiers || {}).map(([k, v]) => h`<span class="chip aud-move">${dimName(k)} → ${tierWord(v)}</span> `)}</td><td>${(c.wins_agents || []).map((id) => nameOf(d, id)).join("、") || "—"}</td></tr>`)}</tbody></table></div>
      </section>
      <div class="grid-2">
        <section class="card aud-fix" aria-labelledby="arFix"><h2 id="arFix" class="card-title">${t("aud.fixTitle")}</h2><p class="lead">${res.best_fix || "—"}</p></section>
        <section class="card" aria-labelledby="arEdits"><h2 id="arEdits" class="card-title">${t("aud.editsTitle")}</h2><ol class="aud-edits">${(res.three_edits || []).map((e) => h`<li>${e}</li>`)}</ol></section>
      </div>
      <section class="card" aria-labelledby="arConf"><h2 id="arConf" class="card-title">${t("aud.resConfTitle")}</h2>
        <p><span class="chip chip-accent">${confWord(res.confidence)}</span> ${meta.allowed ? h`<span class="muted">${t("aud.confCeiling", { level: confWord(meta.allowed) })}</span>` : ""}</p>
        ${notes.length ? h`<h3 class="sub-title">${t("aud.notesTitle")}</h3><ul class="plain">${notes.map((n) => h`<li>${n}</li>`)}</ul>` : ""}
        <p class="muted">${t("aud.notRealReaders")}</p>
      </section>
    </div>`;
  }
  function agentRow(d, a) {
    if (a.abstain)
      return h`<li class="aud-agent aud-abstain"><div class="aud-agent-head"><strong>${nameOf(d, a.agent_id)}</strong><span class="chip">${t("aud.abstain")}</span></div><p class="muted">${a.abstain_reason || ""}</p></li>`;
    return h`<li class="aud-agent"><div class="aud-agent-head"><strong>${nameOf(d, a.agent_id)}</strong>
      <span class="aud-dots">${ANSWERS.map(([k, key]) => h`<span class="aud-dot-cell">${dot(a[k], t(key))}<span class="aud-dot-label">${t(key)}</span></span>`)}</span></div>
      <p class="aud-react">${a.first_reaction || ""}</p>
      <dl class="aud-notes"><div><dt>${t("aud.positive")}</dt><dd>${a.positive || "—"}</dd></div><div><dt>${t("aud.negative")}</dt><dd>${a.negative || "—"}</dd></div><div><dt>${t("aud.change")}</dt><dd>${a.change || "—"}</dd></div></dl></li>`;
  }

  // --- trial read: tab + live region ------------------------------------------------------------
  function rejectionsHtml(list) {
    return h`<ul class="aud-rej">${(list || []).map((r) => h`<li><span class="chip chip-failed">${label("aud.rule", r.rule)}</span> <span>${r.message}</span></li>`)}</ul>`;
  }
  function liveHtml(d) {
    const u = view.ui;
    if (u.demoResult) return resultHtml(u.demoResult.result, u.demoResult.baseline_call, d.agents, { readerComments: d.coverage ? d.coverage.reader_comments : 0, allowed: u.demoResult.brief_summary && u.demoResult.brief_summary.confidence });
    if (!u.runId) return h`<section class="card"><p class="muted">${t("aud.runHint")}</p></section>`;
    const chain = engine.auditionChain((id) => AKB.tasks.get(id), u.runId);
    const task = chain.tail;
    if (!task) return h``;
    const first = chain.first;
    const rejected = first && first.rejections && first.rejections.length ? first.rejections : null;
    if (AKB.tasks.isActive(task) || chain.waiting) {
      const secs = Math.max(0, Math.round((Date.now() - new Date(first.created_at).getTime()) / 1000));
      return h`<section class="card" aria-live="polite"><div class="aud-running" role="status"><span class="chip chip-running"><span class="pulse" aria-hidden="true"></span>${t("task.running")}</span>
        <span>${task.phase === "validating" ? t("aud.validating") : chain.hops || chain.waiting ? t("aud.retrying") : t("aud.reading", { time: fmt.ms(secs * 1000) })}</span>
        <button type="button" class="btn btn-sm btn-quiet" data-action="cancelRun" data-id="${task.id}">${t("common.cancel")}</button></div>
        ${rejected ? h`<p class="muted">${t("aud.firstRejected")}</p>${rejectionsHtml(rejected)}` : ""}</section>`;
    }
    if (task.status === "done" && task.result) {
      return h`${rejected ? h`<section class="card"><p class="muted">${t("aud.retryWorked")}</p>${rejectionsHtml(rejected)}</section>` : ""}${resultHtml(task.result, task.baseline_call, d.agents, { readerComments: d.coverage ? d.coverage.reader_comments : 0, allowed: u.brief && u.brief.confidence && u.brief.confidence.tier })}`;
    }
    if (task.status === "cancelled") return h`<section class="card"><p class="muted">${t("task.cancelled")}</p></section>`;
    return h`<section class="card" data-host><h2 class="card-title">${t("aud.failedTitle")}</h2>
      <p>${task.rejections && task.rejections.length ? t("aud.rejectedTwice") : task.error || t("error.unknown")}</p>
      ${task.rejections && task.rejections.length ? rejectionsHtml(task.rejections) : ""}
      ${task.baseline_call ? h`<div class="vb">${baselineCard(task.baseline_call)}</div><p class="muted">${t("aud.baselineStill")}</p>` : ""}
      ${task.hint ? h`<p class="muted">${task.hint}</p>` : ""}</section>`;
  }
  function runBusy() {
    const u = view.ui;
    if (!u.runId) return false;
    const chain = engine.auditionChain((id) => AKB.tasks.get(id), u.runId);
    return Boolean(chain.tail && (AKB.tasks.isActive(chain.tail) || chain.waiting));
  }
  function briefAreaHtml() {
    const u = view.ui;
    if (!u.draft.trim()) return h`<section class="card"><p class="muted">${t("aud.briefEmpty")}</p></section>`;
    if (u.briefErr) {
      const e = AKB.errorText(u.briefErr);
      return h`<div class="notice notice-error" role="alert"><div class="notice-body"><p>${e.message}</p>${e.hint && h`<p class="notice-hint">${e.hint}</p>`}</div></div>`;
    }
    if (!u.brief || u.briefFor !== u.draft) return h`<section class="card"><p class="muted">${t("compose.checking")}</p></section>`;
    return briefHtml(u.brief);
  }
  function runTabHtml(d) {
    const u = view.ui;
    const detected = d.cli.filter((a) => a.detected);
    const blocked = !d.agents.length ? t("aud.needRoster") : !detected.length ? t("compose.noAgent") : "";
    return h`<div class="aud-run">
      <section class="card" data-host aria-label="${t("aud.draftTitle")}">
        <label class="field-label" for="audDraft">${t("aud.draftTitle")}</label>
        <textarea id="audDraft" class="editor-area aud-draft" data-bind="draft" rows="7" placeholder="${t("aud.draftPh")}" spellcheck="false">
${u.draft}</textarea>
        <div class="editor-foot">
          <div class="actions-row">
            <button type="button" class="btn btn-secondary btn-sm" data-action="pull">${icon("compose")}${t("aud.pull")}</button>
            ${detected.length ? h`<select class="input input-sm" data-bind="cli" aria-label="${t("compose.agent")}">${detected.map((a) => h`<option value="${a.id}" ${a.id === u.cli ? "selected" : ""}>${a.label}</option>`)}</select>` : ""}
          </div>
          <button type="button" class="btn btn-primary" id="audGo" data-action="go" ${blocked || runBusy() || !u.draft.trim() ? "disabled" : ""}>${icon("audience")}${t("aud.go")}</button>
        </div>
        ${blocked ? h`<p class="muted">${blocked} ${!d.agents.length ? h`<a href="#audience" data-action="toRoster">${t("aud.toRoster")}</a>` : h`<a href="#settings">${t("compose.noAgentLink")}</a>`}</p>` : h`<p class="muted">${t("aud.goNote")}</p>`}
      </section>
      <div id="audBrief" aria-live="polite">${briefAreaHtml()}</div>
      <div id="audLive" aria-live="polite">${liveHtml(d)}</div>
    </div>`;
  }

  // --- history tab ---------------------------------------------------------------------------------
  function reviewStatus(r) {
    if (!r) return h`<span class="muted">${t("aud.hist.unpaired")}</span>`;
    if (r.status === "pending") return h`<span class="muted">${t("aud.hist.pending")}</span>`;
    if (r.status === "no_metrics") return h`<span class="muted">${t("aud.hist.noMetrics")}</span>`;
    return h`<span class="chip chip-${r.predicted_tier === r.actual_tier ? "done" : "mixed"}">${baseWord(r.actual_tier)}</span>`;
  }
  function accuracyHtml(d) {
    const rv = d.review;
    if (!rv || !rv.scored) return h`<p class="muted">${rv && rv.paired ? t("aud.acc.waiting", { n: rv.paired }) : t("aud.acc.none")}</p>`;
    const errs = Object.entries(rv.error_types || {}).filter(([k]) => k && k !== "none" && k !== "null");
    return h`<p class="muted">${t("aud.acc.note", { n: rv.scored })}</p>
      <ul class="aud-ci-list"><li><span>${t("aud.acc.agents")}</span>${ci(rv.tercile_accuracy, t("aud.acc.agents"))}</li><li><span>${t("aud.acc.baseline")}</span>${ci(rv.baseline_accuracy, t("aud.acc.baseline"))}</li></ul>
      <p class="muted">${t("aud.acc.chance")}</p>
      ${errs.length ? h`<p class="muted">${t("aud.acc.errors")}${errs.map(([k, n]) => `${label("aud.err", k)} ${n}`).join("、")}</p>` : ""}`;
  }
  function looHtml(d) {
    const l = d.loo;
    if (!l || !l.tercile_accuracy) return h`<p class="muted">${t("aud.loo.none")}</p>`;
    const ta = l.tercile_accuracy;
    const win = engine.compareIntervals(ta.agents, ta.nearest_neighbour);
    const pw = l.pairwise_ranking_accuracy || {};
    return h`<p class="aud-loo-line aud-loo-${win || "none"}">${t(`aud.loo.${win || "unknown"}`)}</p>
      <ul class="aud-ci-list">
        <li><span>${t("aud.loo.agents")}</span>${ci(ta.agents, t("aud.loo.agents"))}</li>
        <li><span>${t("aud.loo.nn")}</span>${ci(ta.nearest_neighbour, t("aud.loo.nn"))}</li>
        <li><span>${t("aud.loo.median")}</span>${ci(ta.account_median, t("aud.loo.median"))}</li>
      </ul>
      <p class="muted">${t("aud.loo.meta", { n: l.n, chance: pctOf(l.chance_tercile || 1 / 3) })}</p>
      ${pw.agents && pw.agents.p != null ? h`<h3 class="sub-title">${t("aud.loo.pairTitle")}</h3><ul class="aud-ci-list"><li><span>${t("aud.loo.agents")}</span>${ci(pw.agents, t("aud.loo.agents"))}</li><li><span>${t("aud.loo.nn")}</span>${ci(pw.nearest_neighbour, t("aud.loo.nn"))}</li></ul>` : ""}
      ${l.conclusion ? h`<p class="muted aud-engine-line"><span>${t("aud.loo.engine")}</span> <span lang="en">${l.conclusion}</span></p>` : ""}`;
  }
  function historyHtml(d) {
    const runs = d.runs || [];
    return h`<div class="page">
      <div class="grid-2">
        <section class="card" aria-labelledby="ahAcc"><h2 id="ahAcc" class="card-title">${t("aud.acc.title")}</h2>${accuracyHtml(d)}</section>
        <section class="card" aria-labelledby="ahLoo"><h2 id="ahLoo" class="card-title">${t("aud.loo.title")}</h2>${looHtml(d)}</section>
      </div>
      <section class="card flush" aria-labelledby="ahRuns"><div class="aud-pad"><h2 id="ahRuns" class="card-title">${t("aud.hist.title")}</h2><p class="muted">${t("aud.hist.note", { n: d.runs_total || 0 })}</p></div>
      ${runs.length
        ? h`<div class="table-wrap"><table class="table aud-hist"><thead><tr><th scope="col">${t("aud.hist.date")}</th><th scope="col">${t("aud.hist.draft")}</th><th scope="col">${t("aud.hist.verdict")}</th><th scope="col">${t("aud.hist.baseline")}</th><th scope="col">${t("aud.hist.actual")}</th><th scope="col"><span class="visually-hidden">${t("aud.hist.open")}</span></th></tr></thead>
          <tbody>${runs.map((r) => h`<tr><td class="muted aud-nowrap">${r.ts ? fmt.date(r.ts) : ""}</td><td class="aud-excerpt">${r.excerpt}</td><td><span class="chip chip-${engine.verdictTier(r.verdict) === "high" ? "done" : engine.verdictTier(r.verdict) === "low" ? "failed" : "mixed"}">${r.verdict || "—"}</span></td><td>${baseWord(r.baseline_call && r.baseline_call.tier)}</td><td>${reviewStatus(r.review)}${r.review && r.review.error_type && r.review.error_type !== "none" ? h` <span class="muted">${label("aud.err", r.review.error_type)}</span>` : ""}</td><td><button type="button" class="btn btn-sm btn-quiet" data-action="openRun" data-id="${r.run_id}">${t("aud.hist.open")}</button></td></tr>`)}</tbody></table></div>`
        : h`<div class="aud-pad"><p class="muted">${t("aud.hist.empty")}</p></div>`}
      </section>
    </div>`;
  }

  // --- edit sheet -------------------------------------------------------------------------------------
  function sheetHtml(agent, errors) {
    const isNew = !agent.id;
    const f = (key) => (agent[key] || []).join("\n");
    return h`<div class="sheet-head"><div><h2 id="sheetTitle">${isNew ? t("aud.add") : t("aud.editTitle", { name: agent.name })}</h2>
        <p class="muted">${agent.basis === "user" || isNew ? t("aud.editUserNote") : t("aud.editBecomesUser")}</p></div>
        <button type="button" class="icon-btn" data-shell="close-dialog" aria-label="${t("common.close")}">${icon("x")}</button></div>
      <form class="sheet-scroll aud-form" data-action="saveAgent" data-host autocomplete="off">
        <div id="agentErrors" aria-live="polite">${errors && errors.length ? h`<div class="notice notice-error" role="alert"><div class="notice-body"><p><strong>${t("aud.rejectedBy")}</strong></p><ul class="plain">${errors.map((e) => h`<li>${e}</li>`)}</ul></div></div>` : ""}</div>
        <label class="field-label" for="agName">${t("aud.f.name")}</label><input id="agName" class="input" name="name" value="${agent.name || ""}" maxlength="40" required />
        <label class="field-label" for="agWho">${t("aud.f.who")}</label><input id="agWho" class="input" name="who" value="${agent.who || ""}" maxlength="140" required />
        ${["stop_triggers", "comment_triggers", "save_forward_triggers", "scroll_triggers"].map((k) => h`<label class="field-label" for="ag-${k}">${t(`aud.trig.${k}`)}</label><textarea id="ag-${k}" class="input aud-ta" name="${k}" rows="3" placeholder="${t("aud.f.perLine")}">${f(k)}</textarea>`)}
        <label class="field-label" for="agBar">${t("aud.f.bar")}</label><input id="agBar" class="input" name="evidence_bar" value="${agent.evidence_bar || ""}" maxlength="200" required />
        <label class="field-label" for="agWeight">${t("aud.f.weight")}</label><input id="agWeight" class="input" name="weight" type="number" min="0" max="100" step="1" value="${agent.basis === "user" && typeof agent.weight === "number" ? Math.round(agent.weight * 100) : ""}" placeholder="${typeof agent.weight === "number" ? Math.round(agent.weight * 100) : t("aud.f.auto")}" />
        <p class="muted">${t("aud.f.weightNote")}</p>
        ${(agent.typical_comments || []).length ? h`<h3 class="sub-title">${t("aud.typical")}</h3>${agent.typical_comments.map((q) => h`<blockquote class="real-quote"><q>${q.text}</q></blockquote>`)}<p class="muted">${t("aud.f.quotesFixed")}</p>` : ""}
        <div class="actions-row end"><button type="button" class="btn btn-quiet" data-shell="close-dialog">${t("common.cancel")}</button><button type="submit" class="btn btn-primary">${t("common.save")}</button></div>
      </form>`;
  }

  // --- the view ------------------------------------------------------------------------------------------
  const view = (AKB.views.audience = {
    ui: { tab: null, draft: saved, brief: null, briefFor: null, briefErr: null, runId: null, cli: null, demoResult: null, buildSeen: null, editing: null },
    async load() {
      const [d, agentsInfo, list] = await Promise.all([
        data.call("GET", "/api/audience"),
        data.agents(),
        data.call("GET", "/api/tasks?limit=20").catch(() => ({ tasks: [] })),
      ]);
      const u = view.ui;
      d.cli = agentsInfo.agents;
      d.agents = d.agents || [];
      d.runs = d.runs || [];
      u.cli = (await AKB.currentAgent()) || u.cli;
      if (!TABS.includes(u.tab)) u.tab = d.agents.length ? "run" : "roster";
      const rows = Array.isArray(list) ? list : list.tasks || [];
      for (const row of rows) {
        if ((row.action === "audience" || row.action === "audience_build") && AKB.tasks.isActive(row) && !AKB.tasks.get(row.id)) {
          try {
            await AKB.tasks.adopt(row.id);
            if (row.action === "audience" && !u.runId) u.runId = row.id;
          } catch (e) {
            /* it finished meanwhile */
          }
        }
      }
      if (!view.unsub) view.unsub = AKB.tasks.listen(view.onTasks);
      return d;
    },
    leave() {
      clearTimeout(briefTimer);
      if (view.unsub) view.unsub();
      view.unsub = null;
      view.setTick(false);
      const sheet = $("sheet");
      if (sheet) sheet.classList.remove("sheet-wide");
    },
    render(d) {
      const u = view.ui;
      const tabs = TABS.map((k) => h`<button type="button" class="seg-btn" data-action="tab" data-tab="${k}" aria-pressed="${u.tab === k}">${t(`aud.tab.${k}`)}</button>`);
      return h`<div class="page">
        <div id="audHead">${headHtml(d)}</div>
        <div class="aud-tabs"><div class="seg" role="group" aria-label="${t("aud.tabs")}">${tabs}</div></div>
        <div id="audBody">${view.bodyHtml(d)}</div>
      </div>`;
    },
    bodyHtml(d) {
      const tab = view.ui.tab;
      if (!d.has_tracker) return "";
      return tab === "roster" ? rosterHtml(d) : tab === "history" ? historyHtml(d) : runTabHtml(d);
    },
    after(root, d) {
      const u = view.ui;
      if (u.tab === "run" && u.draft.trim() && (!u.brief || u.briefFor !== u.draft)) view.fetchBrief();
      view.setTick(Boolean(activeBuild() || runBusy()));
    },
    onTasks() {
      const cur = AKB.app.view();
      if (!cur || cur.id !== "audience") return;
      const u = view.ui;
      // the validator's single follow-up is created on the server: adopt it so it gets polled
      const first = u.runId && AKB.tasks.get(u.runId);
      if (first && first.retry_task_id && !AKB.tasks.get(first.retry_task_id)) AKB.tasks.adopt(first.retry_task_id).catch(() => {});
      const done = engine.auditionChain((id) => AKB.tasks.get(id), u.runId).tail;
      if (done && done.status === "done" && done.result && u.runId && u.refreshedFor !== done.id) {
        u.refreshedFor = done.id;
        view.refreshData();
      }
      const build = AKB.tasks.all().find((x) => x.action === "audience_build");
      if (build && build.status === "done" && u.buildRefreshed !== build.id) {
        u.buildRefreshed = build.id;
        view.refreshData();
      }
      const head = $("audHead");
      if (head) AKB.setHTML(head, headHtml(cur.data));
      const live = $("audLive");
      if (live && u.tab === "run") AKB.setHTML(live, liveHtml(cur.data));
      const go = $("audGo");
      if (go) go.disabled = !cur.data.agents.length || runBusy() || !u.draft.trim() || !cur.data.cli.some((a) => a.detected);
      view.setTick(Boolean(activeBuild() || runBusy()));
    },
    // a one-second repaint of the elapsed time, only while something is running
    setTick(on) {
      if (on && !view.tick) view.tick = setInterval(() => view.onTasks(), 1000);
      else if (!on && view.tick) {
        clearInterval(view.tick);
        view.tick = 0;
      }
    },
    async refreshData() {
      const cur = AKB.app.view();
      if (!cur || cur.id !== "audience") return;
      const fresh = await data.call("GET", "/api/audience");
      Object.assign(cur.data, { agents: fresh.agents || [], runs: fresh.runs || [], runs_total: fresh.runs_total, review: fresh.review, loo: fresh.loo, labels: fresh.labels, coverage: fresh.coverage, shapes: fresh.shapes, has_tracker: fresh.has_tracker });
      const body = $("audBody");
      if (body && view.ui.tab !== "run") AKB.setHTML(body, view.bodyHtml(cur.data));
    },
    async fetchBrief() {
      const u = view.ui;
      const text = u.draft;
      const tok = AKB.app.token();
      u.briefErr = null;
      try {
        const res = await data.call("POST", "/api/audience/brief", { text });
        if (u.draft !== text || !AKB.app.alive(tok)) return;
        u.brief = res;
        u.briefFor = text;
      } catch (e) {
        if (u.draft !== text || !AKB.app.alive(tok)) return;
        u.briefErr = e;
        u.brief = null;
      }
      const el = $("audBrief");
      if (el) AKB.setHTML(el, briefAreaHtml());
    },
    onInput(el) {
      const u = view.ui;
      if (el.dataset.bind !== "draft") return;
      u.draft = el.value;
      store.set("audience-draft", u.draft);
      clearTimeout(briefTimer);
      briefTimer = setTimeout(() => {
        if (!u.draft.trim()) {
          u.brief = null;
          const box = $("audBrief");
          if (box) AKB.setHTML(box, briefAreaHtml());
          return;
        }
        view.fetchBrief();
      }, 500);
      const go = $("audGo");
      const cur = AKB.app.view();
      if (go && cur) go.disabled = !cur.data.agents.length || runBusy() || !u.draft.trim() || !cur.data.cli.some((a) => a.detected);
    },
    onChange(el) {
      if (el.dataset.bind === "cli") {
        view.ui.cli = el.value;
        store.set("agent", el.value);
      }
    },
    // other views hand a draft over without losing it (it stays in their own store as well)
    openWith(text) {
      view.ui.draft = String(text || "");
      store.set("audience-draft", view.ui.draft);
      view.ui.tab = "run";
      view.ui.brief = null;
      view.ui.demoResult = null;
      view.ui.runId = null;
    },
    actions: {
      tab(el) {
        view.ui.tab = el.dataset.tab;
        AKB.app.repaint();
      },
      toRoster() {
        view.ui.tab = "roster";
        AKB.app.repaint();
      },
      pull() {
        const text = (AKB.compose && AKB.compose.state.text) || "";
        if (!text.trim()) return AKB.inline($("audDraft"), "info", t("aud.pullEmpty"));
        view.openWith(text);
        AKB.app.repaint();
      },
      async build(el) {
        el.disabled = true;
        try {
          const agent = view.ui.cli || (await AKB.currentAgent());
          const task = await AKB.tasks.start({ action: "audience_build", input: "", agent });
          view.ui.buildSeen = null;
          view.ui.buildRefreshed = null;
          view.ui.lastBuild = task.id;
          view.onTasks();
        } catch (e) {
          el.disabled = false;
          throw e;
        }
      },
      cancelBuild: (el) => AKB.tasks.cancel(el.dataset.id),
      cancelRun: (el) => AKB.tasks.cancel(el.dataset.id),
      async go(el) {
        const u = view.ui;
        const text = u.draft.trim();
        if (!text) return;
        u.demoResult = null;
        if (state.mode === "demo") {
          // sample mode never executes: show the invented sample run instead, clearly under the demo banner
          u.demoResult = await data.call("GET", "/api/audience/runs/demo-run-1");
          return AKB.setHTML($("audLive"), liveHtml(AKB.app.view().data));
        }
        el.disabled = true;
        try {
          const task = await AKB.tasks.start({ action: "audience", input: text, agent: u.cli || undefined });
          u.runId = task.id;
          u.refreshedFor = null;
          view.onTasks();
          const live = $("audLive");
          if (live) live.scrollIntoView({ block: "nearest", behavior: "smooth" });
        } catch (e) {
          el.disabled = false;
          throw e;
        }
      },
      async openRun(el) {
        const row = await data.call("GET", `/api/audience/runs/${encodeURIComponent(el.dataset.id)}`);
        const cur = AKB.app.view().data;
        const sum = (cur.runs || []).find((r) => r.run_id === row.run_id);
        AKB.setHTML(
          $("sheetBody"),
          h`<div class="sheet-head"><div><h2 id="sheetTitle">${t("aud.hist.runTitle", { date: row.ts ? fmt.day(row.ts) : "" })}</h2><p class="muted">${t("aud.hist.runNote")}</p></div><button type="button" class="icon-btn" data-shell="close-dialog" aria-label="${t("common.close")}">${icon("x")}</button></div>
          <div class="sheet-scroll aud-sheet" data-host><p class="sheet-text">${row.draft_text}</p>${resultHtml(row.result || {}, row.baseline_call, cur.agents, { readerComments: cur.coverage ? cur.coverage.reader_comments : 0, allowed: row.brief_summary && row.brief_summary.confidence })}
          ${sum && sum.review ? h`<p class="muted">${t("aud.hist.reviewLine", { actual: baseWord(sum.review.actual_tier), predicted: baseWord(sum.review.predicted_tier) })}</p>` : ""}</div>`,
        );
        $("sheet").setAttribute("aria-labelledby", "sheetTitle");
        $("sheet").classList.add("sheet-wide");
        AKB.dialog.open($("sheet"));
      },
      editAgent(el) {
        const cur = AKB.app.view().data;
        const a = cur.agents.find((x) => x.id === el.dataset.id);
        if (!a) return;
        view.ui.editing = a.id;
        view.openSheet(localized(a));
      },
      addAgent() {
        view.ui.editing = "__new__";
        view.openSheet({ basis: "user", name: "", who: "", evidence_bar: "", typical_comments: [], evidence: { labels: [] } });
      },
      async saveAgent(form, event) {
        const cur = AKB.app.view().data;
        const fd = new FormData(form);
        const val = (k) => String(fd.get(k) || "");
        const wRaw = val("weight").trim();
        const patch = {
          name: val("name"), who: val("who"), evidence_bar: val("evidence_bar"), basis: "user",
          stop_triggers: engine.splitLines(val("stop_triggers")), comment_triggers: engine.splitLines(val("comment_triggers")),
          save_forward_triggers: engine.splitLines(val("save_forward_triggers")), scroll_triggers: engine.splitLines(val("scroll_triggers")),
          weight: wRaw === "" ? null : Number(wRaw) / 100,
        };
        const editing = view.ui.editing;
        const isNew = editing === "__new__";
        const next = cur.agents.map((a) => engine.agentPayload(a, a.id === editing ? patch : null));
        if (isNew) next.push(engine.agentPayload({ id: `user_${Date.now().toString(36)}`, typical_comments: [], evidence: { labels: [] } }, patch));
        const submit = form.querySelector('[type="submit"]');
        if (submit) submit.disabled = true;
        try {
          const res = await data.call("PUT", "/api/audience/agents", { agents: next });
          cur.agents = res.agents || [];
          AKB.dialog.close($("sheet"));
          AKB.toast(t("aud.saved"));
          AKB.app.repaint();
        } catch (e) {
          if (submit) submit.disabled = false;
          if (e.status === 422) return AKB.setHTML($("agentErrors"), h`<div class="notice notice-error" role="alert"><div class="notice-body"><p><strong>${t("aud.rejectedBy")}</strong></p><ul class="plain">${(e.errors && e.errors.length ? e.errors : [e.message]).map((x) => h`<li>${x}</li>`)}</ul></div></div>`);
          throw e;
        }
      },
    },
    openSheet(agent) {
      AKB.setHTML($("sheetBody"), sheetHtml(agent, []));
      $("sheet").setAttribute("aria-labelledby", "sheetTitle");
      $("sheet").classList.remove("sheet-wide");
      AKB.dialog.open($("sheet"));
      const first = $("agName");
      if (first) first.focus();
    },
  });

  AKB.audience = { openWith: view.openWith };
})();
