/* Cold open, the problem and the title. Every figure is the home page's (#why), with its source on screen. */
(function () {
  const { C, S, W, X, frame, ico, LOGO, clamp, prog, ease } = window.K;

  // ── HOOK: "Every day, three workers die in India's factories." ─────────────────────────────────────────────
  const hk = S('hook');
  Film.scene({ id: 'hook', start: hk.start, end: hk.end, build(tl, el) {
    const css = document.createElement('style');
    css.textContent = `
    #hook .glow { position: absolute; left: 50%; top: 46%; width: 1800px; height: 1200px; margin: -600px 0 0 -900px; border-radius: 50%;
      background: radial-gradient(closest-side, rgb(217 80 63 / .30), rgb(217 80 63 / .07) 55%, transparent 100%); opacity: 0; }
    #hook .cam { position: absolute; inset: 0; }
    #hook .txt { position: absolute; left: 190px; top: 250px; }
    #hook .l1 { font: 700 92px/1.1 var(--display); color: var(--body); letter-spacing: -.02em; }
    #hook .l2 { display: flex; align-items: baseline; gap: 36px; margin-top: 6px; }
    #hook .n3 { font: 800 360px/.86 var(--display); color: #ef5a48; letter-spacing: -.05em; transform-origin: 50% 70%; display: inline-block; }
    #hook .wd { font: 800 168px/1 var(--display); letter-spacing: -.035em; color: var(--text); display: inline-block; }
    #hook .l3 { font: 700 92px/1.15 var(--display); color: var(--text); letter-spacing: -.02em; margin-top: 18px; }
    #hook .src { position: absolute; right: 64px; bottom: 44px; font: 500 21px/1.4 var(--font); color: var(--muted); text-align: right; }
    `;
    el.appendChild(css);
    el.insertAdjacentHTML('beforeend', `<div class="bg-night"></div><div class="grid"></div><div class="glow"></div>
      <div class="cam"><div class="txt">
        <div class="mask"><div class="line l1">Every day,</div></div>
        <div class="l2"><span class="n3">3</span><span class="mask" style="display:inline-block"><span class="line wd">workers die</span></span></div>
        <div class="mask"><div class="line l3">in India’s factories.</div></div>
      </div></div>
      <div class="src">DGFASLI data, obtained by RTI · registered factories, 2017–2020<br>On average 3 deaths and 11 injuries a day</div>`);
    const q = (s) => el.querySelector(s);
    tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.5, ease: 'power2.out' }, 0);
    tl.fromTo(q('.l1'), { yPercent: 110 }, { yPercent: 0, duration: 0.7 }, W('n_hook', 0) - 0.12);
    const boom = X('boom');
    tl.fromTo(q('.n3'), { scale: 1.9, opacity: 0, filter: 'blur(18px)' }, { scale: 1, opacity: 1, filter: 'blur(0px)', duration: 0.42, ease: 'expo.out' }, boom - 0.03);
    tl.fromTo(q('.wd'), { yPercent: 110 }, { yPercent: 0, duration: 0.7 }, W('n_hook', 3) - 0.1);
    tl.fromTo(q('.l3'), { yPercent: 110 }, { yPercent: 0, duration: 0.7 }, W('n_hook', 5) - 0.1);
    tl.fromTo(q('.glow'), { opacity: 0 }, { opacity: 1, duration: 0.15, ease: 'power1.out' }, boom);
    tl.to(q('.glow'), { opacity: 0.45, duration: 1.6, ease: 'power2.out' }, boom + 0.15);
    tl.fromTo(q('.src'), { opacity: 0 }, { opacity: 1, duration: 0.6 }, boom + 0.6);
    tl.fromTo(q('.cam'), { scale: 1 }, { scale: 1.06, duration: hk.end - hk.start + 0.6, ease: 'none' }, 0);
    // the boom shakes the frame for half a second
    const txt = q('.txt');
    frame((t) => {
      const p = t - boom;
      if (p < 0 || p > 0.6) { txt.style.translate = '0px 0px'; return; }
      const a = 14 * Math.exp(-p * 9);
      txt.style.translate = `${(Math.sin(p * 83) * a).toFixed(2)}px ${(Math.cos(p * 71) * a * 0.7).toFixed(2)}px`;
    });
    tl.to(q('.cam'), { opacity: 0, filter: 'blur(14px)', duration: 0.35, ease: 'power2.in' }, hk.end - 0.25);
    tl.to(q('.src'), { opacity: 0, duration: 0.3 }, hk.end - 0.25);
  } });

  // ── PROBLEM: 1 in 10 during maintenance · the English PDF · the senior's head ──────────────────────────────
  const pr = S('prob');
  Film.scene({ id: 'prob', start: pr.start, end: pr.end, build(tl, el) {
    const css = document.createElement('style');
    css.textContent = `
    #prob .beat { position: absolute; inset: 0; opacity: 0; }
    #prob .h { position: absolute; left: 150px; top: 230px; font: 800 112px/1.04 var(--display); letter-spacing: -.03em; }
    #prob .h .soft { color: var(--muted); }
    #prob .sub { position: absolute; left: 154px; font: 600 46px/1.25 var(--font); color: var(--body); }
    #prob .src { position: absolute; right: 64px; bottom: 44px; font: 500 21px/1.4 var(--font); color: var(--muted); text-align: right; }
    /* beat A */
    #prob .people { position: absolute; left: 150px; top: 640px; display: flex; gap: 30px; }
    #prob .pp { width: 116px; height: 150px; color: #3f3f46; display: grid; place-items: center; }
    #prob .pp svg { width: 116px; height: 150px; }
    #prob .pp.red { color: #ef5a48; }
    /* beat B: the SOP, a white page in a dark room */
    #prob .rig { position: absolute; left: 980px; top: 200px; width: 820px; height: 640px; transform-origin: 50% 50%; }
    #prob .sheet { position: absolute; inset: 0; border-radius: 22px; background: linear-gradient(180deg, #f4f4f5, #e4e4e7); color: #18181b;
      box-shadow: 0 90px 160px -40px rgb(0 0 0 / .9), 0 30px 60px -30px rgb(0 0 0 / .7); padding: 46px 54px; overflow: hidden; }
    #prob .sheet .hd { display: flex; justify-content: space-between; font: 700 22px/1 var(--font); color: #52525b; letter-spacing: .04em; padding-bottom: 18px; border-bottom: 2px solid #a1a1aa; }
    #prob .sheet h4 { margin: 26px 0 18px; font: 800 38px/1.15 var(--display); color: #0a0a0a; letter-spacing: -.01em; }
    #prob .sheet p { margin: 0 0 14px; font: 500 25px/1.42 var(--font); color: #3f3f46; }
    #prob .sheet p b { color: #0a0a0a; }
    #prob .sheet .tags { position: absolute; left: 54px; bottom: 40px; display: flex; gap: 12px; }
    #prob .sheet .tag { padding: 9px 16px; border-radius: 10px; background: #0a0a0a; color: #fafafa; font: 700 22px/1 var(--font); }
    #prob .sheet .hl { position: absolute; left: 44px; right: 44px; height: 76px; top: 262px; background: rgb(214 180 108 / .38); border-radius: 8px; transform-origin: 0 50%; }
    #prob .office { position: absolute; left: 1390px; top: 96px; width: 460px; height: 330px; border-radius: 18px; border: 2px solid #3f3f46; background: rgb(24 24 27 / .7); opacity: 0; }
    #prob .office span { position: absolute; left: 0; top: 344px; white-space: nowrap; font: 600 20px/1.2 var(--font); color: var(--muted); }
    #prob .dist { position: absolute; left: 1390px; top: 476px; font: 700 26px/1.2 var(--mono); color: var(--watch); opacity: 0; }
    /* beat C: the senior */
    #prob .sen { position: absolute; left: 1060px; top: 250px; width: 700px; }
    #prob .av { position: relative; width: 300px; height: 300px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #3f3f46, #18181b);
      border: 2px solid #52525b; display: grid; place-items: center; font: 800 120px/1 var(--display); color: #d4d4d8; margin: 0 auto; }
    #prob .ring { position: absolute; left: 50%; top: 150px; width: 300px; height: 300px; margin-left: -150px; border-radius: 50%; border: 2px solid rgb(140 196 166 / .5); opacity: 0; }
    #prob .sen .nm { margin-top: 40px; text-align: center; font: 800 64px/1 var(--display); }
    #prob .sen .rl { margin-top: 16px; text-align: center; font: 500 30px/1.3 var(--font); color: var(--body); }
    #prob .sen .ret { display: flex; justify-content: center; margin-top: 26px; }
    #prob .sen .ret .chip { border-color: rgb(214 180 108 / .6); color: var(--watch); font-size: 26px; padding: 12px 24px; }
    `;
    el.appendChild(css);
    const person = '<svg viewBox="0 0 58 75" fill="currentColor"><circle cx="29" cy="20" r="11"/><path d="M14 13c2-8 9-12 15-12s13 4 15 12z"/><rect x="10" y="12" width="38" height="4" rx="2"/><path d="M8 75V52c0-11 9-19 21-19s21 8 21 19v23z"/></svg>';
    el.insertAdjacentHTML('beforeend', `<div class="bg-night"></div><div class="grid"></div>
      <div class="beat a">
        <div class="h"><div class="mask"><div class="line">At least <span style="color:#ef5a48">1 in 10</span></div></div></div>
        <div class="sub" style="top:380px">of fatal accidents happen during maintenance,<br>with the machine opened up for repair.</div>
        <div class="people">${Array.from({ length: 10 }, (_, k) => `<div class="pp${k === 0 ? ' red' : ''}">${person}</div>`).join('')}</div>
        <div class="src">EU-OSHA, Maintenance and OSH: a statistical picture<br>EUROSTAT data: 10–15% of fatal accidents</div>
      </div>
      <div class="beat b">
        <div class="h"><div class="mask"><div class="line">The procedure?</div></div></div>
        <div class="sub" style="top:380px">An English PDF,<br><span class="where">back in the office.</span></div>
        <div class="office"><span>Admin block</span></div><div class="dist">a walk away from the pump</div>
        <div class="rig"><div class="sheet">
          <div class="hd"><span>SOP-P101-02 · REV 4</span><span>PUMP HOUSE · LINE 2</span></div>
          <h4>Centrifugal pump P-101:<br>abnormal vibration</h4>
          <div class="hl"></div>
          <p><b>3.</b> Isolate the drive at the MCC, apply personal lock and tag, and verify zero energy by a try-start.</p>
          <p><b>5.</b> Check coupling alignment with a dial gauge (0.05 mm TIR) before inspecting bearings.</p>
          <p><b>6.</b> Check foundation bolts and pipe supports for looseness.</p>
          <div class="tags"><span class="tag t1">English</span><span class="tag t2">PDF · 14 pages</span></div>
        </div></div>
      </div>
      <div class="beat c">
        <div class="h"><div class="mask"><div class="line">The real know-how?</div></div></div>
        <div class="sub" style="top:380px">In one senior’s head.</div>
        <div class="sen"><div class="ring r1"></div><div class="ring r2"></div><div class="ring r3"></div>
          <div class="av">R</div><div class="nm">Ramesh-ji</div><div class="rl">Senior technician · 22 years on Line 2</div>
          <div class="ret"><span class="chip">${ico('alert')}Retires next year</span></div></div>
      </div>`);
    const q = (s) => el.querySelector(s), qa = (s) => Array.from(el.querySelectorAll(s));
    tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.3 }, pr.start - 0.15);
    const a = q('.beat.a'), b = q('.beat.b'), c = q('.beat.c');
    const p1 = C('n_prob1'), p2 = C('n_prob2'), p3 = C('n_prob3');
    // A
    tl.fromTo(a, { opacity: 0 }, { opacity: 1, duration: 0.25 }, pr.start - 0.1);
    tl.fromTo(a.querySelector('.h .line'), { yPercent: 110 }, { yPercent: 0, duration: 0.6 }, p1.start - 0.1);
    tl.fromTo(a.querySelector('.sub'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.6 }, W('n_prob1', 5) - 0.15);
    tl.fromTo(qa('.beat.a .pp'), { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.5, stagger: 0.05 }, p1.start + 0.05);
    tl.fromTo(q('.beat.a .pp.red'), { scale: 1 }, { scale: 1.12, duration: 0.3, ease: 'back.out(3)' }, W('n_prob1', 2));
    tl.fromTo(a.querySelector('.src'), { opacity: 0 }, { opacity: 1, duration: 0.5 }, p1.start + 0.6);
    tl.to(a, { opacity: 0, x: -60, duration: 0.3, ease: 'power2.in' }, p2.start - 0.3);
    // B
    tl.fromTo(b, { opacity: 0 }, { opacity: 1, duration: 0.2 }, p2.start - 0.15);
    tl.fromTo(b.querySelector('.h .line'), { yPercent: 110 }, { yPercent: 0, duration: 0.6 }, p2.start - 0.1);
    tl.fromTo(b.querySelector('.sub'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.5 }, W('n_prob2', 2) - 0.1);
    tl.fromTo(q('.rig'), { y: 900, rotation: 8, opacity: 1 }, { y: 0, rotation: -3, duration: 0.8, ease: 'expo.out' }, p2.start - 0.05);
    tl.fromTo(q('.sheet .hl'), { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: 'power2.inOut' }, p2.start + 0.55);
    tl.fromTo(q('.tag.t1'), { scale: 0.4, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.35, ease: 'back.out(2.5)' }, W('n_prob2', 3) - 0.05);
    tl.fromTo(q('.tag.t2'), { scale: 0.4, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.35, ease: 'back.out(2.5)' }, W('n_prob2', 4) - 0.05);
    const away = W('n_prob2', 5) - 0.1;
    tl.to(q('.rig'), { x: 230, y: -309, scale: 0.43, rotation: 0, filter: 'brightness(.55) blur(1px)', duration: 0.9, ease: 'power3.inOut' }, away);
    tl.fromTo(q('.office'), { opacity: 0 }, { opacity: 1, duration: 0.5 }, away + 0.35);
    tl.fromTo(q('.dist'), { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.5 }, away + 0.6);
    tl.to(b, { opacity: 0, x: -60, duration: 0.3, ease: 'power2.in' }, p3.start - 0.3);
    // C
    tl.fromTo(c, { opacity: 0 }, { opacity: 1, duration: 0.2 }, p3.start - 0.15);
    tl.fromTo(c.querySelector('.h .line'), { yPercent: 110 }, { yPercent: 0, duration: 0.6 }, p3.start - 0.1);
    tl.fromTo(c.querySelector('.sub'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.5 }, W('n_prob3', 3) - 0.1);
    tl.fromTo(q('.sen'), { opacity: 0, y: 60, scale: 0.94 }, { opacity: 1, y: 0, scale: 1, duration: 0.8 }, p3.start - 0.05);
    tl.fromTo(q('.ret'), { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.5 }, W('n_prob3', 4));
    qa('.ring').forEach((r, k) => {
      const t0 = p3.start + 0.3 + k * 0.55;
      tl.fromTo(r, { scale: 1, opacity: 0.7 }, { scale: 2.1, opacity: 0, duration: 1.6, ease: 'power1.out' }, t0);
    });
    tl.to(el, { opacity: 0, scale: 1.04, duration: 0.3, ease: 'power2.in' }, pr.end - 0.2);
  } });

  // ── TITLE: the mark draws, the name lands, the phrase rotates ─────────────────────────────────────────────
  const ti = S('title');
  Film.scene({ id: 'title', start: ti.start, end: ti.end, build(tl, el) {
    const css = document.createElement('style');
    css.textContent = `
    #title .flash { position: absolute; inset: 0; background: #fff; opacity: 0; }
    #title .zoom { position: absolute; inset: 0; transform-origin: 50% 46%; }
    #title .lock { position: absolute; left: 50%; top: 300px; transform: translateX(-50%); display: flex; align-items: center; gap: 44px; }
    #title .mark { width: 230px; height: 230px; filter: drop-shadow(0 30px 60px rgb(0 0 0 / .6)); }
    #title .mark .m-bg { fill: #0a0a0a; stroke: #3f3f46; stroke-width: .4; }
    #title .name { font: 800 210px/1 var(--display); letter-spacing: -.045em; }
    #title .deva { font: 700 88px/1 var(--deva); color: var(--muted); margin-left: 8px; }
    #title .tag { position: absolute; left: 0; right: 0; top: 640px; text-align: center; font: 700 64px/1.2 var(--display); letter-spacing: -.02em; color: var(--body); }
    #title .rot { position: relative; display: inline-block; height: 1.2em; width: 560px; text-align: left; vertical-align: top; overflow: hidden; }
    #title .rot span { position: absolute; left: 0; top: 0; color: var(--text); white-space: nowrap; }
    #title .chips { position: absolute; left: 0; right: 0; top: 790px; display: flex; justify-content: center; gap: 16px; }
    `;
    el.appendChild(css);
    const phrases = ['at 2 a.m.', 'in Hinglish.', 'in Tamil.', 'over pump noise.', 'on every shift.'];
    el.insertAdjacentHTML('beforeend', `<div class="bg-night"></div><div class="grid"></div><div class="zoom">
      <div class="lock">${LOGO()}<div><span class="name">Hunar</span><span class="deva" lang="hi">हुनर</span></div></div>
      <div class="tag">The voice of your best technician, <span class="rot">${phrases.map((p) => `<span>${p}</span>`).join('')}</span></div>
      <div class="chips"><span class="chip"><span class="dot"></span>Gemini Live</span><span class="chip">Gemini Enterprise</span><span class="chip">Agent Search</span></div>
      </div><div class="flash"></div>`);
    const q = (s) => el.querySelector(s), qa = (s) => Array.from(el.querySelectorAll(s));
    const t0 = ti.start;
    tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.05 }, t0 - 0.05);
    tl.fromTo(q('.flash'), { opacity: 0.85 }, { opacity: 0, duration: 0.6, ease: 'power2.out' }, t0);
    const line = q('.m-line');
    tl.fromTo(line, { attr: { 'stroke-dasharray': '19 19', 'stroke-dashoffset': 19 } }, { attr: { 'stroke-dashoffset': 0 }, duration: 0.45, ease: 'power3.out' }, t0 + 0.05);
    qa('.m-b').forEach((b, k) => {
      const L = [6, 13, 9.5, 4.5][k];
      tl.fromTo(b, { attr: { 'stroke-dasharray': `${L} ${L}`, 'stroke-dashoffset': L } }, { attr: { 'stroke-dashoffset': 0 }, duration: 0.5, ease: 'back.out(2)' }, t0 + 0.3 + k * 0.07);
    });
    tl.fromTo(q('.mark'), { scale: 0.6, rotation: -8 }, { scale: 1, rotation: 0, duration: 0.8, ease: 'back.out(1.8)' }, t0);
    tl.fromTo(q('.name'), { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.6 }, t0 + 0.25);
    tl.fromTo(q('.deva'), { opacity: 0 }, { opacity: 1, duration: 0.6 }, t0 + 0.55);
    tl.fromTo(q('.tag'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.5 }, t0 + 0.55);
    tl.fromTo(qa('.chips .chip'), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.45, stagger: 0.08 }, t0 + 0.9);
    // the phrase rotates: each one rises in, holds, rises out; the last one stays
    const spans = qa('.rot span');
    const step = Math.min(0.5, (ti.end - t0 - 1.4) / phrases.length);
    spans.forEach((s, k) => {
      const at = t0 + 0.65 + k * step;
      tl.fromTo(s, { yPercent: 110, opacity: 0 }, { yPercent: 0, opacity: 1, duration: 0.3, ease: 'power3.out' }, at);
      if (k < spans.length - 1) tl.to(s, { yPercent: -110, opacity: 0, duration: 0.25, ease: 'power2.in' }, at + step - 0.05);
    });
    // exit: dive through the mark into the floor
    tl.to(q('.zoom'), { scale: 5, opacity: 0, filter: 'blur(10px)', duration: 0.55, ease: 'power3.in' }, ti.end - 0.4);
    tl.to(el, { opacity: 0, duration: 0.2 }, ti.end - 0.05);
  } });
})();
