/* HOOK · PROBLEM · HARD STOP · DROP */
(function () {
  const { C, S, B, W, X, frame, ico, LOGO, clamp, prog } = window.K;
  const { person, face, PUMP, MCC, HL, WAVE, waveFollow, phone, zones, add, place, fig, sticker, pop, out, caption, captions, shake, rattle, flash } = window.K2;

  const GLOVE = `<svg viewBox="0 0 220 260"><g stroke="#0d0d0f" stroke-width="9" stroke-linejoin="round" fill="#e0a030">
    <path d="M40 250 V130 a22 22 0 0 1 44 0 V70 a22 22 0 0 1 44 0 V60 a22 22 0 0 1 44 0 V86 a20 20 0 0 1 40 0 V180 c0 50 -30 70 -70 70 z"/></g>
    <path d="M84 132 V160 M128 120 V160 M172 112 V160" stroke="#0d0d0f" stroke-width="7" opacity=".5"/></svg>`;

  // the opening frame, also used as the last frame of the loop: yellow, the shaking pump, Ravi with the 47-page PDF
  function hookFrame(el, t0, t1) {
    const z = zones(el, { bg: 'var(--yellow)', dots: '#0d0d0f' });
    const mcc = fig(z.art, MCC('MCC-4'), 14, 70, 150, 275);
    const pump = fig(z.art, PUMP, 150, 210, 650, 357);
    const rv = fig(z.art, person('ravi'), 0, 368, 420, 449);
    const ph = add(z.art, `<div class="fig" style="left:318px;top:430px;width:180px;height:360px;transform:rotate(7deg)">${phone('', 180)}</div>`);
    const scr = ph.querySelector('.scr');
    scr.innerHTML = `<div class="pdf" style="position:absolute;left:0;top:0;width:100%;background:#fff;padding:22px 16px">${Array.from({ length: 60 }, (_, k) =>
      k % 9 === 0 ? `<div style="font:800 13px/1.2 Inter;color:#0d0d0f;margin:10px 0 6px">SOP-P101-0${(k / 9 | 0) + 1} · ${['Isolation', 'Vibration', 'Alignment', 'Bearings', 'Seal', 'Restart', 'Records'][(k / 9) | 0] || 'Notes'}</div>`
        : `<div style="height:6px;border-radius:3px;background:#c9c9cf;margin:7px 0;width:${60 + ((k * 37) % 38)}%"></div>`).join('')}</div>
      <div style="position:absolute;left:10px;right:10px;bottom:12px;padding:6px 8px;border-radius:8px;background:#0d0d0f;color:#fff;font:700 13px/1 Inter;text-align:center">page 1 of 47 · English</div>`;
    const pdf = scr.querySelector('.pdf');
    fig(z.art, GLOVE, 360, 640, 150, 177);
    z.hdr.innerHTML = `<span class="chip">POV</span>
      <div class="stk" style="position:relative;display:block;width:max-content;margin-top:18px;transform:rotate(-2deg);opacity:1">Machine hil rahi hai</div>
      <div class="stk wh" style="position:relative;display:block;width:max-content;margin-top:16px;margin-left:40px;transform:rotate(2deg);opacity:1">aur manual English mein hai</div>`;
    // everything rattles with the pump; the PDF flies past
    rattle(pump, t0, t1, 4.5); rattle(mcc, t0, t1, 2); rattle(rv, t0, t1, 2.5);
    scr.style.background = '#fff';
    frame((t) => { if (t >= t0 && t < t1) pdf.style.transform = `translateY(${-(((t - t0) * 700) % 640).toFixed(1)}px)`; });
    face(rv.querySelector('svg'), { voice: 'ravi', mood: 'worried', seed: 2 });
    return { z, mcc, pump, rv };
  }

  // ── HOOK ──────────────────────────────────────────────────────────────────────────────────────────────
  const hk = S('hook');
  Film.scene({ id: 'hook', start: hk.start, end: hk.end, build(tl, el) {
    const h = hookFrame(el, 0, hk.end + 0.5);
    caption(tl, h.z.cap, 'r_hook', { to: hk.end + 0.2, big: true });
    const lk = add(h.mcc, HL('H'));
    place(lk, 92, 168);
    flash(tl, lk, 0.22, 0.52);
  } });

  // ── PROBLEM: four quick cuts, then the freeze ───────────────────────────────────────────────────────
  const pr = S('prob');
  Film.scene({ id: 'prob', start: pr.start, end: pr.end, build(tl, el) {
    const beat = (bg, dark, dots) => { const d = add(el, '<div style="position:absolute;inset:0"></div>'); return { d, z: zones(d, { bg, dark, dots }) }; };
    const cM = C('r_manual'), cT = C('r_type'), cA = C('r_asli'), cS = C('r_sleep'), fz = B('freeze');
    const b1 = beat('var(--paper)', false, '#0d0d0f'), b2 = beat('var(--blue)', true, '#ffffff'), b3 = beat('var(--mint)', false, '#0d0d0f'),
      b4 = beat('#0b1026', true, '#ffffff'), b5 = beat('var(--yellow)', false, '#0d0d0f');
    const cuts = [[b1, pr.start], [b2, cT.start - 0.12], [b3, cA.start - 0.12], [b4, cS.start - 0.08], [b5, fz.start - 0.25]];
    cuts.forEach(([b, t], k) => { tl.set(b.d, { opacity: 0 }, 0); tl.set(b.d, { opacity: 1 }, t); if (k + 1 < cuts.length) tl.set(b.d, { opacity: 0 }, cuts[k + 1][1]); });
    const big = (z, txt, color = 'var(--ink)') => { z.hdr.innerHTML = `<span class="ttl" style="display:block;font:400 150px/.9 var(--tall);text-transform:uppercase;color:${color}">${txt}</span>`; return z.hdr.firstElementChild; };

    // 1 · the manual: an English PDF, and the office door shuts
    {
      const { z } = b1;
      const h = big(z, 'Manual?');
      tl.fromTo(h, { scale: 1.8, opacity: 0, rotation: -5 }, { scale: 1, opacity: 1, rotation: -2, duration: 0.3, ease: 'expo.out' }, pr.start);
      const sheet = add(z.art, `<div style="position:absolute;left:170px;top:40px;width:470px;height:620px;border-radius:18px;background:#fff;border:6px solid #0d0d0f;box-shadow:14px 14px 0 #0d0d0f;padding:34px 34px;overflow:hidden">
        <div style="display:flex;justify-content:space-between;font:700 17px/1 Inter;color:#52525b;letter-spacing:.04em;padding-bottom:14px;border-bottom:2px solid #a1a1aa"><span>SOP-P101-02 · REV 4</span><span>47 PAGES</span></div>
        <div style="margin:20px 0 14px;font:800 30px/1.12 var(--fun);color:#0d0d0f">Centrifugal pump P-101: abnormal vibration or noise</div>
        ${['3. Isolate P-101 at MCC panel 4, apply your personal lock and tag, and verify zero energy by a try-start.', '4. Check the bearing housings for temperature (above 80 °C is abnormal).', '5. Check coupling alignment with a dial gauge. Limits: 0.05 mm offset, 0.05 mm/100 mm angularity.', '6. Check foundation bolts and pipe supports for looseness.'].map((p) => `<p style="margin:0 0 12px;font:500 19px/1.4 Inter;color:#3f3f46">${p}</p>`).join('')}</div>`);
      tl.fromTo(sheet, { y: 900, rotation: 10 }, { y: 0, rotation: -4, duration: 0.5, ease: 'expo.out' }, pr.start + 0.05);
      const s1 = sticker(z.art, 'English PDF.', 40, 600, '', -6);
      pop(tl, s1, W('r_manual', 1) - 0.05);
      // the door: open edge-on, slams shut on "Office"
      const tOff = W('r_manual', 3) - 0.08;
      const door = add(z.art, `<div style="position:absolute;left:150px;top:40px;width:500px;height:700px;opacity:0">
        <div style="position:absolute;inset:0;border:16px solid #0d0d0f;border-radius:10px;background:#2b2b30"></div>
        <div class="leaf" style="position:absolute;left:16px;top:16px;right:16px;bottom:0;background:#9a6a46;border:6px solid #0d0d0f;transform-origin:0 50%">
          <div style="position:absolute;left:50%;top:70px;transform:translateX(-50%);padding:14px 22px;border-radius:10px;background:#fff;border:5px solid #0d0d0f;font:800 30px/1.1 var(--fun);white-space:nowrap;text-align:center">ADMIN BLOCK<br><span style="font:600 20px Inter">Office · SOP files</span></div>
          <div style="position:absolute;right:40px;top:50%;width:34px;height:34px;border-radius:50%;background:#ffd21f;border:5px solid #0d0d0f"></div>
          <div style="position:absolute;left:40px;right:40px;top:230px;height:150px;border:5px solid rgb(13 13 15 / .35);border-radius:8px"></div>
          <div style="position:absolute;left:40px;right:40px;top:420px;height:150px;border:5px solid rgb(13 13 15 / .35);border-radius:8px"></div></div></div>`);
      tl.set(door, { opacity: 1 }, tOff - 0.12);
      tl.set(sheet, { opacity: 0 }, tOff - 0.12);
      tl.set(s1, { opacity: 0 }, tOff - 0.12);
      tl.fromTo(door.querySelector('.leaf'), { scaleX: 0.12 }, { scaleX: 1, duration: 0.14, ease: 'power3.in' }, tOff - 0.12);
      shake(door, tOff + 0.02, 0.45, 16);
      const s2 = sticker(z.art, 'Office mein.', 430, 640, 'wh', 5);
      pop(tl, s2, tOff + 0.05);
      caption(tl, z.cap, 'r_manual', { to: cT.start - 0.12 });
    }
    // 2 · type it? in gloves? "coupling" becomes "cuddling"
    {
      const { z } = b2;
      const h = big(z, 'Google?', '#fff');
      tl.fromTo(h, { scale: 1.8, opacity: 0, rotation: -5 }, { scale: 1, opacity: 1, rotation: -2, duration: 0.3, ease: 'expo.out' }, cT.start - 0.12);
      const p = add(z.art, `<div style="position:absolute;left:190px;top:10px">${phone('', 420)}</div>`);
      const scr = p.querySelector('.scr');
      scr.style.background = '#fff';
      scr.innerHTML = `<div style="position:absolute;left:26px;right:26px;top:90px;height:84px;border-radius:42px;border:4px solid #d4d4d8;display:flex;align-items:center;gap:14px;padding:0 24px;font:600 36px/1 Inter;color:#0d0d0f">
          ${window.K.ico('search', '', 2.4)}<span class="typed"></span><span class="caret" style="width:3px;height:40px;background:#2f5bff"></span></div>
        <div class="fix" style="position:absolute;left:26px;top:196px;padding:10px 16px;border-radius:12px;background:#fee2e2;color:#b91c1c;font:700 24px/1 Inter;opacity:0">Autocorrect: cuddling</div>
        <div style="position:absolute;left:0;right:0;bottom:0;height:330px;background:#d1d5db;display:grid;grid-template-columns:repeat(10,1fr);gap:8px;padding:14px">${'qwertyuiopasdfghjkl;zxcvbnm,./'.split('').map((ch) => `<div style="border-radius:8px;background:#fff;display:grid;place-items:center;font:500 26px Inter;color:#0d0d0f">${ch}</div>`).join('')}</div>`;
      const typed = scr.querySelector('.typed');
      const word = 'coupling', wrong = 'cuddling';
      const tFix = W('r_type', 2) - 0.05;
      frame((t) => {
        if (t < cT.start - 0.15 || t > fz.end) return;
        const n = clamp(Math.floor((t - (cT.start - 0.1)) / 0.07), 0, word.length);
        const s = t >= tFix ? `<span style="text-decoration:underline wavy #e5261b;text-underline-offset:8px">${wrong}</span>` : word.slice(0, n);
        if (typed.innerHTML !== s) typed.innerHTML = s;
      });
      tl.fromTo(scr.querySelector('.fix'), { opacity: 0, y: -10 }, { opacity: 1, y: 0, duration: 0.2 }, tFix);
      const th1 = fig(z.art, GLOVE, 130, 560, 210, 248), th2 = fig(z.art, GLOVE, 470, 560, 210, 248);
      th2.style.transform = 'scaleX(-1)';
      frame((t) => { if (t < cT.start - 0.2 || t > cA.start) return; const a = Math.sin(t * 30) * 10; th1.style.translate = `0 ${a.toFixed(1)}px`; th2.style.translate = `0 ${(-a).toFixed(1)}px`; });
      const s = sticker(z.art, 'Gloves ≠ typing', 450, 470, 'red', 5);
      pop(tl, s, tFix + 0.05);
      shake(p, tFix, 0.35, 12);
      caption(tl, z.cap, 'r_type', { to: cA.start - 0.12 });
    }
    // 3 · the real manual is Ramesh-ji (lock U on his chai)
    {
      const { z } = b3;
      const h = big(z, 'Ramesh-ji?');
      tl.fromTo(h, { scale: 1.8, opacity: 0, rotation: -5 }, { scale: 1, opacity: 1, rotation: -2, duration: 0.3, ease: 'expo.out' }, cA.start - 0.12);
      const halo = add(z.art, `<svg style="position:absolute;left:250px;top:40px;width:300px;height:90px;overflow:visible" viewBox="0 0 300 90"><ellipse cx="150" cy="45" rx="130" ry="30" fill="none" stroke="#0d0d0f" stroke-width="22"/><ellipse cx="150" cy="45" rx="130" ry="30" fill="none" stroke="#ffd21f" stroke-width="12"/></svg>`);
      const rm = fig(z.art, person('ramesh'), 160, 110, 480, 513);
      face(rm.querySelector('svg'), { voice: 'ramesh', mood: 'happy', seed: 5 });
      const mug = add(z.art, `<div style="position:absolute;left:540px;top:520px;width:170px;height:190px">
        <svg viewBox="0 0 170 190" style="width:100%;height:100%;overflow:visible"><g fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" opacity=".9" class="steam"><path d="M50 50 q-14 -20 0 -40"/><path d="M85 44 q-14 -20 0 -40"/><path d="M120 50 q-14 -20 0 -40"/></g>
        <g stroke="#0d0d0f" stroke-width="9"><path d="M128 96 h18 a26 26 0 0 1 0 52 h-18" fill="none"/><path d="M22 70 h112 v86 a30 30 0 0 1 -30 30 h-52 a30 30 0 0 1 -30 -30 z" fill="#fff"/></g>
        <path d="M30 92 h96" stroke="#c77b3a" stroke-width="12"/><text x="76" y="150" text-anchor="middle" font-family="Anton" font-size="30" fill="#0d0d0f">CHAI</text></svg></div>`);
      const lk = add(mug, HL('U'));
      place(lk, 98, 104);
      lk.style.transform = 'scale(.72) rotate(-8deg)';
      flash(tl, lk, cA.start + 0.1, cS.start - 0.1);
      tl.fromTo(rm, { y: 140, opacity: 0 }, { y: 0, opacity: 1, duration: 0.35, ease: 'back.out(1.6)' }, cA.start - 0.1);
      tl.fromTo(halo, { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.35, ease: 'back.out(2)' }, W('r_asli', 3) - 0.1);
      frame((t) => { halo.style.translate = `0 ${(Math.sin(t * 5) * 6).toFixed(1)}px`; });
      const s = sticker(z.art, 'The real manual<small>22 saal · Line 2</small>', 10, 560, 'wh', -5);
      pop(tl, s, W('r_asli', 1));
      caption(tl, z.cap, 'r_asli', { to: cS.start - 0.08 });
    }
    // 4 · …and he's asleep: 2:07 a.m.
    {
      const { z } = b4;
      const h = big(z, '2:07 AM', '#fff');
      tl.fromTo(h, { scale: 1.8, opacity: 0, rotation: -5 }, { scale: 1, opacity: 1, rotation: -2, duration: 0.3, ease: 'expo.out' }, cS.start - 0.08);
      add(z.art, `<svg style="position:absolute;left:560px;top:20px;width:170px;height:170px" viewBox="0 0 100 100"><path d="M62 8 a42 42 0 1 0 30 62 a34 34 0 1 1 -30 -62 z" fill="#ffd21f" stroke="#0d0d0f" stroke-width="5"/></svg>`);
      const rnd = Film.rand(77);
      add(z.art, `<div>${Array.from({ length: 16 }, () => `<i style="position:absolute;left:${(rnd() * 760) | 0}px;top:${(rnd() * 320) | 0}px;width:6px;height:6px;border-radius:50%;background:#fff;opacity:${(0.4 + rnd() * 0.6).toFixed(2)}"></i>`).join('')}</div>`);
      const rm = fig(z.art, person('ramesh'), 160, 200, 480, 513);
      face(rm.querySelector('svg'), { voice: null, mood: 'sleep', seed: 5 });
      frame((t) => { rm.style.rotate = `${(Math.sin(t * 2.2) * 2.5).toFixed(2)}deg`; });
      const zz = ['Z', 'Z', 'Z'].map((c, k) => add(z.art, `<div style="position:absolute;left:${560 + k * 50}px;top:${250 - k * 70}px;font:400 ${70 + k * 22}px/1 var(--tall);color:#fff">${c}</div>`));
      zz.forEach((n, k) => tl.fromTo(n, { opacity: 0, y: 30, scale: 0.6 }, { opacity: 1, y: 0, scale: 1, duration: 0.3, ease: 'back.out(2)' }, W('r_sleep', 3) - 0.1 + k * 0.12));
      caption(tl, z.cap, 'r_sleep', { to: fz.start - 0.25 });
    }
    // 5 · the freeze: a gloved hand reaching for a running machine
    {
      const { z } = b5;
      const pump = fig(z.art, PUMP, 60, 140, 740, 407);
      const hand = fig(z.art, GLOVE, 300, 560, 220, 260);
      rattle(pump, fz.start - 0.3, fz.start, 4.5);
      tl.fromTo(hand, { y: 260, rotation: 8 }, { y: 0, rotation: -6, duration: 0.3, ease: 'power2.out' }, fz.start - 0.25);
      const ring = add(z.art, `<svg style="position:absolute;left:270px;top:230px;width:380px;height:300px;overflow:visible" viewBox="0 0 380 300"><path d="M190 18 C320 14 370 90 360 160 C350 250 250 290 170 284 C70 276 14 220 20 140 C26 60 110 20 210 24" fill="none" stroke="#e5261b" stroke-width="16" stroke-linecap="round" pathLength="1" stroke-dasharray="1 1"/></svg>`);
      tl.fromTo(ring.querySelector('path'), { attr: { 'stroke-dashoffset': 1 } }, { attr: { 'stroke-dashoffset': 0 }, duration: 0.3, ease: 'power2.out' }, fz.start + 0.02);
      tl.fromTo(z.art, { filter: 'saturate(1) contrast(1)' }, { filter: 'saturate(0.15) contrast(1.15)', duration: 0.05 }, fz.start);
      const s = sticker(z.art, 'Running machine.', 40, 40, 'red', -4);
      pop(tl, s, fz.start + 0.05);
      shake(z.art, fz.start, 0.3, 10);
    }
  } });

  // ── HARD STOP: no stickers, no music. Two plain lines. ──────────────────────────────────────────────
  const st = S('stop');
  Film.scene({ id: 'stop', start: st.start, end: st.end, build(tl, el) {
    const land = window.K2.land;
    el.insertAdjacentHTML('beforeend', `<div class="bg" style="background:#000"></div>
      <div class="mid" style="color:#fff">
        <div class="l1" style="font:800 ${land ? 96 : 84}px/1.08 var(--fun);letter-spacing:-.03em">Every day, <span style="color:#ff5a3c">3 workers</span> die<br>in India’s factories.</div>
        <div class="l2" style="margin-top:${land ? 56 : 64}px;font:700 ${land ? 58 : 54}px/1.15 var(--fun);color:#d4d4d8;letter-spacing:-.02em">At least <span style="color:#ff5a3c">1 in 10</span>, during maintenance.</div>
      </div>
      <div style="position:absolute;left:0;right:0;bottom:${land ? 70 : 420}px;text-align:center;font:500 22px/1.45 var(--font);color:#8b8b94">DGFASLI data via RTI, registered factories, 2017–2020<br>EU-OSHA, EUROSTAT data: 10–15% of fatal accidents</div>`);
    const q = (s) => el.querySelector(s);
    tl.fromTo(q('.l1'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.6, ease: 'power2.out' }, st.start + 0.2);
    tl.fromTo(q('.l2'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.6, ease: 'power2.out' }, st.start + 1.85);
    tl.to(q('.mid'), { opacity: 0, duration: 0.3 }, st.end - 0.35);
  } });

  // ── DROP: Hunar answers, then the name slams in ─────────────────────────────────────────────────────
  const dr = S('drop');
  Film.scene({ id: 'drop', start: dr.start, end: dr.end, build(tl, el) {
    const z = zones(el, { bg: 'var(--ink)', dark: true });
    const slam = B('slam').start;
    const mk = add(z.art, `<div style="position:absolute;left:250px;top:120px;width:300px;height:300px">${LOGO()}</div>`);
    const wv = add(z.art, `<div style="position:absolute;left:100px;top:500px;width:600px;display:flex;justify-content:center">${WAVE(22, 160, '#ff5a3c', 14, 10)}</div>`);
    waveFollow(wv.querySelector('.wave'), 'hunar', 9);
    tl.fromTo(mk, { scale: 0.4, opacity: 0, rotation: -12 }, { scale: 1, opacity: 1, rotation: 0, duration: 0.5, ease: 'back.out(2)' }, dr.start + 0.05);
    frame((t) => { const lv = window.K.level(t, 'hunar'); mk.style.scale = (1 + lv * 0.06).toFixed(3); });
    caption(tl, z.cap, 'h_ack', { to: slam });
    // the slam: coral, the lockup, "Bolo. Bas."
    const sl = add(el, `<div style="position:absolute;inset:0;opacity:0"><div class="bg" style="background:var(--coral)"></div><div class="dots" style="color:#0d0d0f;opacity:.12"></div>
      <div class="mid"><div class="lock" style="display:inline-flex;align-items:center;gap:${window.K2.land ? 44 : 30}px">
        <div style="width:${window.K2.land ? 250 : 200}px;height:${window.K2.land ? 250 : 200}px">${LOGO()}</div>
        <div style="text-align:left"><div style="font:800 ${window.K2.land ? 230 : 170}px/.9 var(--fun);letter-spacing:-.05em;color:#0d0d0f">Hunar</div>
        <div style="font:700 ${window.K2.land ? 86 : 70}px/1.1 var(--deva);color:#fff;margin-top:6px">हुनर</div></div></div>
        <div class="tag" style="margin-top:${window.K2.land ? 46 : 60}px;font:700 ${window.K2.land ? 46 : 44}px/1.2 var(--fun);color:#0d0d0f">The voice of your best technician,<br>on every shift.</div></div>
      <div class="flashw" style="position:absolute;inset:0;background:#fff;opacity:0"></div></div>`);
    tl.set(sl, { opacity: 1 }, slam);
    tl.fromTo(sl.querySelector('.flashw'), { opacity: 0.9 }, { opacity: 0, duration: 0.35, ease: 'power2.out' }, slam);
    tl.fromTo(sl.querySelector('.lock'), { scale: 1.7, rotation: -6 }, { scale: 1, rotation: 0, duration: 0.45, ease: 'expo.out' }, slam);
    tl.fromTo(sl.querySelector('.tag'), { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.4 }, slam + 0.35);
    const s = sticker(sl, 'Bolo. Bas.<small>Just say it.</small>', 0, 0, '', -7);
    if (window.K2.land) { s.style.left = '1380px'; s.style.top = '170px'; } else { s.style.left = '600px'; s.style.top = '560px'; }
    pop(tl, s, slam + 0.55);
    shake(sl.querySelector('.mid'), slam, 0.5, 22);
  } });

  window.S1 = { hookFrame };
})();
