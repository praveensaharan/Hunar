// Hunar: technician voice screen, senior approvals, ops view.
import { Player, Mic, b64 } from "/web/audio.js";
import { initActivity, activity, activityQuestion } from "/web/activity.js";

// The demo view (/demo) frames this page twice: ?embed=floor shows only the Floor, ?embed=phone only Approvals and Ops.
// ?tab= picks the first screen. Embedded frames don't change the tab the full app remembers.
const params = new URLSearchParams(location.search);
// An onboarded plant runs its own copy of the app at /p/<plant>/app: every call goes to that plant's API.
const BASE = location.pathname.replace(/\/app\/?$/, "");
const embed = ["floor", "phone"].includes(params.get("embed")) ? params.get("embed") : null;
if (embed) document.documentElement.dataset.embed = embed;
// ?theme=dark or ?theme=light pins the colour scheme (the demo view keeps both frames dark).
if (["dark", "light"].includes(params.get("theme"))) document.documentElement.dataset.theme = params.get("theme");

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>';
const fmtTime = (ts) => ts ? new Date(ts * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "";

let state = { plant: null, know_how: [], work_orders: [], metrics: {}, assets: [], sops: [] };
// How this plant shows a machine is isolated (plant.json "isolation", chosen at onboarding): "lock", "permit" or "key"
const proofNoun = () => ({ permit: "permit", key: "key" })[state.plant?.isolation?.method] || "lock";
const player = new Player();
let live = null;

// ---------------- state ----------------
async function refresh() {
  const r = await fetch(`${BASE}/api/state`);
  if (!r.ok) return;
  state = await r.json();
  const s = state.plant.senior;
  document.querySelectorAll(".senior-name").forEach((el) => (el.textContent = `${s.name}${s.honorific || ""}`));
  $("plant").textContent = state.plant.plant;
  fillSelect($("speaker"), state.people.filter((p) => ["technician", "trainee", "senior"].includes(p.role)), "hunar-speaker");
  fillSelect($("approver"), state.people.filter((p) => ["senior", "supervisor"].includes(p.role)), "hunar-approver");
  renderSenior();
  renderOps();
}

function fillSelect(sel, people, key) {
  if (sel.options.length) return;
  for (const p of people) sel.add(new Option(`${p.name} · ${p.role_label}`, p.id));
  try { const v = localStorage.getItem(key); if (v && people.some((p) => p.id === v)) sel.value = v; } catch {}
  sel.onchange = () => { try { localStorage.setItem(key, sel.value); } catch {} renderSenior.sig = null; renderSenior(); };
}

// ---------------- clips ----------------
const clipEl = $("clip");
function playClip(name, btn) {
  return new Promise((resolve) => {
    if (!name) return resolve();
    if (live?.mic) live.mic.muted = true; // the senior's recording must not be heard as the technician
    document.querySelectorAll(".playing").forEach((b) => b.classList.remove("playing"));
    btn?.classList.add("playing");
    clipEl.src = `${BASE}/api/clips/${encodeURIComponent(name)}`;
    const done = () => { btn?.classList.remove("playing"); if (live?.mic) live.mic.muted = false; resolve(); };
    clipEl.onended = done; clipEl.onerror = done;
    clipEl.play().catch(done);
  });
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-clip]");
  if (b) playClip(b.dataset.clip, b);
});

// ---------------- floor ----------------
function setConn(cls, text) { $("conn").className = `pill ${cls}`; $("conn").textContent = text; }

function addCard(html, cls) {
  const list = $("cards");
  list.querySelector(".empty")?.remove();
  const li = document.createElement("li");
  li.className = `card ${cls}`;
  li.innerHTML = html;
  list.prepend(li);
  return li;
}

function khCard(k) {
  const clip = k.clip ? `<button class="play" data-clip="${esc(k.clip)}">${PLAY}${esc(k.said_by)}'s own voice · ${k.clip_seconds}s</button>` : '<span class="tag">no recording yet</span>';
  return `<div class="kind">Senior know-how <span class="tag ok">approved by ${esc(k.approved_by)}</span>${k.synthetic_clip ? '<span class="tag synthetic">test voice</span>' : ""}</div>
    <p>${esc(k.text)}</p><p class="quote">“${esc(k.quote)}”</p>${clip}`;
}

