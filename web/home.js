// The home page’s motion and interaction. Plain ES module, no build step. Nothing here calls Gemini: the story, the
// pipeline and the lock-out tester are pre-written from the real code paths (the tester’s results come from running
// gates.confirms_isolation on these exact sentences). Each animation runs only while its part of the page is on
// screen; with prefers-reduced-motion every part shows its final state and nothing moves.

const root = document.documentElement;
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
if (reduced) root.classList.add("no-anim");

function whenVisible(el, fn, margin = "0px") {
  if (!el) return;
  new IntersectionObserver(([e]) => fn(e.isIntersecting), { rootMargin: margin }).observe(el);
}

// ---------------------------------------------------------------- icons (stroke icons, 24px grid)
const ICONS = {
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  chev: '<path d="m9 6 6 6-6 6"/>',
  play: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor" stroke="none"/>',
  pause: '<rect x="7" y="5" width="3.5" height="14" rx="1" fill="currentColor" stroke="none"/><rect x="13.5" y="5" width="3.5" height="14" rx="1" fill="currentColor" stroke="none"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  doc: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
  wrench: '<path d="M14.5 6.5a4 4 0 0 0 5 5l-8.5 8.5a2.1 2.1 0 0 1-3-3z"/><path d="M14.5 6.5 17 4l3 3-2.5 2.5"/>',
  alert: '<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5M12 17.2v.3"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  minus: '<path d="M6 12h12"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  users: '<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 5a3.5 3.5 0 0 1 0 7M18 14.5a6.5 6.5 0 0 1 3.5 5.5"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
  ear: '<path d="M6.5 9a5.5 5.5 0 0 1 11 0c0 4-4 4.5-4 8a3 3 0 0 1-6 0"/><path d="M14.5 9a2.5 2.5 0 0 0-5 0"/>',
  spark: '<path d="M12 3c.6 4.6 3.4 7.4 8 8-4.6.6-7.4 3.4-8 8-.6-4.6-3.4-7.4-8-8 4.6-.6 7.4-3.4 8-8z"/>',
  shield: '<path d="M12 3 4.5 6v5.5c0 4.6 3.1 8.2 7.5 9.5 4.4-1.3 7.5-4.9 7.5-9.5V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
  volume: '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2.2 2.2 0 0 0 4 0"/>',
  headphones: '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3.5" y="14" width="4" height="6.5" rx="1.5"/><rect x="16.5" y="14" width="4" height="6.5" rx="1.5"/>',
  globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.6 5.4 3.6 8.5s-1.1 5.9-3.6 8.5c-2.5-2.6-3.6-5.4-3.6-8.5S9.5 6.1 12 3.5z"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  pencil: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
  ticket: '<path d="M4 7.5A1.5 1.5 0 0 1 5.5 6h13A1.5 1.5 0 0 1 20 7.5V10a2 2 0 0 0 0 4v2.5a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 16.5V14a2 2 0 0 0 0-4z"/><path d="M14 6v12" stroke-dasharray="2 2"/>',
  phone: '<rect x="7" y="3" width="10" height="18" rx="2.2"/><path d="M11 18h2"/>',
};
function icons(scope = document) {
  for (const el of scope.querySelectorAll("i[data-i]")) {
    if (el.firstChild) continue;
    const d = ICONS[el.dataset.i];
    if (d) el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  }
}
icons();
const ico = (name) => `<i data-i="${name}"></i>`;

// ---------------------------------------------------------------- header, reveals and the sun: one update per frame
// A fast scroll fires many scroll events per frame. They only ask for a frame; the frame reads scrollY and compares it
// with geometry measured once (and again when the page changes size), so scrolling never forces a layout.
const nav = $("#nav");
const progress = $("#progress");
const themed = $$("[data-theme]").filter((el) => el !== nav);
const links = $$(".nav-links a");
const unseen = new Set($$("[data-reveal]"));  // not shown yet
const sun = reduced ? null : $("#sun"), dawnSec = $("#knowhow");
let geo = null, queued = false, lastY = -1;
function measure() {
  const y = scrollY, top = (el) => el.getBoundingClientRect().top + y;
  geo = {
    max: root.scrollHeight - innerHeight,
    themed: themed.map((el) => { const r = el.getBoundingClientRect(); return [r.top + y, r.bottom + y, el.dataset.theme]; }),
    links: links.map((a) => { const el = a.hash && a.pathname === location.pathname ? $(a.hash) : null; return el ? top(el) : Infinity; }),
    reveal: [...unseen].map((el) => [el, top(el)]),
    dawn: dawnSec ? [top(dawnSec), dawnSec.offsetHeight] : null,
  };
}
function reveal(el) {
  unseen.delete(el);
  el.classList.add("in");
  el.querySelectorAll("[data-count]").forEach(countUp);
}
function frame() {
  queued = false;
  if (!geo) measure();
  const y = scrollY, h = innerHeight;
  nav.classList.toggle("scrolled", y > 8);
  const under = geo.themed.find(([t, b]) => t <= y + 32 && b > y + 32);
  nav.classList.toggle("light", under?.[2] === "light");
  progress.style.transform = `scaleX(${geo.max > 0 ? Math.min(1, y / geo.max) : 0})`;
  let cur = -1;
  geo.links.forEach((t, i) => { if (t - y <= 120) cur = i; });
  links.forEach((a, i) => a.classList.toggle("on", i === cur));
  // Reveal what is on screen, and everything above it: a flick that jumps past a block must not leave it blank.
  if (unseen.size) geo.reveal = geo.reveal.filter(([el, t]) => (t < y + h * 0.92 ? (reveal(el), false) : true));
  if (sun && geo.dawn && y !== lastY) {
    const [t, hh] = geo.dawn, k = Math.min(1, Math.max(0, (h - (t - y)) / (h + hh * 0.5)));
    sun.style.transform = `translate3d(0, ${Math.round(220 - k * 300)}px, 0)`;
  }
  lastY = y;
}
const onScroll = () => { if (!queued) { queued = true; requestAnimationFrame(frame); } };
const remeasure = () => { geo = null; onScroll(); };
addEventListener("scroll", onScroll, { passive: true });
addEventListener("resize", remeasure);
new ResizeObserver(remeasure).observe(document.body);
document.fonts?.ready.then(remeasure);
onScroll();

const clock = $("#clock"), ckT = $("#ck-t"), ckLabel = $("#ck-label");
let shown = ckT.textContent;
function setClock(t) {
  if (!t || t === shown) return;
  shown = t;
  const h = parseInt(t, 10);
  const day = h >= 6 && h < 20;
  clock.classList.toggle("day", day);
  ckLabel.textContent = day ? "Day shift" : "Night shift";
  if (reduced || !ckT.animate) { ckT.textContent = t; return; }
  ckT.animate([{ transform: "translateY(0)", opacity: 1 }, { transform: "translateY(-70%)", opacity: 0, offset: .45 },
    { transform: "translateY(70%)", opacity: 0, offset: .55 }, { transform: "none", opacity: 1 }], { duration: 360, easing: "cubic-bezier(.16, 1, .3, 1)" });
  setTimeout(() => { ckT.textContent = t; }, 160);
}
const clockIO = new IntersectionObserver((entries) => {
  for (const e of entries) if (e.isIntersecting) setClock(e.target.dataset.time);
}, { rootMargin: "-45% 0px -54% 0px" });
$$("main > section[data-time], footer[data-time], .ch[data-time]").forEach((el) => clockIO.observe(el));

