// Onboarding a plant. Plain ES module, no build step. The landing lists the plants on this server; #/<plant>/<step>
// opens the six-step wizard for one. Every step saves to /api/onboard/... and re-renders from what the server sends
// back, so the screen always shows what is stored. The admin PIN, when the server has one, is kept for this tab only.

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ICONS = {
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  back: '<path d="M19 12H5M11 18l-6-6 6-6"/>',
  out: '<path d="M14 5h5v5M19 5l-8 8"/><path d="M18 14v4a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h4"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  doc: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
  grid: '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M3.5 9.5h17M3.5 14.5h17M9.5 4.5v15"/>',
  users: '<circle cx="9" cy="8" r="3.2"/><path d="M3 19c.6-3.2 3-5 6-5s5.4 1.8 6 5"/><path d="M16 4.8a3.2 3.2 0 0 1 0 6.4M18 14.4c1.7.7 2.8 2.3 3 4.6"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5"/><path d="M5 16v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6"/><path d="M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
  alert: '<path d="M12 4 2.8 19.5h18.4z"/><path d="M12 10v4.5M12 17.2v.3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.8v.3"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  live: '<circle cx="12" cy="12" r="3"/><path d="M6.3 6.3a8 8 0 0 0 0 11.4M17.7 6.3a8 8 0 0 1 0 11.4"/>',
};
const ico = (name) => `<i data-i="${name}"></i>`;
function icons(scope = document) {
  for (const el of scope.querySelectorAll("i[data-i]")) {
    if (el.firstChild || !ICONS[el.dataset.i]) continue;
    el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[el.dataset.i]}</svg>`;
  }
}
const ago = (t) => {
  const s = Math.max(0, Math.round(Date.now() / 1000 - t));
  return s < 45 ? "just now" : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`;
};
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const kb = (n) => (n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`);

const STEPS = [
  { id: "plant", title: "Plant", sub: "Name, site and languages" },
  { id: "people", title: "People", sub: "Who approves, who works" },
  { id: "equipment", title: "Equipment", sub: "The machines, by tag" },
  { id: "documents", title: "SOPs", sub: "Upload, then a senior checks" },
  { id: "jira", title: "Jira", sub: "A project for work orders" },
  { id: "live", title: "Go live", sub: "Checks, then the Floor link" },
];
const ROLE_HELP = {
  trainee: "Asks and follows steps. Can’t confirm lock-out on A-critical machines. Every work order goes to the supervisor.",
  technician: "Everything on the floor. High-priority work on A-critical machines goes to the supervisor.",
  senior: "Approves know-how, records tips in their own voice, and checks the lock-out marks on every SOP.",
  supervisor: "Approves routed work orders and acknowledges danger alerts and help requests.",
};

// ---------------------------------------------------------------- talking to the server

class ApiError extends Error {
  constructor(message, errors = [], status = 0) { super(message); this.errors = errors; this.status = status; }
}
const PIN_KEY = "hunar-admin-pin";
const getPin = () => { try { return sessionStorage.getItem(PIN_KEY) || ""; } catch { return ""; } };
const setPin = (p) => { try { p ? sessionStorage.setItem(PIN_KEY, p) : sessionStorage.removeItem(PIN_KEY); } catch {} };

async function api(path, { method = "GET", json, body, headers = {} } = {}) {
  const h = { ...headers };
  if (getPin()) h["X-Admin-Pin"] = getPin();
  let payload = body;
  if (json !== undefined) { h["Content-Type"] = "application/json"; payload = JSON.stringify(json); }
  let r;
  try { r = await fetch(path, { method, headers: h, body: payload }); }
  catch { throw new ApiError("The server didn’t answer. Check the connection and try again."); }
  const data = await r.json().catch(() => null);
  if (r.status === 403 && String(data?.detail || "").includes("PIN")) {
    const tried = getPin();
    setPin("");
    if (await askPin(tried ? "That PIN didn’t work. Try again." : "")) return api(path, { method, json, body, headers });
    throw new ApiError("The admin PIN is needed to continue.");
  }
  if (!r.ok) {
    const d = data?.detail;
    throw new ApiError(typeof d === "string" ? d : d?.message || `The server answered ${r.status}.`, d?.errors || [], r.status);
  }
  return data;
}

function askPin(message = "") {
  const dlg = $("#pin-dialog"), input = $("#pin-input"), err = $("#pin-err");
  err.hidden = !message; err.textContent = message; input.value = "";
  return new Promise((resolve) => {
    const done = (ok) => { dlg.close(); cleanup(); resolve(ok); };
    const submit = (e) => { e.preventDefault(); if (!input.value.trim()) return; setPin(input.value.trim()); done(true); };
    const cancel = () => done(false);
    const onClose = () => { cleanup(); resolve(false); };
    const cleanup = () => { $("#pin-form").removeEventListener("submit", submit); $("#pin-cancel").removeEventListener("click", cancel); dlg.removeEventListener("cancel", onClose); };
    $("#pin-form").addEventListener("submit", submit);
    $("#pin-cancel").addEventListener("click", cancel);
    dlg.addEventListener("cancel", onClose);
    dlg.showModal();
    input.focus();
  });
}

let toastTimer = 0;
function toast(text, tone = "") {
  const t = $("#toast");
  t.textContent = text; t.className = `ob-toast ${tone}`; t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, tone === "bad" ? 6000 : 3200);
}
function errorBox(e) {
  if (!e) return "";
  const list = (e.errors || []).map((x) => `<li>${esc(x)}</li>`).join("");
  return `<div class="ob-errors" role="alert"><b>${esc(e.message)}</b>${list ? `<ul>${list}</ul>` : ""}</div>`;
}

// ---------------------------------------------------------------- state and routing

let config = { languages: [], industries: [], isolation_methods: [], roles: [], jira: { enabled: false }, limits: {} };
let plant = null;      // the plant open in the wizard, as the server last sent it
let step = "plant";
let dirty = false;     // unsaved edits in the people or equipment rows
let lastError = null;  // the last refusal, shown at the top of the step

function route() {
  const m = location.hash.match(/^#\/([a-z0-9-]+)(?:\/([a-z]+))?/);
  if (m) return openPlant(m[1], STEPS.some((s) => s.id === m[2]) ? m[2] : null);
  plant = null;
  $("#wizard").hidden = true;
  $("#landing").hidden = false;
  document.title = "Hunar onboarding";
  loadPlants();
  const anchor = location.hash && document.getElementById(location.hash.slice(1));
  if (anchor) anchor.scrollIntoView();
}
window.addEventListener("hashchange", () => {
  if (dirty && !confirm("You have changes that aren’t saved. Leave this step anyway?")) {
    if (plant) history.replaceState(null, "", `#/${plant.id}/${step}`);  // stay, and keep the address in step
    return;
  }
  dirty = false;
  route();
});
window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
const go = (id, s) => { location.hash = `#/${id}/${s}`; };