const floor = { you: "", ai: "", fresh: true, pendingClip: null, orders: new Map(), ack: null, grounded: null };
function showLatency() {
  const f = (ms) => (ms == null ? "–" : `${(ms / 1000).toFixed(1)}s`);
  $("latency").textContent = `first word ${f(floor.ack)} · answer ${f(floor.grounded)}`;
}
// The Jira issue behind a raised order: a link once Jira has it, or what is happening while it does not.
function jiraLine(o) {
  if (o.jira_url) return `<p><a class="jira" href="${esc(o.jira_url)}" target="_blank" rel="noopener">Open ${esc(o.jira_key)} in Jira</a></p>`;
  if (o.status === "raised" && state.jira?.enabled) {
    return `<p><small>${o.jira_status === "failed" ? "Jira has not taken it yet. It will be sent again." : "Sending to Jira…"}</small></p>`;
  }
  return "";
}

// Ops: the issues as Jira has them now, read on the server (Jira itself needs a login).
let jiraRead = 0;
async function renderJiraLive() {
  const box = $("jira-live");
  if (!box || !state.jira?.enabled || !$("ops").classList.contains("active") || Date.now() - jiraRead < 25000) return;
  jiraRead = Date.now();
  const d = await fetch(`${BASE}/api/jira/issues`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  if (!d?.enabled) return;
  box.hidden = false;
  $("jira-live-when").innerHTML = d.ok ? `read from ${esc(d.site.replace(/^https?:\/\//, ""))}, project ${esc(d.project)} · <a class="jira" href="/proof#jira" target="_blank" rel="noopener">Live proof</a>` : "Jira didn't answer just now";
  $("jira-rows").innerHTML = (d.issues || []).map((i) => `<tr><td class="key"><a class="jira" href="${esc(i.url)}" target="_blank" rel="noopener">${esc(i.key)}</a></td>
    <td class="${i.done ? "done" : ""}">${esc(i.status)}</td><td>${esc(i.priority)}</td><td>${esc(i.summary)}</td><td>${fmtTime(Date.parse(i.created) / 1000)}</td></tr>`).join("")
    || '<tr><td colspan="5" style="color:var(--muted)">No issues yet.</td></tr>';
}

const STATUS = {
  draft: "waiting for spoken yes", pending_approval: "waiting for supervisor", raised: "raised",
  cancelled: "cancelled", superseded: "replaced by a correction", rejected: "rejected by supervisor",
};

function onFloorMessage(m) {
  if (m.t === "in" && floor.fresh) activityQuestion();  // the technician spoke after Hunar finished: a new question
  activity(m);  // the Agent activity panel: every tool call, search and code check, as it happens
  switch (m.t) {
    case "status":
      if (m.state === "connected") setConn("on", `Gemini Live · ${state.live?.location || ""}`);
      else if (m.state === "reconnecting") setConn("wait", "reconnecting…");
      else if (m.state === "failed") setConn("off", "can't connect");
      break;
    case "audio": player.play(m.d, m.mime); break;
    case "interrupted":
      // The technician talked over the answer: drop the rest of it, and the senior's recording it cited,
      // so nothing from the old question plays or stays in the captions while the new one is answered.
      player.stop(); floor.pendingClip = null; floor.fresh = true; break;
    case "latency": floor.ack = m.ms; showLatency(); break;
    case "grounded_latency": floor.grounded = m.ms; showLatency(); break;
    case "in":
      if (floor.fresh) { floor.you = ""; floor.ai = ""; $("cap-ai").textContent = ""; $("uncited").hidden = true; floor.fresh = false; }
      floor.you += m.text; $("cap-you").textContent = floor.you; break;
    case "out":
      floor.ai += m.text; $("cap-ai").textContent = floor.ai; break;
    case "turn_end":
      floor.fresh = true;
      if (floor.pendingClip && m.text) {
        const [name, btn] = floor.pendingClip; floor.pendingClip = null;
        player.drained().then(() => playClip(name, btn));
      }
      break;
    case "citation":
      for (const c of m.cards.slice().reverse()) {
        if (c.kind === "history") {
          addCard(`<div class="kind">Past work order <span class="key">${esc(c.key)}</span><span class="tag">${esc(c.date)}</span></div>
            <p><b>${esc(c.problem)}</b></p><p>Found: ${esc(c.finding)}. Fix: ${esc(c.action)}.</p><small>closed by ${esc(c.closed_by)}</small>`, "history");
        } else if (c.kind === "sop") {
          addCard(`<div class="kind">SOP <span class="mono">${esc(c.id)}</span>${c.requires_isolation ? '<span class="tag lock">needs isolation</span>' : ""}</div>
            <p><b>Step ${c.step}.</b> ${c.text == null ? `<i>Withheld until this equipment is isolated and the ${proofNoun()} number is said.</i>` : esc(c.text)}</p><small>${esc(c.title)}</small>`, "sop");
        } else if (c.kind === "manual") {
          addCard(`<div class="kind">Maker's manual <span class="mono">${esc(c.id)}</span>${c.requires_isolation ? '<span class="tag lock">needs isolation</span>' : ""}</div>
            <p>${c.text == null ? `<i>Withheld until this equipment is isolated and the ${proofNoun()} number is said.</i>` : esc(c.text)}</p>
            <small>${esc(c.title)}, page ${esc(c.page)}${c.year ? ` (${esc(c.year)})` : ""} · general guidance, not a plant SOP</small>`, "manual");
        } else if (c.kind === "web") {
          addCard(`<div class="kind">From the web <span class="tag lock">unverified</span></div>
            <p>${c.text == null ? "<i>Only hands-on advice came back, and that never comes from the web.</i>" : esc(c.text)}</p>
            <small>${(c.sites || []).map(esc).join(" · ")} · via Google Search, not checked for this plant</small>`, "web");
        } else if (c.kind === "know_how") {
          const li = addCard(khCard(c), "kh");
          if (c.clip) floor.pendingClip = [c.clip, li.querySelector(".play")];
        }
      }
      break;
    case "loto": {
      const el = $("loto");
      el.hidden = false;
      if (m.state === "isolated") {
        el.className = "loto isolated"; el.textContent = `🔒 ${m.asset} isolated · ${m.proof || proofNoun()} ${m.lock} · confirmed by the technician`;
        addCard(`<div class="kind">Lock-out / tag-out <span class="tag ok">isolated</span></div><p>${esc(m.asset)}: ${esc(m.proof || proofNoun())} <span class="key">${esc(m.lock)}</span>. Steps that need isolation are now unlocked.</p>`, "loto-ok");
      } else {
        // m.how is the plant's own isolation step for this machine, when its SOP has one
        el.className = "loto required"; el.textContent = `⛔ ${m.asset}: isolate first · ${m.how || "as the plant's isolation step says"} · then say your ${proofNoun()} number`;
        addCard(`<div class="kind">Lock-out / tag-out <span class="tag lock">required</span></div>${m.how ? `<p><b>Isolate first:</b> ${esc(m.how)}</p>` : ""}<p>Steps on ${esc(m.asset)} are withheld by code until the technician confirms isolation and says their ${esc(proofNoun())} number.</p>`, "loto-req");
      }
      break;
    }
    case "work_order": {
      const o = m.order;
      const parts = o.parts.map((p) => `<span class="mono">${esc(p.code)}</span>`).join(", ") || "none";
      const extra = o.status === "pending_approval" ? `<p><small>${esc(o.approval_reason)}</small></p>` : (o.approved_by && o.status === "raised" ? `<p><small>approved by ${esc(o.approved_by)}</small></p>` : "");
      const html = `<div class="kind">Work order <span class="key">${esc(o.key)}</span><span class="tag ${o.status === "raised" ? "ok" : ""}">${STATUS[o.status] || o.status}</span></div>
        <p><b>${esc(o.asset_tag)}</b> · ${esc(o.problem)}</p><p>${esc(o.action)} · parts ${parts} · ${esc(o.priority)}${o.isolation_lock ? ` · ${proofNoun()} ${esc(o.isolation_lock)}` : ""}${o.requested_by ? ` · by ${esc(o.requested_by)}` : ""}</p>${extra}${jiraLine(o)}`;
      const existing = floor.orders.get(o.id);
      if (existing) { existing.innerHTML = html; existing.className = `card wo ${o.status}`; $("cards").prepend(existing); }
      else floor.orders.set(o.id, addCard(html, `wo ${o.status}`));
      break;
    }
    case "learning": {
      const k = m.know_how;
      addCard(`<div class="kind">Captured learning <span class="tag">pending ${esc(state.plant.senior.name)}${esc(state.plant.senior.honorific || "")}'s approval</span></div>
        <p>${esc(k.text)}</p><p class="quote">“${esc(k.quote)}”</p>`, "learn");
      refresh();
      break;
    }
    case "tool":
      if (m.name === "check_spares" && m.result.ok) {
        const rows = (m.result.results || []).map((p) => `<li><span class="mono">${esc(p.code)}</span> ${esc(p.part)}: <b>${p.qty}</b> in ${esc(p.location)}</li>`).join("");
        addCard(`<div class="kind">Spares</div><ul>${rows || "<li>No matching part.</li>"}</ul>`, "spare");
      }
      break;
    case "duplicate":
      addCard(`<div class="kind">Duplicate caught <span class="key">${esc(m.key)}</span></div><p>${esc(m.asset)} already has an open order: ${esc(m.problem)}. No second order raised.</p>`, "dup");
      break;
    case "permission":
      addCard(`<div class="kind">Role limit <span class="tag lock">${esc(m.role)}</span></div><p>${esc(m.text)}</p>`, "perm");
      break;
    case "danger": {
      // The code gate reports the word it heard; the model's own escalation of the same alert comes without one,
      // so it must not overwrite the banner with "null" or add the same alert card twice.
      const el = $("danger");
      if (m.word || el.hidden) el.textContent = m.word ? `STOP · "${m.word}" reported · senior and supervisor alerted` : "STOP · danger reported · senior and supervisor alerted";
      el.hidden = false;
      floor.alerts = floor.alerts || new Set();
      if (!floor.alerts.has(m.alert.id)) {
        floor.alerts.add(m.alert.id);
        addCard(`<div class="kind">Danger alert <span class="tag lock">sent</span></div><p>${esc(m.alert.text)}</p>`, "alert");
      }
      break;
    }
    case "escalated":
      addCard(`<div class="kind">Escalated to ${esc(state.plant.senior.name)}${esc(state.plant.senior.honorific || "")} <span class="tag lock">${esc(m.alert.kind)}</span></div><p>${esc(m.alert.text)}</p>`, "alert");
      break;
    case "uncited": $("uncited").hidden = false; break;
    case "error": console.warn(m.message); break;
  }
}

async function startShift() {
  await player.unlock();
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}${BASE}/ws/technician?user=${encodeURIComponent($("speaker").value || "")}`);
  $("speaker").disabled = true; $("danger").hidden = true;
  live = { ws, mic: null };
  ws.onmessage = (ev) => onFloorMessage(JSON.parse(ev.data));
  ws.onclose = () => { setConn("off", "Gemini Live · offline"); stopShift(); };
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  live.mic = new Mic((pcm) => { if (ws.readyState === 1) ws.send(JSON.stringify({ t: "a", d: b64(pcm) })); });
  await live.mic.start();
  $("talk").setAttribute("aria-pressed", "true");
  $("talk-label").textContent = "Listening · tap to end";
}
function stopShift() {
  if (!live) return;
  try { live.ws.send(JSON.stringify({ t: "stop" })); } catch {}
  live.mic?.stop(); player.stop();
  try { live.ws.close(); } catch {}
  live = null;
  $("talk").setAttribute("aria-pressed", "false");
  $("talk-label").textContent = "Start shift";
  $("speaker").disabled = false;
  refresh();
}
$("talk").onclick = async () => {
  if (live) return stopShift();
  try { await startShift(); }
  catch (err) { $("cap-ai").textContent = `Could not start: ${err?.message || err}`; live = null; }
};

// ---------------- senior ----------------
function pinHeader() {
  const h = { "X-Approver": $("approver").value || "" };
  try { const p = sessionStorage.getItem("senior-pin"); if (p) h["X-Approver-Pin"] = p; } catch {}
  return h;
}
async function guarded(url, opts) {
  let r = await fetch(url, { ...opts, headers: { ...(opts.headers || {}), ...pinHeader() } });
  if (r.status === 403) {
    const p = prompt("Senior PIN");
    if (p) { try { sessionStorage.setItem("senior-pin", p); } catch {} r = await fetch(url, { ...opts, headers: { ...(opts.headers || {}), ...pinHeader(), "X-Approver-Pin": p } }); }
  }
  if (!r.ok && r.status !== 403) { const d = await r.clone().json().catch(() => ({})); if (d.detail) alert(d.detail); }
  else if (r.status === 403) { const d = await r.clone().json().catch(() => ({})); if (d.detail && !/PIN/.test(d.detail)) alert(d.detail); }
  return r;
}

function renderSenior() {
  const alerts = state.alerts || [];
  $("alerts").innerHTML = alerts.length ? alerts.slice(0, 8).map((a) => `
    <li class="kh alert-item ${a.status}" data-alert="${a.id}">
      <p class="text">${a.kind === "danger" ? "Danger: " : "Help needed: "}${esc(a.text)}</p>
      <div class="meta"><span>${esc(a.reported_by)}</span>${a.asset_tag ? `<span class="mono">${esc(a.asset_tag)}</span>` : ""}<span>${fmtTime(a.created_at)}</span>
      ${a.status === "open" ? '<button class="approve" data-ack>Acknowledge</button>' : `<span>acknowledged by ${esc(a.acknowledged_by)}</span>`}</div>
    </li>`).join("") : '<li class="empty">No alerts.</li>';
  const routed = (state.work_orders || []).filter((w) => w.status === "pending_approval");
  $("wo-pending").innerHTML = routed.length ? routed.map((w) => `
    <li class="kh" data-wo="${w.id}">
      <p class="text"><span class="key">${esc(w.key)}</span> · ${esc(w.asset_tag)} · ${esc(w.problem)}</p>
      <div class="meta"><span>${esc(w.action)}</span><span>priority ${esc(w.priority)}</span><span>requested by ${esc(w.requested_by)} (${esc(w.requested_role)})</span>${w.isolation_lock ? `<span>${proofNoun()} ${esc(w.isolation_lock)}</span>` : ""}</div>
      <p class="quote">${esc(w.approval_reason)}</p>
      <div class="actions"><button class="approve" data-wo-act="approve">Approve and raise</button><button class="reject" data-wo-act="reject">Reject</button></div>
    </li>`).join("") : '<li class="empty">Nothing waiting.</li>';
  const pending = state.know_how.filter((k) => k.status === "pending");
  const approved = state.know_how.filter((k) => k.status === "approved");
  const waiting = pending.length + routed.length + alerts.filter((a) => a.status === "open").length;
  $("pending-count").hidden = !waiting; $("pending-count").textContent = waiting;
  const sig = pending.map((k) => k.id).join("|");
  if (sig !== renderSenior.sig && !document.activeElement?.closest?.("#pending")) {
    renderSenior.sig = sig;
    $("pending").innerHTML = pending.length ? pending.map((k) => `
      <li class="kh" data-id="${k.id}">
        <textarea aria-label="Finding (you can edit)">${esc(k.text)}</textarea>
        <p class="quote">“${esc(k.quote)}” — ${esc(k.said_by)}</p>
        <div class="meta">${k.clip ? `<button class="clipbtn" data-clip="${esc(k.clip)}">${PLAY}hear ${esc(k.said_by)} · ${k.clip_seconds}s</button>` : ""}<span class="mono">${esc(k.asset_tag)}</span><span>${fmtTime(k.created_at)}</span></div>
        <div class="actions"><button class="approve" data-act="approve">Approve</button><button class="reject" data-act="reject">Reject</button></div>
      </li>`).join("") : '<li class="empty">Nothing waiting.</li>';
  }
  if (!recorder.on) {
    $("approved").innerHTML = approved.map((k) => `
      <li class="kh" data-id="${k.id}">
        <p class="text">${esc(k.text)}</p>
        <p class="quote">“${esc(k.quote)}” — ${esc(k.said_by)}</p>
        <div class="meta">
          ${k.clip ? `<button class="clipbtn" data-clip="${esc(k.clip)}">${PLAY}recording · ${k.clip_seconds}s</button>` : '<span class="tag lock">no recording</span>'}
          ${k.synthetic_clip ? '<span class="tag synthetic">test voice: re-record</span>' : ""}
          <button class="rec" data-rec="${k.id}">${k.clip ? "Re-record my voice" : "Record my voice"}</button>
          <span class="mono">${esc(k.asset_tag)}</span><span>approved by ${esc(k.approved_by)} · ${fmtTime(k.decided_at)}</span>
        </div>
      </li>`).join("") || '<li class="empty">None yet.</li>';
  }
}

$("alerts").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-ack]");
  if (!b) return;
  b.disabled = true;
  await guarded(`${BASE}/api/alerts/${b.closest("[data-alert]").dataset.alert}/ack`, { method: "POST" });
  refresh();
});
$("wo-pending").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-wo-act]");
  if (!b) return;
  b.disabled = true;
  await guarded(`${BASE}/api/work-orders/${b.closest("[data-wo]").dataset.wo}/${b.dataset.woAct}`, { method: "POST" });
  refresh();
});
$("pending").addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-act]");
  if (!btn) return;
  const li = btn.closest("[data-id]");
  btn.disabled = true;
  const body = btn.dataset.act === "approve" ? { text: li.querySelector("textarea").value } : {};
  await guarded(`${BASE}/api/know-how/${li.dataset.id}/${btn.dataset.act}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  renderSenior.sig = null;
  refresh();
});