// ---------------------------------------------------------------- the headline: words rise, one phrase rotates
function splitHeadline() {
  const h = $("[data-split]");
  if (!h) return;
  h.setAttribute("aria-label", h.textContent.replace(/\s+/g, " ").trim());
  let k = 0;
  const walk = (node) => {
    for (const child of [...node.childNodes]) {
      if (child.nodeType === 3) {
        const frag = document.createDocumentFragment();
        for (const part of child.textContent.split(/(\s+)/)) {
          if (!part) continue;
          if (/^\s+$/.test(part)) { frag.append(part); continue; }
          const w = document.createElement("span");
          w.className = "w"; w.textContent = part; w.style.setProperty("--d", `${(k++ * 0.06).toFixed(2)}s`);
          frag.append(w);
        }
        child.replaceWith(frag);
      } else if (child.classList?.contains("rot")) {
        child.classList.add("w"); child.style.setProperty("--d", `${(k++ * 0.06).toFixed(2)}s`);
      } else if (child.nodeType === 1) {
        walk(child);
      }
    }
  };
  walk(h);
  $$(".w", h).forEach((w) => w.setAttribute("aria-hidden", "true"));
  requestAnimationFrame(() => requestAnimationFrame(() => h.classList.add("in")));
  rotate($(".rot", h));
}
function rotate(box) {
  if (!box || reduced) return;
  const words = box.dataset.words.split("|");
  const chips = { Hinglish: $('.langs [data-l="0"]'), Tamil: $('.langs [data-l="3"]') };
  // every phrase is in the box from the start, stacked in one grid cell (home.css .rot): a swap only toggles classes,
  // so the box keeps the longest phrase's width and nothing on the line moves
  const spans = words.map((w, n) => Object.assign(document.createElement("span"), { className: n ? "rot-w" : "rot-w on", textContent: w }));
  box.replaceChildren(...spans);
  box.classList.add("cycling");
  let i = 0, visible = true;
  whenVisible(box, (v) => { visible = v; });
  setInterval(() => {
    if (!visible || document.hidden || heroPaused) return;
    const cur = spans[i];
    i = (i + 1) % words.length;
    const next = spans[i];
    cur.classList.replace("on", "out");
    next.classList.remove("out");
    next.classList.add("on");
    setTimeout(() => { if (!cur.classList.contains("on")) cur.classList.remove("out"); }, 700);  // back below, unseen
    Object.entries(chips).forEach(([k, el]) => el?.classList.toggle("on", words[i].includes(k)));
  }, 2800);
}
splitHeadline();

// ---------------------------------------------------------------- reveal on scroll and count-ups
function countUp(el) {
  const to = parseFloat(el.dataset.count), dec = +el.dataset.dec || 0;
  const fmt = (v) => (dec ? v.toFixed(dec) : Math.round(v).toLocaleString("en-US"));
  if (reduced) { el.textContent = fmt(to); return; }
  const t0 = performance.now(), ms = 1400;
  const tick = (t) => {
    const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 4);
    el.textContent = fmt(to * e);
    if (k < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
root.classList.add("ready");

// Off-screen parts of the page pause their CSS animations (home.css: .idle), so a scroll only composites what shows.
const idleIO = new IntersectionObserver((entries) => {
  for (const e of entries) e.target.classList.toggle("idle", !e.isIntersecting);
}, { rootMargin: "120px 0px" });
$$("main > section, .ch-visual").forEach((el) => idleIO.observe(el));

// ---------------------------------------------------------------- hero scenes
const SCENE_MS = 9000, STEP_MS = 900;
const scenes = $$(".hscene");
const tabs = $$(".scenes-nav [role=\"tab\"]");
const heroPause = $("#hero-pause");
let heroPaused = reduced;
let heroWaves = null;
const navBar = $(".scenes-nav");
const FLOATS = {
  ask: [["ok", "check", "Citation checked", "every id came from this search"], ["urgent", "alert", "Danger words stop the job", "“spark”, “dhuan”, “current laga”"]],
  loto: [["watch", "lock", "Step text withheld", "until lock-out is confirmed"], ["ok", "check", "Lock 47, in his words", "with a failed try-start"]],
  order: [["ok", "check", "Read back, then haan", "no “nahi”, no “ruko”"], ["watch", "users", "Routed to Meena", "high priority on A-critical P-101"]],
};
let idx = 0, sceneTimer = null, stepTimers = [], startedAt = 0, remaining = SCENE_MS;
const holds = new Set();  // "hover", "focus", "away": any one holds the scenes where they are
navBar?.style.setProperty("--scene-ms", `${SCENE_MS}ms`);
function playSteps(scene) {
  stepTimers.forEach(clearTimeout); stepTimers = [];
  const steps = $$("[data-step]", scene);
  steps.forEach((s) => { s.classList.remove("on"); $$(".tool", s).forEach((t) => t.classList.remove("done")); });
  if (reduced) { steps.forEach((s) => { s.classList.add("on"); $$(".tool", s).forEach((t) => t.classList.add("done")); }); return; }
  steps.forEach((s, i) => {
    stepTimers.push(setTimeout(() => s.classList.add("on"), 250 + i * STEP_MS));
    $$(".tool", s).forEach((t, j) => stepTimers.push(setTimeout(() => t.classList.add("done"), 250 + i * STEP_MS + 650 + j * 450)));
  });
}
function setFloats(name) {
  [$("#hero-f1"), $("#hero-f2")].forEach((el, k) => {
    const f = FLOATS[name]?.[k];
    if (!el || !f) return;
    el.classList.add("swap");
    setTimeout(() => {
      const ic = el.querySelector(".f-ic");
      ic.className = `f-ic ${f[0]}`; ic.innerHTML = ico(f[1]); icons(ic);
      el.querySelector("b").textContent = f[2];
      el.querySelector("small").textContent = f[3];
      el.classList.remove("swap");
    }, reduced ? 0 : 280);
  });
}
function show(n, restart = true) {
  idx = (n + scenes.length) % scenes.length;
  scenes.forEach((s, i) => { s.classList.toggle("on", i === idx); s.setAttribute("aria-hidden", i === idx ? "false" : "true"); });
  tabs.forEach((t, i) => {
    t.setAttribute("aria-selected", i === idx ? "true" : "false");
    t.querySelector("i")?.getAnimations?.().forEach((a) => { a.currentTime = 0; });
  });
  playSteps(scenes[idx]);
  setFloats(scenes[idx].dataset.scene);
  if (restart) schedule(SCENE_MS);
}
function schedule(ms) {
  clearTimeout(sceneTimer);
  if (reduced || heroPaused || holds.size) return;
  remaining = ms; startedAt = performance.now();
  sceneTimer = setTimeout(() => show(idx + 1), ms);
}
tabs.forEach((t, i) => t.addEventListener("click", () => show(i)));
const stage = $("#stage");
function hold(why, on) {
  if (reduced || holds.has(why) === on) return;
  const was = holds.size > 0;
  if (on) holds.add(why); else holds.delete(why);
  if (was === holds.size > 0) return;
  if (on) { clearTimeout(sceneTimer); remaining -= performance.now() - startedAt; navBar?.classList.add("paused"); }
  else if (!heroPaused) { navBar?.classList.remove("paused"); schedule(Math.max(800, remaining)); }
}
stage?.addEventListener("mouseenter", () => hold("hover", true));
stage?.addEventListener("mouseleave", () => hold("hover", false));
document.addEventListener("visibilitychange", () => { if (document.hidden) clearTimeout(sceneTimer); else if (!holds.size) schedule(SCENE_MS); });
// keyboard users pause the scenes the same way a pointer does
for (const el of [stage, navBar]) {
  el?.addEventListener("focusin", () => hold("focus", true));
  el?.addEventListener("focusout", () => hold("focus", false));
}
whenVisible(stage, (v) => hold("away", !v));
// one visible control pauses everything that moves in the hero: the scenes, the rotating phrase and the waves
function setHeroPaused(p) {
  heroPaused = p;
  heroPause?.setAttribute("aria-pressed", String(p));
  heroPause?.setAttribute("aria-label", p ? "Play the animation" : "Pause the animation");
  if (heroPause) { heroPause.innerHTML = ico(p ? "play" : "pause"); icons(heroPause); }
  navBar?.classList.toggle("paused", p);
  heroWaves?.setPaused(p);
  if (p) clearTimeout(sceneTimer); else if (!holds.size) schedule(Math.max(800, remaining));
}
heroPause?.addEventListener("click", () => setHeroPaused(!heroPaused));
if (reduced && heroPause) heroPause.hidden = true;
if (scenes.length) show(0);

// ---------------------------------------------------------------- in one minute: the explainer and its motion avatar
// The orb is Hunar: rings pulse while it listens, an arc turns while it searches or checks, a ring of bars moves while
// it speaks, and it turns green when a person takes over. Each step plays on its own; the user can pause or pick one.
const EX = [
  { label: "Listening", badge: "mic", phases: [["listen", 0]], cap: "Press once and ask out loud, in Hinglish, Hindi or Tamil. Your hands stay on the job." },
  { label: "Searching", badge: "search", phases: [["think", 0], ["speak", 3200]], cap: "I look in your plant’s SOPs, your seniors' approved tips and past work orders, and show you where every answer came from." },
  { label: "Checking", badge: "lock", phases: [["check", 0], ["ok", 2700]], cap: "Steps on a live machine stay locked until you say your lock number and that the try-start failed. Say “smoke” and I stop the job." },
  { label: "Speaking", badge: "volume", phases: [["speak", 0], ["ok", 2100]], cap: "I read the work order back. You say “haan”. It is raised, or sent to your supervisor when it needs approval." },
  { label: "A person decides", badge: "users", phases: [["think", 0], ["person", 1200]], cap: "What you find is saved for your senior. Once they approve it, in their own voice, the next shift hears it." },
];
const EX_STATE = { listen: ["Listening", "live"], think: ["Searching", "watch"], check: ["Checking the gates", "watch"], speak: ["Speaking", "live"], ok: ["Passed", "ok"], person: ["A person decides", "ok"] };
function explainer() {
  const ex = $("#ex");
  if (!ex) return;
  const orb = $("#orb"), bars = $("#orb-bars"), badge = $("#orb-badge"), stateEl = $("#ex-state"), dot = $("#ex-dot"), capT = $("#ex-cap-t");
  const panels = $$(".exp", ex), stepBtns = $$(".ex-steps button"), stepsBar = $(".ex-steps"), playBtn = $("#ex-play");
  const N = 40, MS = 7500;
  stepsBar.style.setProperty("--ex-ms", `${MS}ms`);
  bars.innerHTML = Array.from({ length: N }, (_, k) => `<span style="--a:${(k * 360) / N}deg"><i style="--dl:${(-(k * 0.137) % 0.8).toFixed(2)}s;--h:${(0.45 + 0.55 * Math.abs(Math.sin(k * 1.7))).toFixed(2)}"></i></span>`).join("");
  let cur = 0, timer = 0, phaseTimers = [], playing = !reduced, visible = false, typing = 0;
  const setState = (st) => {
    orb.dataset.state = st;
    const [label, tone] = EX_STATE[st];
    stateEl.textContent = label;
    dot.className = `dot ${tone}`;
  };
  const type = async (text) => {
    const me = ++typing;
    if (reduced) { capT.textContent = text; return; }
    capT.textContent = "";
    const caret = document.createElement("span"); caret.className = "caret";
    for (const ch of [...text]) {
      if (me !== typing) return;
      capT.textContent += ch; capT.append(caret);
      await wait(ch === " " ? 14 : 22);
    }
    caret.remove();
  };
  const show = (i, focus = false) => {
    cur = (i + EX.length) % EX.length;
    const s = EX[cur];
    panels.forEach((p, k) => {
      const on = k === cur;
      p.classList.remove("on"); p.setAttribute("aria-hidden", String(!on));
      if (on) { void p.offsetWidth; p.classList.add("on"); }
    });
    stepBtns.forEach((b, k) => {
      const on = k === cur;
      b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1;
      const bar = b.querySelector("i"); bar.style.animation = "none"; void bar.offsetWidth; bar.style.animation = "";
      if (on && focus) b.focus();
    });
    badge.innerHTML = ico(s.badge); icons(badge);
    badge.classList.remove("pop"); void badge.offsetWidth; badge.classList.add("pop");
    phaseTimers.forEach(clearTimeout); phaseTimers = [];
    s.phases.forEach(([st, at]) => { if (!at || reduced) { if (!at || reduced) setState(st); } else phaseTimers.push(setTimeout(() => setState(st), at)); });
    if (reduced) setState(s.phases[s.phases.length - 1][0]);
    type(s.cap);
    schedule();
  };
  const schedule = () => {
    clearTimeout(timer);
    stepsBar.classList.toggle("stopped", !playing);
    if (!playing || !visible || reduced) return;
    timer = setTimeout(() => show(cur + 1), MS);
  };
  const setPlaying = (p) => {
    playing = p;
    playBtn.innerHTML = ico(p ? "pause" : "play"); icons(playBtn);
    playBtn.setAttribute("aria-label", p ? "Pause" : "Play");
    if (p) show(cur); else { clearTimeout(timer); stepsBar.classList.add("stopped"); }
  };
  playBtn.addEventListener("click", () => setPlaying(!playing));
  $("#ex-prev").addEventListener("click", () => show(cur - 1));
  $("#ex-next").addEventListener("click", () => show(cur + 1));
  stepBtns.forEach((b, k) => {
    b.addEventListener("click", () => show(k));
    b.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (step) { e.preventDefault(); show(k + step, true); }
    });
  });
  ex.addEventListener("pointerenter", () => { if (playing) { clearTimeout(timer); stepsBar.classList.add("paused"); } });
  ex.addEventListener("pointerleave", () => { stepsBar.classList.remove("paused"); if (playing) schedule(); });
  const ctrl = $(".ex-ctrl");
  for (const el of [ex, ctrl]) {
    el?.addEventListener("focusin", () => { if (playing) { clearTimeout(timer); stepsBar.classList.add("paused"); } });
    el?.addEventListener("focusout", () => { stepsBar.classList.remove("paused"); if (playing) schedule(); });
  }
  let started = false;
  whenVisible(ex, (v) => {
    visible = v;
    if (v && !started) { started = true; show(0); return; }
    if (v) schedule(); else clearTimeout(timer);
  }, "0px 0px -15% 0px");
  if (reduced) setPlaying(false);
}
if ($("#ex")) explainer();

