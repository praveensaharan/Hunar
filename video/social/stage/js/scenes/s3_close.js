/* PROOF · HEART · LOOP (the end card, then the opening frame again) */
(function () {
  const { C, S, B, W, X, frame, ico, LOGO, clamp, level } = window.K;
  const { person, face, PUMP, MCC, LOCK, HL, WAVE, waveFollow, phone, zones, add, place, fig, sticker, pop, out, caption, captions, shake, rattle, flash, land } = window.K2;

  // ── PROOF: four captures of the live service, then the measured numbers ─────────────────────────────
  { const sc = S('proof');
    Film.scene({ id: 'proof', start: sc.start, end: sc.end, build(tl, el) {
      const z = zones(el, { bg: 'var(--ink)', dark: true, dots: '#ffffff' });
      z.hdr.innerHTML = `<span class="num">LIVE</span><span class="ttl" style="color:#fff">${land ? 'Not a<br>mock-up.' : 'Not a mock-up.'}</span>`;
      tl.fromTo(z.hdr.querySelector('.num'), { y: -30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.25 }, sc.start);
      tl.fromTo(z.hdr.querySelector('.ttl'), { scale: 2, opacity: 0, rotation: -6 }, { scale: 1, opacity: 1, rotation: -2, duration: 0.34, ease: 'expo.out' }, sc.start + 0.03);
      const shots = [['proof', 'Live proof · /proof'], ['search', 'Agent Search over the SOP PDFs'], ['cards', 'A2UI approval card · Gemini Enterprise'], ['meas', 'Measured on Cloud Run, Mumbai']];
      const ph = add(z.art, `<div style="position:absolute;left:230px;top:10px">${phone('', 350)}</div>`);
      const scr = ph.querySelector('.scr');
      scr.innerHTML = shots.map(([n]) => `<img src="shots/${n}.png" alt="" style="opacity:0">`).join('');
      const imgs = Array.from(scr.querySelectorAll('img'));
      const lbl = add(z.art, `<div class="chip" style="position:absolute;left:50%;top:760px;transform:translateX(-50%)"><span style="width:12px;height:12px;border-radius:50%;background:#36c46a"></span><span class="t"></span></div>`);
      const whiteF = add(z.art, `<div style="position:absolute;left:230px;top:10px;width:350px;height:735px;border-radius:54px;background:#fff;opacity:0"></div>`);
      shots.forEach(([n, label], k) => {
        const t = sc.start + k;
        tl.set(imgs[k], { opacity: 1 }, t);
        if (k + 1 < shots.length) tl.set(imgs[k], { opacity: 0 }, t + 1);
        tl.fromTo(whiteF, { opacity: 0.85 }, { opacity: 0, duration: 0.22, ease: 'power2.out' }, t);
        tl.call(() => {}, null, t);
      });
      frame((t) => {
        const k = clamp(Math.floor(t - sc.start), 0, shots.length - 1);
        const s = shots[k][1];
        const tt = lbl.querySelector('.t');
        if (tt.textContent !== s) tt.textContent = s;
      });
      tl.fromTo(ph, { y: 700, rotation: 10 }, { y: 0, rotation: -2, duration: 0.35, ease: 'back.out(1.4)' }, sc.start - 0.05);
      // the measured numbers slam in over the phone, one a beat
      const tS = sc.start + 4;
      tl.to(ph, { x: land ? -150 : 0, scale: 0.8, rotation: -8, opacity: 0.35, duration: 0.35, ease: 'power2.inOut' }, tS - 0.2);
      tl.to(lbl, { opacity: 0, duration: 0.2 }, tS - 0.2);
      const lkA = add(z.art, HL('A')); place(lkA, 548, 64); lkA.style.transform = 'scale(.8)';
      flash(tl, lkA, sc.start + 3.42, sc.start + 3.42 + 8 / 60);
      const stats = [
        ['30/30', 'spoken questions on today’s build · 26/30 held out', 10, 30, -5, ''],
        ['0', 'repair steps before lock-out, in 239 live questions', 410, 90, 4, 'wh'],
        ['₹1', 'of Gemini Live per question', 30, 420, 3, 'mint'],
        ['0.98 s', 'to the first spoken word', 400, 450, -4, 'wh'],
      ];
      stats.forEach(([n, l, x, y, r, cls], k) => {
        const s = sticker(z.art, `<span style="display:block;font:400 ${n.length > 4 ? 104 : 130}px/1 var(--tall);letter-spacing:.01em">${n}</span><small style="white-space:normal;width:300px;font-size:26px">${l}</small>`, x, y, cls, r);
        s.style.whiteSpace = 'normal';
        pop(tl, s, tS + k, { from: -20, dur: 0.32 });
      });
      caption(tl, z.cap, 'r_live', { to: tS + 0.4 });
      const src = add(z.cap, `<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;font:600 32px/1.35 var(--font);color:rgb(255 255 255 / .8);opacity:0"><div>
        Measured against the deployed service: 30 spoken questions over pump noise down to 0 dB. 30/30 on today’s build, 26/30 held out.<br><span style="color:#ffd21f;font-weight:800">Built with Gemini 3.8 Live · Agent Search · Gemini Enterprise</span></div></div>`);
      tl.fromTo(src, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.35 }, tS + 0.5);
    } });
  }

  // ── HEART: his last shift, his recording, the next night ───────────────────────────────────────────
  { const sc = S('heart');
    Film.scene({ id: 'heart', start: sc.start, end: sc.end, build(tl, el) {
      const tip = C('r_tip'), th = C('r_thanks');
      const cutT = tip.end + 0.15;
      // A · Ramesh-ji records his tip
      const a = add(el, '<div style="position:absolute;inset:0"></div>');
      const za = zones(a, { bg: 'linear-gradient(180deg, #1b1f4a 0%, #5b2a6b 58%, #ff7a3c 100%)', dark: true });
      const locker = add(za.art, `<div style="position:absolute;left:10px;top:60px;width:230px;height:560px;border-radius:12px;background:#3a4256;border:7px solid #0d0d0f">
        <div style="position:absolute;left:22px;right:22px;top:40px;height:16px;border-radius:8px;background:#0d0d0f;opacity:.6"></div><div style="position:absolute;left:22px;right:22px;top:72px;height:16px;border-radius:8px;background:#0d0d0f;opacity:.6"></div>
        <div style="position:absolute;left:40px;right:40px;top:150px;padding:10px;border-radius:8px;background:#fff;border:4px solid #0d0d0f;font:800 22px/1.1 var(--fun);text-align:center">RAMESH-JI<br><span style="font:600 16px Inter">since 2004</span></div></div>`);
      const lkR = add(locker, HL('R')); place(lkR, 160, 300);
      flash(tl, lkR, sc.start + 0.4, sc.start + 1.7);
      const rm = fig(za.art, person('ramesh'), 170, 240, 460, 491);
      face(rm.querySelector('svg'), { voice: 'ramesh', mood: 'happy', seed: 12 });
      const ph = add(za.art, `<div style="position:absolute;left:560px;top:250px;transform:rotate(-10deg)">${phone('', 200)}</div>`);
      const scr = ph.querySelector('.scr');
      scr.style.background = '#111113';
      scr.innerHTML = `<div style="position:absolute;left:0;right:0;top:70px;text-align:center;font:800 20px/1.2 var(--fun);color:#fff">Record my voice</div>
        <div style="position:absolute;left:50%;top:130px;margin-left:-38px;width:76px;height:76px;border-radius:50%;background:#e5261b;border:6px solid #fff"></div>
        <div class="wv" style="position:absolute;left:0;right:0;top:250px;display:flex;justify-content:center">${WAVE(9, 80, '#ff5a3c', 8, 6)}</div>`;
      waveFollow(scr.querySelector('.wave'), 'ramesh', 31);
      const rec = sticker(za.art, `<span style="color:#e5261b">●</span> REC · his own voice`, 470, 690, 'wh sm', 3);
      pop(tl, rec, tip.start - 0.1);
      const cd = sticker(za.art, `<span style="font:400 44px/1 var(--tall)">Retires in</span> <span style="font:400 110px/1 var(--tall)">0</span> <span style="font:400 44px/1 var(--tall)">days</span>`, 250, 40, '', -4);
      pop(tl, cd, sc.start + 0.05);
      const last = sticker(za.art, 'Last shift.', 520, 170, 'ink sm', 6);
      pop(tl, last, sc.start + 0.6);
      za.hdr.innerHTML = '';
      caption(tl, za.cap, 'r_tip', { to: cutT });
      tl.set(a, { opacity: 1 }, 0);
      tl.set(a, { opacity: 0 }, cutT);
      // B · the next night: Ravi hears it at P-101
      const b = add(el, '<div style="position:absolute;inset:0;opacity:0"></div>');
      const zb = zones(b, { bg: 'linear-gradient(180deg, #0b1026 0%, #18204a 100%)', dark: true });
      fig(zb.art, PUMP, 200, 160, 600, 330);
      const rv = fig(zb.art, person('ravi'), 0, 340, 420, 449);
      face(rv.querySelector('svg'), { voice: 'ravi', mood: 'happy', seed: 14 });
      const card = add(zb.art, `<div style="position:absolute;left:400px;top:520px;width:380px;padding:16px 18px;border-radius:18px;background:#fff;border:5px solid #0d0d0f;box-shadow:8px 8px 0 #0d0d0f">
        <div style="display:flex;align-items:center;gap:10px;font:800 20px/1 var(--fun);color:#0d0d0f"><span style="padding:6px 9px;border-radius:7px;background:#7fe0b8">approved</span>Ramesh-ji’s tip</div>
        <div style="margin-top:12px;display:flex;align-items:center;gap:12px"><div style="width:48px;height:48px;border-radius:50%;background:#0d0d0f;color:#ffd21f;display:grid;place-items:center;font-size:22px">${ico('play')}</div>${WAVE(14, 44, '#0d0d0f', 7, 6)}</div></div>`);
      const bub = add(zb.art, `<div style="position:absolute;left:250px;top:40px;padding:22px 30px;border-radius:30px;background:#fff;border:6px solid #0d0d0f;box-shadow:10px 10px 0 #0d0d0f;font:800 50px/1.05 var(--fun);color:#0d0d0f;white-space:nowrap">Thank you, Ramesh-ji.
        <div style="position:absolute;left:60px;bottom:-34px;width:40px;height:40px;background:#fff;border-right:6px solid #0d0d0f;border-bottom:6px solid #0d0d0f;transform:rotate(45deg)"></div></div>`);
      tl.set(b, { opacity: 1 }, cutT);
      tl.fromTo(card, { y: 200, opacity: 0 }, { y: 0, opacity: 1, duration: 0.3, ease: 'back.out(1.6)' }, cutT + 0.1);
      tl.fromTo(bub, { scale: 0, opacity: 0, rotation: -8 }, { scale: 1, opacity: 1, rotation: -2, duration: 0.35, ease: 'back.out(2.2)' }, th.start - 0.1);
      const tag = add(zb.cap, `<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center">
        <div style="font:800 ${land ? 84 : 80}px/1.02 var(--fun);letter-spacing:-.03em;color:#fff">Ramesh-ji retire<br>ho gaye. <span style="color:#ffd21f">Unka<br>hunar nahi.</span></div>
        <div style="margin-top:18px;font:600 30px/1.3 var(--font);color:rgb(255 255 255 / .78)">Ramesh-ji retired. His skill didn’t. <i style="font-style:normal;opacity:.7">(hunar = skill)</i></div></div>`);
      tl.fromTo(tag, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.45, ease: 'power2.out' }, cutT + 0.35);
    } });
  }

  // ── LOOP: the end card, then the opening frame so the loop restarts cleanly ─────────────────────────
  { const sc = S('loop');
    Film.scene({ id: 'loop', start: sc.start, end: sc.end, build(tl, el) {
      el.insertAdjacentHTML('beforeend', `<div class="bg" style="background:var(--ink)"></div><div class="dots" style="color:#fff;opacity:.08"></div>`);
      const L = land;
      const card = add(el, `<div style="position:absolute;${L ? 'left:120px;top:250px;width:860px' : 'left:70px;top:330px;width:940px'}">
        <div style="display:flex;align-items:center;gap:30px"><div style="width:${L ? 170 : 150}px;height:${L ? 170 : 150}px">${LOGO()}</div>
          <div><div style="font:800 ${L ? 170 : 150}px/.9 var(--fun);letter-spacing:-.05em;color:#fff">Hunar</div><div style="font:700 ${L ? 60 : 54}px/1.1 var(--deva);color:#8b8b94;margin-top:4px">हुनर</div></div></div>
        <div style="margin-top:34px;font:700 ${L ? 46 : 46}px/1.2 var(--fun);color:#fff">The voice of your best technician,<br>on every shift.</div>
        <div style="margin-top:28px;display:flex;flex-wrap:wrap;gap:14px"><span class="chip" style="background:#fff;color:#0d0d0f">Built with Gemini</span><span class="chip" style="background:#1f1f23">Live demo: link in the post</span></div></div>`);
      tl.fromTo(card, { opacity: 0, x: -60 }, { opacity: 1, x: 0, duration: 0.4, ease: 'expo.out' }, sc.start);
      const s1 = add(el, `<div class="stk" style="${L ? 'left:1080px;top:230px' : 'left:70px;top:960px'}">5 locks chhupe hain. Naam bolo.<small>5 locks are hidden in this video. Spell the name in the comments.</small></div>`);
      const s2 = add(el, `<div class="stk wh" style="${L ? 'left:1110px;top:520px' : 'left:110px;top:1180px'}">Aapke plant mein “dhuan”<br>ko kya bolte hain?<small>Hunar hears: dhuan · smoke · புகை · chingari · aag</small></div>`);
      [[s1, -3, 0.5], [s2, 3, 0.9]].forEach(([s, r, d]) => { s.dataset.rot = r; gsap.set(s, { scale: 0, opacity: 0 }); pop(tl, s, sc.start + d); });
      // the last half second: the opening frame again
      const cp = add(el, '<div style="position:absolute;inset:0;opacity:0"></div>');
      window.S1.hookFrame(cp, sc.end - 0.5, sc.end + 1);
      tl.set(cp, { opacity: 1 }, sc.end - 0.5);
    } });
  }
})();