// record the senior's own voice (16 kHz PCM -> WAV)
const recorder = { on: false, chunks: [], mic: null, id: null, btn: null };
function wav(chunks) {
  const len = chunks.reduce((n, c) => n + c.byteLength, 0);
  const buf = new ArrayBuffer(44 + len), v = new DataView(buf);
  const w = (o, s) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
  w(0, "RIFF"); v.setUint32(4, 36 + len, true); w(8, "WAVE"); w(12, "fmt "); v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 16000, true); v.setUint32(28, 32000, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, len, true);
  let o = 44; for (const c of chunks) { new Uint8Array(buf, o, c.byteLength).set(new Uint8Array(c)); o += c.byteLength; }
  return new Blob([buf], { type: "audio/wav" });
}
$("approved").addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-rec]");
  if (!btn) return;
  if (!recorder.on) {
    if (live) stopShift();
    recorder.on = true; recorder.chunks = []; recorder.id = btn.dataset.rec; recorder.btn = btn;
    recorder.mic = new Mic((pcm) => recorder.chunks.push(pcm));
    try { await recorder.mic.start(); } catch (err) { recorder.on = false; alert(`Mic: ${err?.message || err}`); return; }
    btn.classList.add("on"); btn.textContent = "Recording… tap to save";
    return;
  }
  recorder.mic.stop(); recorder.on = false;
  btn.textContent = "Saving…";
  const r = await guarded(`${BASE}/api/know-how/${recorder.id}/clip`, { method: "POST", headers: { "Content-Type": "audio/wav" }, body: wav(recorder.chunks) });
  if (!r.ok) alert((await r.json().catch(() => ({}))).detail || "Could not save the recording");
  refresh();
});