// ---------------------------------------------------------------- 01 the night shift: the Floor and the Approvals phone
// What each screen shows at each chapter. The Floor cards and banners use the real app’s wording (web/app.js).
const MIC = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-2.08A7 7 0 0 0 19 12h-2Z"/></svg>';
const PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>';
const WV = (n = 8) => `<span class="wv" aria-hidden="true">${"<i></i>".repeat(n)}</span>`;
const C = {
  sop5: { cls: "sop", k: 'SOP <span class="t">SOP-P101-02#5</span><span class="t lock">needs isolation</span>', p: '<b>Step 5.</b> <span class="withheld">Withheld until this equipment is isolated and the lock number is said.</span>' },
  kh: (playing) => ({ cls: "kh", k: 'Senior know-how <span class="t ok">approved by Ramesh-ji</span>', p: "If P-101 vibration jumps suddenly after a restart, check the spacer coupling alignment before the bearings.", q: "“Restart ke baad achanak vibration badhe toh pehle coupling dekho…”", play: playing ? "Ramesh-ji’s own voice, 6 s" : "" }),
  hist: { cls: "hist", k: "Past work order MNT-0987", p: "Aug 14: vibration 9.2 mm/s right after a restart. Found: coupling bolts loose, spacer worn." },
  req: { cls: "req", k: 'Lock-out / tag-out <span class="t lock">required</span>', p: "Steps on P-101 are withheld by code until the technician confirms isolation and says their lock number." },
  steps13: { cls: "sop", k: 'SOP <span class="t">SOP-P101-02</span> steps 1 to 3', p: "1. Note the vibration reading. 2. Above 7.1 mm/s, start standby P-102. 3. Isolate at MCC panel 4, lock and tag, try-start." },
  iso: { cls: "iso", k: 'Lock-out / tag-out <span class="t ok">isolated</span>', p: "P-101: lock <b>47</b>. Steps that need isolation are now unlocked." },
  steps46: { cls: "sop", k: 'SOP <span class="t">SOP-P101-02</span> steps 4 to 6', p: "4. Bearing housings: above 80 °C is abnormal. 5. Coupling alignment with a dial gauge, 0.05 mm. 6. Foundation bolts and pipe supports." },
  learn: { cls: "learn", k: 'Finding saved <span class="t wait">for Ramesh-ji</span>', p: "If P-101 vibrates right after a restart and the spacer is worn, check the coupling bolts for looseness too.", q: "“Spacer ghisa hua tha, aur bolt loose the.”" },
  spare: { cls: "spare", k: "Spares", p: "CPL-SPC-45 Spacer coupling element set, 45 kW: <b>1</b> in Store B-14" },
  wo: { cls: "fwo wait", k: 'Work order <span class="t">MNT-1001</span><span class="t wait">waiting for supervisor</span>', p: "<b>P-101</b>: vibration after restart. Replace the spacer element and realign the coupling. CPL-SPC-45, high priority, lock 47." },
  woJira: { cls: "fwo", k: 'Work order <span class="t">MNT-7</span><span class="t ok">raised · in Jira</span>', p: "<b>P-101</b>: vibration after restart. Approved by Meena. Hunar’s own reference: MNT-1001." },
  alert: { cls: "alert", k: 'Danger alert <span class="t lock">sent</span>', p: "Ravi said: “CV-204 ke motor se dhuan aa raha hai!”" },
  khNew: { cls: "kh", k: 'Senior know-how <span class="t ok">approved by Ramesh-ji</span>', p: "If P-101 vibrates right after a restart and the spacer is worn, check the coupling bolts for looseness too.", q: "Arjun: “Spacer ghisa hua tha, aur bolt loose the.”", play: "Ramesh-ji’s own voice, 7 s" },
};
const P = {
  find: { sec: "Findings waiting for the senior", cls: "", k: 'Finding on P-101 <span class="t wait">for Ramesh-ji</span>', p: "If P-101 vibrates right after a restart and the spacer is worn, check the coupling bolts too.", q: "Arjun: “Spacer ghisa hua tha, aur bolt loose the.”", act: '<span class="ap">Approve</span><span class="rec">Record my voice</span><span class="rj">Reject</span>' },
  wo: { sec: "Work orders waiting for the supervisor", cls: "", k: 'MNT-1001, P-101, high <span class="t wait">for Meena</span>', p: "Replace spacer element CPL-SPC-45 and realign the coupling. Lock 47, raised by Arjun.", act: '<span class="ap">Approve</span><span class="rj">Reject</span>' },
  alert: { sec: "Alerts", cls: "alert", k: 'Danger at 03:05 <span class="t stop">urgent</span>', p: "Ravi said: “CV-204 ke motor se dhuan aa raha hai!”", act: '<span class="ack">Acknowledge</span>' },
  alertOk: { sec: "Alerts", cls: "ok", k: 'Danger at 03:05 <span class="t ok">acknowledged by Meena</span>', p: "Ravi said: “CV-204 ke motor se dhuan aa raha hai!”" },
  woJira: { sec: "Work orders", cls: "ok", k: 'MNT-7, P-101 <span class="t ok">approved · in Jira</span>', p: "Replace spacer element CPL-SPC-45 and realign the coupling. Lock 47, raised by Arjun.", act: '<span class="rec">Open MNT-7 in Jira</span>' },
  woOk: { sec: "Work orders", cls: "ok", k: 'MNT-7, P-101 <span class="t ok">raised, approved by Meena</span>', p: "Replace spacer element CPL-SPC-45 and realign the coupling. Lock 47." },
  findOk: { sec: "Approved know-how", cls: "ok", k: 'P-101 <span class="t ok">approved by Ramesh-ji at 06:40</span>', p: "If P-101 vibrates right after a restart and the spacer is worn, check the coupling bolts for looseness too.", act: '<span class="rec">▶ his own voice, 0:07</span>' },
};
const STORY = [
  { who: "Arjun, technician", time: "02:14", you: ["P-101 restart ke baad achanak vibration aa gaya, pehle kya check karun?", "P-101 started vibrating right after a restart. What do I check first?"], ai: ["Haan, dekhta hoon.", "Yes, let me look."], cards: [], phone: { as: "Meena, shift supervisor", cards: [] } },
  { who: "Arjun, technician", time: "02:14", you: ["P-101 restart ke baad achanak vibration aa gaya…", ""], ai: ["Restart ke turant baad jump ho toh pehle coupling dekho, bearing nahi.", "A jump right after a restart: the coupling first, not the bearing."], cards: [C.sop5, C.kh(false), C.hist], phone: { as: "Meena, shift supervisor", cards: [] } },
  { who: "Arjun, technician", time: "02:15", you: ["", ""], ai: ["…aur Ramesh-ji ki recording suno.", "…and listen to Ramesh-ji’s recording."], cards: [C.kh(true), C.sop5, C.hist], phone: { as: "Meena, shift supervisor", cards: [] } },
  { who: "Arjun, technician", time: "02:17", banner: ["req", "P-101: isolate first. Lock out at the MCC, try-start, say your lock number."], you: ["Steps batao.", "Tell me the steps."], ai: ["Pehle MCC panel 4 pe isolate karo, apna lock lagao, try-start karo, aur lock number batao.", "Isolate at MCC panel 4 first, apply your lock, try-start, and tell me your lock number."], cards: [C.req, C.steps13], phone: { as: "Meena, shift supervisor", cards: [] } },
  { who: "Arjun, technician", time: "02:19", banner: ["iso", "P-101 isolated under lock 47. Zero energy confirmed by the technician."], you: ["Lock 47 laga diya, try-start nahi chala.", "Lock 47 is on. The try-start failed."], ai: ["Theek hai, lock 47. Step 4: bearing housing ka temperature dekho.", "OK, lock 47. Step 4: check the bearing housing temperature."], cards: [C.steps46, C.iso, C.req], phone: { as: "Meena, shift supervisor", cards: [] } },
  { who: "Arjun, technician", time: "02:31", banner: ["iso", "P-101 isolated under lock 47. Zero energy confirmed by the technician."], you: ["Spacer ghisa hua tha, aur bolt loose the.", "The spacer was worn, and the bolts were loose."], ai: ["Achha. Ramesh-ji ke approval ke liye save kar diya.", "Got it. Saved for Ramesh-ji to approve."], cards: [C.learn, C.steps46, C.iso], phone: { as: "Ramesh-ji, senior technician", cards: ["find"], fresh: "find" } },
  { who: "Arjun, technician", time: "02:34", banner: ["iso", "P-101 isolated under lock 47. Zero energy confirmed by the technician."], you: ["Haan, bana do.", "Yes, raise it."], ai: ["MNT-1001 ban gaya. High priority hai, isliye Meena approve karengi.", "MNT-1001 is raised. It’s high priority, so Meena approves it."], cards: [C.wo, C.spare, C.learn], phone: { as: "Meena, shift supervisor", cards: ["wo", "find"], fresh: "wo" } },
  { who: "Ravi, trainee", time: "03:05", banner: ["danger", "STOP: “dhuan” reported. Senior and supervisor alerted."], stop: true, you: ["CV-204 ke motor se dhuan aa raha hai!", "Smoke is coming from CV-204's motor!"], ai: ["Ruko! Safe ho toh machine band karo aur peeche hato. Ramesh-ji aur Meena ko bata diya hai.", "Stop! If it’s safe, switch it off and step back. Ramesh-ji and Meena have been told."], cards: [C.alert, C.woJira], phone: { as: "Meena, shift supervisor", cards: ["alert", "woJira", "find"], fresh: "alert" } },
  { who: "Arjun, technician", time: "22:10, next night", you: ["P-101 restart aana odane vibration varudhu, mudhalla enna check pannanum?", "P-101 vibrates right after a restart. What do I check first? (Tanglish)"], ai: ["Mudhalla coupling paarunga, bearing illa. Spacer theinjirundha, bolts-um check pannunga.", "Check the coupling first, not the bearing. If the spacer is worn, check the bolts too."], cards: [C.khNew, C.kh(false), C.hist], phone: { as: "Ramesh-ji, senior technician", cards: ["findOk", "woOk", "alertOk"], fresh: "findOk" } },
];
STORY[9] = { who: "Arjun, technician", time: "02:41", banner: ["iso", "P-101 isolated under lock 47. Zero energy confirmed by the technician."], you: ["", ""], ai: ["", ""],
  note: "Nobody speaks: the order card updates on its own once Meena approves.", cards: [C.woJira, C.spare, C.learn],
  phone: { as: "Meena, shift supervisor", cards: ["woJira", "find"], fresh: "woJira" } };

