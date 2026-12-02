// Agent activity: what Hunar is doing, step by step, as it happens.
// Each question gets a group. Each tool call shows up the moment Gemini makes it ("Searching the makers' manuals…"),
// then turns into what came back: the Agent Search chunks and the SOP steps they map to, manual pages, web sources,
// the code checks that passed or refused, the Jira issue. Lock-out text never reaches this panel: the server masks it.

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sec = (ms) => (ms == null ? "" : ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`);
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const words = (s) => (s?.withheld_words?.length ? ` <span class="ai-sub">(${s.withheld_words.map((w) => `“${esc(w)}”`).join(", ")})</span>` : "");

const P = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5Z"/><path d="m3 13 9 5 9-5"/>',
  book: '<path d="M4 19V5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2Zm0 0a2 2 0 0 0 2 2h13"/><path d="M8 7h7"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9s1.3-6.4 3.8-9Z"/>',
  shield: '<path d="M12 3 5 6v6c0 4.4 3 7.6 7 9 4-1.4 7-4.6 7-9V6Z"/><path d="m9 12 2 2 4-4"/>',
  shieldx: '<path d="M12 3 5 6v6c0 4.4 3 7.6 7 9 4-1.4 7-4.6 7-9V6Z"/><path d="m10 10 4 4m0-4-4 4"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  ticket: '<path d="M3 8a2 2 0 0 0 2-2h14a2 2 0 0 0 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 0-2 2H5a2 2 0 0 0-2-2v-2a2 2 0 0 0 0-4Z"/><path d="M13 6v12" stroke-dasharray="2 2"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10 21a2 2 0 0 0 4 0"/>',
  box: '<path d="M21 8 12 3 3 8v8l9 5 9-5Z"/><path d="m3 8 9 5 9-5M12 13v8"/>',
  tag: '<path d="M3 12V4h8l10 10-8 8Z"/><circle cx="7.5" cy="7.5" r="1.3"/>',
  pen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  alert: '<path d="M12 3 2 20h20Z"/><path d="M12 10v4M12 17v.5"/>',
  list: '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8"/>',
};
const icon = (k) => `<svg class="ai-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[k] || P.spark}</svg>`;
const GATE = '<span class="ai-gate" title="Decided by code, not by the model">code check</span>';

const ICON = {
  research: "search", search_sop: "search", search_know_how: "search", search_history: "list", lookup_asset: "tag",
  search_manual: "book", search_web: "globe", cite: "shield", check_spares: "box", get_steps: "list",
  confirm_isolation: "lock", draft_work_order: "ticket", confirm_work_order: "ticket", cancel_work_order: "ticket",
  escalate_to_senior: "bell", capture_learning: "pen",
};

let ctx = () => ({});
const ui = { list: null, group: null, rows: new Map(), orders: new Map(), timer: null };

export function initActivity(listEl, getContext) {
  ui.list = listEl;
  ctx = getContext;
  ui.list.addEventListener("click", (e) => {
    const b = e.target.closest(".ai-more-btn");
    if (!b) return;
    const box = b.nextElementSibling;
    const open = box.hidden;
    box.hidden = !open;
    b.setAttribute("aria-expanded", String(open));
  });
}

function senior() { const s = ctx().plant?.senior; return s ? `${s.name}${s.honorific || ""}` : "the senior"; }
function supervisor() { return ctx().plant?.supervisor?.name || "the supervisor"; }

// ---- groups: one per question ----
function newGroup() {
  if (ui.group) ui.group.el.classList.add("past");
  ui.list.querySelector(".ai-empty")?.remove();
  const el = document.createElement("li");
  el.className = "ai-group";
  el.innerHTML = `<div class="ai-q"><span class="ai-q-text">…</span><span class="ai-q-meta"></span></div><ol class="ai-steps"></ol>`;
  ui.list.prepend(el);
  ui.list.scrollTop = 0;
  ui.group = { el, steps: el.querySelector(".ai-steps"), heard: "", t0: performance.now(), first: null, answer: null, n: 0 };
  while (ui.list.children.length > 8) ui.list.lastElementChild.remove();
  return ui.group;
}
function group() { return ui.group || newGroup(); }
// keep the newest step in view inside the panel (not the page): in the demo frame the panel is short
function reveal(li) {
  const box = ui.list, b = box.getBoundingClientRect(), r = li.getBoundingClientRect();
  if (r.bottom > b.bottom) box.scrollTop += r.bottom - b.bottom + 6;
  else if (r.top < b.top) box.scrollTop -= b.top - r.top + 6;
}
function groupMeta() {
  const g = ui.group;
  if (!g) return;
  const bits = [];
  if (g.first != null) bits.push(`first word ${sec(g.first)}`);
  if (g.answer != null) bits.push(`cited answer ${sec(g.answer)}`);
  if (g.n) bits.push(plural(g.n, "step"));
  g.el.querySelector(".ai-q-meta").textContent = bits.join(" · ");
}

// ---- rows ----
function row(id, kind) {
  const g = group();
  const li = document.createElement("li");
  li.className = `ai-step running ${kind || ""}`;
  li.innerHTML = `<div class="ai-dot"></div><div class="ai-body"><div class="ai-line"><span class="ai-title"></span><span class="ai-ms"></span></div><div class="ai-detail"></div></div>`;
  g.steps.append(li);
  g.n += 1; groupMeta();
  if (id) ui.rows.set(id, { el: li, t0: performance.now() });
  tick();
  return li;
}
function fill(li, { ic, title, cls = "", lines = [], more = null, moreLabel = "", ms = null }) {
  li.className = `ai-step ${cls}`;
  li.querySelector(".ai-dot").innerHTML = icon(ic);
  li.querySelector(".ai-title").innerHTML = title;
  li.querySelector(".ai-ms").textContent = sec(ms);
  li.querySelector(".ai-detail").innerHTML = lines.filter(Boolean).map((l) => `<p>${l}</p>`).join("")
    + (more ? `<button class="ai-more-btn" type="button" aria-expanded="false">${moreLabel}</button><div class="ai-more" hidden>${more}</div>` : "");
  if (li.parentElement?.parentElement === ui.group?.el) reveal(li);
}
// running rows show a live timer
function tick() {
  if (ui.timer) return;
  ui.timer = setInterval(() => {
    let any = false;
    for (const { el, t0 } of ui.rows.values()) {
      if (!el.classList.contains("running")) continue;
      any = true;
      el.querySelector(".ai-ms").textContent = sec(performance.now() - t0);
    }
    if (!any) { clearInterval(ui.timer); ui.timer = null; }
  }, 100);
}

// ---- what each tool is doing, in words ----
function starting(name, a) {
  const tag = a.asset_tag || a.tag || "";
  const t = {
    research: [`Searching the plant's knowledge${tag ? ` for ${esc(tag)}` : ""}`, "SOPs in Agent Search · approved tips · past work orders"],
    lookup_asset: [`Checking ${esc(tag)} in the asset register`],
    search_sop: ["Searching the SOPs"],
    search_know_how: ["Searching approved tips"],
    search_history: [`Reading ${esc(tag)}'s past work orders`],
    search_manual: ["Searching the makers' manuals", "Agent Search over the pump and seal manuals"],
    search_web: ["Searching the web", "Gemini with Google Search · last resort"],
    cite: ["Checking the sources before answering"],
    check_spares: [`Checking the store for “${esc(a.query || "")}”`],
    get_steps: [`Opening ${esc((a.sop_id || "").split("#")[0])}`],
    confirm_isolation: [`Verifying the lock-out on ${esc(tag)}`, "in the technician's own words"],
    draft_work_order: [`Drafting a work order for ${esc(tag)}`],
    confirm_work_order: [ctx().jira?.enabled ? "Raising the work order in Jira" : "Raising the work order"],
    cancel_work_order: ["Cancelling the work order"],
    escalate_to_senior: [`Alerting ${esc(senior())}`],
    capture_learning: [`Saving the finding for ${esc(senior())}`],
  }[name] || [esc(name.replaceAll("_", " "))];
  return { ic: ICON[name], title: `${t[0]}<span class="ai-ellipsis">…</span>`, cls: "running", lines: t[1] ? [esc(t[1])] : [] };
}

function citeLabel(id) {
  if (/#\d+$/.test(id)) return `SOP step ${id.split("#")[1]}`;
  if (id.startsWith("K-")) return `${senior()}'s tip`;
  if (id.startsWith("MAN-") || id.startsWith("REF-")) return `${id.replace(/-p(\d+)$/, " · p.$1")}`;
  if (id.startsWith("WEB-")) return "web, unverified";
  return id;
}

function chunkTable(s) {
  const rows = (s.previews || []).map((c) => `<li><span class="ai-rank">${c.rank}</span><div><b>${esc(c.sop || c.file)}</b>${c.steps?.length ? ` · steps ${c.steps.join(", ")}` : ""}${c.sop ? "" : ' · <i>not a plant SOP, ignored</i>'}
      <p>${c.withheld ? '<i class="ai-held">Holds lock-out text: hidden until isolated.</i>' : esc(c.snippet || "")}</p></div></li>`).join("");
  return `${s.query ? `<p class="ai-query">Query sent: “${esc(s.query)}”</p>` : ""}<ol class="ai-chunks">${rows}</ol>`;
}

function searchLine(s, steps) {
  if (!s) return null;
  if (s.source === "agent_search") {
    const docs = (s.docs || []).map((d) => `<span class="ai-chip">${esc(d)}</span>`).join(" ");
    return `<b>Agent Search</b> · ${plural(s.chunks ?? 0, "chunk")} ${docs ? `from ${docs} ` : ""}→ ${plural(steps, "SOP step")} <span class="ai-sub">${sec(s.ms)}</span>`;
  }
  if (s.fallback) return `Agent Search ${s.fallback === "no matching steps" ? "found no matching step" : `didn't answer (${esc(s.fallback)})`} → local word match`;
  return `SOP word match → ${plural(steps, "step")}`;
}

function finished(m) {
  const r = m.result || {}, a = m.args || {}, s = m.search, ok = r.ok !== false;
  const tag = a.asset_tag || a.tag || "";
  const base = { ic: ICON[m.name], ms: m.ms };
  if (!ok) {
    const refused = { ...base, ic: "shieldx", cls: "blocked", lines: [`${GATE} ${esc(r.error || "refused")}`] };
    switch (m.name) {
      case "cite": return { ...refused, title: "Citation refused" };
      case "confirm_isolation": return { ...refused, ic: "lock", title: "Lock-out not accepted" };
      case "confirm_work_order": return { ...refused, title: "Not raised yet" };
      case "draft_work_order": return r.duplicate_of
        ? { ...base, cls: "gate", ic: "shield", title: `${esc(r.duplicate_of)} is already open: no duplicate`, lines: [`${GATE} ${esc(r.existing_problem || "")}`] }
        : { ...refused, title: "Draft refused" };
      case "search_manual": case "search_web":
        if (s?.fallback) return { ...base, cls: "warn", title: m.name === "search_web" ? "The web search didn't answer" : "The manuals didn't answer", lines: [`${esc(s.fallback)} after ${sec(s.ms)} · escalating instead`] };
        return { ...refused, title: "Held back: the plant's own sources come first" };
      case "capture_learning": return { ...refused, title: "Finding not saved" };
      default: return { ...refused, title: r.permission ? "Not allowed for this role" : (/no asset/.test(r.error || "") ? `“${esc(tag)}” isn't in the register` : "Refused") };
    }
  }
  switch (m.name) {
    case "research": case "search_sop": {
      const steps = (r.sop_steps || r.results || []), held = steps.filter((x) => x.requires_isolation).length;
      const tips = r.approved_tips || [], past = r.past_work_orders || [];
      const lines = [searchLine(s, steps.length)];
      if (held) lines.push(`${GATE} ${plural(held, "step")} held back until ${esc(tag || "the equipment")} is locked out`);
      if (m.name === "research" && tag) {
        lines.push(`${esc(senior())}'s approved tips · ${tips.length ? tips.map((k) => `<span class="ai-chip">${esc(k.id)}</span>`).join(" ") : "none"}`);
        lines.push(`Past work orders · ${past.length ? past.map((h) => `<span class="ai-chip">${esc(h.key)}</span>`).join(" ") : "none"}`);
      }
      const more = s?.previews?.length ? chunkTable(s) : null;
      return { ...base, title: m.name === "research" ? `Searched the plant's knowledge${tag ? ` for ${esc(tag)}` : ""}` : "Searched the SOPs",
               lines, more, moreLabel: `See the ${plural(s?.chunks ?? s?.previews?.length ?? 0, "chunk")} Agent Search returned` };
    }
    case "search_manual": {
      const res = r.results || [];
      if (!res.length) return { ...base, cls: "warn", title: "No maker's manual covers this", lines: [s?.skipped ? `${plural(s.skipped, "result")} for other equipment or outside the approved library skipped` : null, s?.web ? "so the web was searched alongside" : null] };
      const held = res.filter((x) => x.requires_isolation).length;
      return { ...base, title: `Found ${plural(res.length, "passage")} in the makers' manuals`,
        lines: [res.map((x) => `<span class="ai-chip" title="${esc(x.manual)}">${esc(x.id.replace(/^(MAN|REF)-/, "").replace(/-p\d+$/, ""))} · p.${esc(x.page)}</span>`).join(" "),
                held ? `${GATE} hands-on sentences held back until lock-out${words(s)}` : null,
                s?.skipped ? `${GATE} ${plural(s.skipped, "result")} for other equipment skipped` : null,
                '<span class="ai-sub">general guidance, not a plant SOP</span>'],
        more: res.map((x) => `<blockquote>${x.text ? esc(x.text) : "<i>All hands-on: hidden until isolated.</i>"}<cite>${esc(x.manual)}, page ${esc(x.page)}</cite></blockquote>`).join(""),
        moreLabel: "Read the passages" };
    }
    case "search_web": {
      if (s?.cached) return { ...base, cls: "web", title: "Already searched the web for this question", lines: ["same answer, no second search"] };
      const res = r.results || [], sites = s?.sites || [];
      const chips = sites.slice(0, 6).map((x) => `<a class="ai-chip link" href="${esc(x.uri)}" target="_blank" rel="noopener">${esc(x.domain || x.title)}</a>`).join(" ");
      const queries = (s?.queries || []).map((q) => `“${esc(q)}”`).join(", ");
      const g = s?.rendered ? `<iframe class="ai-gsearch" title="Google Search suggestions" sandbox="allow-popups allow-popups-to-escape-sandbox" srcdoc="${esc(s.rendered)}"></iframe>` : "";
      if (!res.length) return { ...base, cls: "warn", title: "The web had no clear, sourced answer", lines: [queries ? `Google Search · ${queries}` : null], more: g || null, moreLabel: "Google Search suggestions" };
      return { ...base, cls: "web", title: "Searched the web",
        lines: [queries ? `<b>Google Search</b> · ${queries}` : null,
                chips ? `${plural(sites.length, "source")} · ${chips}` : null,
                `${GATE} only sentences backed by a page · marked unverified`,
                s?.withheld ? `${GATE} hands-on advice held back${words(s)}` : null, g || null],
        more: res.map((x) => `<blockquote>${x.text ? esc(x.text) : "<i>All hands-on: not passed on.</i>"}<cite>the web, unverified</cite></blockquote>`).join(""),
        moreLabel: "Read what was passed to Hunar" };
    }
    case "cite": {
      const ids = r.cited || [];
      return { ...base, ic: "shield", cls: "gate", title: "Sources checked",
        lines: [`${GATE} ${plural(ids.length, "source")}, all found for this question`, ids.map((i) => `<span class="ai-chip">${esc(citeLabel(i))}</span>`).join(" "),
                r.senior ? `${GATE} not approved for this plant: ${esc(r.senior.split(":")[0])}` : null] };
    }
    case "lookup_asset": return { ...base, title: `${esc(r.tag)} · ${esc(r.name)}`, lines: [esc(r.area || "")] };
    case "search_know_how": return { ...base, title: `${plural((r.results || []).length, "approved tip")}` };
    case "search_history": return { ...base, title: `${plural((r.past_work_orders || []).length, "past work order")}`, lines: [(r.past_work_orders || []).map((h) => `<span class="ai-chip">${esc(h.key)}</span>`).join(" ")] };
    case "check_spares": {
      const res = r.results || [];
      return { ...base, title: res.length ? "Checked the store" : "No matching part in the store",
        lines: res.map((p) => `<span class="ai-chip">${esc(p.code)}</span> ${esc(p.part)} · <b>${esc(p.qty)}</b> in ${esc(p.location)}`) };
    }
    case "get_steps": {
      const n = (r.steps || []).length;
      return { ...base, title: `Opened ${esc(r.sop)}`, lines: [`${plural(n, "step")} shown`, r.withheld ? `${GATE} ${esc(r.withheld.split(".")[0])}` : null] };
    }
    case "confirm_isolation": return { ...base, cls: "gate ok", title: `${esc(r.asset)} isolated · ${esc(r.proof || "lock")} ${esc(r.lock)}`, lines: [`${GATE} ${esc(r.proof || "lock")} number heard in the technician's own words`] };
    case "draft_work_order": return { ...base, title: `Drafted a work order for ${esc(tag)}`, lines: [esc(r.readback || ""), "Read back aloud · waiting for a spoken yes", r.after_yes ? `Goes to ${esc(supervisor())} after the yes` : null] };
    case "confirm_work_order": {
      if (r.status === "pending_approval") return { ...base, title: `${esc(r.key)} sent to ${esc(supervisor())} for approval`, lines: [`${GATE} spoken yes heard after the read-back`, esc(r.note || "")] };
      const jira = r.jira && r.jira !== "pending" ? `<span class="ai-jira">${icon("ticket")} Created in Jira as <b>${esc(r.jira)}</b></span>` : r.jira === "pending" ? "Jira hasn't answered yet: it will be sent again" : null;
      return { ...base, cls: "ok", title: `Raised ${esc(r.key)}`, lines: [`${GATE} spoken yes heard after the read-back`, jira] };
    }
    case "cancel_work_order": return { ...base, title: `Cancelled ${esc(r.key)}` };
    case "escalate_to_senior": return { ...base, cls: "alert", title: `Alerted ${esc(senior())}`, lines: [esc(a.reason || "")] };
    case "capture_learning": return { ...base, title: `Saved for ${esc(senior())}'s approval`, lines: [`${GATE} quote matched the technician's own words`] };
    default: return { ...base, title: esc(m.name.replaceAll("_", " ")) };
  }
}

// ---- events from the bridge ----
export function activity(m) {
  if (!ui.list) return;
  switch (m.t) {
    case "in": {
      const g = group();
      g.heard += m.text;
      g.el.querySelector(".ai-q-text").textContent = `“${g.heard.trim()}”`;
      break;
    }
    case "tool_start": fill(row(m.id, "running"), starting(m.name, m.args || {})); break;
    case "tool": {
      const known = m.id && ui.rows.get(m.id);
      const li = known ? known.el : row(null);
      fill(li, finished(m));
      // no maker's manual for this equipment: the web search ran in the same call, shown as its own step
      if (m.name === "search_manual" && m.search?.web) {
        const w = m.search.web;
        fill(row(null), finished({ name: "search_web", args: m.args, ms: w.ms, search: w,
          result: w.fallback ? { ok: false, error: m.result.note } : { ok: true, results: m.result.web_results || [] } }));
      }
      if (m.name === "confirm_work_order" && m.args?.work_order_id) ui.orders.set(m.args.work_order_id, li);
      break;
    }
    case "work_order": {  // Jira answered after the tool returned: add the link to the step that raised it
      const li = ui.orders.get(m.order.id);
      if (li && m.order.jira_url && !li.querySelector(".ai-jira a")) {
        const p = document.createElement("p");
        p.innerHTML = `<span class="ai-jira">${icon("ticket")} <a href="${esc(m.order.jira_url)}" target="_blank" rel="noopener">Open ${esc(m.order.jira_key)} in Jira ↗</a></span>`;
        li.querySelector(".ai-detail").append(p);
      }
      break;
    }
    case "danger":
      fill(row(null), { ic: "alert", cls: "danger", title: m.word ? `Danger words heard: “${esc(m.word)}”` : "Danger reported",
        lines: [`${m.by === "model" ? "Hunar" : GATE} stop order sent · ${esc(senior())} and ${esc(supervisor())} alerted`] });
      break;
    case "uncited": fill(row(null), { ic: "shieldx", cls: "blocked", title: "An answer had no source", lines: [`${GATE} flagged on screen and logged`] }); break;
    case "nudge": fill(row(null), { ic: "spark", cls: "gate", title: "Hunar said it would check, then stopped", lines: [`${GATE} told it to carry on`] }); break;
    case "latency": group().first = m.ms; groupMeta(); break;
    case "grounded_latency": group().answer = m.ms; groupMeta(); break;
    case "interrupted": ui.group?.el.classList.add("interrupted"); break;
  }
}

// A new question starts: the floor calls this when the technician speaks after Hunar finished.
export function activityQuestion() { if (ui.list) newGroup(); }
