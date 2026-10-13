(function () {
  "use strict";

  /* The only file that talks to the network. Same-origin, JSON only.
     Routes the panel calls (spec section 6.1):
       GET  /api/status                 GET  /api/tracker
       GET  /api/workspace              PUT  /api/workspace   {revision, ideas, drafts, queue}  (409 = stale)
       POST /api/check                  {text, exemplar_id?, plan?}
       GET  /api/voice                  POST /api/voice/build
       POST /api/voice/packet           {brief, format?, length?, k?}
       PUT  /api/voice/never            {items}
       POST /api/voice/learn            {draft, final}
       GET  /api/agents                 PUT  /api/agents      {agents, default_agent}
       POST /api/agents/detect          POST /api/agents/test {id}
       GET  /api/audience               PUT  /api/audience/agents {agents}  (422 = validator rejections in .errors)
       POST /api/audience/brief         {text}            GET /api/audience/runs/{id}
       POST /api/tasks                  {action, input, agent?, model?, depth?, draft_id?}
                                        actions: draft analyze predict ideas review today free voice
                                                 audience audience_build voice_build
       GET  /api/tasks?limit=&since=    GET  /api/tasks/{id}
       POST /api/tasks/{id}/cancel
       POST /api/threads/validate       POST /api/threads/sync       GET /api/threads/sync
       POST /api/rebuild                POST /api/import/tracker
     Every non-GET request carries content-type: application/json and x-akb-panel: 1.
     Failures throw an Error with .code .hint .status, from {"error":{code,message,hint}}. */

  const WRITE_HEADERS = { "content-type": "application/json", "x-akb-panel": "1" };

  function fail(status, detail, payload) {
    const d = detail || {};
    const error = new Error(d.message || `HTTP ${status}`);
    error.code = d.code || (status ? "http_" + status : "network");
    error.hint = d.hint || "";
    error.status = status;
    // the validator's own rejection list (PUT /api/audience/agents) travels next to the error object
    if (payload && Array.isArray(payload.errors)) error.errors = payload.errors.map(String);
    return error;
  }

  async function request(method, path, body) {
    const init = { method, cache: "no-store", headers: { accept: "application/json" } };
    if (method !== "GET") {
      init.headers = { ...init.headers, ...WRITE_HEADERS };
      init.body = JSON.stringify(body == null ? {} : body);
    }
    let response;
    try {
      response = await fetch(path, init);
    } catch (e) {
      throw fail(0, { code: "network", message: e.message });
    }
    if (response.status === 204) return {};
    let payload;
    try {
      payload = await response.json();
    } catch (e) {
      throw fail(response.status, { code: "bad_response", message: "The server did not answer with JSON." });
    }
    if (!response.ok) throw fail(response.status, payload && payload.error, payload);
    return payload;
  }

  // Resolves to the status object, or null when no panel server answers (-> demo mode).
  async function probe() {
    if (!/^https?:$/.test(window.location.protocol)) return null;
    try {
      const response = await fetch("/api/status", { cache: "no-store", headers: { accept: "application/json" } });
      if (!response.ok || !/json/i.test(response.headers.get("content-type") || "")) return null;
      const status = await response.json();
      return status && typeof status === "object" && !status.error ? status : null;
    } catch (e) {
      return null;
    }
  }

  window.AKBLocal = { probe, request };
})();