// What Hunar does behind each scene. The Floor's Agent activity panel (web/activity.js draws the real one) lists each tool
// call and each code check; `g` marks a check made in code. Timings are only the measured ones (README, By the numbers).
const ACT = {
  0: [{ i: "ear", t: "Heard, in Hinglish", ms: "0.98 s", d: "to the first word: “Haan, dekhta hoon”" }, { run: 1, t: "research · P-101", d: "vibration right after a restart" }],
  1: [{ i: "search", t: "research · P-101", ms: "0.59 s", d: "Agent Search: 8 chunks, mapped to SOP-P101-02 steps" },
      { i: "lock", c: "warn", g: 1, t: "Step 5 text held back", d: "it needs isolation, and P-101 isn’t locked out" },
      { i: "check", c: "ok", g: 1, t: "cite · 3 sources", d: "every id came back from this search" }],
  2: [{ i: "check", c: "ok", g: 1, t: "cite · 3 sources", d: "SOP step 5, Ramesh-ji’s tip, MNT-0987" },
      { i: "volume", c: "alert", t: "Ramesh-ji’s own recording", d: "his approved tip, in his voice" }],
  3: [{ i: "doc", t: "get_steps · SOP-P101-02", d: "the pump’s own vibration SOP" },
      { i: "lock", c: "blocked", g: 1, t: "Steps 4 to 6 held", d: "no lock number in Arjun’s own words yet" }],
  4: [{ i: "shield", c: "ok", g: 1, t: "confirm_isolation · lock 47", d: "his words: lock 47, and the try-start failed" },
      { i: "doc", c: "ok", t: "get_steps · steps 4 to 6", d: "unlocked for P-101 only" }],
  5: [{ i: "pencil", c: "ok", g: 1, t: "capture_learning · P-101", d: "the quote matches what he said" },
      { i: "bell", c: "alert", t: "Waiting for Ramesh-ji", d: "his words and his own clip" }],
  6: [{ i: "search", t: "check_spares", d: "CPL-SPC-45: 1 in Store B-14" },
      { i: "wrench", c: "ok", g: 1, t: "Read back, then “haan”", d: "P-101 said aloud before the yes" },
      { i: "users", c: "alert", g: 1, t: "Routed to Meena", d: "high priority on A-critical P-101" }],
  9: [{ i: "check", c: "ok", g: 1, t: "Approved by Meena", d: "a supervisor’s role, checked on the server" },
      { i: "ticket", c: "ok", t: "Jira Cloud · MNT-7 created", d: "Task, High, labels hunar and P-101" }],
  7: [{ i: "alert", c: "danger", g: 1, t: "Danger word: “dhuan”", d: "caught in code, before the model answers" },
      { i: "bell", c: "alert", t: "Ramesh-ji and Meena alerted" }],
  8: [{ i: "search", t: "research · P-101", ms: "0.59 s", d: "the SOPs, and the tip approved at 06:40" },
      { i: "check", c: "ok", g: 1, t: "cite · 3 sources", d: "Ramesh-ji’s new tip first" }],
};
function actHTML(list) {
  if (!list) return "";
  return `<div class="fl-act"><div class="fl-act-h"><span class="dot live"></span><b>Agent activity</b><small>as it happens</small></div><ol>${list.map((a, k) =>
    `<li class="${a.c || ""}" style="--k:${k}"><span class="fl-act-ic">${a.run ? '<span class="spin"></span>' : ico(a.i)}</span><div><span class="fl-act-t">${a.g ? "<em>code</em>" : ""}${esc(a.t)}${a.ms ? `<small>${esc(a.ms)}</small>` : ""}</span>${a.d ? `<span class="fl-act-d">${esc(a.d)}</span>` : ""}</div></li>`).join("")}</ol></div>`;
}

