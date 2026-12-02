/* Hunar social cut: the promo's film framework (fonts list extended) (from takumi-no-koe/film/stage/js/film.js). Every frame is a seek of ONE paused GSAP
   master timeline (Film.tl) at absolute film time. No CSS transitions/animations, no setTimeout/rAF motion, no
   Date.now, no Math.random: use Film.rand(seed). Times come from window.TL (timeline.js, made by make_timeline.py). */
(function () {
  'use strict';
  const TL = window.TL, FPS = 60;
  const DURATION = Math.round(TL.duration * FPS) / FPS;
  gsap.registerPlugin(CustomEase);
  CustomEase.create('film', 'M0,0 C0.16,1 0.3,1 1,1');          // expo-like settle: the house "out" ease
  CustomEase.create('filmIn', 'M0,0 C0.7,0 0.84,0 1,1');         // accelerate away (exits)
  CustomEase.create('filmInOut', 'M0,0 C0.65,0 0.15,1 1,1');     // big moves, wipes
  gsap.config({ force3D: false, nullTargetWarn: false });       // 2D transforms keep scaled type crisp

  const tl = gsap.timeline({ paused: true, defaults: { ease: 'film', lazy: false } });
  tl.set({}, {}, DURATION);                                     // pin the timeline length to DURATION

  const scenes = [], footages = [], sfxList = [], errors = [];
  const params = new URLSearchParams(location.search);

  const tokens = {
    ink: '#0a0a0a', dk1: '#111113', dk2: '#18181b', dk3: '#1f1f23', line: '#27272a', line2: '#3f3f46',
    text: '#fafafa', body: '#a1a1aa', muted: '#8b8b94', ok: '#8cc4a6', watch: '#d6b46c', urgent: '#e3958b', model: '#a3b4d4',
  };

  // mulberry32: Film.rand(seed) returns a generator; call it for floats in [0,1)
  function rand(seed) {
    let a = (seed >>> 0) || 0x9e3779b9;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const seg = (typeof Intl !== 'undefined' && Intl.Segmenter) ? new Intl.Segmenter('ja', { granularity: 'grapheme' }) : null;
  const graphemes = (s) => seg ? Array.from(seg.segment(s), (x) => x.segment) : Array.from(s);

  // Film.split(el): wrap every grapheme in <span class="ch"> (Latin/Vietnamese words also kept together in <span class="w">).
  // Recurses into child elements, so <b>/<mark> inside keep their styling. Returns the array of .ch spans in reading order.
  function split(el) {
    const out = [];
    const walk = (node) => {
      for (const child of Array.from(node.childNodes)) {
        if (child.nodeType === 3) {
          const frag = document.createDocumentFragment();
          const parts = child.nodeValue.match(/[\p{Script=Latin}\p{N}\p{M}'’.\-]+|\s+|[\s\S]/gu) || [];
          for (const p of parts) {
            if (/^\s+$/.test(p)) { frag.appendChild(document.createTextNode(p)); continue; }
            const gs = graphemes(p);
            const word = gs.length > 1 ? document.createElement('span') : null;
            if (word) word.className = 'w';
            for (const g of gs) {
              const s = document.createElement('span');
              s.className = 'ch'; s.textContent = g;
              (word || frag).appendChild(s); out.push(s);
            }
            if (word) frag.appendChild(word);
          }
          child.replaceWith(frag);
        } else if (child.nodeType === 1 && !child.classList.contains('ch') && child.tagName !== 'BR') walk(child);
      }
    };
    walk(el);
    return out;
  }

  // Film.count(el, to, at, dur, opts): number count-up on the master timeline (a setter proxy, so it is right in both seek directions)
  function count(el, to, at, dur = 1.4, opts = {}) {
    const { from = 0, decimals = 0, ease = 'expo.out', prefix = '', suffix = '', group = true } = opts;
    const k = Math.pow(10, decimals);
    const fmt = (v) => {
      const r = Math.round(v * k) / k;
      const s = group ? r.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) : r.toFixed(decimals);
      return prefix + s + suffix;
    };
    let cur = from;
    const proxy = {};
    Object.defineProperty(proxy, 'v', {
      get: () => cur,
      set: (v) => { cur = v; const s = fmt(v); if (el.textContent !== s) el.textContent = s; },
    });
    el.textContent = fmt(from);
    tl.fromTo(proxy, { v: from }, { v: to, duration: dur, ease, immediateRender: false }, at);
    return proxy;
  }

  function scene(def) {
    if (!def || !def.id || typeof def.build !== 'function') { errors.push('bad scene def'); return; }
    scenes.push(def);
    return def;
  }

  // Film.footage(clip, img, [{src_in, src_out, film_at, gain_db?}]): drives img.src from frames/<clip>/f_%05d.jpg
  function footage(clip, img, segments) {
    const segs = segments.map((s) => ({
      clip, src_in: +s.src_in, src_out: +s.src_out, film_at: +s.film_at,
      gain_db: s.gain_db === undefined ? 0 : s.gain_db,
    })).sort((a, b) => a.film_at - b.film_at);
    img.alt = img.alt || '';
    img.decoding = 'sync';
    img.dataset.footage = clip;
    const f = { clip, img, segs, cur: null };
    footages.push(f);
    return f;
  }
  const firstIdx = (s) => Math.round(s.src_in * FPS) + 1;
  const lastIdx = (s) => Math.max(firstIdx(s), Math.round(s.src_out * FPS));
  function frameFor(f, t) {
    let best = null, bestD = Infinity;
    for (const s of f.segs) {
      const end = s.film_at + (s.src_out - s.src_in);
      if (t >= s.film_at && t < end) {
        const i = Math.round((s.src_in + (t - s.film_at)) * FPS) + 1;
        return Math.min(lastIdx(s), Math.max(firstIdx(s), i));
      }
      const before = t < s.film_at;
      const d = before ? s.film_at - t : t - end;
      if (d < bestD) { bestD = d; best = before ? firstIdx(s) : lastIdx(s); }
    }
    return best;
  }

  function sfx(name, at, gain_db = 0) { sfxList.push({ name, at: +(+at).toFixed(4), gain_db }); }

  const music = { file: 'audio/music.wav', gain_db: 0, duck: [], duck_db: -12 };

  function applyVisibility(t) {
    for (const s of scenes) {
      if (!s.el) continue;
      const live = t >= s.start - 0.5 && t <= s.end + 0.5;
      const d = live ? 'block' : 'none';
      if (s.el.style.display !== d) { s.el.style.display = d; s.el.style.visibility = live ? 'visible' : 'hidden'; }
    }
  }

  let lastT = -1, isReady = false, readyP = null;
  // public seek: always waits for ready, so a renderer that forgets to await ready can't race the build
  function seek(t) { return isReady ? seekNow(t) : readyP.then(() => seekNow(t)); }
  async function seekNow(t) {
    t = Math.max(0, Math.min(DURATION, +t || 0));
    tl.time(t, false);
    applyVisibility(t);
    const pending = [];
    for (const f of footages) {
      const idx = frameFor(f, t);
      if (idx == null) continue;
      const src = 'frames/' + f.clip + '/f_' + String(idx).padStart(5, '0') + '.jpg';
      if (f.cur !== src) {
        f.cur = src;
        f.img.src = src;
        pending.push(f.img.decode().catch(() => {}));
      }
    }
    lastT = t;
    if (pending.length) await Promise.all(pending);
    return t;
  }

  function mergeRanges(r) {
    r.sort((a, b) => a[0] - b[0]);
    const out = [];
    for (const [a, b] of r) {
      if (out.length && a <= out[out.length - 1][1]) out[out.length - 1][1] = Math.max(out[out.length - 1][1], b);
      else out.push([a, b]);
    }
    return out.map(([a, b]) => [+Math.max(0, a).toFixed(3), +Math.min(DURATION, b).toFixed(3)]);
  }

  function manifest() {
    const dialog = [];
    for (const [id, c] of Object.entries(TL.cues)) dialog.push({ clip: id, src_in: 0, src_out: c.dur, film_at: c.start, gain_db: 0 });
    const extra = Object.entries(TL.sfx).map(([id, x]) => ({ name: id, at: x.at, gain_db: x.gain }));
    if (TL.ambience) extra.push({ name: 'ambience', at: TL.ambience.from, gain_db: TL.ambience.gain });
    dialog.sort((a, b) => a.film_at - b.film_at);
    const m = JSON.parse(JSON.stringify(music));
    if (!m.duck || !m.duck.length) m.duck = mergeRanges(dialog.map((d) => [d.film_at - 0.3, d.film_at + (d.src_out - d.src_in) + 0.3]));
    const s = sfxList.concat(extra).sort((a, b) => a.at - b.at || (a.name < b.name ? -1 : 1));
    return { duration: DURATION, fps: FPS, sfx: s, dialog, music: m, built: scenes.length > 0 && scenes.every((x) => !!x.el) };
  }

  function build() {
    const stage = document.getElementById('stage');
    scenes.sort((a, b) => a.start - b.start);               // stable: later scenes stack on top
    for (const s of scenes) {
      const el = document.createElement('section');
      el.className = 'scene'; el.id = s.id;
      el.style.display = 'none'; el.style.visibility = 'hidden';
      stage.appendChild(el);
      s.el = el;
    }
    for (const s of scenes) {
      try { s.build(tl, s.el, Film); }
      catch (e) { errors.push(s.id + ': ' + (e && e.stack || e)); console.error('scene', s.id, e); }
    }
    for (const fn of Film._after) { try { fn(tl, Film); } catch (e) { errors.push('after: ' + e); console.error(e); } }
  }

  // Film.measure(fn): fn(tl, F) runs after fonts + images are ready, with every scene laid out (display:block,
  // visibility:hidden), so it can read offsetLeft/offsetWidth etc. and add tweens. Runs before the warm-up.
  function runMeasure() {
    if (!Film._measure.length) return;
    for (const s of scenes) if (s.el) { s.el.style.display = 'block'; s.el.style.visibility = 'hidden'; }
    for (const fn of Film._measure) { try { fn(tl, Film); } catch (e) { errors.push('measure: ' + (e && e.stack || e)); console.error(e); } }
    for (const s of scenes) if (s.el) { s.el.style.display = 'none'; }
  }

  // Load every font face the film's text needs now (unicode-range subsets of hidden scenes would otherwise load late).
  async function loadFonts() {
    await document.fonts.ready;
    const text = (document.body.textContent || '') + (Film.extraText || '') + '0123456789,.%+−-×·:/ ';
    const uniq = Array.from(new Set(Array.from(text.replace(/\s+/g, '')))).join('') + ' ';
    const faces = ['400 40px Inter', '500 40px Inter', '600 40px Inter', '700 40px Inter', '800 40px Inter',
      '600 40px Manrope', '700 40px Manrope', '800 40px Manrope', '500 40px "JetBrains Mono"', '600 40px "JetBrains Mono"',
      '600 40px "Noto Sans Devanagari"', '700 40px "Noto Sans Devanagari"',
      '800 40px "Bricolage Grotesque"', '400 40px Anton', '700 40px "Noto Sans Tamil"'];
    await Promise.all(faces.map((f) => document.fonts.load(f, uniq).catch(() => {})));
    await document.fonts.ready;
  }
  async function decodeStatic() {
    const imgs = Array.from(document.images).filter((i) => !i.dataset.footage && i.getAttribute('src'));
    await Promise.all(imgs.map((i) => i.decode().catch(() => console.warn('img decode failed', i.src))));
  }

  readyP = new Promise((resolve) => {
    const go = async () => {
      await document.fonts.ready;
      await decodeStatic();
      build();
      await loadFonts();
      await decodeStatic();
      runMeasure();
      tl.time(DURATION, false);   // warm-up: every tween records its start values in chronological order
      tl.time(0, false);
      await seekNow(0);
      isReady = true;
      document.documentElement.dataset.ready = '1';
      resolve(true);
    };
    if (document.readyState === 'complete') go(); else window.addEventListener('load', go, { once: true });
  });
  // ready works both as a Promise (await __film.ready; instanceof Promise) and as a function (await __film.ready())
  const ready = function () { return readyP; };
  Object.setPrototypeOf(ready, Promise.prototype);
  ready.then = readyP.then.bind(readyP);
  ready.catch = readyP.catch.bind(readyP);
  ready.finally = readyP.finally.bind(readyP);

  const Film = {
    tl, duration: DURATION, fps: FPS, tokens, music, rand, split, count, scene, footage, sfx, seek, manifest,
    errors, scenes, _after: [], _measure: [], extraText: '',
    measure(fn) { this._measure.push(fn); },
    after(fn) { this._after.push(fn); },                    // run after all scenes are built (overlays)
    frameFor,
  };
  window.Film = Film;
  window.__film = { duration: DURATION, fps: FPS, ready, seek, manifest, errors };

  // ── preview only ────────────────────────────────────────────────────────────
  readyP.then(() => {
    let hud = null;
    if (params.has('hud') || params.has('play')) {
      hud = document.createElement('div');
      hud.style.cssText = 'position:fixed;right:12px;top:10px;z-index:9999;font:600 16px/1 ui-monospace,monospace;color:#0f0;background:rgb(0 0 0/.6);padding:6px 10px;border-radius:6px';
      document.body.appendChild(hud);
    }
    const t0 = params.has('t') ? +params.get('t') : 0;
    if (!params.has('play')) {
      if (t0) seek(t0).then(() => { document.documentElement.dataset.seeked = String(t0); if (hud) hud.textContent = t0.toFixed(2); });
      return;
    }
    let base = performance.now() - t0 * 1000, paused = false, cur = t0;
    window.addEventListener('keydown', (e) => {
      if (e.code === 'Space') { paused = !paused; base = performance.now() - cur * 1000; }
      if (e.code === 'ArrowLeft') { cur = Math.max(0, cur - 2); base = performance.now() - cur * 1000; }
      if (e.code === 'ArrowRight') { cur = Math.min(DURATION, cur + 2); base = performance.now() - cur * 1000; }
    });
    const loop = () => {
      if (!paused) cur = ((performance.now() - base) / 1000) % DURATION;
      seek(cur);
      if (hud) hud.textContent = cur.toFixed(2);
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  });
})();
