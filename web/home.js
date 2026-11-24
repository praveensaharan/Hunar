// The home page's motion: icons, the header that follows the section under it, reveal on scroll, the hero's three
// scenes, the count-ups, two quiet waveform canvases and the live model name from /api/health. With
// prefers-reduced-motion everything shows its final state and nothing moves.

const root = document.documentElement;
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------------------------------------------------------------- icons (stroke icons, 24px grid)
const ICONS = {
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  play: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor" stroke="none"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  doc: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
  wrench: '<path d="M14.5 6.5a4 4 0 0 0 5 5l-8.5 8.5a2.1 2.1 0 0 1-3-3z"/><path d="M14.5 6.5 17 4l3 3-2.5 2.5"/>',
  alert: '<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5M12 17.2v.3"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  users: '<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 5a3.5 3.5 0 0 1 0 7M18 14.5a6.5 6.5 0 0 1 3.5 5.5"/>',
};
for (const el of document.querySelectorAll("i[data-i]")) {
  const d = ICONS[el.dataset.i];
  if (d) el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
}

// ---------------------------------------------------------------- header: scrolled, light or dark, progress
const nav = document.getElementById("nav");
const progress = document.getElementById("progress");
const themed = [...document.querySelectorAll("[data-theme]")];
const links = [...document.querySelectorAll(".nav-links a")];
function onScroll() {
  const y = scrollY;
  nav.classList.toggle("scrolled", y > 8);
  const probe = 32;
  const under = themed.find((s) => { const r = s.getBoundingClientRect(); return r.top <= probe && r.bottom > probe; });
  nav.classList.toggle("light", under?.dataset.theme === "light");
  const max = document.documentElement.scrollHeight - innerHeight;
  progress.style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`;
  let current = null;
  for (const a of links) {
    const sec = document.querySelector(a.getAttribute("href"));
    if (sec && sec.getBoundingClientRect().top <= 120) current = a;
  }
  links.forEach((a) => a.classList.toggle("on", a === current));
}
addEventListener("scroll", onScroll, { passive: true });
onScroll();

// ---------------------------------------------------------------- reveal on scroll and count-ups
function countUp(el) {
  const to = parseFloat(el.dataset.count), dec = +el.dataset.dec || 0;
  if (reduced) { el.textContent = to.toFixed(dec); return; }
  const t0 = performance.now(), ms = 1400;
  const tick = (t) => {
    const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 4);
    el.textContent = (to * e).toFixed(dec);
    if (k < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
const io = new IntersectionObserver((entries) => {
  for (const en of entries) {
    if (!en.isIntersecting) continue;
    en.target.classList.add("in");
    en.target.querySelectorAll("[data-count]").forEach(countUp);
    io.unobserve(en.target);
  }
}, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
document.querySelectorAll("[data-reveal]").forEach((el) => io.observe(el));
root.classList.add("ready");

// ---------------------------------------------------------------- hero scenes
const SCENE_MS = 9000, STEP_MS = 900;
const scenes = [...document.querySelectorAll(".hscene")];
const tabs = [...document.querySelectorAll(".scenes-nav button")];
const navBar = document.querySelector(".scenes-nav");
let idx = 0, sceneTimer = null, stepTimers = [], paused = false, startedAt = 0, remaining = SCENE_MS;
navBar?.style.setProperty("--scene-ms", `${SCENE_MS}ms`);

function playSteps(scene) {
  stepTimers.forEach(clearTimeout); stepTimers = [];
  const steps = [...scene.querySelectorAll("[data-step]")];
  steps.forEach((s) => { s.classList.remove("on"); s.querySelectorAll(".tool").forEach((t) => t.classList.remove("done")); });
  if (reduced) { steps.forEach((s) => { s.classList.add("on"); s.querySelectorAll(".tool").forEach((t) => t.classList.add("done")); }); return; }
  steps.forEach((s, i) => {
    stepTimers.push(setTimeout(() => s.classList.add("on"), 250 + i * STEP_MS));
    s.querySelectorAll(".tool").forEach((t, j) => stepTimers.push(setTimeout(() => t.classList.add("done"), 250 + i * STEP_MS + 650 + j * 450)));
  });
}
function show(n, restart = true) {
  idx = (n + scenes.length) % scenes.length;
  scenes.forEach((s, i) => { s.classList.toggle("on", i === idx); s.setAttribute("aria-hidden", i === idx ? "false" : "true"); });
  tabs.forEach((t, i) => {
    t.setAttribute("aria-selected", i === idx ? "true" : "false");
    const bar = t.querySelector("i"); if (bar) { bar.style.animation = "none"; void bar.offsetWidth; bar.style.animation = ""; }
  });
  playSteps(scenes[idx]);
  if (restart) schedule(SCENE_MS);
}
function schedule(ms) {
  clearTimeout(sceneTimer);
  if (reduced) return;
  remaining = ms; startedAt = performance.now();
  sceneTimer = setTimeout(() => show(idx + 1), ms);
}
tabs.forEach((t, i) => t.addEventListener("click", () => show(i)));
const stage = document.getElementById("stage");
stage?.addEventListener("mouseenter", () => {
  if (reduced || paused) return;
  paused = true; clearTimeout(sceneTimer); remaining -= performance.now() - startedAt; navBar?.classList.add("paused");
});
stage?.addEventListener("mouseleave", () => {
  if (!paused) return;
  paused = false; navBar?.classList.remove("paused"); schedule(Math.max(800, remaining));
});
document.addEventListener("visibilitychange", () => { if (document.hidden) clearTimeout(sceneTimer); else if (!paused) schedule(SCENE_MS); });
if (scenes.length) show(0);

// ---------------------------------------------------------------- spotlight on cards
for (const el of document.querySelectorAll(".spot")) {
  el.addEventListener("pointermove", (e) => {
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${e.clientX - r.left}px`);
    el.style.setProperty("--my", `${e.clientY - r.top}px`);
  });
}