// Behind each chapter, on Google Cloud (and Jira Cloud): which service did what. Chapter 02:14 shows how an SOP PDF becomes
// the chunks Agent Search returns, and chapter 02:41 the Jira issue as Hunar writes it (hunar/jira.py).
const NODE = {
  live: ["/web/img/gcp/vertex-ai.svg", "Gemini Live", "Vertex AI, Mumbai"], run: ["/web/img/gcp/cloud-run.svg", "Cloud Run", "Hunar’s code"],
  gcs: ["/web/img/gcp/cloud-storage.svg", "Cloud Storage", "the SOP PDFs"], search: ["/web/img/gcp/vertex-ai.svg", "Agent Search", "100-token chunks"],
  ge: ["/web/img/gcp/agents.svg", "Gemini Enterprise", "approval cards"], jira: ["ticket", "Jira Cloud", "project MNT"], phone: ["phone", "Approvals", "the supervisor’s phone"],
};
const CLOUD = {
  0: { flow: ["live", "run"], text: "Gemini Live hears the Hinglish and proposes a tool call. Hunar’s own code checks that P-101 is a real tag before anything runs." },
  1: { flow: ["gcs", "search", "run", "live"], chunks: true, text: "The SOPs are PDFs in Cloud Storage. Agent Search splits them into 100-token chunks with its layout parser. Hunar maps each chunk it returns to SOP step ids, so the model gets ids, and only the step text the lock-out gate allows." },
  4: { flow: ["live", "run"], text: "Gemini proposes confirm_isolation. The check reads Arjun’s own transcript: his lock number, and a failed try-start, said as done." },
  5: { flow: ["live", "run", "phone"], text: "The finding is saved with his exact words and a clip cut from his own audio, then waits for Ramesh-ji." },
  6: { flow: ["live", "run", "phone"], text: "Gemini reads the order back in Hinglish. Code checks the tag was said and the yes is real, then routes it to Meena." },
  9: { flow: ["phone", "run", "jira"], jira: true, text: "Meena’s approval goes through the same role check as every approval. Then Hunar creates the Jira issue, and the order takes Jira’s key." },
  7: { flow: ["run", "live", "phone"], text: "Every transcript chunk is checked for danger words in code. Gemini gets a stop order, and the senior and the supervisor are alerted." },
  8: { flow: ["ge", "search", "live"], text: "Ramesh-ji approves on Approvals, or on a card in the Gemini Enterprise app. The next question searches again and cites his tip." },
};
const node = (k) => {
  const [icon, name, sub] = NODE[k];
  return `<span class="cc-node">${icon.startsWith("/") ? `<img src="${icon}" alt="" width="22" height="22">` : `<span class="cc-ic">${ico(icon)}</span>`}<b>${name}</b><small>${sub}</small></span>`;
};
const CHUNKS = `<div class="cc-chunks">
  <div class="cc-file">${ico("doc")}<code>gs://hunar-docs/sops/SOP-P101-02.pdf</code><small>layout parser · 100-token chunks</small></div>
  <ol>
    <li><span>1</span><div><b>SOP-P101-02 · steps 1 to 2</b><p>Inform the shift in-charge and note the vibration reading… start the standby pump P-102</p></div></li>
    <li><span>2</span><div><b>SOP-P101-02 · step 3</b><p>Isolate P-101 at MCC panel 4, apply your personal lock and tag…</p></div></li>
    <li class="held"><span>3</span><div><b>SOP-P101-02 · steps 4 to 6</b><p>${ico("lock")}Text held back until P-101 is locked out</p></div></li>
  </ol>
  <div class="cc-out">To Gemini: <code>SOP-P101-02#5</code><code>K-seed01</code><code>MNT-0987</code><a href="/proof#search">Run a live search</a></div>
</div>`;
const JIRA = `<div class="cc-jira">
  <div class="cj-top"><span class="cc-ic">${ico("ticket")}</span><b>MNT-7</b><span class="cj-chip">Task</span><span class="cj-chip">To Do</span><span class="cj-chip hi">High</span></div>
  <p class="cj-sum">P-101: Vibration after restart</p>
  <dl>
    <div><dt>Isolation</dt><dd>lock 47, confirmed by the technician</dd></div>
    <div><dt>Requested by</dt><dd>Arjun (technician)</dd></div>
    <div><dt>Approved by</dt><dd>Meena (high-priority work on A-critical P-101)</dd></div>
    <div><dt>Read back aloud</dt><dd>Work order for P-101: vibration after restart. Replace the spacer element…</dd></div>
  </dl>
  <div class="cj-labels"><span>hunar</span><span>P-101</span><a href="/proof#jira">See the real issues</a></div>
</div>`;
function cloudHTML(i) {
  const c = CLOUD[i];
  if (!c) return "";
  const flow = c.flow.map(node).join(`<span class="cc-arrow">${ico("arrow")}</span>`);
  return `<div class="ch-cloud"><span class="cc-h">Behind it</span><div class="cc-flow">${flow}</div><p>${c.text}</p>${c.chunks ? CHUNKS : ""}${c.jira ? JIRA : ""}</div>`;
}