// ---------------------------------------------------------------- the landing

async function loadPlants() {
  const list = $("#plant-list");
  let plants;
  try { plants = (await api("/api/onboard")).plants; }
  catch (e) { list.innerHTML = `<li class="ob-empty">${esc(e.message)}</li>`; return; }
  $("#plants-count").textContent = plants.length ? `${plural(plants.length, "plant")} · ${plants.filter((p) => p.status === "live").length} live` : "";
  if (!plants.length) { list.innerHTML = '<li class="ob-empty">No plants yet. Start with the plant’s name, above.</li>'; return; }
  list.innerHTML = plants.map((p) => `
    <li class="ob-plant ${p.status}">
      <div class="ob-plant-top">
        <div><h3>${esc(p.plant)}</h3><small>${esc(p.site || "Site not set")} · updated ${ago(p.updated_at)}</small></div>
        <span class="tag ${p.status === "live" ? "ok" : ""}">${p.status === "live" ? "Live" : "Draft"}</span>
      </div>
      <div class="ob-bar-mini" aria-hidden="true"><i style="width:${Math.round((p.steps_done / p.steps) * 100)}%"></i></div>
      <div class="ob-plant-meta"><span>${p.steps_done} of ${p.steps} steps done</span>${p.jira ? `<span>Jira <code>${esc(p.jira)}</code></span>` : ""}</div>
      <div class="ob-plant-actions">
        <a class="btn ${p.status === "live" ? "outline" : "dark-btn"} sm" href="#/${esc(p.id)}">${p.status === "live" ? "Manage" : "Continue"}${ico("arrow")}</a>
        ${p.app ? `<a class="btn dark-btn sm" href="${esc(p.app)}#floor" target="_blank" rel="noopener">Open the Floor${ico("out")}</a>` : ""}
      </div>
    </li>`).join("");
  icons(list);
}

$("#new-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = $("#new-name").value.trim(), err = $("#new-err");
  err.hidden = true;
  if (name.length < 2) { err.textContent = "Give the plant a name, for example “Kotputli Works, Line 1”."; err.hidden = false; $("#new-name").focus(); return; }
  const btn = e.submitter || $("#new-form button");
  btn.disabled = true;
  try {
    const p = await api("/api/onboard", { method: "POST", json: { plant: name } });
    $("#new-name").value = "";
    go(p.id, "plant");
  } catch (ex) { err.textContent = ex.message; err.hidden = false; }
  finally { btn.disabled = false; }
});

// ---------------------------------------------------------------- the wizard

async function openPlant(id, s) {
  if (!plant || plant.id !== id) {
    try { plant = await api(`/api/onboard/${id}`); }
    catch (e) { toast(e.message, "bad"); location.hash = "#plants"; return; }
  }
  step = s || firstOpenStep();
  if (!s) history.replaceState(null, "", `#/${id}/${step}`);
  lastError = null;
  $("#landing").hidden = true;
  $("#wizard").hidden = false;
  render();
  window.scrollTo({ top: 0 });
}
const firstOpenStep = () => (plant.status === "live" ? "live" : (STEPS.find((s) => !plant.done[s.id]) || STEPS[STEPS.length - 1]).id);

function setPlant(p) { plant = p; dirty = false; renderChrome(); }

function renderChrome() {
  document.title = `${plant.profile.plant} · Hunar onboarding`;
  $("#w-name").textContent = plant.profile.plant;
  const live = plant.status === "live";
  $("#w-status").className = `ob-status ${live ? "live" : ""}`;
  $("#w-status").innerHTML = live ? '<span class="dot live" aria-hidden="true"></span>Live' : "Draft";
  $("#w-saved").textContent = `Saved ${ago(plant.updated_at)}`;
  const done = STEPS.filter((s) => plant.done[s.id]).length;
  $("#w-progress-label").textContent = `${done} of ${STEPS.length} done`;
  $("#w-progress").style.width = `${(done / STEPS.length) * 100}%`;
  $("#w-steps").innerHTML = STEPS.map((s, i) => `
    <li class="${plant.done[s.id] ? "done" : ""}"><a href="#/${plant.id}/${s.id}" ${s.id === step ? 'aria-current="step"' : ""}>
      <span class="ob-n">${plant.done[s.id] ? ico("check") : i + 1}</span><b>${s.title}</b><small>${s.sub}</small></a></li>`).join("");
  icons($("#w-steps"));
}

function render() {
  renderChrome();
  // a fresh panel each time, so no listener from the step before stays attached
  const old = $("#panel"), panel = old.cloneNode(false);
  old.replaceWith(panel);
  const views = { plant: viewPlant, people: viewPeople, equipment: viewEquipment, documents: viewDocs, jira: viewJira, live: viewLive };
  panel.innerHTML = views[step]();
  icons(panel);
  const binders = { plant: bindPlant, people: bindPeople, equipment: bindEquipment, documents: bindDocs, jira: bindJira, live: bindLive };
  binders[step](panel);
  panel.dataset.step = step;
}
const head = (n, title, text) => `<header class="ob-panel-head"><span class="eyebrow">Step ${n} of 6</span><h2>${title}</h2><p>${text}</p></header>`;
const nextLink = (to, label) => `<a class="btn outline" href="#/${plant.id}/${to}">${label}${ico("arrow")}</a>`;

async function save(fn, okText, then) {
  lastError = null;
  try {
    const p = await fn();
    setPlant(p.plant || p);
    if (okText) toast(okText);
    if (then) go(plant.id, then); else render();
  } catch (e) {
    lastError = e;
    render();
    $("#panel .ob-errors")?.scrollIntoView({ block: "center", behavior: "smooth" });
  }
}

