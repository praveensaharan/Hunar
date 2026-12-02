/* The social cut's own parts: the three people (flat sticker cut-outs), the pump, the MCC panel, padlocks, phones,
   stickers, word-timed captions and the zone layout. Everything moves on the one paused timeline (or K.frame). */
(function () {
  'use strict';
  const { C, frame, clamp, level } = window.K;
  const land = document.documentElement.classList.contains('land');
  let uid = 0;

  // ── people ──────────────────────────────────────────────────────────────────────────────────────────
  const PEOPLE = {
    ravi: { skin: '#c68a5e', dark: '#a56d46', shirt: '#24365c', shirt2: '#1b2946', helmet: '#36c46a', helmet2: '#2aa257', cups: '#2b2b30',
      hair: '#1d1512', stripe: '#ffd21f', tag: 'RAVI · TRAINEE' },
    arjun: { skin: '#a8704a', dark: '#8a5836', shirt: '#155e63', shirt2: '#0f4a4e', helmet: '#ff8a1f', helmet2: '#e06f0c', cups: '#2b2b30',
      hair: '#1d1512', beard: '#2a1c15', tag: 'ARJUN · TECHNICIAN' },
    ramesh: { skin: '#9b6a48', dark: '#7d5336', shirt: '#5b6470', shirt2: '#4a525d', helmet: '#f4f4f2', helmet2: '#d9d9d4', cups: null,
      hair: '#d8d4cc', mus: '#efece6', glasses: true, tag: 'RAMESH-JI · 22 YRS' },
  };

  function person(who, extra = '') {
    const o = PEOPLE[who];
    const id = 'fig' + (++uid);
    const sil = [
      ['path', { d: 'M38 480 C42 390 108 342 200 342 C292 342 358 390 362 480 Z' }],
      ['path', { d: 'M166 286 h68 v74 h-68 z' }],
      ['ellipse', { cx: 110, cy: 224, rx: 19, ry: 27 }], ['ellipse', { cx: 290, cy: 224, rx: 19, ry: 27 }],
      ['ellipse', { cx: 200, cy: 216, rx: 92, ry: 104 }],
      ['path', { d: 'M98 178 C94 88 146 44 200 44 C254 44 306 88 302 178 Z' }],
      ['path', { d: 'M70 166 h260 a13 13 0 0 1 0 26 h-260 a13 13 0 0 1 0 -26 z' }],
    ];
    if (o.cups) sil.push(['rect', { x: 80, y: 196, width: 40, height: 80, rx: 17 }], ['rect', { x: 280, y: 196, width: 40, height: 80, rx: 17 }]);
    const el = (t, a, fill, more = '') => `<${t} ${Object.entries(a).map(([k, v]) => `${k}="${v}"`).join(' ')} ${fill ? `fill="${fill}"` : ''} ${more}/>`;
    const fills = [o.shirt, o.dark, o.skin, o.skin, o.skin, o.helmet, o.helmet2, o.cups, o.cups];
    const outline = sil.map(([t, a]) => el(t, a, '#fff', 'stroke="#fff" stroke-width="22" stroke-linejoin="round"')).join('');
    const ink = sil.map(([t, a]) => el(t, a, '#0d0d0f', 'stroke="#0d0d0f" stroke-width="34" stroke-linejoin="round"')).join('');
    const body = sil.map(([t, a], k) => el(t, a, fills[k])).join('');
    const hair = o.hair ? `<path d="M110 182 q-6 32 6 56 l14 -6 q-8 -24 -2 -50 z M290 182 q6 32 -6 56 l-14 -6 q8 -24 2 -50 z" fill="${o.hair}"/>` : '';
    const stripe = o.stripe ? `<rect x="52" y="420" width="296" height="20" fill="${o.stripe}" opacity=".95"/>` : '';
    const beard = o.beard ? `<path d="M114 236 C118 322 160 334 200 334 C240 334 282 322 286 236 C276 300 248 316 200 316 C152 316 124 300 114 236 Z" fill="${o.beard}"/>` : '';
    const mus = o.mus ? `<path d="M160 276 q20 -16 40 -5 q20 -11 40 5 q-6 14 -40 6 q-34 8 -40 -6 z" fill="${o.mus}"/>` : '';
    const glasses = o.glasses ? `<g fill="rgb(255 255 255 / .18)" stroke="#1a1a1a" stroke-width="6"><circle cx="164" cy="226" r="25"/><circle cx="236" cy="226" r="25"/><path d="M189 224 q11 -8 22 0" fill="none"/></g>` : '';
    return `<svg class="person ${who} ${extra}" id="${id}" viewBox="-20 20 440 470" data-voice="${who === 'ravi' ? 'ravi' : who}">
      <g class="ink">${ink}</g><g class="ol">${outline}</g><g class="body">${body}</g>
      <path d="M200 342 l-34 0 l34 44 l34 -44 z" fill="${o.shirt2}"/>${stripe}
      <rect x="236" y="392" width="96" height="30" rx="6" fill="#fff" opacity=".92"/><text x="284" y="413" text-anchor="middle" font-family="Inter" font-weight="800" font-size="12.5" fill="#0d0d0f">${o.tag}</text>
      <rect x="190" y="48" width="20" height="124" rx="6" fill="${o.helmet2}" opacity=".7"/>
      ${hair}${beard}
      <g class="cheek" fill="#ff5a3c" opacity=".18"><circle cx="146" cy="266" r="15"/><circle cx="254" cy="266" r="15"/></g>
      <g class="brows" fill="#1d1512"><rect class="bl" x="144" y="188" width="40" height="10" rx="5"/><rect class="br" x="216" y="188" width="40" height="10" rx="5"/></g>
      <g class="eyes"><g class="open"><ellipse cx="164" cy="226" rx="10.5" ry="14" fill="#16100d"/><ellipse cx="236" cy="226" rx="10.5" ry="14" fill="#16100d"/>
        <circle cx="168" cy="220" r="3.6" fill="#fff"/><circle cx="240" cy="220" r="3.6" fill="#fff"/></g>
        <g class="shut" opacity="0" fill="none" stroke="#16100d" stroke-width="6" stroke-linecap="round"><path d="M151 228 q13 10 26 0"/><path d="M223 228 q13 10 26 0"/></g></g>
      ${glasses}
      <path d="M200 236 q-9 22 3 28" fill="none" stroke="${o.dark}" stroke-width="6" stroke-linecap="round"/>
      <g class="mouth"><ellipse class="mo" cx="200" cy="290" rx="25" ry="4" fill="#4a1414"/><path class="mt" d="M186 300 q14 6 28 0" fill="none" stroke="#ff8a8a" stroke-width="0"/>
        <path class="mc" d="M178 286 q22 17 44 0" fill="none" stroke="#3a1a10" stroke-width="6.5" stroke-linecap="round"/></g>
      ${mus}${extra.includes('withchai') ? '' : ''}
    </svg>`;
  }

  // brows and the mouth follow the mood and the voice; eyes blink on a fixed, seeded rhythm
  const MOODS = { neutral: [0, 0, 0], worried: [-13, 13, -4], happy: [0, 0, -8], angry: [14, -14, 4], shock: [-6, 6, -14], smug: [-4, 10, -2] };
  function face(svg, { voice = null, mood = 'neutral', seed = 1, moods = null } = {}) {
    const bl = svg.querySelector('.bl'), br = svg.querySelector('.br');
    const mo = svg.querySelector('.mo'), mc = svg.querySelector('.mc');
    const open = svg.querySelector('.eyes .open'), shut = svg.querySelector('.eyes .shut');
    let last = '';
    const period = 3.1 + (seed % 7) * 0.23;
    frame((t) => {
      let m = mood;
      if (moods) for (const [t0, mm] of moods) if (t >= t0) m = mm;
      const lv = voice ? level(t, voice) : 0;
      const sleep = m === 'sleep';
      const blink = !sleep && ((t + seed * 0.71) % period) < 0.11;
      const [a, b, dy] = MOODS[sleep ? 'neutral' : m] || MOODS.neutral;
      const key = `${m}|${blink}|${lv.toFixed(2)}`;
      if (key === last) return;
      last = key;
      bl.setAttribute('transform', `translate(0 ${dy}) rotate(${a} 164 193)`);
      br.setAttribute('transform', `translate(0 ${dy}) rotate(${b} 236 193)`);
      const shocked = m === 'shock';
      const ry = shocked ? 15 + lv * 6 : 3 + lv * 19;
      mo.setAttribute('ry', ry.toFixed(1));
      mo.setAttribute('opacity', shocked || lv > 0.04 ? 1 : 0);
      mc.setAttribute('opacity', shocked || lv > 0.04 ? 0 : 1);
      mc.setAttribute('d', m === 'worried' || m === 'angry' ? 'M180 296 q20 -12 40 0' : m === 'sleep' ? 'M184 290 q16 6 32 0' : 'M178 286 q22 17 44 0');
      open.setAttribute('opacity', sleep || blink ? 0 : 1);
      shut.setAttribute('opacity', sleep || blink ? 1 : 0);
    });
  }

  // ── machines ─────────────────────────────────────────────────────────────────────────────────────────
  const PUMP = `<svg viewBox="0 0 800 440" class="pump"><ellipse cx="400" cy="410" rx="380" ry="22" fill="rgb(0 0 0 / .22)"/>
    <g stroke="#0d0d0f" stroke-width="7" stroke-linejoin="round">
      <rect x="34" y="330" width="732" height="46" rx="8" fill="#3b4150"/>
      <rect x="560" y="40" width="70" height="130" fill="#8a95a8"/><rect x="544" y="30" width="102" height="24" rx="5" fill="#a3adbf"/>
      <rect x="660" y="214" width="140" height="62" fill="#8a95a8"/><rect x="650" y="202" width="24" height="86" rx="5" fill="#a3adbf"/>
      <circle cx="594" cy="246" r="96" fill="#7c8799"/><circle cx="594" cy="246" r="40" fill="#5d6778"/>
      <rect x="540" y="300" width="110" height="34" fill="#5d6778"/>
      <rect x="66" y="166" width="312" height="166" rx="24" fill="#4a6fa5"/>
      <rect x="44" y="190" width="34" height="118" rx="8" fill="#3d5f91"/>
      <rect x="168" y="124" width="96" height="48" rx="8" fill="#3d5f91"/>
      <path class="guard" d="M372 214 h126 v92 h-126 z" fill="#ff8a1f"/>
    </g>
    <g stroke="#0d0d0f" stroke-width="4" opacity=".35"><path d="M110 196 v110 M146 196 v110 M182 196 v110 M218 196 v110 M254 196 v110 M290 196 v110 M326 196 v110"/></g>
    <path d="M384 226 l26 -12 M384 250 l48 -36 M386 276 l74 -62 M404 296 l86 -76 M440 304 l58 -50 M476 304 l22 -20" stroke="#0d0d0f" stroke-width="7" opacity=".6"/>
    <rect x="230" y="270" width="104" height="40" rx="6" fill="#fff" stroke="#0d0d0f" stroke-width="4"/>
    <text x="282" y="298" text-anchor="middle" font-family="JetBrains Mono" font-weight="600" font-size="22" fill="#0d0d0f">P-101</text>
  </svg>`;

  const MCC = (label = 'MCC-4') => `<svg viewBox="0 0 240 440" class="mcc"><g stroke="#0d0d0f" stroke-width="7" stroke-linejoin="round">
      <rect x="10" y="10" width="220" height="420" rx="14" fill="#8b93a1"/><path d="M120 22 v396" fill="none"/>
      <rect x="146" y="180" width="54" height="96" rx="10" fill="#2b2b30"/><rect class="iso" x="158" y="196" width="30" height="64" rx="8" fill="#e5261b"/>
      <circle cx="60" cy="120" r="16" fill="#36c46a"/><circle cx="60" cy="170" r="16" fill="#e5261b"/></g>
      <rect x="30" y="40" width="80" height="34" rx="6" fill="#fff" stroke="#0d0d0f" stroke-width="4"/>
      <text x="70" y="64" text-anchor="middle" font-family="JetBrains Mono" font-weight="600" font-size="19" fill="#0d0d0f">${label}</text>
    </svg>`;

  const LOCK = (txt = '47', fill = '#ffd21f') => `<svg viewBox="0 0 200 250" class="padlock"><g stroke="#0d0d0f" stroke-width="12" stroke-linejoin="round">
      <path class="shackle" d="M52 112 V74 a48 48 0 0 1 96 0 V112" fill="none" stroke-linecap="round" stroke-width="24"/>
      <rect x="20" y="104" width="160" height="136" rx="22" fill="${fill}"/></g>
      <text x="100" y="200" text-anchor="middle" font-family="Anton" font-size="78" fill="#0d0d0f">${txt}</text></svg>`;

  // a hidden lock with one letter of H-U-N-A-R
  const HL = (letter) => `<div class="hlock"><svg viewBox="0 0 46 56"><path d="M12 24 V16 a11 11 0 0 1 22 0 V24" fill="none" stroke="#0d0d0f" stroke-width="5"/>
      <rect x="4" y="22" width="38" height="32" rx="6" fill="#ffd21f" stroke="#0d0d0f" stroke-width="3.5"/>
      <text x="23" y="47" text-anchor="middle" font-family="Anton" font-size="21" fill="#0d0d0f">${letter}</text></svg></div>`;

  const WAVE = (n = 24, h = 120, color = '#0d0d0f', w = 12, gap = 8) =>
    `<div class="wave" style="display:flex;align-items:center;gap:${gap}px;height:${h}px">${Array.from({ length: n }, () => `<i style="display:block;width:${w}px;height:${h}px;border-radius:${w}px;background:${color};transform-origin:50% 50%"></i>`).join('')}</div>`;
  // bars follow a voice (or a constant 0..1 function) every frame
  function waveFollow(waveEl, src, seed = 3) {
    const bars = Array.from(waveEl.querySelectorAll('i'));
    const rnd = Film.rand(seed), ph = bars.map(() => rnd() * 6.28), sp = bars.map(() => 7 + rnd() * 9);
    let last = -1;
    frame((t) => {
      const lv = typeof src === 'function' ? src(t) : level(t, src);
      const q = Math.round(t * 60);
      if (q === last) return;
      last = q;
      bars.forEach((b, k) => {
        const env = 0.5 + 0.5 * Math.sin(k / bars.length * Math.PI);
        const v = 0.08 + lv * env * (0.55 + 0.45 * Math.sin(t * sp[k] + ph[k]));
        b.style.transform = `scaleY(${clamp(v, 0.06, 1).toFixed(3)})`;
      });
    });
  }

  function phone(src, w = 360, extra = '') {
    const h = Math.round(w * 2.1);
    return `<div class="phone ${extra}" style="width:${w}px;height:${h}px"><div class="notch"></div><div class="scr">${src ? `<img src="${src}" alt="">` : ''}</div></div>`;
  }

  // ── layout, stickers, captions ──────────────────────────────────────────────────────────────────────
  function zones(el, { bg = 'var(--paper)', dark = false, dots = null } = {}) {
    if (dark) el.classList.add('on-dark');
    el.insertAdjacentHTML('beforeend', `<div class="bg" style="background:${bg}"></div>${dots ? `<div class="dots" style="color:${dots}"></div>` : ''}
      <div class="art"><div class="cam"></div></div><div class="hdr"></div><div class="cap"></div>`);
    return { art: el.querySelector('.art .cam'), hdr: el.querySelector('.hdr'), cap: el.querySelector('.cap'), bg: el.querySelector('.bg') };
  }
  const add = (parent, html) => { parent.insertAdjacentHTML('beforeend', html); return parent.lastElementChild; };
  const place = (node, x, y, w, h) => { node.style.left = x + 'px'; node.style.top = y + 'px'; if (w) node.style.width = w + 'px'; if (h) node.style.height = h + 'px'; return node; };
  function fig(parent, html, x, y, w, h) { const d = add(parent, `<div class="fig">${html}</div>`); return place(d, x, y, w, h); }
  function sticker(parent, html, x, y, cls = '', rot = -3) {
    const s = add(parent, `<div class="stk ${cls}">${html}</div>`);
    place(s, x, y);
    s.dataset.rot = rot;
    gsap.set(s, { rotation: rot, scale: 0, opacity: 0 });
    return s;
  }
  function pop(tl, node, t, { rot = null, from = -14, dur = 0.42, ease = 'back.out(2.6)' } = {}) {
    const r = rot != null ? rot : +(node.dataset.rot || 0);
    tl.fromTo(node, { scale: 0, opacity: 0, rotation: r + from }, { scale: 1, opacity: 1, rotation: r, duration: dur, ease }, t);
  }
  function out(tl, node, t, dur = 0.18) { tl.to(node, { scale: 0.6, opacity: 0, duration: dur, ease: 'power2.in' }, t); }

  const SPK = { ravi: ['Ravi', '#36c46a'], hunar: ['Hunar', '#ff5a3c'], ramesh: ['Ramesh-ji', '#ffd21f'], arjun: ['Arjun', '#ff8a1f'] };
  // one spoken line: speaker chip, Hinglish words that pop as they are said, the English under it
  function caption(tl, capEl, id, { from = null, to = null, big = false, who = null, spk = true } = {}) {
    const c = C(id);
    const [name, color] = SPK[c.voice] || ['', '#fff'];
    const d = add(capEl, `<div class="cl${big ? ' big' : ''}${c.words.length > 8 ? ' long' : ''}">${spk ? `<div class="spk" style="color:${color}"><span class="dot"></span><span style="color:#fff">${who || name}</span></div>` : ''}
      <div class="hl"></div><div class="en">${c.en || ''}</div></div>`);
    const hl = d.querySelector('.hl');
    hl.innerHTML = c.words.map((w) => `<span class="wr"><span class="w">${w.w.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</span></span>`).join(' ');
    const spans = Array.from(hl.querySelectorAll('.w'));
    const t0 = from != null ? from : c.start - 0.14;
    tl.fromTo(d, { opacity: 0, y: 26 }, { opacity: 1, y: 0, duration: 0.2, ease: 'power2.out' }, t0);
    spans.forEach((s, k) => {
      const w = c.words[k];
      tl.fromTo(s, { opacity: 0.16, y: 22, scale: 0.8 }, { opacity: 1, y: 0, scale: 1, duration: 0.24, ease: 'back.out(3)' }, Math.max(t0, w.s - 0.05));
    });
    tl.fromTo(d.querySelector('.en'), { opacity: 0 }, { opacity: 1, duration: 0.25 }, Math.max(t0, c.start + 0.15));
    if (to != null) tl.to(d, { opacity: 0, y: -18, duration: 0.16, ease: 'power2.in' }, to - 0.16);
    return d;
  }
  // a run of lines in one caption zone: each stays until the next one starts
  function captions(tl, capEl, ids, end, opts = {}) {
    ids.forEach((id, k) => {
      const next = k + 1 < ids.length ? C(ids[k + 1]).start - 0.16 : end;
      caption(tl, capEl, id, { ...opts, to: next });
    });
  }
  // a power's title: the counter, then the two words slam in
  function title(tl, hdr, n, text, t, color = 'var(--ink)') {
    const fs = land ? 150 : Math.min(136, Math.floor(952 / (text.length * 0.47)));
    hdr.innerHTML = `<span class="num">${String(n).padStart(2, '0')}<span style="opacity:.55">/06</span></span><span class="ttl" style="color:${color};font-size:${fs}px${land ? '' : ';white-space:nowrap'}">${text}</span>`;
    const ttl = hdr.querySelector('.ttl'), num = hdr.querySelector('.num');
    tl.fromTo(num, { y: -30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.25, ease: 'back.out(2)' }, t);
    tl.fromTo(ttl, { scale: 2.1, opacity: 0, rotation: -6 }, { scale: 1, opacity: 1, rotation: -2, duration: 0.34, ease: 'expo.out' }, t + 0.03);
    return { ttl, num };
  }
  // a decaying shake (style.translate, so it adds to the GSAP transforms)
  function shake(node, t0, dur, amp = 14, f1 = 83, f2 = 71) {
    frame((t) => {
      const p = t - t0;
      if (p < 0 || p > dur) { if (node.style.translate) node.style.translate = ''; return; }
      const a = amp * Math.exp(-p * 5 / dur);
      node.style.translate = `${(Math.sin(p * f1) * a).toFixed(2)}px ${(Math.cos(p * f2) * a * 0.7).toFixed(2)}px`;
    });
  }
  // a steady rattle while t is in [a, b)
  function rattle(node, a, b, amp = 5) {
    frame((t) => {
      if (t < a || t >= b) { if (node.style.translate) node.style.translate = ''; return; }
      node.style.translate = `${(Math.sin(t * 97) * amp).toFixed(2)}px ${(Math.cos(t * 113) * amp * 0.6).toFixed(2)}px`;
    });
  }
  // show a node only for [a, b) (for the hidden locks and the flash frames)
  function window_(tl, node, a, b) { tl.set(node, { opacity: 0 }, 0); tl.set(node, { opacity: 1 }, a); tl.set(node, { opacity: 0 }, b); }

  window.K2 = { land, PEOPLE, person, face, PUMP, MCC, LOCK, HL, WAVE, waveFollow, phone, zones, add, place, fig, sticker, pop, out,
    caption, captions, title, shake, rattle, flash: window_ };
})();