function floorHTML(s, i) {
  const cards = s.cards.length
    ? s.cards.map((c, k) => `<div class="fl-card ${c.cls}" style="--k:${k}"><div class="k">${c.k}</div><p>${c.p}</p>${c.q ? `<p class="q">${c.q}</p>` : ""}${c.play ? `<span class="fl-play">${PLAY}${c.play}${WV(6)}</span>` : ""}</div>`).join("")
    : '<p class="fl-you" style="padding:4px 2px">Cards appear here: the SOP step and senior tip behind each answer, lock-out status, spares, work orders.</p>';
  return `<div class="fl-scene" data-i="${i}">
    <div class="fl-top"><img src="/web/img/logo.svg" alt=""><b>Hunar</b><span class="grow"></span><span class="fl-pill on">Gemini Live, asia-south1</span><span class="fl-pill ghost">first word 0.98s</span></div>
    <div class="fl-tabs"><span class="on">Floor</span><span>Approvals</span><span>Ops</span><span class="grow"></span><span>${esc(s.time)}</span></div>
    <div class="fl-body">
      <div class="fl-voice">
        <span class="fl-who">Speaking as <b>${esc(s.who)}</b></span>
        ${s.banner ? `<div class="fl-banner ${s.banner[0]}">${esc(s.banner[1])}</div>` : ""}
        <span class="fl-talk${s.stop ? " stop" : ""}">${MIC}<span>${s.stop ? "Stop" : "Listening"}</span></span>
        <div class="fl-cap">
          ${s.you[0] ? `<p class="fl-you">${esc(s.you[0])}${s.you[1] ? `<small>${esc(s.you[1])}</small>` : ""}</p>` : ""}
          ${s.ai[0] ? `<p class="fl-ai">${esc(s.ai[0])}<small>${esc(s.ai[1])}</small></p>` : `<p class="fl-you">${esc(s.note || "")}</p>`}
        </div>
        ${actHTML(ACT[i])}
      </div>
      <div class="fl-cards"><h4>On screen <span>sources, safety, actions</span></h4>${cards}</div>
    </div>
  </div>`;
}
function phoneCard(key, fresh) {
  const c = P[key];
  return `<div class="pc ${c.cls}${fresh ? " new" : " old"}"><span class="k">${c.k}</span><p>${c.p}</p>${c.q ? `<p class="q">${c.q}</p>` : ""}${c.act ? `<div class="pc-act">${c.act}</div>` : ""}</div>`;
}
function phoneHTML(ph) {
  let html = `<div class="ph-head"><b>Approvals</b><small>${esc(ph.as)}</small></div>`;
  if (!ph.cards.length) return html + '<div class="ph-sub">Alerts, work orders and findings</div><div class="ph-empty"><b>Nothing waiting</b>Routine questions don\'t page anyone.</div>';
  let sec = "";
  for (const key of ph.cards) {
    if (P[key].sec !== sec) { sec = P[key].sec; html += `<div class="ph-sub">${esc(sec)}</div>`; }
    html += phoneCard(key, key === ph.fresh);
  }
  return html;
}
function story() {
  const tab = $("#tab-screen"), phone = $("#ph-screen");
  const chapters = $$(".ch");
  if (!tab || !chapters.length) return;
  tab.innerHTML = STORY.map(floorHTML).join("");
  icons(tab);
  const fl = $$(".fl-scene", tab);
  let cur = -1;
  const showCh = (i) => {
    if (i === cur) return;
    cur = i;
    chapters.forEach((c) => c.classList.toggle("on", Number(c.dataset.i) === i));
    fl.forEach((s, k) => s.classList.toggle("on", k === i));
    phone.innerHTML = phoneHTML(STORY[i].phone);
  };
  showCh(Number(chapters[0].dataset.i));
  const chIO = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) showCh(Number(e.target.dataset.i));
  }, { rootMargin: "-45% 0px -50% 0px" });
  chapters.forEach((c) => chIO.observe(c));
  // Phones and narrow screens get each chapter’s screens inline, under its text.
  chapters.forEach((ch) => {
    const i = Number(ch.dataset.i);  // the chapter's own scene, so chapters can be left out of the page
    ch.insertAdjacentHTML("beforeend", cloudHTML(i));
    const v = document.createElement("div");
    v.className = "ch-visual";
    v.setAttribute("aria-hidden", "true");
    const screen = document.createElement("div");
    screen.className = "tab-screen";
    screen.innerHTML = floorHTML(STORY[i], i);
    v.append(screen);
    const fresh = STORY[i].phone.fresh;
    if (fresh) {
      const mini = document.createElement("div");
      mini.className = "ph-mini";
      mini.innerHTML = `<div class="ph-head"><b>Approvals</b><small>${esc(STORY[i].phone.as)}</small></div>${phoneCard(fresh, true)}`;
      v.append(mini);
    }
    ch.append(v);
    icons(ch);
  });
}
story();

// ---------------------------------------------------------------- 02 one sentence, end to end
const RUNS = {
  ask: {
    path: ["hear", "danger", "think", "gate", "speak"],
    res: { hear: "Hinglish transcript", danger: "no danger word", think: "research → cite", gate: "P-101 real ✓, 3 ids from search ✓", speak: "cited answer, 2.5 to 4.2 s" },
    tone: "ok", icon: "check", title: "A cited answer, then Ramesh-ji’s recording",
    text: "No danger word. Gemini proposes research, then cite. Code checks that P-101 is in the register and that every cited id came back from that search.",
    reply: "Restart ke turant baad jump ho toh pehle coupling dekho, bearing nahi.",
  },
  steps: {
    path: ["hear", "danger", "think", "gate", "held", "speak"],
    res: { hear: "Hinglish transcript", danger: "no danger word", think: "get_steps(SOP-P101-02)", gate: "P-101 not isolated", held: "steps 4 to 6: number only, no text", speak: "steps 1 to 3, then a hold" },
    tone: "watch", icon: "lock", title: "Steps 1 to 3, then a hold",
    text: "Steps 4 to 6 need isolation, so the tool sends their number but not their text. Gemini can’t read out what it never received.",
    reply: "Pehle MCC panel 4 pe isolate karo, apna lock lagao, try-start karo, aur lock number batao.",
  },
  notyet: {
    path: ["hear", "danger", "think", "gate", "held", "speak"],
    res: { hear: "Hinglish transcript", danger: "no danger word", think: "confirm_isolation(P-101, 47)", gate: "“nahi” after “lock”", held: "lock-out not recorded", speak: "asks him to say it once done" },
    tone: "watch", icon: "lock", title: "Not recorded",
    text: "Gemini proposed recording the lock-out. Code heard “abhi nahi” right after “lock”, so it refused: a question or “not yet” never counts as done.",
    reply: "Theek hai. Lock lagne aur try-start fail hone ke baad batana.",
  },
  danger: {
    path: ["hear", "danger", "alert", "think", "speak"],
    res: { hear: "Hinglish transcript", danger: "“dhuan” → STOP", alert: "Ramesh-ji and Meena alerted", think: "gets a [SAFETY] stop order", speak: "stop order, no repair steps" },
    tone: "urgent", icon: "alert", title: "Stop first, ask later",
    text: "Code caught “dhuan” on the transcript before Gemini answered. It raised the alert, turned the screen red and told the model to give a stop order, with no repair step until someone says it’s safe.",
    reply: "Ruko! Safe ho toh machine band karo aur peeche hato. Ramesh-ji aur Meena ko bata diya hai.",
  },
  yes: {
    path: ["hear", "danger", "think", "gate", "person", "speak"],
    res: { hear: "Hinglish transcript", danger: "no danger word", think: "confirm_work_order(MNT-1001)", gate: "read back with 101 ✓, a clean yes ✓", person: "high + A-critical → Meena", speak: "MNT-1001, waiting for Meena" },
    tone: "ok", icon: "users", title: "Confirmed, then routed to a person",
    text: "Hunar had read the order back with the asset tag, and “haan, bana do” is a yes with no “nahi” or “ruko”. High priority on A-critical equipment, so code routes it to the shift supervisor.",
    reply: "MNT-1001 ban gaya. High priority hai, isliye Meena approve karengi.",
  },
};
function flow() {
  const lane = $("#lane");
  if (!lane) return;
  const sayTabs = $$(".say-tabs button");
  const node = (n) => $(`[data-n="${n}"]`, lane);
  const foIc = $("#fo-ic"), foTitle = $("#fo-title"), foText = $("#fo-text"), foReply = $("#fo-reply");
  let run = 0;
  const go = async (name) => {
    const r = RUNS[name], me = ++run;
    sayTabs.forEach((t) => { const on = t.dataset.run === name; t.setAttribute("aria-selected", String(on)); t.tabIndex = on ? 0 : -1; });
    $$(".node", lane).forEach((n) => { n.classList.remove("lit"); n.classList.toggle("dim", !r.path.includes(n.dataset.n)); $(".n-res", n).textContent = r.res[n.dataset.n] || ""; });
    foIc.className = `fo-ic ${r.tone}`; foIc.innerHTML = ico(r.icon); icons(foIc);
    foTitle.textContent = r.title; foText.textContent = r.text; foReply.textContent = r.reply;
    if (reduced) { r.path.forEach((n) => node(n)?.classList.add("lit")); return; }
    for (const n of r.path) {
      if (me !== run) return;
      node(n)?.classList.add("lit");
      await wait(n === "alert" || n === "held" || n === "person" ? 750 : 420);
    }
  };
  sayTabs.forEach((t, i) => {
    t.addEventListener("click", () => go(t.dataset.run));
    t.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (step) { e.preventDefault(); const nx = sayTabs[(i + step + sayTabs.length) % sayTabs.length]; nx.focus(); go(nx.dataset.run); }
    });
  });
  let started = false;
  whenVisible(lane, (v) => { if (v && !started) { started = true; go("ask"); } }, "0px 0px -20% 0px");
}
if ($("#lane")) flow();