// ---- 1. plant
function viewPlant() {
  const p = plant.profile, locked = ["created", "existing"].includes(plant.jira.mode);
  const langs = config.languages.map((l) => `<label class="ob-chip"><input type="checkbox" name="languages" value="${esc(l)}" ${p.languages.includes(l) ? "checked" : ""}>${esc(l)}</label>`).join("");
  const inds = ['<option value="">Choose…</option>', ...config.industries.map((x) => `<option ${x === p.industry ? "selected" : ""}>${esc(x)}</option>`)].join("");
  const iso = p.isolation || { method: "lock", try_start: true };
  const methods = config.isolation_methods.map((m) => `<label class="ob-chip"><input type="radio" name="iso_method" value="${esc(m.id)}" ${m.id === iso.method ? "checked" : ""}>${esc(m.label)}</label>`).join("");
  return `${head(1, "The plant", "How your people name the plant, where it is, and the languages on the floor. The work-order key numbers every order Hunar raises here.")}
    ${errorBox(lastError)}
    <form class="ob-section" id="f-plant" novalidate>
      <div class="ob-field"><label for="p-plant">Plant name</label><input id="p-plant" name="plant" maxlength="80" value="${esc(p.plant)}" required><small>As your people say it. Hunar uses it when it speaks.</small></div>
      <div class="ob-grid2">
        <div class="ob-field"><label for="p-site">Site</label><input id="p-site" name="site" maxlength="80" value="${esc(p.site)}" placeholder="Kotputli, Rajasthan"></div>
        <div class="ob-field"><label for="p-industry">Industry</label><select id="p-industry" name="industry">${inds}</select></div>
      </div>
      <fieldset class="ob-field"><legend>Languages on the floor</legend><div class="ob-chips">${langs}</div><small>Hunar answers each technician in the language they speak. These are the ones it is tested in today.</small></fieldset>
      <fieldset class="ob-field"><legend>How a technician shows a machine is isolated</legend><div class="ob-chips">${methods}</div>
        <div class="ob-chips ob-iso-check"><label class="ob-chip"><input type="checkbox" name="try_start" ${iso.try_start ? "checked" : ""}>They also try-start it to prove zero energy</label></div>
        <small id="p-iso-say">${isoSay(iso)}</small></fieldset>
      <div class="ob-field"><label for="p-key">Work-order key</label><input id="p-key" class="mono" name="key" maxlength="10" value="${esc(p.key)}" ${locked ? "readonly" : ""} autocomplete="off" spellcheck="false">
        <small>${locked ? `The Jira project <code>${esc(plant.jira.key)}</code> uses this key, so it can’t change now.` : `Orders are numbered <code id="p-key-eg">${esc(p.key)}-1001</code> and up. It also becomes the key of the plant’s Jira project: 2 to 10 capital letters or digits.`}</small></div>
      <div class="ob-actions"><span class="grow"></span><button class="btn dark-btn" type="submit">Save and continue${ico("arrow")}</button></div>
    </form>`;
}
// What the plant's choice means on the floor: how isolation works there, and what Hunar waits to hear before a lock-out step.
function isoSay(iso) {
  const m = config.isolation_methods.find((x) => x.id === iso.method) || config.isolation_methods[0];
  if (!m) return "";
  const said = `“${m.example}${iso.try_start ? ", and the try-start failed" : ""}.”`;
  return `${esc(m.help)} How to isolate each machine comes from your SOPs’ isolation steps. Hunar holds back every lock-out step until the technician says it themselves, for example ${esc(said)}`;
}
function bindPlant(panel) {
  const f0 = $("#f-plant", panel);
  const isoNow = () => ({ method: f0.iso_method.value || "lock", try_start: f0.try_start.checked });
  f0.addEventListener("change", (e) => { if (["iso_method", "try_start"].includes(e.target.name)) $("#p-iso-say", panel).innerHTML = isoSay(isoNow()); });
  const key = $("#p-key", panel);
  key.addEventListener("input", () => { key.value = key.value.toUpperCase().replace(/[^A-Z0-9]/g, ""); const eg = $("#p-key-eg", panel); if (eg) eg.textContent = `${key.value || "KEY"}-1001`; });
  $("#f-plant", panel).addEventListener("submit", (e) => {
    e.preventDefault();
    const f = e.target;
    const body = { plant: f.plant.value, site: f.site.value, industry: f.industry.value, key: f.key.value, languages: $$('input[name="languages"]:checked', f).map((x) => x.value), isolation: isoNow() };
    save(() => api(`/api/onboard/${plant.id}/profile`, { method: "PUT", json: body }), "Plant details saved", "people");
  });
}

// ---- 2. people
let peopleRows = null;
function viewPeople() {
  peopleRows = peopleRows && peopleRows.pid === plant.id && dirty ? peopleRows : { pid: plant.id, rows: plant.people.map((p) => ({ ...p })) };
  if (!peopleRows.rows.length) peopleRows.rows = [{ name: "", role: "senior", honorific: "-ji" }, { name: "", role: "supervisor" }, { name: "", role: "technician" }];
  const order = ["senior", "supervisor", "technician", "trainee"];
  const roles = [...config.roles].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
  const have = new Set(peopleRows.rows.filter((r) => r.name.trim()).map((r) => r.role));
  const cards = roles.map((r) => {
    const n = peopleRows.rows.filter((x) => x.name.trim() && x.role === r.id).length;
    const need = (r.id === "senior" || r.id === "supervisor") && !have.has(r.id) || r.id === "technician" && !have.has("technician") && !have.has("trainee");
    return `<div class="ob-role ${need ? "missing" : ""}"><b>${esc(r.label)}<span>${n}</span></b><p>${esc(ROLE_HELP[r.id] || "")}</p></div>`;
  }).join("");
  const opts = (sel) => roles.map((r) => `<option value="${r.id}" ${r.id === sel ? "selected" : ""}>${esc(r.label)}</option>`).join("");
  const rows = peopleRows.rows.map((r, i) => `
    <div class="ob-row people" data-i="${i}">
      <input aria-label="Name" data-f="name" value="${esc(r.name)}" maxlength="60" placeholder="Name">
      <input aria-label="Honorific" data-f="honorific" value="${esc(r.honorific || "")}" maxlength="12" placeholder="${r.role === "senior" ? "-ji" : ""}">
      <select aria-label="Role" data-f="role">${opts(r.role)}</select>
      <button class="ob-icon-btn" type="button" data-del="${i}" aria-label="Remove ${esc(r.name || "this person")}">${ico("trash")}</button>
    </div>`).join("");
  return `${head(2, "Who’s who", "Everyone who will talk to Hunar on the floor, and the two people who approve. Each role’s limits are enforced in code, not left to the model.")}
    ${errorBox(lastError)}
    <div class="ob-roles">${cards}</div>
    <form class="ob-section" id="f-people" novalidate>
      <div class="ob-rows">
        <div class="ob-row people head" aria-hidden="true"><span>Name</span><span>Honorific</span><span>Role</span><span></span></div>
        ${rows}
      </div>
      <button class="btn outline sm ob-add" type="button" id="add-person">${ico("plus")}Add a person</button>
      <div class="ob-actions"><small>The senior is the one Hunar names when it plays an approved tip (“Suresh-ji’s tip”).</small><button class="btn dark-btn" type="submit">Save and continue${ico("arrow")}</button></div>
    </form>`;
}
function bindPeople(panel) {
  const form = $("#f-people", panel);
  form.addEventListener("input", (e) => {
    const row = e.target.closest("[data-i]"); if (!row) return;
    peopleRows.rows[+row.dataset.i][e.target.dataset.f] = e.target.value;
    dirty = true;
    if (e.target.dataset.f === "role") { const y = scrollY; render(); scrollTo({ top: y }); }
  });
  form.addEventListener("click", (e) => {
    const del = e.target.closest("[data-del]"); if (!del) return;
    peopleRows.rows.splice(+del.dataset.del, 1); dirty = true; const y = scrollY; render(); scrollTo({ top: y });
  });
  $("#add-person", panel).addEventListener("click", () => {
    peopleRows.rows.push({ name: "", role: "technician", honorific: "" }); dirty = true; render();
    $$('#f-people .ob-row:not(.head) input[data-f="name"]').pop()?.focus();
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const rows = peopleRows.rows.filter((r) => r.name.trim());
    save(() => api(`/api/onboard/${plant.id}/people`, { method: "PUT", json: { people: rows } }), "People saved", "equipment");
  });
}

