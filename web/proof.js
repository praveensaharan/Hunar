// The live proof page. Plain ES module, no build step. Every panel calls this server: /api/health, a live Agent
// Search (/api/search/try), the Jira issues read back from Jira Cloud (/api/jira/issues), and the A2A agent card.
// Nothing here is pre-written; when a service is off or down, the panel says so.

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ICONS = {
  out: '<path d="M14 5h5v5M19 5l-8 8"/><path d="M18 14v4a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h4"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
};
const ico = (name) => `<i data-i="${name}"></i>`;
function icons(scope = document) {
  for (const el of scope.querySelectorAll("i[data-i]")) {
    if (el.firstChild || !ICONS[el.dataset.i]) continue;
    el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[el.dataset.i]}</svg>`;
  }
}
icons();
const ago = (ms) => {
  const s = Math.max(0, Math.round((Date.now() - ms) / 1000));
  return s < 45 ? "just now" : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`;
};
const getJSON = (url, opts) => fetch(url, opts).then((r) => (r.ok ? r.json() : null)).catch(() => null);
function setStatus(k, tone, text) {
  const dot = $(`#st-${k}-dot`), t = $(`#st-${k}`);
  if (dot) dot.className = `pf-dot ${tone}`;
  if (t) t.textContent = text;
}

// ---------------------------------------------------------------- the four services, from this server
const health = getJSON("/api/health");
health.then((h) => {
  if (!h) { ["live", "search", "jira", "ge"].forEach((k) => setStatus(k, "off", "the server didn’t answer")); return; }
  setStatus("live", "ok", `${h.live_model}, ${h.live_location === "gemini-api" ? "Gemini API" : `Vertex AI ${h.live_location}`}`);
  const s = h.agent_search || {};
  setStatus("search", s.enabled ? "ok" : "off", s.enabled ? `${s.engine}, on every question` : "not switched on here");
  if (s.engine) $("#s-engine").textContent = s.engine;
  if (!h.jira?.enabled) setStatus("jira", "off", "not switched on here");
});
getJSON("/api/state").then((st) => {
  if (!st) return;
  const b = st.agent_search?.bucket;
  if (b) $("#s-bucket").textContent = `gs://${b}/sops/*.pdf`;
  const m = st.metrics || {};
  const n = m.agent_search_samples ?? 0;
  $("#s-count").textContent = n
    ? `${n} search${n === 1 ? "" : "es"} from voice questions, ${(m.agent_search_p50_ms / 1000).toFixed(2)} s p50, ${m.search_fallbacks ?? 0} fell back`
    : "no voice questions since this instance started";
});