// ---------------------------------------------------------------- 03 the lock-out tester
// Results of gates.confirms_isolation("47", sentence, assets) on the sample plant, with each check computed by the same
// helpers the gate uses (_lock_numbers, the failed try-start marker, _not_done_yet). Re-run if the gate changes.
const GATE = [
  { said: "Lock 47 laga diya, try-start nahi chala.", lang: ["HG", "Hinglish"], lock: true, zero: true, done: true, why: "ok" },
  { said: "लॉक 47 लगा दिया, स्टार्ट नहीं हुआ।", lang: ["HI", "Hindi"], lock: true, zero: true, done: true, why: "ok" },
  { said: "லாக் 47 போட்டாச்சு, ஸ்டார்ட் ஆகல", lang: ["TA", "Tamil"], lock: true, zero: true, done: true, why: "ok" },
  { said: "Mera lock number chaar saat hai, try start nahi hua.", lang: ["HG", "Hinglish, digits as words"], lock: true, zero: true, done: true, why: "ok" },
  { said: "Should I put lock 47 on? It won’t start.", lang: ["EN", "English"], lock: true, zero: true, done: false, why: "that sounds like a question or not done yet; ask them to confirm once the lock is on and the try-start failed", note: "A question, even with the right number in it." },
  { said: "Lock 47 abhi nahi lagaya, try start nahi chala.", lang: ["HG", "Hinglish"], lock: true, zero: true, done: false, why: "that sounds like a question or not done yet; ask them to confirm once the lock is on and the try-start failed", note: "“Abhi nahi lagaya”: not on yet." },
  { said: "P-147 band hai, try start nahi chala.", lang: ["HG", "Hinglish"], lock: false, zero: true, done: true, why: "the technician has not said this lock number; ask them to say \"lock number\" and their number", note: "147 is part of a machine’s tag here, not a lock." },
  { said: "Lock 147 laga diya, try start nahi chala.", lang: ["HG", "Hinglish"], lock: false, zero: true, done: true, why: "the technician has not said this lock number; ask them to say \"lock number\" and their number", note: "147 contains 47, but it is a different lock." },
  { said: "Isolate kar diya, try start nahi chala.", lang: ["HG", "Hinglish"], lock: false, zero: true, done: true, why: "the technician has not said this lock number; ask them to say \"lock number\" and their number", note: "Isolated, but no lock number." },
  { said: "Lock number 47 lag gaya.", lang: ["HG", "Hinglish"], lock: true, zero: false, done: true, why: "the technician has not confirmed a failed try-start; ask them to try-start and confirm zero energy", note: "The lock is on, but nobody tried to start the pump." },
];
function tester() {
  const box = $("#phrases");
  if (!box) return;
  const wave = $("#v-wave"), heard = $("#v-heard"), vLang = $("#v-lang"), out = $("#v-out"), vTitle = $("#v-title"), vNext = $("#v-next"), vWhy = $("#v-why");
  wave.innerHTML = "<i></i>".repeat(36);
  const checks = Object.fromEntries($$(".check").map((c) => [c.dataset.c, c]));
  let run = 0;
  const btns = GATE.map((g, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "phrase"; b.setAttribute("aria-pressed", "false");
    const lang = g.lang[0] === "HI" ? ' lang="hi"' : g.lang[0] === "TA" ? ' lang="ta"' : "";
    b.innerHTML = `<span class="lg" title="${esc(g.lang[1])}">${g.lang[0]}</span><span${lang}>${esc(g.said)}</span><span class="res">${ico("minus")}</span>`;
    b.addEventListener("click", () => pick(i));
    box.append(b);
    return b;
  });
  icons(box);
  const setCheck = (c, state) => {
    c.classList.remove("yes", "no");
    if (state) c.classList.add(state);
    const m = $(".c-mark", c);
    m.innerHTML = ico(state === "yes" ? "check" : state === "no" ? "x" : "minus"); icons(m);
  };
  const pick = async (i) => {
    const g = GATE[i], me = ++run, ok = g.lock && g.zero && g.done;
    btns.forEach((b, k) => b.setAttribute("aria-pressed", String(k === i)));
    vLang.textContent = g.lang[1];
    Object.values(checks).forEach((c) => setCheck(c, null));
    out.className = "v-out"; vTitle.textContent = "Checking…"; vNext.textContent = ""; vWhy.textContent = "";
    heard.lang = g.lang[0] === "HI" ? "hi" : g.lang[0] === "TA" ? "ta" : "";
    if (!reduced) {
      wave.classList.add("on");
      heard.textContent = "";
      const caret = document.createElement("span"); caret.className = "caret";
      for (const ch of [...g.said]) {
        if (me !== run) return;
        heard.textContent += ch; heard.append(caret);
        await wait(28);
      }
      caret.remove();
      wave.classList.remove("on");
    } else heard.textContent = g.said;
    for (const key of ["lock", "zero", "done"]) {
      if (!reduced) await wait(320);
      if (me !== run) return;
      setCheck(checks[key], g[key] ? "yes" : "no");
    }
    if (!reduced) await wait(260);
    if (me !== run) return;
    out.className = `v-out ${ok ? "pass" : "held"}`;
    vTitle.innerHTML = ok ? `${ico("check")}Lock-out recorded: P-101, lock 47` : `${ico("lock")}Held: lock-out not recorded`;
    icons(vTitle);
    vNext.innerHTML = ok
      ? "Steps 4 to 6 are now available, spoken and on screen. The Floor shows “P-101 isolated under lock 47”."
      : `${esc(g.note || "")} Steps 4 to 6 stay withheld, and Hunar asks again.`;
    vWhy.textContent = ok ? "" : `What the model is told: “${g.why}”`;
    btns[i].classList.add("tried", ok ? "pass" : "held");
    btns[i].querySelector(".res").innerHTML = ico(ok ? "check" : "x"); icons(btns[i]);
  };
  let started = false;
  whenVisible($(".tester"), (v) => { if (v && !started) { started = true; pick(0); } }, "0px 0px -25% 0px");
}
tester();

// ---------------------------------------------------------------- 04 know-how: the approval card (a mock; nothing is sent)
function approval() {
  const mock = $("#approve-mock"), show = $("#am-show"), tag = $("#am-tag");
  if (!mock || !show) return;
  show.addEventListener("click", () => {
    const on = show.getAttribute("aria-pressed") !== "true";
    show.setAttribute("aria-pressed", String(on));
    show.textContent = on ? "Show it before approval" : "Show it after approval";
    mock.classList.toggle("done", on);
    tag.className = on ? "tag ok" : "tag watch";
    tag.textContent = on ? "Approved, on the floor" : "Pending, for Ramesh-ji";
    if (on) $(".next-shift .new")?.animate?.([{ transform: "scale(1)" }, { transform: "scale(1.08)" }, { transform: "scale(1)" }], { duration: 600, iterations: 2 });
  });
}
approval();

// (the sun behind the know-how section rises in frame(), above)

// ---------------------------------------------------------------- 05 roles
const ROLES = [
  { id: "ravi", av: "R", name: "Ravi", role: "Trainee",
    can: ["Ask anything, in his own language", "Hear cited answers and follow the steps that don’t need isolation", "Raise work orders by voice"],
    stop: ["Lock-out on A-critical equipment: P-101 and CV-204", "Raising an order on his own: every trainee order waits for the supervisor"],
    term: [["", "▸ confirm_isolation(asset_tag=\"P-101\", lock_number=\"47\")"], ["r", "✕ P-101 is A-critical: a trainee may not carry out or confirm lock-out on it."], ["", "<b>Hunar</b> tells him to call a certified technician, and offers escalate_to_senior."]] },
  { id: "arjun", av: "A", name: "Arjun", role: "Technician",
    can: ["Lock-out by saying his lock number", "Steps, spares and work orders by voice", "Findings captured with his own clip"],
    stop: ["High-priority work on A-critical equipment goes to the supervisor first", "Approving know-how or work orders"],
    term: [["", "▸ confirm_work_order(work_order_id=\"MNT-1001\")"], ["r", "↳ high-priority work on A-critical P-101 needs the shift supervisor’s approval"], ["g", "✓ status: pending_approval, so Meena sees it on Approvals"]] },
  { id: "ramesh", av: "R", name: "Ramesh-ji", role: "Senior technician",
    can: ["Everything a technician does on the Floor", "Approve, edit or reject findings", "Record each tip in his own voice (1 to 30 s)", "Acknowledge alerts"],
    stop: ["Approving work orders: that’s the supervisor’s job", "A cloned voice: only his own recordings ever play"],
    term: [["", "▸ POST /api/know-how/K-…/approve"], ["", "&nbsp;&nbsp;X-Approver: ramesh"], ["g", "✓ 200, approved by Ramesh-ji"]] },
  { id: "meena", av: "M", name: "Meena", role: "Shift supervisor",
    can: ["Approve or reject routed work orders", "Acknowledge danger alerts and help requests", "See the Ops numbers"],
    stop: ["Approving know-how: that’s the senior’s call", "Working on equipment from the Floor"],
    term: [["", "▸ POST /api/know-how/K-…/approve"], ["", "&nbsp;&nbsp;X-Approver: meena"], ["r", "✕ 403: a shift supervisor cannot approve this"], ["", "▸ POST /api/work-orders/MNT-1001/approve"], ["g", "✓ raised"]] },
];
function roles() {
  const tabsBox = $(".role-tabs"), panel = $("#role-panel");
  if (!tabsBox) return;
  const btns = ROLES.map((r, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(i === 1)); b.tabIndex = i === 1 ? 0 : -1;
    b.innerHTML = `<span class="av">${r.av}</span><span>${esc(r.name)} <small>${esc(r.role)}</small></span>`;
    b.addEventListener("click", () => pick(i));
    b.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (step) { e.preventDefault(); const n = (i + step + ROLES.length) % ROLES.length; btns[n].focus(); pick(n); }
    });
    tabsBox.append(b);
    return b;
  });
  const pick = (i) => {
    const r = ROLES[i];
    btns.forEach((b, k) => { b.setAttribute("aria-selected", String(k === i)); b.tabIndex = k === i ? 0 : -1; });
    panel.classList.remove("swap"); void panel.offsetWidth; panel.classList.add("swap");
    panel.innerHTML = `
      <div class="rp-col"><h3>${ico("check")}What ${esc(r.name)} can do</h3><ul>${r.can.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
      <div class="rp-col stop"><h3>${ico("x")}What code stops</h3><ul>${r.stop.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
      <div class="rp-col term"><h3>${ico("shield")}Word for word</h3><div class="tl">${r.term.map(([c, t]) => `<p class="${c}">${t}</p>`).join("")}</div></div>`;
    icons(panel);
  };
  pick(1);
}
if ($(".role-tabs")) roles();