// ---- 3. equipment
let assetRows = null, imported = null;
const TEMPLATE = "tag,name,type,area,criticality,state\nP-101,Cooling water pump P-101,\"Centrifugal pump, 45 kW\",Utility block,A,running\nCV-204,Clinker conveyor CV-204,\"Belt conveyor, 1200 mm\",Clinker yard,A,running\n";
function viewEquipment() {
  assetRows = assetRows && assetRows.pid === plant.id && dirty ? assetRows : { pid: plant.id, rows: plant.assets.map((a) => ({ ...a })) };
  if (!assetRows.rows.length) assetRows.rows = [{ tag: "", name: "", type: "", area: "", criticality: "B", state: "running" }];
  const sel = (f, v, opts) => `<select aria-label="${f}" data-f="${f}">${opts.map(([val, label]) => `<option value="${val}" ${val === v ? "selected" : ""}>${label}</option>`).join("")}</select>`;
  const rows = assetRows.rows.map((a, i) => `
    <div class="ob-row assets" data-i="${i}">
      <input aria-label="Tag" data-f="tag" class="mono" value="${esc(a.tag)}" maxlength="20" placeholder="P-101" spellcheck="false">
      <input aria-label="Name" data-f="name" value="${esc(a.name)}" maxlength="80" placeholder="Cooling water pump">
      <input aria-label="Type" data-f="type" value="${esc(a.type)}" maxlength="80" placeholder="Centrifugal pump, 45 kW">
      <input aria-label="Area" data-f="area" value="${esc(a.area)}" maxlength="60" placeholder="Utility block">
      ${sel("criticality", a.criticality || "B", [["A", "A"], ["B", "B"], ["C", "C"]])}
      ${sel("state", a.state || "running", [["running", "Running"], ["standby", "Standby"], ["stopped", "Stopped"]])}
      <button class="ob-icon-btn" type="button" data-del="${i}" aria-label="Remove ${esc(a.tag || "this machine")}">${ico("trash")}</button>
    </div>`).join("");
  const imp = imported ? `<div class="ob-note ${imported.skipped.length ? "watch" : "ok"} ob-import">${ico(imported.skipped.length ? "alert" : "check")}<div>
      <b>Read ${plural(imported.rows.length, "machine")} from ${esc(imported.name)}.</b> They’re in the list below; check them, then save.
      ${imported.skipped.length ? `<ul>${imported.skipped.slice(0, 8).map((x) => `<li>${esc(x)}</li>`).join("")}${imported.skipped.length > 8 ? `<li>and ${imported.skipped.length - 8} more</li>` : ""}</ul>` : ""}</div></div>` : "";
  return `${head(3, "Equipment", "Every machine Hunar should know, by the tag your technicians say aloud. The type picks the right makers’ manuals; criticality A means a trainee can’t lock it out, and high-priority work on it goes to the supervisor.")}
    ${errorBox(lastError)}
    <div class="ob-section">
      <div class="ob-drops" style="grid-template-columns:minmax(0,1fr)">
        <label class="ob-drop compact" id="asset-drop">${ico("upload")}<b>Import the equipment register</b><small>Excel (.xlsx) or CSV, up to ${config.limits.table_mb || 2} MB. The first row names the columns: tag, name, type, area, criticality, state.</small>
          <input type="file" id="asset-file" accept=".csv,.tsv,.txt,.xlsx" aria-label="Import the equipment register"></label>
      </div>
      <p class="ob-hint"><a class="ob-link" id="asset-template" download="hunar-equipment-template.csv" href="data:text/csv;charset=utf-8,${encodeURIComponent(TEMPLATE)}">Download a template</a> · Tags are 1 to 3 letters and up to 4 digits (P-101, CV-204, K-1501), so Hunar can hear them over noise.</p>
      ${imp}
    </div>
    <form class="ob-section" id="f-assets" novalidate>
      <div class="ob-rows">
        <div class="ob-row assets head" aria-hidden="true"><span>Tag</span><span>Name</span><span>Type</span><span>Area</span><span>Crit.</span><span>State</span><span></span></div>
        ${rows}
      </div>
      <button class="btn outline sm ob-add" type="button" id="add-asset">${ico("plus")}Add a machine</button>
      <div class="ob-actions"><small>${plural(assetRows.rows.filter((a) => a.tag.trim()).length, "machine")}</small><button class="btn dark-btn" type="submit">Save and continue${ico("arrow")}</button></div>
    </form>`;
}
function bindEquipment(panel) {
  const form = $("#f-assets", panel);
  form.addEventListener("input", (e) => {
    const row = e.target.closest("[data-i]"); if (!row) return;
    assetRows.rows[+row.dataset.i][e.target.dataset.f] = e.target.value; dirty = true;
  });
  form.addEventListener("click", (e) => {
    const del = e.target.closest("[data-del]"); if (!del) return;
    assetRows.rows.splice(+del.dataset.del, 1); dirty = true; const y = scrollY; render(); scrollTo({ top: y });
  });
  $("#add-asset", panel).addEventListener("click", () => {
    assetRows.rows.push({ tag: "", name: "", type: "", area: "", criticality: "B", state: "running" }); dirty = true; render();
    $$('#f-assets .ob-row:not(.head) input[data-f="tag"]').pop()?.focus();
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    imported = null;
    const rows = assetRows.rows.filter((a) => a.tag.trim() || a.name.trim() || a.type.trim());
    save(() => api(`/api/onboard/${plant.id}/equipment`, { method: "PUT", json: { assets: rows } }), "Equipment saved", "documents");
  });
  const drop = $("#asset-drop", panel), file = $("#asset-file", panel);
  dragTarget(drop, (files) => importAssets(files[0]));
  file.addEventListener("change", () => file.files[0] && importAssets(file.files[0]));
}
async function importAssets(f) {
  lastError = null;
  try {
    const r = await api(`/api/onboard/${plant.id}/equipment/import?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f });
    const byTag = new Map(assetRows.rows.filter((a) => a.tag.trim()).map((a) => [a.tag.trim().toUpperCase(), a]));
    for (const a of r.rows) byTag.set(a.tag, a);  // the file wins for a tag already in the list
    assetRows.rows = [...byTag.values()];
    imported = { ...r, name: f.name };
    dirty = true;
  } catch (e) { lastError = e; imported = null; }
  render();
}
function dragTarget(el, onFiles) {
  el.addEventListener("dragover", (e) => { e.preventDefault(); el.classList.add("over"); });
  el.addEventListener("dragleave", () => el.classList.remove("over"));
  el.addEventListener("drop", (e) => { e.preventDefault(); el.classList.remove("over"); if (e.dataTransfer.files.length) onFiles([...e.dataTransfer.files]); });
}

// ---- 4. SOPs
let queue = [];  // uploads in flight or just finished: {name, state: busy|ok|err, text}
let checker = "";
function viewDocs() {
  const seniors = plant.people.filter((p) => p.role === "senior");
  if (!seniors.some((s) => s.id === checker)) checker = seniors[0]?.id || "";
  const sops = plant.docs.filter((d) => d.kind === "sop"), manuals = plant.docs.filter((d) => d.kind === "manual");
  const waiting = sops.filter((d) => d.sop.steps.length && !d.reviewed_by);
  const steps = sops.reduce((n, d) => n + d.sop.steps.length, 0), held = sops.reduce((n, d) => n + d.sop.steps.filter((s) => s.loto).length, 0);
  const q = queue.length ? `<ul class="ob-queue">${queue.map((x) => `<li class="${x.state}">${x.state === "busy" ? '<span class="ob-spin" aria-hidden="true"></span>' : ico(x.state === "ok" ? "check" : "alert")}<span>${esc(x.name)}</span><small>${esc(x.text)}</small></li>`).join("")}</ul>` : "";
  const checkerUI = seniors.length
    ? `<div class="ob-checker"><label for="checker">Checking as</label><select id="checker">${seniors.map((s) => `<option value="${s.id}" ${s.id === checker ? "selected" : ""}>${esc(s.name + (s.honorific || ""))}, senior technician</option>`).join("")}</select></div>`
    : `<div class="ob-note watch">${ico("alert")}<div><b>Add a senior technician first.</b> Only a senior can confirm an SOP’s lock-out marks. <a class="ob-link" href="#/${plant.id}/people">Go to People</a></div></div>`;
  return `${head(4, "SOPs and manuals", "Upload each SOP as PDF, Word or text. Hunar reads the numbered steps, finds the machine, and suggests the isolation step and the steps that need lock-out. Then a senior checks every SOP: Hunar won’t give those steps until the technician confirms their own lock.")}
    ${errorBox(lastError)}
    <div class="ob-section">
      <div class="ob-drops">
        <label class="ob-drop" id="sop-drop">${ico("upload")}<b>Drop SOPs here, or choose files</b><small>PDF (exported, not scanned), Word .docx, Markdown or text. One procedure per file, up to ${config.limits.doc_mb || 15} MB each.</small>
          <input type="file" id="sop-file" multiple accept=".pdf,.docx,.md,.markdown,.txt" aria-label="Upload SOPs"></label>
        <label class="ob-drop" id="man-drop">${ico("doc")}<b>Makers’ manuals</b><small>The OEM’s PDF manuals for your machines. Optional: kept with the plant’s documents for the makers’ manual search.</small>
          <input type="file" id="man-file" multiple accept=".pdf" aria-label="Upload makers’ manuals"></label>
      </div>
      ${q}
    </div>
    ${sops.length ? `<div class="ob-summary"><span><b>${plural(sops.length, "SOP")}</b>, ${plural(steps, "step")}</span><span><b>${held}</b> held until lock-out</span><span>${waiting.length ? `<b>${waiting.length}</b> waiting for a senior` : '<b>All</b> checked by a senior'}</span><span class="grow"></span>${checkerUI}</div>` : !seniors.length ? checkerUI : ""}
    <div class="ob-docs">${sops.map(docCard).join("")}${manuals.map(manualCard).join("")}</div>
    ${!sops.length && !queue.length ? '<p class="ob-fine">No SOPs yet. Start with the lock-out tag-out procedure and the SOPs for your A-critical machines.</p>' : ""}
    <div class="ob-actions"><span class="grow"></span>${nextLink("jira", "Continue to Jira")}</div>`;
}
const MARK_SOURCE = { document: "Marks from the document", suggested: "Marks suggested by Hunar", edited: "Marks edited", none: "No lock-out steps" };
function docCard(d) {
  const s = d.sop, waiting = s.steps.length && !d.reviewed_by;
  const opts = [["all", "All equipment"], ...plant.assets.map((a) => [a.tag, `${a.tag} · ${a.name}`])];
  if (s.applies !== "all" && !plant.assets.some((a) => a.tag === s.applies)) opts.unshift([s.applies, `${s.applies} (not in the equipment list)`]);
  const notes = [...(s.notes || []).map((t) => ["info", t]), ...(d.checks || []).map((t) => ["watch", t])];
  const isoN = s.steps.filter((x) => x.isolate).length, lotoN = s.steps.filter((x) => x.loto).length;
  const seg = (st) => `<div class="ob-seg" role="group" aria-label="Step ${st.n}">
      ${[["none", "None", ""], ["isolate", "Isolation", "lock"], ["loto", "Lock-out", "lock"]].map(([m, label, ic]) => {
        const on = m === "isolate" ? st.isolate : m === "loto" ? st.loto : !st.isolate && !st.loto;
        return `<button type="button" data-mark="${m}" data-n="${st.n}" aria-pressed="${on}">${ic && on ? ico(ic) : ""}${label}</button>`;
      }).join("")}</div>`;
  return `<article class="ob-doc ${waiting ? "waiting" : ""}" data-doc="${d.id}">
    <div class="ob-doc-head">
      <h3><code>${esc(s.id)}</code>${esc(s.title)}</h3>
      <div class="ob-doc-tools">${d.reviewed_by ? `<span class="tag ok">Checked</span>` : s.steps.length ? '<span class="tag watch">Waiting for a senior</span>' : '<span class="tag urgent">No steps found</span>'}
        <button class="ob-icon-btn" type="button" data-del-doc="${d.id}" aria-label="Remove ${esc(d.name)}">${ico("trash")}</button></div>
      <div class="ob-doc-meta"><span>${esc(d.name)}</span>${d.pages ? `<span>${plural(d.pages, "page")}</span>` : ""}<span>${kb(d.bytes)}</span><span>${esc(MARK_SOURCE[s.marks] || "")}</span></div>
    </div>
    <div class="ob-doc-body">
      <div class="ob-doc-row"><label for="ap-${d.id}">Applies to</label><select id="ap-${d.id}" data-applies="${d.id}">${opts.map(([v, l]) => `<option value="${esc(v)}" ${v === s.applies ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
      ${notes.map(([tone, t]) => `<div class="ob-note ${tone === "watch" ? "watch" : ""}">${ico(tone === "watch" ? "alert" : "info")}<div>${esc(t)}</div></div>`).join("")}
    </div>
    ${s.steps.length ? `<details ${waiting ? "open" : ""}><summary><span>${plural(s.steps.length, "step")} <small>· ${isoN ? `isolation at step ${s.steps.filter((x) => x.isolate).map((x) => x.n).join(", ")}` : "no isolation step"} · ${lotoN} held until lock-out</small></span></summary>
      <ol class="ob-steplist">${s.steps.map((st) => `<li class="${st.isolate ? "isolate" : st.loto ? "loto" : ""}"><span class="sn">${st.n}</span><p>${esc(st.text)}</p>${seg(st)}</li>`).join("")}</ol></details>` : ""}
    ${s.steps.length ? `<div class="ob-doc-foot">${d.reviewed_by
      ? `<span class="ob-checked">${ico("check")}Lock-out marks checked by ${esc(d.reviewed_by)}, ${ago(d.reviewed_at)}</span><button class="ob-link" type="button" data-unreview="${d.id}">Undo</button>`
      : `<p>Read each step. Isolation and lock-out marks decide what Hunar holds back until lock-out.</p><button class="btn dark-btn sm" type="button" data-review="${d.id}" ${checker ? "" : "disabled"}>${ico("check")}Confirm the lock-out marks</button>`}</div>` : ""}
  </article>`;
}
function manualCard(d) {
  return `<article class="ob-doc" data-doc="${d.id}">
    <div class="ob-doc-head"><h3><code>Manual</code>${esc(d.name)}</h3>
      <div class="ob-doc-tools"><span class="tag">Kept</span><button class="ob-icon-btn" type="button" data-del-doc="${d.id}" aria-label="Remove ${esc(d.name)}">${ico("trash")}</button></div>
      <div class="ob-doc-meta">${d.pages ? `<span>${plural(d.pages, "page")}</span>` : ""}<span>${kb(d.bytes)}</span><span>Indexed for the makers’ manual search by the Hunar team</span></div></div>
  </article>`;
}
function bindDocs(panel) {
  dragTarget($("#sop-drop", panel), (files) => upload(files, "sop"));
  dragTarget($("#man-drop", panel), (files) => upload(files, "manual"));
  $("#sop-file", panel).addEventListener("change", (e) => upload([...e.target.files], "sop"));
  $("#man-file", panel).addEventListener("change", (e) => upload([...e.target.files], "manual"));
  $("#checker", panel)?.addEventListener("change", (e) => { checker = e.target.value; });
  panel.addEventListener("change", (e) => {
    const id = e.target.dataset.applies;
    if (id) patchDoc(id, { applies: e.target.value }, "Machine changed: a senior checks it again");
  });
  panel.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    const card = b.closest("[data-doc]");
    if (b.dataset.mark) {
      if (b.getAttribute("aria-pressed") === "true") return;
      patchDoc(card.dataset.doc, { marks: [{ n: +b.dataset.n, mark: b.dataset.mark }] });
    } else if (b.dataset.review) patchDoc(b.dataset.review, { review: checker }, "Lock-out marks confirmed");
    else if (b.dataset.unreview) patchDoc(b.dataset.unreview, { review: false });
    else if (b.dataset.delDoc) {
      const d = plant.docs.find((x) => x.id === b.dataset.delDoc);
      if (!confirm(`Remove ${d?.name || "this document"}?`)) return;
      save(() => api(`/api/onboard/${plant.id}/docs/${b.dataset.delDoc}`, { method: "DELETE" }), "Document removed");
    }
  });
}
async function patchDoc(id, change, okText) {
  const open = new Set($$("#panel details[open]").map((x) => x.closest("[data-doc]").dataset.doc));
  const y = scrollY;
  lastError = null;
  try { setPlant(await api(`/api/onboard/${plant.id}/docs/${id}`, { method: "PATCH", json: change })); if (okText) toast(okText); }
  catch (e) { lastError = e; }
  render();
  for (const d of open) $(`#panel [data-doc="${d}"] details`)?.setAttribute("open", "");
  if (change.marks) $(`#panel [data-doc="${id}"] details`)?.setAttribute("open", "");
  scrollTo({ top: y });
}
async function upload(files, kind) {
  if (!files.length) return;
  lastError = null;
  queue = files.map((f) => ({ name: f.name, state: "busy", text: "Reading…" }));
  render();
  for (const [i, f] of files.entries()) {
    try {
      const r = await api(`/api/onboard/${plant.id}/docs?name=${encodeURIComponent(f.name)}&kind=${kind}`, { method: "POST", body: f });
      plant = r.plant;
      const s = r.doc.sop;
      queue[i] = { name: f.name, state: "ok", text: s ? `${s.id}: ${plural(s.steps.length, "step")}, ${s.steps.filter((x) => x.loto).length} held until lock-out` : "Kept" };
    } catch (e) {
      queue[i] = { name: f.name, state: "err", text: e.message };
    }
    setPlant(plant);
    render();
  }
  setTimeout(() => { queue = queue.filter((x) => x.state === "err"); if (step === "documents") render(); }, 6000);
}

// ---- 5. Jira
let jiraMode = "create", keyState = { key: "", ok: null, message: "" }, keyTimer = 0;
function viewJira() {
  const j = plant.jira, site = config.jira.site ? config.jira.site.replace(/^https?:\/\//, "") : "";
  const top = `${head(5, "A Jira project for work orders", "Each plant gets its own project, so its work orders, boards and reports stay its own. A work order reaches Jira only after Hunar reads it back, the technician says yes, and the supervisor approves it when it needs that.")}${errorBox(lastError)}`;
  const how = `<ol class="ob-flowlist"><li>The technician asks for a work order by voice. Hunar reads it back with the machine’s tag and waits for “haan”.</li><li>Trainee orders, and high-priority work on A-critical machines, wait for the supervisor on Approvals.</li><li>Once raised, the order becomes a Task in <b>${esc(j.key || plant.profile.key)}</b>, labelled <code>hunar</code> and the machine’s tag. A cancel by voice comments on it and closes it.</li></ol>`;
  if (j.mode === "created" || j.mode === "existing") {
    return `${top}<div class="ob-section">
      <div class="ob-jira-key"><b>${esc(j.key)}</b><span class="tag ok">${j.mode === "created" ? "Created" : "Connected"}</span><span class="grow"></span><a class="btn outline sm" href="${esc(j.url)}" target="_blank" rel="noopener">Open in Jira${ico("out")}</a></div>
      <dl class="ob-facts"><div><dt>Project</dt><dd>${esc(j.name)}</dd></div><div><dt>Jira site</dt><dd><code>${esc(site)}</code></dd></div>
        ${j.lead ? `<div><dt>Project lead</dt><dd>${esc(j.lead)}</dd></div>` : ""}<div><dt>Work orders arrive as</dt><dd>${j.has_task ? "Task" : `<span class="tag watch">No Task issue type</span>`}${j.issue_types?.length ? ` <small class="ob-fine">(${esc(j.issue_types.join(", "))})</small>` : ""}</dd></div></dl>
      <h3 class="ob-h3">How work orders arrive</h3>${how}
      ${plant.status === "draft" ? `<p class="ob-fine">Chose the wrong project? <button class="ob-link" type="button" id="jira-reset">Choose again</button>. The project itself stays in Jira.</p>` : ""}
      </div><div class="ob-actions"><span class="grow"></span>${nextLink("live", "Continue to go live")}</div>`;
  }
  if (j.mode === "skipped") {
    return `${top}<div class="ob-section"><div class="ob-note">${ico("info")}<div><b>Skipped for now.</b> Work orders stay in Hunar, on the plant’s Ops screen. You can set Jira up later, even after the plant is live.</div></div>
      ${config.jira.enabled ? '<button class="btn outline ob-add" type="button" id="jira-reset">Set up Jira now</button>' : ""}</div>
      <div class="ob-actions"><span class="grow"></span>${nextLink("live", "Continue to go live")}</div>`;
  }
  if (!config.jira.enabled) {
    return `${top}<div class="ob-section"><div class="ob-note watch">${ico("alert")}<div><b>Jira isn’t connected on this server.</b> The Hunar team connects a Jira Cloud site once (four settings in the server’s .env). Until then, continue without it: work orders stay on the plant’s Ops screen.</div></div>
      <div class="ob-actions"><span class="grow"></span><button class="btn dark-btn" type="button" id="jira-skip">Continue without Jira${ico("arrow")}</button></div></div>`;
  }
  const key = keyState.key || plant.profile.key;
  const line = (st) => st.ok === null ? `<span class="ob-keyline wait">${st.message || "Checking the key…"}</span>` : `<span class="ob-keyline ${st.ok ? "ok" : "bad"}">${ico(st.ok ? "check" : "alert")}${esc(st.message)}</span>`;
  const radio = (m, title, sub) => `<label><input type="radio" name="jmode" value="${m}" ${jiraMode === m ? "checked" : ""}><b>${title}</b><small>${sub}</small></label>`;
  return `${top}<div class="ob-options">
    <div class="ob-option">${radio("create", "Create a new project for this plant", `Recommended. A company-managed Kanban project on <code>${esc(site)}</code>, led by Hunar’s Jira account.`)}
      <form class="ob-opt-body" id="f-jira-create" novalidate>
        <div class="ob-grid2">
          <div class="ob-field"><label for="j-key">Project key</label><input id="j-key" class="mono" maxlength="10" value="${esc(key)}" autocomplete="off" spellcheck="false">${line(keyState)}</div>
          <div class="ob-field"><label for="j-name">Project name</label><input id="j-name" maxlength="80" value="${esc(`${plant.profile.plant} maintenance`.slice(0, 80))}"></div>
        </div>
        <div class="ob-actions"><small>Issues are numbered <code>${esc(key)}-1</code> and up.</small><button class="btn dark-btn" type="submit" id="j-create" ${keyState.ok ? "" : "disabled"}>Create the Jira project${ico("arrow")}</button></div>
      </form></div>
    <div class="ob-option">${radio("existing", "Use a project that already exists", "For a plant that already tracks maintenance in Jira on this site. It needs the Task issue type.")}
      <form class="ob-opt-body" id="f-jira-existing" novalidate>
        <div class="ob-field"><label for="j-existing">Project key</label><input id="j-existing" class="mono" maxlength="10" autocomplete="off" spellcheck="false" placeholder="MAINT"></div>
        <div class="ob-actions"><span class="grow"></span><button class="btn dark-btn" type="submit">Connect the project${ico("arrow")}</button></div>
      </form></div>
    <div class="ob-option">${radio("skip", "Skip for now", "Work orders stay on the plant’s Ops screen. Jira can be added later, even after go-live.")}
      <div class="ob-opt-body"><div class="ob-actions"><span class="grow"></span><button class="btn outline" type="button" id="jira-skip">Skip Jira for now</button></div></div></div>
  </div>
  <div class="ob-section"><h3 class="ob-h3">How work orders arrive</h3>${how}</div>`;
}
function checkKey(key) {
  clearTimeout(keyTimer);
  keyState = { key, ok: null, message: "Checking the key…" };
  keyTimer = setTimeout(async () => {
    try { const r = await api(`/api/onboard/${plant.id}/jira/check?key=${encodeURIComponent(key)}`); if (keyState.key === key) keyState = { key, ok: r.ok, message: r.message }; }
    catch (e) { keyState = { key, ok: false, message: e.message }; }
    if (step === "jira") { const btn = $("#j-create"); const holder = $("#j-key")?.parentElement; if (btn) btn.disabled = !keyState.ok; holder?.querySelector(".ob-keyline")?.replaceWith(Object.assign(document.createElement("span"), { className: `ob-keyline ${keyState.ok ? "ok" : "bad"}`, innerHTML: `${ico(keyState.ok ? "check" : "alert")}${esc(keyState.message)}` })); icons(holder || document); }
  }, 350);
}
function bindJira(panel) {
  $$('input[name="jmode"]', panel).forEach((r) => r.addEventListener("change", () => { jiraMode = r.value; }));
  const key = $("#j-key", panel);
  if (key) {
    if (keyState.key !== (key.value || "") || keyState.ok === null) checkKey(key.value);
    key.addEventListener("input", () => { key.value = key.value.toUpperCase().replace(/[^A-Z0-9]/g, ""); $("#j-create", panel).disabled = true; checkKey(key.value); });
  }
  const ex = $("#j-existing", panel);
  ex?.addEventListener("input", () => { ex.value = ex.value.toUpperCase().replace(/[^A-Z0-9]/g, ""); });
  $("#f-jira-create", panel)?.addEventListener("submit", (e) => {
    e.preventDefault();
    const btn = $("#j-create", panel); btn.disabled = true; btn.innerHTML = '<span class="ob-spin" aria-hidden="true"></span>Creating in Jira…';
    save(() => api(`/api/onboard/${plant.id}/jira`, { method: "POST", json: { mode: "create", key: key.value, name: $("#j-name", panel).value } }), `Jira project ${key.value} created`);
  });
  $("#f-jira-existing", panel)?.addEventListener("submit", (e) => {
    e.preventDefault();
    save(() => api(`/api/onboard/${plant.id}/jira`, { method: "POST", json: { mode: "existing", key: ex.value } }), `Connected to ${ex.value}`);
  });
  $("#jira-skip", panel)?.addEventListener("click", () => save(() => api(`/api/onboard/${plant.id}/jira`, { method: "POST", json: { mode: "skip" } }), "Jira skipped for now", "live"));
  $("#jira-reset", panel)?.addEventListener("click", () => { keyState = { key: "", ok: null, message: "" }; save(() => api(`/api/onboard/${plant.id}/jira`, { method: "POST", json: { mode: "reset" } })); });
}

// ---- 6. go live
function viewLive() {
  const live = plant.status === "live", checks = plant.readiness;
  const req = checks.filter((c) => c.required), rec = checks.filter((c) => !c.required);
  const row = (c) => `<li class="${c.ok ? "ok" : c.required ? "no" : "warn"}"><span class="ic">${ico(c.ok ? "check" : c.required ? "x" : "alert")}</span>
      <div><b>${esc(c.label)}${c.required ? "" : '<span class="opt">Recommended</span>'}</b><small>${esc(c.detail)}</small></div>
      ${c.ok ? "" : `<a class="btn outline sm" href="#/${plant.id}/${c.step}">Fix</a>`}</li>`;
  const origin = location.origin;
  const card = (href, title, text) => `<a class="ob-linkcard" href="${esc(href)}" target="_blank" rel="noopener"><b>${title}${ico("out")}</b><small>${text}</small><code>${esc(origin + href)}</code></a>`;
  const jira = plant.jira.mode === "created" || plant.jira.mode === "existing";
  const success = live ? `<div class="ob-live">
      <span class="eyebrow"><span class="dot live" aria-hidden="true"></span>Live since ${new Date(plant.live_at * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</span>
      <h3>Hunar is live at ${esc(plant.profile.plant)}.</h3>
      <p>The plant runs on its own copy of Hunar, with the same tools, lock-out gate, roles and approvals as the sample plant. Its technicians pick their name under “Speaking as” and press Start shift.</p>
      <div class="ob-links">
        ${card(plant.links.floor, "Floor", "For technicians, on a phone with headphones.")}
        ${card(plant.links.approvals, "Approvals", "For the senior and the supervisor.")}
        ${card(plant.links.ops, "Ops", "Work orders and the plant’s numbers.")}
      </div>
      <div class="cta-row" style="margin-top:0"><button class="btn light sm" type="button" id="copy-floor">Copy the Floor link</button>${jira ? `<a class="btn ghost-dark sm" href="${esc(plant.jira.url)}" target="_blank" rel="noopener">Jira ${esc(plant.jira.key)}${ico("out")}</a>` : ""}</div>
      <h3 class="ob-h3" style="font-size:16px">What happens next</h3>
      <ol class="ob-flowlist">
        <li>Share the Floor link with the technicians. Each one picks their own name, so their role’s limits apply.</li>
        <li>${esc(seniorName())} opens Approvals, approves what technicians find, and records each tip in their own voice.</li>
        <li>${jira ? `Work orders arrive in Jira <b>${esc(plant.jira.key)}</b> after the read-back and the technician’s yes.` : "Work orders show on the plant’s Ops screen. Jira can be added on step 5 at any time."}</li>
      </ol>
      <p class="ob-fine">Changed something since going live? Publish it below. The plant’s work orders, findings and numbers are kept.</p>
    </div>` : "";
  return `${head(6, live ? "Live" : "Go live", live ? "The plant is live. Edits on any step reach the floor when you publish them." : "Every required check must pass. Recommended ones are worth doing, but they don’t block going live.")}
    ${errorBox(lastError)}
    ${success}
    <div class="ob-section"><h3>Readiness</h3><ul class="ob-checks">${req.map(row).join("")}${rec.map(row).join("")}</ul></div>
    <div class="ob-actions"><small class="ob-fine">Prototype note: this server keeps the plant’s data on its own disk, so a redeploy of the server starts it fresh.</small>
      <button class="btn dark-btn lg" type="button" id="go-live" ${plant.ready ? "" : "disabled"}>${live ? "Publish changes" : "Go live"}${ico("arrow")}</button></div>`;
}
const seniorName = () => { const s = plant.people.find((p) => p.role === "senior"); return s ? s.name + (s.honorific || "") : "The senior"; };
function bindLive(panel) {
  $("#go-live", panel)?.addEventListener("click", (e) => {
    const was = plant.status;
    e.currentTarget.disabled = true;
    save(() => api(`/api/onboard/${plant.id}/live`, { method: "POST" }), was === "live" ? "Changes published to the floor" : `${plant.profile.plant} is live`);
  });
  $("#copy-floor", panel)?.addEventListener("click", async (e) => {
    try { await navigator.clipboard.writeText(location.origin + plant.links.floor); e.target.textContent = "Copied"; }
    catch { toast(location.origin + plant.links.floor); }
  });
}

// ---------------------------------------------------------------- start

icons();
(async () => {
  try { config = await api("/api/onboard/config"); }
  catch (e) { toast(e.message, "bad"); }
  route();
})();