// ---------------- ops ----------------
function renderOps() {
  const m = state.metrics || {};
  const sec = (ms) => (ms != null ? `${(ms / 1000).toFixed(1)}s` : "–");
  const tiles = [
    ["hero", sec(m.latency_p50_ms), `time to first word, p50 (${m.latency_samples ?? 0})`],
    ["hero", sec(m.grounded_p50_ms), `time to grounded answer, p50 (${m.grounded_samples ?? 0})`],
    ["", m.answers_cited ?? 0, "answers with a cited source"],
    ["", m.answers_uncited ?? 0, "answers without a source (flagged)"],
    ["", m.blocked_by_code ?? 0, "tool calls blocked by code gates"],
    ["", m.isolations_confirmed ?? 0, "isolations confirmed by the technician"],
    ["", m.work_orders_raised ?? 0, "work orders raised after a spoken yes"],
    ["", `${m.learnings_approved ?? 0}/${m.learnings_captured ?? 0}`, "learnings approved / captured"],
    ["", m.duplicates_caught ?? 0, "duplicate work orders caught"],
    ["", `${m.corrections ?? 0} / ${m.cancellations ?? 0}`, "spoken corrections / cancellations"],
    ["", `${m.approved_by_supervisor ?? 0}/${m.approvals_routed ?? 0}`, "supervisor approvals / routed"],
    ["", `${m.danger_alerts ?? 0} / ${m.help_requests ?? 0}`, "danger alerts / help requests"],
    ["", m.permission_blocks ?? 0, "actions blocked by role limits"],
    ["", m.agent_search_p50_ms != null ? sec(m.agent_search_p50_ms) : "off", `SOP search in Agent Search, p50 (${m.agent_search_samples ?? 0} searches, ${m.search_fallbacks ?? 0} fell back)`],
    ["", m.approved_in_gemini_enterprise ?? 0, "decisions made on Gemini Enterprise cards"],
    ["", m.est_cost_per_answer_usd != null ? `$${m.est_cost_per_answer_usd}` : "–", m.cost_from_tokens
      ? "Gemini Live cost per answer, from Gemini's token counts"
      : `Live audio cost per answer (est., ${m.audio_in_min ?? 0} min in / ${m.audio_out_min ?? 0} min out)`],
  ];
  $("tiles").innerHTML = tiles.map(([c, v, l]) => `<div class="tile ${c}"><b>${v}</b><span>${l}</span></div>`).join("");
  const jl = $("jira-line");
  if (jl) {
    const j = state.jira || {};
    const waiting = state.work_orders.filter((o) => o.status === "raised" && !o.jira_key).length;
    jl.hidden = !j.enabled;
    if (j.enabled) {
      jl.innerHTML = `Raised orders go to Jira project <a class="jira" href="${esc(j.url)}/jira/software/projects/${esc(j.project)}/boards" target="_blank" rel="noopener">${esc(j.project)}</a>.`
        + (waiting ? ` ${waiting} not sent yet. <button type="button" class="ghost-btn" id="jira-retry">Send again</button>` : "");
    }
  }
  renderJiraLive();
  $("orders").innerHTML = state.work_orders.map((o) => `<tr>
    <td class="key">${o.jira_url ? `<a class="jira" href="${esc(o.jira_url)}" target="_blank" rel="noopener">${esc(o.key)}</a>` : esc(o.key)}${o.local_key ? `<br><small>${esc(o.local_key)}</small>` : ""}${o.jira_status === "failed" ? '<br><small class="jira-failed">not in Jira yet</small>' : ""}</td><td class="mono">${esc(o.asset_tag)}</td><td>${esc(o.problem)}</td><td>${esc(o.action)}</td>
    <td>${o.parts.map((p) => `<span class="mono">${esc(p.code)}</span>`).join(", ") || "–"}</td><td>${esc(o.priority)}</td>
    <td>${o.isolation_lock ? `${proofNoun()} ${esc(o.isolation_lock)}` : "–"}</td><td class="status ${o.status}">${esc(o.status)}</td></tr>`).join("")
    || '<tr><td colspan="8" style="color:var(--muted)">No work orders yet.</td></tr>';
  $("assets").innerHTML = state.assets.map((a) => `<div class="asset"><b>${esc(a.tag)}</b> ${esc(a.name)}<br><small>${esc(a.type)} · ${esc(a.area)} · ${esc(a.state)}</small>
    <ul>${state.sops.filter((s) => s.applies === a.tag || s.applies === "all").map((s) => `<li><span class="mono">${esc(s.id)}</span> ${esc(s.title)}</li>`).join("")}</ul></div>`).join("");
}