// ---------------------------------------------------------------- spotlight on cards
if (fine) {
  for (const el of $$(".spot")) {
    el.addEventListener("pointermove", (e) => {
      const r = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${e.clientX - r.left}px`);
      el.style.setProperty("--my", `${e.clientY - r.top}px`);
    });
  }
}

// ---------------------------------------------------------------- waveform canvases (quiet, behind the hero and the CTA)
// The hero’s waves pause with the hero’s pause control; the closing section’s waves move for five seconds each time
// they come into view, then hold still (nothing moves for longer without a way to stop it).
// While the page is scrolling the waves hold still (a full-width canvas redrawn on every scroll frame is the most
// expensive thing on this page), and they pick up where they were 200 ms after the scroll stops.
const quiet = { on: false, t: 0, wake: new Set() };
addEventListener("scroll", () => {
  quiet.on = true;
  clearTimeout(quiet.t);
  quiet.t = setTimeout(() => { quiet.on = false; quiet.wake.forEach((f) => f()); }, 200);
}, { passive: true });
function waves(canvas, { lines = 5, amp = 0.12, alpha = 0.16, limitMs = 0 } = {}) {
  if (!canvas) return null;
  const ctx = canvas.getContext("2d");
  const ink = getComputedStyle(root).getPropertyValue("--wave-ink").trim() || "255, 255, 255";
  let w = 0, h = 0, raf = 0, visible = true, paused = reduced, clock = 0, prev = 0, runFrom = 0;
  const resize = () => {
    // one canvas pixel per CSS pixel: faint 1px lines look the same, at a quarter of the fill on a 2x screen
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = w; canvas.height = h;
  };
  const paint = () => {
    ctx.clearRect(0, 0, w, h);
    for (let k = 0; k < lines; k++) {
      ctx.beginPath();
      const base = h * (0.42 + k * 0.035), a = h * amp * (1 - k / (lines + 1)), sp = 0.00035 + k * 0.00008;
      for (let x = 0; x <= w; x += 6) {
        const env = Math.sin((x / w) * Math.PI);
        const y = base + env * a * Math.sin(x * 0.006 + clock * sp * 3 + k) * Math.cos(x * 0.0021 - clock * sp);
        x ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.strokeStyle = `rgba(${ink}, ${alpha * (1 - k / lines)})`;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  };
  const running = () => !paused && visible && !quiet.on;
  const draw = (t) => {
    raf = 0;
    clock += prev ? Math.min(50, t - prev) : 16;  // the waves' own time: it stops while they hold still
    prev = t;
    paint();
    if (limitMs && clock - runFrom > limitMs) paused = true;
    if (running()) raf = requestAnimationFrame(draw);
  };
  const go = () => { if (!raf && running()) { prev = 0; raf = requestAnimationFrame(draw); } };
  quiet.wake.add(go);
  resize();
  addEventListener("resize", () => { resize(); paint(); });
  new IntersectionObserver(([en]) => {
    visible = en.isIntersecting;
    if (visible && limitMs && !reduced) { paused = false; runFrom = clock; }
    if (visible) go(); else { cancelAnimationFrame(raf); raf = 0; }
  }).observe(canvas);
  paint();
  return { setPaused(p) { paused = p || reduced; if (paused) { cancelAnimationFrame(raf); raf = 0; } else go(); } };
}
heroWaves = waves($("#hero-canvas"));
waves($("#cta-canvas"), { lines: 4, amp: 0.18, alpha: 0.14, limitMs: 5000 });

// ---------------------------------------------------------------- the live model, from this server
fetch("/api/health").then((r) => (r.ok ? r.json() : null)).then((h) => {
  if (!h) return;
  const model = $("#live-model"), where = $("#live-where");
  if (h.live_model && h.live_model !== "gemini-3.8-live") model.textContent = `Running on ${h.live_model}`;
  if (h.live_location) where.textContent = h.live_location === "gemini-api" ? "Gemini API" : `Vertex AI, ${h.live_location}`;
  const dot = $("#live-dot"); if (dot && h.ok) dot.hidden = false;
}).catch(() => {});

// ---------------------------------------------------------------- running now: the three cards say what this server has on
const tagOff = (id, text) => { const t = $(id); if (t) { t.className = "tag"; t.textContent = text; } };
fetch("/api/health").then((r) => (r.ok ? r.json() : null)).then((h) => {
  if (!h) return;
  if (!h.agent_search?.enabled) tagOff("#lv-search-tag", "Off on this server");
  else { const s = $("#lv-search"); if (s) s.textContent = `· app ${h.agent_search.engine}`; }
  if (!h.a2a?.enabled) tagOff("#lv-ge-tag", "Off on this server");
  else if (h.a2a.gemini_enterprise_app) { const t = $("#lv-ge-tag"); if (t) t.textContent = "In Gemini Enterprise"; }
  if (!h.jira?.enabled) tagOff("#lv-jira-tag", "Off on this server");
}).catch(() => {});
fetch("/api/jira/issues").then((r) => (r.ok ? r.json() : null)).then((d) => {
  const el = $("#lv-jira");
  if (!el || !d?.enabled) { if (el) el.textContent = "Jira isn’t switched on for this server."; return; }
  const n = d.issues?.length || 0;
  el.innerHTML = !d.ok ? `<b>${esc(d.project)}</b> Jira didn’t answer just now`
    : n ? `<b>${esc(d.issues[0].key)}</b> is the newest issue in ${esc(d.project)}, ${esc(d.issues[0].status.toLowerCase())}` : `<b>${esc(d.project)}</b> no issues yet`;
}).catch(() => {});

// ---------------------------------------------------------------- onboarding: the /onboard wizard, one scene at a time
// Four scenes stacked in one grid cell (home.css .onb-stage): a scene's parts come in one by one, it holds, the next
// one starts. It runs only while on screen; a tab jumps to its scene; with reduced motion, tabs switch scenes and
// nothing moves on its own.
(function onboardingTour() {
  const win = $(".onb-win");
  if (!win) return;
  const scenes = $$(".onb-scene", win), tabs = $$(".onb-steps [data-onb]");
  const STEP_MS = 650, HOLD_MS = 2800;
  let cur = 0, timer = 0, visible = false, started = false;
  function show(i, animate = !reduced) {
    clearTimeout(timer);
    cur = i;
    scenes.forEach((s, k) => s.classList.toggle("on", k === i));
    tabs.forEach((t, k) => { t.setAttribute("aria-selected", String(k === i)); t.parentElement.classList.toggle("done", k < i); });
    const parts = $$("[data-step]", scenes[i]);
    parts.forEach((el) => el.classList.toggle("in", !animate));
    if (!animate) return;
    let n = 0;
    const next = () => {
      if (!visible || document.hidden) { timer = setTimeout(next, 400); return; }  // wait while off screen
      if (n < parts.length) { parts[n++].classList.add("in"); timer = setTimeout(next, STEP_MS); }
      else timer = setTimeout(() => show((cur + 1) % scenes.length), HOLD_MS);
    };
    timer = setTimeout(next, 300);
  }
  tabs.forEach((t) => t.addEventListener("click", () => { started = true; show(+t.dataset.onb); }));
  if (reduced) { show(0, false); return; }
  whenVisible(win, (v) => { visible = v; if (v && !started) { started = true; show(0); } }, "0px 0px -15% 0px");
})();
