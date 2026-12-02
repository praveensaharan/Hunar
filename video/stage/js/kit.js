/* Shared parts for the Hunar scenes: timeline lookups, eases, a per-frame hook, icons, the logo, word-timed text. */
(function () {
  'use strict';
  const F = window.Film, tl = F.tl, TL = window.TL;

  const C = (id) => { const c = TL.cues[id]; if (!c) throw new Error('no cue ' + id); return c; };
  const S = (id) => { const s = TL.scenes[id]; if (!s) throw new Error('no scene ' + id); return s; };
  const B = (id) => { const b = TL.beats[id]; if (!b) throw new Error('no beat ' + id); return b; };
  const X = (id) => { const x = TL.sfx[id]; if (!x) throw new Error('no sfx ' + id); return x.at; };
  const W = (id, i) => C(id).words[i].s;   // start of word i of a cue

  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const prog = (t, a, d) => clamp((t - a) / d);
  const ease = {
    out3: (p) => 1 - Math.pow(1 - p, 3),
    out5: (p) => 1 - Math.pow(1 - p, 5),
    expo: (p) => (p >= 1 ? 1 : 1 - Math.pow(2, -10 * p)),
    inOut: (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
    in3: (p) => p * p * p,
    back: (p) => { const c1 = 1.5, c3 = c1 + 1; return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2); },
  };
  const lerp = (a, b, p) => a + (b - a) * p;

  // K.frame(fn): fn(t) runs on every seek, after the tweens that GSAP renders before it. Use it for state that is a
  // pure function of time (word highlights, meters, the camera). One proxy tween spans the whole film.
  const frameFns = [];
  const proxy = {}; let pv = -1;
  Object.defineProperty(proxy, 't', { get: () => pv, set: (v) => { pv = v; for (const f of frameFns) f(v); } });
  F.after(() => { tl.fromTo(proxy, { t: 0 }, { t: F.duration, duration: F.duration, ease: 'none', immediateRender: false }, 0); });
  const frame = (fn) => frameFns.push(fn);

  const ICONS = {
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    play: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor" stroke="none"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
    lock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    unlock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 7.6-1.7"/>',
    doc: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
    wrench: '<path d="M14.5 6.5a4 4 0 0 0 5 5l-8.5 8.5a2.1 2.1 0 0 1-3-3z"/><path d="M14.5 6.5 17 4l3 3-2.5 2.5"/>',
    alert: '<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5M12 17.2v.3"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    users: '<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 5a3.5 3.5 0 0 1 0 7M18 14.5a6.5 6.5 0 0 1 3.5 5.5"/>',
    ear: '<path d="M6.5 9a5.5 5.5 0 0 1 11 0c0 4-4 4.5-4 8a3 3 0 0 1-6 0"/><path d="M14.5 9a2.5 2.5 0 0 0-5 0"/>',
    shield: '<path d="M12 3 4.5 6v5.5c0 4.6 3.1 8.2 7.5 9.5 4.4-1.3 7.5-4.9 7.5-9.5V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
    volume: '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2.2 2.2 0 0 0 4 0"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    pencil: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    ticket: '<path d="M4 7.5A1.5 1.5 0 0 1 5.5 6h13A1.5 1.5 0 0 1 20 7.5V10a2 2 0 0 0 0 4v2.5a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 16.5V14a2 2 0 0 0 0-4z"/><path d="M14 6v12" stroke-dasharray="2 2"/>',
    phone: '<rect x="7" y="3" width="10" height="18" rx="2.2"/><path d="M11 18h2"/>',
    globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.6 5.4 3.6 8.5s-1.1 5.9-3.6 8.5c-2.5-2.6-3.6-5.4-3.6-8.5S9.5 6.1 12 3.5z"/>',
    headphones: '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3.5" y="14" width="4" height="6.5" rx="1.5"/><rect x="16.5" y="14" width="4" height="6.5" rx="1.5"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/>',
    book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" stroke="none"/>',
  };
  const ico = (name, cls = '', sw = 1.8) =>
    `<i class="ic ${cls}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg></i>`;

  // the Hunar mark: a Devanagari headline (shirorekha) with a voice waveform hanging from it (web/img/logo.svg)
  const LOGO = (cls = '') => `<div class="mark ${cls}"><svg viewBox="0 0 32 32"><rect class="m-bg" width="32" height="32" rx="8" fill="#0A0A0A"/>
    <g stroke="#fff" stroke-width="2.4" stroke-linecap="round" fill="none"><path class="m-line" d="M6.5 10h19"/><path class="m-b m-b1" d="M10 10v6"/>
    <path class="m-b m-b2" d="M14 10v13"/><path class="m-b m-b3" d="M18 10v9.5"/><path class="m-b m-b4" d="M22 10v4.5"/></g></svg></div>`;

  // K.words(el, cueId): fills el with one span per shown word of the cue; returns the spans. The cue's word times
  // (ElevenLabs alignment, or an estimate) say when each one is spoken.
  function words(el, id) {
    const c = C(id);
    el.innerHTML = c.words.map((w) => `<span class="w">${w.w.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</span>`).join(' ');
    return Array.from(el.querySelectorAll('.w'));
  }
  // which cue (of a list) is speaking at t, with its local progress
  function speaking(t, ids) {
    for (const id of ids) { const c = C(id); if (t >= c.start && t < c.end) return id; }
    return null;
  }
  // a voice level 0..1 while a cue of `voice` speaks: syllable-ish bumps from the word times, deterministic
  function level(t, voice) {
    let v = 0;
    for (const c of Object.values(TL.cues)) {
      if (c.voice !== voice || t < c.start - 0.05 || t > c.end + 0.1) continue;
      for (const w of c.words) {
        if (t < w.s - 0.04 || t > w.e + 0.06) continue;
        const p = clamp((t - w.s) / Math.max(0.08, w.e - w.s));
        v = Math.max(v, Math.sin(Math.PI * p) * (0.75 + 0.25 * Math.sin(t * 37 + w.s * 11)));
      }
    }
    return clamp(v);
  }

  window.K = { C, S, B, X, W, clamp, prog, ease, lerp, frame, ico, LOGO, words, speaking, level, ICONS };
})();