// ---------------------------------------------------------------- waveform canvases (quiet, behind the hero and the CTA)
function waves(canvas, { lines = 5, amp = 0.12, alpha = 0.16 } = {}) {
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  let w = 0, h = 0, raf = 0, visible = true;
  const resize = () => {
    const dpr = Math.min(2, devicePixelRatio || 1);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = w * dpr; canvas.height = h * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  const draw = (t) => {
    ctx.clearRect(0, 0, w, h);
    for (let k = 0; k < lines; k++) {
      ctx.beginPath();
      const base = h * (0.42 + k * 0.035), a = h * amp * (1 - k / (lines + 1)), sp = 0.00035 + k * 0.00008;
      for (let x = 0; x <= w; x += 6) {
        const env = Math.sin((x / w) * Math.PI);  // quiet at the edges
        const y = base + env * a * Math.sin(x * 0.006 + t * sp * 3 + k) * Math.cos(x * 0.0021 - t * sp);
        x ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.strokeStyle = `rgba(255,255,255,${alpha * (1 - k / lines)})`;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
    if (!reduced && visible) raf = requestAnimationFrame(draw);
  };
  resize();
  addEventListener("resize", () => { resize(); if (reduced) draw(0); });
  new IntersectionObserver(([en]) => {
    visible = en.isIntersecting;
    cancelAnimationFrame(raf);
    if (visible) raf = requestAnimationFrame(draw);
  }).observe(canvas);
  draw(0);
}
waves(document.getElementById("hero-canvas"));
waves(document.getElementById("cta-canvas"), { lines: 4, amp: 0.18, alpha: 0.14 });

// ---------------------------------------------------------------- the live model, from this server
fetch("/api/health").then((r) => (r.ok ? r.json() : null)).then((h) => {
  if (!h) return;
  const model = document.getElementById("live-model"), where = document.getElementById("live-where");
  if (h.live_model && h.live_model !== "gemini-3.8-live") model.textContent = `Live on ${h.live_model}`;
  if (h.live_location) where.textContent = h.live_location === "gemini-api" ? "Gemini API" : `Vertex AI · ${h.live_location}`;
}).catch(() => {});
