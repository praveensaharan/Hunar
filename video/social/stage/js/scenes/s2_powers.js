/* The six powers, 4 s each: a colour block, a title slam, the scene, the spoken lines. */
(function () {
  const { C, S, B, W, X, frame, ico, LOGO, clamp, level } = window.K;
  const { person, face, PUMP, MCC, LOCK, HL, WAVE, waveFollow, phone, zones, add, place, fig, sticker, pop, out, caption, captions, title, shake, rattle, flash, land } = window.K2;

  // the Hunar phone: the mark, a live waveform, the status line
  function hunarPhone(parent, x, y, w, voice = 'hunar', status = 'Gemini Live · asia-south1') {
    const p = add(parent, `<div style="position:absolute;left:${x}px;top:${y}px">${phone('', w)}</div>`);
    const scr = p.querySelector('.scr');
    scr.style.background = '#111113';
    scr.innerHTML = `<div style="position:absolute;left:0;right:0;top:${w * 0.22}px;display:flex;flex-direction:column;align-items:center;gap:${w * 0.07}px">
        <div style="width:${w * 0.34}px;height:${w * 0.34}px">${LOGO()}</div>
        <div style="font:800 ${w * 0.11}px/1 var(--fun);color:#fff">Hunar</div>
        <div class="wv" style="display:flex;justify-content:center;margin-top:${w * 0.06}px">${WAVE(13, w * 0.42, '#ff5a3c', w * 0.035, w * 0.024)}</div>
        <div style="margin-top:${w * 0.08}px;display:inline-flex;align-items:center;gap:8px;padding:${w * 0.025}px ${w * 0.05}px;border-radius:999px;background:#1f1f23;color:#a1a1aa;font:600 ${w * 0.042}px/1 Inter">
          <span style="width:${w * 0.026}px;height:${w * 0.026}px;border-radius:50%;background:#36c46a"></span>${status}</div></div>`;
    waveFollow(scr.querySelector('.wave'), voice, x + y);
    return p;
  }

  // ── 01 · BOLO HINGLISH ─────────────────────────────────────────────────────────────────────────────────
  { const sc = S('p1');
    Film.scene({ id: 'p1', start: sc.start, end: sc.end, build(tl, el) {
      const z = zones(el, { bg: 'var(--yellow)', dots: '#0d0d0f' });
      title(tl, z.hdr, 1, 'Bolo Hinglish', sc.start);
      const rv = fig(z.art, person('ravi'), 0, 330, 420, 449);
      face(rv.querySelector('svg'), { voice: 'ravi', mood: 'worried', seed: 3, moods: [[C('p1_ans').start + 0.3, 'happy']] });
      add(z.art, `<svg style="position:absolute;left:40px;top:690px;width:380px;height:110px;overflow:visible" viewBox="0 0 380 110"><g stroke="#0d0d0f" stroke-width="9" stroke-linejoin="round">
        <path d="M30 70 L300 40 l30 -26 l40 4 l-22 34 l22 34 l-40 4 l-30 -26 L30 92 a11 11 0 0 1 0 -22 z" fill="#c9ced8"/></g></svg>`);
      const hp = hunarPhone(z.art, 450, 40, 320);
      tl.fromTo(hp, { x: 300, rotation: 14, opacity: 0 }, { x: 0, rotation: 4, opacity: 1, duration: 0.4, ease: 'back.out(1.6)' }, sc.start + 0.15);
      const chip = add(z.art, `<div class="stk sm" style="left:420px;top:560px">${ico('arrow')}first word 0.98 s</div>`);
      chip.dataset.rot = -4; gsap.set(chip, { scale: 0, opacity: 0 });
      pop(tl, chip, C('p1_ans').start);
      captions(tl, z.cap, ['p1_ask', 'p1_ans'], sc.end);
    } });
  }

  // ── 02 · RAMESH-JI KI AWAAZ ───────────────────────────────────────────────────────────────────────────
  { const sc = S('p2');
    Film.scene({ id: 'p2', start: sc.start, end: sc.end, build(tl, el) {
      const z = zones(el, { bg: 'var(--coral)', dots: '#0d0d0f' });
      title(tl, z.hdr, 2, 'Ramesh-ji ki awaaz', sc.start);
      const c = C('p2_tip');
      const card = add(z.art, `<div style="position:absolute;left:20px;top:40px;width:560px;padding:30px 32px;border-radius:26px;background:#fff;border:6px solid #0d0d0f;box-shadow:14px 14px 0 #0d0d0f">
        <div style="display:flex;align-items:center;gap:12px;font:800 22px/1 var(--fun);letter-spacing:.04em;text-transform:uppercase;color:#52525b">
          <span style="padding:8px 12px;border-radius:8px;background:#7fe0b8;color:#0d0d0f">approved</span>Senior know-how</div>
        <div style="margin-top:20px;font:800 34px/1.15 var(--fun);color:#0d0d0f">If P-101 jumps right after a restart, check the coupling first.</div>
        <div style="margin-top:26px;display:flex;align-items:center;gap:18px">
          <div style="width:74px;height:74px;border-radius:50%;background:#0d0d0f;color:#ffd21f;display:grid;place-items:center;font-size:34px">${ico('play')}</div>
          <div class="wv">${WAVE(18, 70, '#0d0d0f', 9, 7)}</div></div>
        <div style="margin-top:16px;font:700 22px/1 Inter;color:#52525b">Ramesh-ji’s own recording · 22 years on Line 2</div></div>`);
      waveFollow(card.querySelector('.wave'), 'ramesh', 21);
      tl.fromTo(card, { y: -500, rotation: -10 }, { y: 0, rotation: -3, duration: 0.45, ease: 'back.out(1.4)' }, sc.start + 0.1);
      const rm = fig(z.art, person('ramesh'), 390, 330, 420, 449);
      face(rm.querySelector('svg'), { voice: 'ramesh', mood: 'happy', seed: 8 });
      tl.fromTo(rm, { y: 300 }, { y: 0, duration: 0.4, ease: 'back.out(1.6)' }, c.start - 0.25);
      frame((t) => { if (t > sc.start && t < sc.end) rm.style.rotate = `${(Math.sin((t - c.start) * 9) * (level(t, 'ramesh') > 0.05 ? 3 : 0.6)).toFixed(2)}deg`; });
      const s = sticker(z.art, 'Asli awaaz. Clone nahi.<small>His real voice, not a clone.</small>', 0, 560, 'wh', -4);
      pop(tl, s, c.start + 0.5);
      caption(tl, z.cap, 'p2_tip', { to: sc.end });
    } });
  }

  // ── 03 · PEHLE LOCK: the trainee tries his luck ───────────────────────────────────────────────────────
  { const sc = S('p3');
    Film.scene({ id: 'p3', start: sc.start, end: sc.end, build(tl, el) {
      const z = zones(el, { bg: 'var(--ink)', dark: true, dots: '#ffffff' });
      title(tl, z.hdr, 3, 'Pehle lock', sc.start, '#ffd21f');
      const lk = C('p3_lock'), no = C('p3_no');
      const mcc = fig(z.art, MCC('MCC-4'), 30, 110, 230, 422);
      const rv = fig(z.art, person('ravi'), 330, 330, 440, 470);
      face(rv.querySelector('svg'), { voice: 'ravi', mood: 'smug', seed: 4, moods: [[no.start, 'shock'], [no.start + 0.6, 'worried']] });
      const big = fig(z.art, LOCK('47'), 60, 300, 170, 212);
      const tHit = W('p3_lock', 1);
      tl.fromTo(big, { y: -700, rotation: -20 }, { y: 0, rotation: 6, duration: 0.22, ease: 'power3.in' }, tHit - 0.22);
      shake(mcc, tHit, 0.4, 14);
      // the gate says no: a red stamp, Ravi bounces back
      const x = add(z.art, `<svg style="position:absolute;left:20px;top:240px;width:290px;height:290px;overflow:visible" viewBox="0 0 100 100"><g stroke-linecap="round"><path d="M14 14 L86 86 M86 14 L14 86" stroke="#0d0d0f" stroke-width="26"/><path d="M14 14 L86 86 M86 14 L14 86" stroke="#e5261b" stroke-width="16"/></g></svg>`);
      tl.fromTo(x, { scale: 2.4, opacity: 0, rotation: -20 }, { scale: 1, opacity: 1, rotation: 0, duration: 0.25, ease: 'expo.out' }, no.start);
      tl.fromTo(rv, { x: 0, rotation: 0 }, { x: 90, rotation: 9, duration: 0.3, ease: 'back.out(3)' }, no.start + 0.02);
      const s = sticker(z.art, 'Trainee? Nice try.<small>A-critical machine: the gate says no</small>', 280, 40, '', 4);
      pop(tl, s, no.start + 0.35);
      captions(tl, z.cap, ['p3_lock', 'p3_no'], sc.end);
    } });
  }

  // ── 04 · BEECH MEIN BOLO: talk over it, it stops ──────────────────────────────────────────────────────
  { const sc = S('p4');
    Film.scene({ id: 'p4', start: sc.start, end: sc.end, build(tl, el) {
      const z = zones(el, { bg: 'var(--paper)', dots: '#0d0d0f' });
      title(tl, z.hdr, 4, 'Beech mein bolo', sc.start);
      const iso = C('p4_iso'), ru = C('p4_ruko');
      const hp = hunarPhone(z.art, 60, 30, 340);
      tl.fromTo(hp, { y: 600, rotation: -8 }, { y: 0, rotation: -3, duration: 0.4, ease: 'back.out(1.5)' }, sc.start + 0.1);
      const ar = fig(z.art, person('arjun'), 380, 330, 420, 449);
      face(ar.querySelector('svg'), { voice: 'arjun', mood: 'angry', seed: 6 });
      tl.set(ar, { opacity: 0 }, 0);
      tl.fromTo(ar, { opacity: 1, x: 520, rotation: 12 }, { opacity: 1, x: 0, rotation: -2, duration: 0.18, ease: 'power3.out', immediateRender: false }, ru.start - 0.12);
      const burst = add(z.art, `<div style="position:absolute;left:360px;top:60px;width:420px;height:300px">
        <svg viewBox="0 0 420 300" style="width:100%;height:100%;overflow:visible"><path d="M210 6 L250 82 L340 30 L318 118 L414 128 L330 176 L392 252 L292 226 L270 296 L210 236 L150 296 L128 226 L28 252 L90 176 L6 128 L102 118 L80 30 L170 82 Z" fill="#ffd21f" stroke="#0d0d0f" stroke-width="10" stroke-linejoin="round"/>
        <text x="210" y="186" text-anchor="middle" font-family="Anton" font-size="104" fill="#e5261b" stroke="#0d0d0f" stroke-width="4">RUKO!</text></svg></div>`);
      tl.fromTo(burst, { scale: 0, rotation: -25, opacity: 0 }, { scale: 1, rotation: 0, opacity: 1, duration: 0.25, ease: 'back.out(3)' }, ru.start);
      shake(z.art, ru.start, 0.45, 16);
      // Hunar's line shatters when Arjun cuts in
      const cl = caption(tl, z.cap, 'p4_iso', { to: null });
      const rnd = Film.rand(404);
      Array.from(cl.querySelectorAll('.hl .w')).forEach((w) => {
        tl.to(w, { x: (rnd() - 0.5) * 900, y: 200 + rnd() * 500, rotation: (rnd() - 0.5) * 140, opacity: 0, duration: 0.5, ease: 'power2.in' }, ru.start + 0.02);
      });
      tl.to(cl.querySelector('.en'), { opacity: 0, duration: 0.1 }, ru.start);
      tl.to(cl.querySelector('.spk'), { opacity: 0, duration: 0.1 }, ru.start);
      const cut = add(z.cap, `<div class="stk red sm" style="left:0;top:0">${ico('stop')}interrupted · Hunar stops mid-word</div>`);
      cut.dataset.rot = -2; gsap.set(cut, { scale: 0, opacity: 0 });
      pop(tl, cut, ru.start + 0.05);
      const s = sticker(z.art, 'Beech mein bolo.<br>Turant chup.<small>Talk over it. It stops.</small>', 20, 560, '', -4);
      pop(tl, s, ru.end + 0.05);
      caption(tl, z.cap, 'p4_ruko', { to: sc.end, big: true });
    } });
  }

  // ── 05 · BOLKE WORK ORDER: "haan", and a ticket in Jira ────────────────────────────────────────────────
  { const sc = S('p5');
    Film.scene({ id: 'p5', start: sc.start, end: sc.end, build(tl, el) {
      const z = zones(el, { bg: 'var(--blue)', dark: true, dots: '#ffffff' });
      title(tl, z.hdr, 5, 'Bolke work order', sc.start, '#fff');
      const ha = C('p5_haan'), dn = C('p5_done');
      const ar = fig(z.art, person('arjun'), 0, 350, 400, 427);
      face(ar.querySelector('svg'), { voice: 'arjun', mood: 'happy', seed: 7 });
      const board = add(z.art, `<div style="position:absolute;left:330px;top:20px;width:450px;height:560px;border-radius:24px;background:#f4f5f7;border:6px solid #0d0d0f;box-shadow:14px 14px 0 #0d0d0f;padding:22px">
        <div style="display:flex;align-items:center;gap:10px;font:800 22px/1 var(--fun);color:#0d0d0f"><span style="width:30px;height:30px;border-radius:7px;background:#2f5bff;display:inline-block"></span>Jira · MNT board</div>
        <div style="margin-top:18px;font:700 17px/1 Inter;letter-spacing:.06em;color:#6b7280">TO DO</div>
        <div class="slot" style="margin-top:12px;height:200px;border-radius:14px;border:3px dashed #c3c7cf"></div>
        <div style="margin-top:14px;height:84px;border-radius:14px;background:#fff;border:3px solid #e5e7eb;opacity:.7"></div>
        <div style="margin-top:12px;height:84px;border-radius:14px;background:#fff;border:3px solid #e5e7eb;opacity:.5"></div></div>`);
      tl.fromTo(board, { x: 500, rotation: 10 }, { x: 0, rotation: 2, duration: 0.4, ease: 'back.out(1.4)' }, sc.start + 0.1);
      const card = add(z.art, `<div style="position:absolute;left:358px;top:108px;width:394px;padding:18px 20px;border-radius:14px;background:#fff;border:4px solid #0d0d0f;box-shadow:6px 6px 0 #0d0d0f">
        <div style="font:800 25px/1.15 var(--fun);color:#0d0d0f">P-101: replace the spacer, realign the coupling</div>
        <div style="margin-top:12px;display:flex;flex-wrap:wrap;gap:8px;font:700 16px/1 Inter">
          <span style="padding:6px 10px;border-radius:6px;background:#fee2e2;color:#b91c1c">High</span><span style="padding:6px 10px;border-radius:6px;background:#e0e7ff;color:#3730a3">hunar</span><span style="padding:6px 10px;border-radius:6px;background:#e0e7ff;color:#3730a3">P-101</span>
          <span style="padding:6px 10px;border-radius:6px;background:#dcfce7;color:#166534">read back · “haan”</span></div>
        <div style="margin-top:12px;display:flex;align-items:center;gap:8px;font:700 18px/1 JetBrains Mono;color:#2f5bff"><span style="width:18px;height:18px;border-radius:4px;background:#2f5bff"></span>MNT-12</div></div>`);
      const lkN = add(card, HL('N')); place(lkN, 340, 96); lkN.style.transform = 'scale(.62) rotate(10deg)';
      const tFly = ha.end + 0.05;
      tl.set(card, { opacity: 0 }, 0);
      tl.fromTo(card, { opacity: 1, x: -330, y: 420, rotation: -30, scale: 0.5 }, { opacity: 1, x: 0, y: 0, rotation: -2, scale: 1, duration: 0.32, ease: 'power3.out', immediateRender: false }, tFly);
      shake(board, tFly + 0.3, 0.3, 10);
      flash(tl, lkN, tFly + 0.32, dn.end + 0.4);
      const chip = add(z.art, `<div class="stk sm mint" style="left:420px;top:600px">${ico('check')}Raised in Jira Cloud</div>`);
      chip.dataset.rot = 3; gsap.set(chip, { scale: 0, opacity: 0 });
      pop(tl, chip, dn.start);
      const s = sticker(z.art, 'No typing. Seedha Jira.', 0, 230, '', -5);
      pop(tl, s, dn.end + 0.15);
      captions(tl, z.cap, ['p5_haan', 'p5_done'], sc.end);
    } });
  }

  // ── 06 · DHUAN = STOP ─────────────────────────────────────────────────────────────────────────────────
  { const sc = S('p6');
    Film.scene({ id: 'p6', start: sc.start, end: sc.end, build(tl, el) {
      const z = zones(el, { bg: 'var(--ink)', dark: true, dots: '#ffffff' });
      title(tl, z.hdr, 6, 'Dhuan = stop', sc.start, '#fff');
      const dh = C('p6_dhuan'), sp = C('p6_stop');
      const tHit = W('p6_dhuan', 1);
      const red = add(z.art.parentNode.parentNode, `<div class="bg" style="background:#e5261b;opacity:0;z-index:0"></div>`);
      z.bg.after(red);
      tl.set(red, { opacity: 1 }, tHit);
      const motor = add(z.art, `<svg style="position:absolute;left:300px;top:250px;width:500px;height:300px;overflow:visible" viewBox="0 0 500 300"><g stroke="#0d0d0f" stroke-width="8" stroke-linejoin="round">
        <rect x="0" y="190" width="500" height="70" rx="35" fill="#3b4150"/><circle cx="40" cy="225" r="26" fill="#8a95a8"/><circle cx="460" cy="225" r="26" fill="#8a95a8"/>
        <rect x="250" y="60" width="210" height="130" rx="18" fill="#ff8a1f"/><rect x="290" y="30" width="80" height="36" rx="6" fill="#e06f0c"/></g>
        <rect x="290" y="110" width="130" height="40" rx="6" fill="#fff" stroke="#0d0d0f" stroke-width="4"/><text x="355" y="138" text-anchor="middle" font-family="JetBrains Mono" font-weight="600" font-size="22" fill="#0d0d0f">CV-204</text></svg>`);
      const rnd = Film.rand(66);
      const puffs = Array.from({ length: 9 }, (_, k) => {
        const p = add(z.art, `<div style="position:absolute;left:${560 + (rnd() - 0.5) * 80}px;top:260px;width:110px;height:110px;border-radius:50%;background:#a1a1aa;border:6px solid #0d0d0f;opacity:0"></div>`);
        return { p, t0: sc.start + 0.3 + k * 0.32, dx: (rnd() - 0.5) * 160 };
      });
      frame((t) => {
        for (const { p, t0, dx } of puffs) {
          const a = (t - t0) / 1.6;
          if (a < 0 || a > 1 || t > sc.end + 0.5) { if (p.style.opacity !== '0') p.style.opacity = '0'; continue; }
          p.style.opacity = (Math.sin(a * Math.PI) * 0.95).toFixed(2);
          p.style.transform = `translate(${(dx * a).toFixed(1)}px, ${(-a * 300).toFixed(1)}px) scale(${(0.4 + a * 1.1).toFixed(2)})`;
        }
      });
      const rv = fig(z.art, person('ravi'), 0, 340, 400, 427);
      face(rv.querySelector('svg'), { voice: 'ravi', mood: 'worried', seed: 9, moods: [[dh.start, 'shock']] });
      const stop = add(z.art, `<svg style="position:absolute;left:330px;top:-10px;width:300px;height:300px;overflow:visible" viewBox="0 0 100 100"><path d="M30 4 h40 l26 26 v40 l-26 26 h-40 l-26 -26 v-40 z" fill="#fff" stroke="#0d0d0f" stroke-width="5"/><path d="M32 10 h36 l22 22 v36 l-22 22 h-36 l-22 -22 v-36 z" fill="#e5261b"/>
        <text x="50" y="62" text-anchor="middle" font-family="Anton" font-size="30" fill="#fff">STOP</text></svg>`);
      tl.fromTo(stop, { scale: 2.6, opacity: 0, rotation: -30 }, { scale: 1, opacity: 1, rotation: -8, duration: 0.28, ease: 'expo.out' }, tHit + 0.04);
      shake(z.art, tHit, 0.6, 18);
      rattle(motor, sc.start, tHit, 3);
      const al = add(z.art, `<div class="stk sm wh" style="left:360px;top:560px">${ico('bell')}Alert: Ramesh-ji · Meena</div>`);
      al.dataset.rot = 3; gsap.set(al, { scale: 0, opacity: 0 });
      pop(tl, al, sp.start + 0.2);
      const s = sticker(z.art, 'Danger word → job stops.<small>Caught in code, before the model replies.</small>', 0, 650, 'wh', -3);
      pop(tl, s, sp.end - 0.3);
      captions(tl, z.cap, ['p6_dhuan', 'p6_stop'], sc.end);
    } });
  }
})();