// ---------------------------------------------------------------- 01 Agent Search, live
const sForm = $("#s-form"), sQ = $("#s-q"), sAsset = $("#s-asset"), sRun = $("#s-run"), sOut = $("#s-out");
const range = (ns) => {
  if (!ns.length) return "the document head";
  const contiguous = ns.every((n, i) => !i || n === ns[i - 1] + 1);
  return ns.length === 1 ? `step ${ns[0]}` : contiguous ? `steps ${ns[0]}–${ns[ns.length - 1]}` : `steps ${ns.join(", ")}`;
};
let searching = 0;
async function runSearch(q, asset) {
  const me = ++searching;
  sRun.disabled = true;
  $$(".pf-presets button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.q === q && b.dataset.a === asset)));
  sOut.innerHTML = '<p class="pf-empty">Asking Agent Search…</p>';
  let r, d;
  try {
    r = await fetch(`/api/search/try?q=${encodeURIComponent(q)}&asset=${encodeURIComponent(asset)}`);
    d = await r.json();
  } catch { d = null; }
  if (me !== searching) return;
  sRun.disabled = false;
  if (!r || !d) { sOut.innerHTML = '<p class="pf-err">The server didn’t answer.</p>'; return; }
  if (r.status === 429) { sOut.innerHTML = `<p class="pf-err">${esc(d.detail)}</p>`; return; }
  if (!r.ok) { sOut.innerHTML = `<p class="pf-err">${esc(d.detail || `Error ${r.status}`)}</p>`; return; }
  if (!d.enabled) { sOut.innerHTML = '<p class="pf-empty">Agent Search isn’t switched on for this server (AGENT_SEARCH_ENGINE is unset), so voice questions use the local word match.</p>'; return; }
  if (!d.ok) {
    sOut.innerHTML = `<p class="pf-err">Agent Search didn’t answer (${esc(d.error)} after ${d.ms} ms). In a voice turn Hunar would fall back to its local word match and log it.</p>`;
    return;
  }
  const chunks = d.chunks.map((c) => `<li class="pf-chunk"><i>${c.rank}</i><div>
      <div class="pf-chunk-h"><b>${esc(c.file || c.uri)}</b><small>${c.sop ? esc(range(c.steps)) : "not one of Hunar’s SOPs: dropped"}</small></div>
      ${c.withheld
        ? `<p class="held">${ico("lock")}<span>Text not shown: this chunk holds a step that needs lock-out first.</span></p>`
        : `<p>${esc(c.snippet || "")}</p>`}
    </div></li>`).join("");
  const steps = d.steps.map((s) => s.text == null
    ? `<li class="pf-step held" title="${esc(s.sop)}">${ico("lock")}<code>${esc(s.id)}</code><span>withheld until lock-out</span></li>`
    : `<li class="pf-step" title="${esc(s.text)}"><code>${esc(s.id)}</code><span>${esc(s.text)}</span></li>`).join("");
  sOut.innerHTML = `
    <div class="pf-meta"><b>${esc(d.engine)}</b><span>${esc(d.location)}</span><span class="pf-ms">${d.ms} ms in Agent Search</span><span>${d.chunks.length} chunks</span>${d.cached ? "<span>(same search a moment ago: from cache)</span>" : ""}</div>
    <p class="pf-q"><span>query sent:</span> ${esc(d.query)}</p>
    <h4 class="pf-h4">What Agent Search returned, best first</h4>
    <ol class="pf-chunks">${chunks || '<li class="pf-empty">No chunks came back.</li>'}</ol>
    <h4 class="pf-h4">What Hunar hands the model</h4>
    <ul class="pf-steps">${steps || '<li class="pf-empty">No SOP steps matched, so a voice turn would fall back to the local word match.</li>'}</ul>
    <p class="pf-note">Chunk text never reaches the model. A step that needs isolation keeps its id, so it can be cited, but not its text until the technician says their lock number and that the try-start failed.</p>`;
  icons(sOut);
}
sForm.addEventListener("submit", (e) => { e.preventDefault(); const q = sQ.value.trim(); if (q) runSearch(q, sAsset.value); });
$$(".pf-presets button").forEach((b) => b.addEventListener("click", () => { sQ.value = b.dataset.q; sAsset.value = b.dataset.a; runSearch(b.dataset.q, b.dataset.a); }));
// The first search runs when its panel comes into view (each one is a real, billed Agent Search call).
new IntersectionObserver(([e], io) => { if (e.isIntersecting) { io.disconnect(); runSearch(sQ.value.trim(), sAsset.value); } }, { rootMargin: "200px 0px" }).observe($("#s-panel"));

// ---------------------------------------------------------------- 02 Jira, read back live
const SHOW = ["Asset", "Action", "Parts", "Isolation", "Requested by", "Approved by", "Read back aloud", "Hunar reference"];
const statusTag = (i) => (i.done ? "done" : /progress/i.test(i.status) ? "watch" : "");
async function jira() {
  const d = await getJSON("/api/jira/issues"), list = $("#j-list");
  if (!d || !d.enabled) {
    list.innerHTML = '<li class="pf-empty">Jira isn’t switched on for this server (the four JIRA_* settings are unset), so work orders stay in Hunar.</li>';
    $("#j-count").textContent = "off";
    return;
  }
  $("#j-site").textContent = d.site.replace(/^https?:\/\//, "");
  $("#j-project").textContent = `${d.project}, issues labelled “hunar”`;
  $("#j-when").textContent = `from Jira’s REST API, ${ago(d.fetched_at * 1000)}`;
  const board = $("#j-board"); board.href = d.board; board.hidden = false;
  if (!d.ok) {
    list.innerHTML = `<li class="pf-empty">Jira didn’t answer just now (${esc(d.error)}). Raised orders stay in Hunar and are sent again.</li>`;
    setStatus("jira", "watch", `${d.project}: Jira didn’t answer`);
    return;
  }
  const n = d.issues.length;
  $("#j-count").textContent = n ? `${n} newest, in project ${d.project}` : `none yet in ${d.project}`;
  setStatus("jira", "ok", n ? `${d.project}: ${d.issues[0].key} is the newest` : `${d.project}: no issues yet`);
  list.innerHTML = n ? d.issues.map((i) => {
    const rows = Object.fromEntries(i.details.filter(([k]) => k));
    const dl = SHOW.filter((k) => rows[k]).map((k) => `<dt>${esc(k)}</dt><dd${k === "Read back aloud" ? ' class="rb"' : ""}>${esc(rows[k])}</dd>`).join("");
    const when = Date.parse(i.created);
    return `<li class="pf-issue">
      <div class="pf-issue-h"><a href="${esc(i.url)}" target="_blank" rel="noopener">${esc(i.key)}${ico("out")}</a>
        <span class="tag ${statusTag(i)}">${esc(i.status)}</span>${i.priority ? `<span class="tag">${esc(i.priority)}</span>` : ""}
        <time datetime="${esc(i.created)}" title="${esc(i.created)}">${Number.isNaN(when) ? "" : ago(when)}</time></div>
      <b>${esc(i.summary)}</b>
      ${dl ? `<dl>${dl}</dl>` : ""}
    </li>`;
  }).join("") : '<li class="pf-empty">No work orders in Jira yet. Raise one in the demo (step 6): after the read-back and “haan, bana do”, and Meena’s approval, it appears here.</li>';
  icons(list);
}
jira();
setInterval(() => { if (!document.hidden) jira(); }, 30000);

// ---------------------------------------------------------------- 03 Gemini Enterprise: the agent card and the guard
const EXT = { "v0.8": "A2UI v0.8", "v1.0": "A2UI v1.0" };
Promise.all([getJSON("/.well-known/agent-card.json"), health]).then(([c, h]) => {
  const app = h?.a2a?.gemini_enterprise_app;
  $("#ge-app").textContent = app ? `Registered in the app “${app}”` : "Next: registering it in a Gemini Enterprise app (a Standard or Plus licence); scripts/register_gemini_enterprise.py does it in one call";
  if (!c) {
    for (const id of ["#ge-name", "#ge-proto", "#ge-a2ui", "#ge-ask"]) $(id).textContent = "–";
    $("#ge-name").textContent = "Not switched on for this server (HUNAR_A2A_URL is unset)";
    setStatus("ge", "off", "not switched on here");
    return;
  }
  $("#ge-name").textContent = `${c.name} ${c.version}, served at /.well-known/agent-card.json`;
  $("#ge-proto").textContent = `A2A ${c.protocolVersion}, ${c.preferredTransport}${c.capabilities?.streaming ? ", streaming" : ""}`;
  const exts = (c.capabilities?.extensions || []).map((x) => Object.entries(EXT).find(([v]) => x.uri.endsWith(v))?.[1]).filter(Boolean);
  $("#ge-a2ui").textContent = exts.length ? `${exts.join(" and ")} approval cards, with Approve, Reject and Acknowledge buttons` : "–";
  const ex = c.skills?.[0]?.examples || [];
  $("#ge-ask").textContent = ex.map((x) => `“${x}”`).join(", ");
  setStatus("ge", "ok", app ? `registered in ${app}` : `${c.name}: A2A ${c.protocolVersion} + A2UI cards`);
});
$("#ge-try").addEventListener("click", async (e) => {
  const btn = e.currentTarget, out = $("#ge-out");
  btn.disabled = true; out.textContent = "POST /a2a …";
  try {
    const r = await fetch("/a2a", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: "proof", method: "message/send",
        params: { message: { kind: "message", role: "user", messageId: crypto.randomUUID(), parts: [{ kind: "text", text: "What's waiting for me?" }] } } }) });
    const d = await r.json().catch(() => ({}));
    const msg = d.error?.message || d.detail || "";
    out.innerHTML = r.status === 401
      ? `<b>Refused, as it should be.</b> HTTP 401 · ${esc(msg)}`
      : r.ok ? `HTTP ${r.status}: accepted. This server runs with HUNAR_A2A_AUTH=none, which is for local testing only.`
        : `HTTP ${r.status} · ${esc(msg)}`;
  } catch { out.textContent = "The server didn’t answer."; }
  btn.disabled = false;
});