$("reset").onclick = async () => {
  if (!confirm("Reset work orders, captured learnings and numbers? Senior recordings for seed tips are kept.")) return;
  const r = await guarded(`${BASE}/api/reset`, { method: "POST" });  // asks for the PIN when the server has one
  if (!r.ok) return;
  $("cards").innerHTML = '<li class="empty">Cards appear here.</li>';
  refresh();
};

// ---------------- tabs ----------------
document.querySelectorAll("[data-tab]").forEach((btn) => btn.addEventListener("click", () => {
  const tab = btn.dataset.tab;
  if (tab !== "floor" && live) stopShift();
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", b === btn ? "true" : "false"));
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("active", s.id === tab));
  if (!embed) try { localStorage.setItem("hunar-tab", tab); } catch {}
  refresh();
}));

initActivity($("act-list"), () => state);

(async () => {
  await refresh();
  let tab = null;
  try { tab = localStorage.getItem("hunar-tab"); } catch {}
  const first = embed === "floor" ? "floor" : params.get("tab") || location.hash.slice(1) || (embed ? "senior" : tab) || "floor";
  document.querySelector(`[data-tab="${first}"]`)?.click();
  setInterval(() => { if (!document.hidden) refresh(); }, 5000);
})();

// Ops: send again whatever Jira has not taken yet
document.addEventListener("click", async (e) => {
  const b = e.target.closest("#jira-retry");
  if (!b) return;
  b.disabled = true; b.textContent = "Sending…";
  try { await fetch(`${BASE}/api/jira/retry`, { method: "POST" }); } catch {}
  refresh();
});
