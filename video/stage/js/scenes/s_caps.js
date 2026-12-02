/* Over the product (not moved by its camera): chapter titles, the spoken lines as big captions with English under
   them, and the three pop-ups (steps held, lock 47, the Jira issue). */
(function () {
  const { C, S, B, X, frame, ico, LOGO, clamp, prog, ease, lerp } = window.K;
  const sAsk = S('ask'), sDanger = S('danger');
  const START = sAsk.start - 0.3, END = sDanger.end;

  Film.scene({ id: 'caps', start: START, end: END, build(tl, el) {
    const css = document.createElement('style');
    css.textContent = `
    #caps .scrimT { position: absolute; left: 0; right: 0; top: 0; height: 340px; background: linear-gradient(180deg, rgb(10 10 12 / .97) 0, rgb(10 10 12 / .93) 150px, rgb(10 10 12 / .5) 240px, transparent); }
    #caps .scrimB { position: absolute; left: 0; right: 0; bottom: 0; height: 440px; background: linear-gradient(0deg, rgb(8 8 10 / .98) 0, rgb(8 8 10 / .92) 200px, rgb(8 8 10 / .6) 310px, transparent); }
    #caps .chap { position: absolute; left: 84px; top: 58px; opacity: 0; }
    #caps .chap .chip { font-size: 21px; padding: 9px 18px 10px; }
    #caps .chap .chip .n { font-size: 18px; color: var(--text); }
    #caps .chap h2 { margin: 18px 0 0; font: 800 66px/1.04 var(--display); letter-spacing: -.03em; white-space: nowrap; }
    #caps .chap h2 em { font-style: normal; }
    #caps .chap .sub { margin-top: 14px; font: 600 32px/1.2 var(--font); color: var(--body); opacity: 0; white-space: nowrap; }
    #caps .cline { position: absolute; left: 160px; right: 160px; bottom: 132px; text-align: center; opacity: 0; }
    #caps .who { display: inline-flex; align-items: center; gap: 12px; font: 700 22px/1 var(--font); color: var(--body); letter-spacing: .02em; }
    #caps .who .dot { width: 12px; height: 12px; border-radius: 50%; }
    #caps .who .mark { width: 28px; height: 28px; }
    #caps .say { margin-top: 16px; font: 700 54px/1.18 var(--display); letter-spacing: -.015em; color: var(--text); text-wrap: balance; }
    #caps .say .w { opacity: .22; }
    #caps .en { margin-top: 12px; font: 500 30px/1.3 var(--font); color: var(--body); opacity: 0; }
    #caps .cline.hunar .say { color: #dbe4f5; }
    #caps .pop { position: absolute; left: 50%; top: 440px; width: 760px; margin-left: -380px; text-align: center; opacity: 0; }
    #caps .pop .disc { width: 250px; height: 250px; margin: -125px auto 0; border-radius: 50%; display: grid; place-items: center; }
    #caps .pop .disc .ic { font-size: 132px; }
    #caps .pop b { display: block; margin-top: 28px; font: 800 56px/1.05 var(--display); letter-spacing: -.025em; }
    #caps .pop small { display: block; margin-top: 12px; font: 600 28px/1.3 var(--font); color: #d4d4d8; }
    #caps .pop.held .disc { background: radial-gradient(circle, rgb(214 180 108 / .32), rgb(214 180 108 / .08) 62%, transparent 70%); color: #f0cf86; box-shadow: inset 0 0 0 3px rgb(214 180 108 / .7); }
    #caps .pop.open .disc { background: radial-gradient(circle, rgb(140 196 166 / .32), rgb(140 196 166 / .08) 62%, transparent 70%); color: #a9dcc0; box-shadow: inset 0 0 0 3px rgb(140 196 166 / .7); }
    #caps .popbg { position: absolute; inset: 0; background: radial-gradient(1000px 760px at 50% 42%, rgb(5 5 6 / .93), rgb(5 5 6 / .7)); opacity: 0; }
    #caps .jira { position: absolute; left: 50%; top: 232px; width: 980px; margin-left: -490px; padding: 34px 40px 30px; border-radius: 26px; background: #f8f8f9; color: #18181b; opacity: 0;
      box-shadow: 0 60px 140px -30px rgb(0 0 0 / .9); }
    #caps .jira .top { display: flex; align-items: center; gap: 14px; font: 700 26px/1 var(--font); }
    #caps .jira .top .ic { font-size: 34px; color: #1d4ed8; }
    #caps .jira .top .key { font: 700 28px/1 var(--mono); }
    #caps .jira .top .c { padding: 8px 12px; border-radius: 8px; background: #e4e4e7; font: 700 18px/1 var(--font); color: #3f3f46; }
    #caps .jira .top .c.hi { background: #fde2dd; color: #9f2a1c; }
    #caps .jira .top .src { margin-left: auto; font: 600 20px/1 var(--font); color: #71717a; display: flex; gap: 10px; align-items: center; }
    #caps .jira h3 { margin: 22px 0 18px; font: 800 46px/1.1 var(--display); letter-spacing: -.02em; color: #0a0a0a; }
    #caps .jira dl { margin: 0; display: grid; grid-template-columns: 250px 1fr; row-gap: 12px; font: 500 25px/1.35 var(--font); }
    #caps .jira dt { color: #71717a; } #caps .jira dd { margin: 0; color: #18181b; }
    #caps .jira .lb { display: flex; gap: 10px; margin-top: 22px; }
    #caps .jira .lb span { padding: 7px 12px; border-radius: 8px; background: #eef2ff; color: #3730a3; font: 600 19px/1 var(--mono); }
    #caps .jira .made { margin-top: 18px; font: 600 21px/1.3 var(--font); color: #2f6b4f; display: flex; gap: 10px; align-items: center; }
    `;
    el.appendChild(css);
    el.insertAdjacentHTML('beforeend', `<div class="scrimT"></div><div class="scrimB"></div><div class="popbg"></div>`);
    const q = (s) => el.querySelector(s);

    // ── chapters ──
    const CH = [
      ['ask', '01', 'Ask', 'Ask out loud, <em style="color:#c7d3ea">hands busy.</em>', 'First spoken word in 0.98 s.', C('h_ack').start + 0.1],
      ['cite', '02', 'Cited', 'Cited, <em style="color:#a9dcc0">not guessed.</em>', 'The senior’s tip, in his own voice.', C('r_tip').start],
      ['loto', '03', 'Lock-out', 'No repair steps <em style="color:#f0cf86">before lock-out.</em>', 'Enforced in code, not in the prompt.', C('a_lock').end + 0.2],
      ['wo', '04', 'Work order', 'A work order, <em style="color:#c7d3ea">by voice.</em>', 'Read back, a “haan”, then the supervisor.', C('a_haan').start],
      ['danger', '05', 'Danger', 'Danger words <em style="color:#ff8a7a">stop the job.</em>', 'Caught in code, before the model answers.', C('h_stop').start + 0.2],
    ];
    for (const [sid, n, chip, h, sub, subAt] of CH) {
      const s = S(sid);
      el.insertAdjacentHTML('beforeend', `<div class="chap"><span class="chip"><span class="n">${n}</span>${chip}</span><h2><span class="mask"><span class="line" style="display:block">${h}</span></span></h2><div class="sub">${sub}</div></div>`);
      const box = el.lastElementChild;
      const tin = sid === 'ask' ? s.start + 0.25 : s.start - 0.05;
      tl.fromTo(box, { opacity: 0 }, { opacity: 1, duration: 0.3 }, tin);
      tl.fromTo(box.querySelector('h2 .line'), { yPercent: 110 }, { yPercent: 0, duration: 0.7 }, tin);
      tl.fromTo(box.querySelector('.chip'), { x: -30, opacity: 0 }, { x: 0, opacity: 1, duration: 0.5 }, tin);
      tl.fromTo(box.querySelector('.sub'), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.5 }, subAt);
      tl.to(box, { opacity: 0, y: -16, duration: 0.3, ease: 'power2.in' }, s.end - 0.3);
    }

    // ── spoken lines as captions ──
    const LINES = ['a_ask', 'h_ack', 'h_cite', 'r_tip', 'a_steps', 'h_iso', 'a_lock', 'h_unlock', 'h_read', 'a_haan', 'h_raised', 'v_dhuan', 'h_stop'];
    const DOT = { arjun: '#fafafa', ramesh: '#8cc4a6', ravi: '#ef5a48' };
    const items = LINES.map((id, k) => {
      const c = C(id);
      const who = c.voice === 'hunar'
        ? `${LOGO()}<span>${c.who.toUpperCase()}</span>`
        : `<span class="dot" style="background:${DOT[c.voice]}"></span><span>${c.who.toUpperCase()}</span>`;
      el.insertAdjacentHTML('beforeend', `<div class="cline ${c.voice}"><div class="who">${who}</div><div class="say"></div><div class="en">${c.en}</div></div>`);
      const box = el.lastElementChild;
      const ws = window.K.words(box.querySelector('.say'), id);
      const next = LINES[k + 1] ? C(LINES[k + 1]) : null;
      const out = Math.min(next ? next.start - 0.12 : Infinity, c.end + 1.0, END - 0.3);
      return { id, c, box, ws, en: box.querySelector('.en'), tin: c.start - 0.14, out };
    });
    frame((t) => {
      if (t < START - 0.5 || t > END + 0.6) return;
      for (const it of items) {
        if (t < it.tin - 0.05 || t > it.out + 0.3) { it.box.style.opacity = '0'; continue; }
        const pin = ease.out5(prog(t, it.tin, 0.3)), pout = ease.in3(prog(t, it.out, 0.22));
        it.box.style.opacity = String(clamp(pin * (1 - pout)));
        it.box.style.transform = `translateY(${((1 - pin) * 18 - pout * 10).toFixed(1)}px)`;
        it.c.words.forEach((w, k) => { it.ws[k].style.opacity = String(lerp(0.22, 1, clamp((t - w.s + 0.05) / 0.12))); });
        it.en.style.opacity = String(clamp(prog(t, it.c.start + 0.2, 0.35)) * 0.95);
      }
    });

    // ── pop-ups ──
    el.insertAdjacentHTML('beforeend', `
      <div class="pop held"><div class="disc">${ico('lock', '', 1.6)}</div><b>Steps 4 to 6 held</b><small>until Arjun says his lock number and the try-start failed</small></div>
      <div class="pop open"><div class="disc">${ico('unlock', '', 1.6)}</div><b>Lock 47 · isolated</b><small>the steps unlock for P-101 only</small></div>
      <div class="jira"><div class="top">${ico('ticket')}<span class="key">MNT-7</span><span class="c">Task</span><span class="c">To Do</span><span class="c hi">High</span><span class="src">Jira Cloud</span></div>
        <h3>P-101: Vibration after restart</h3>
        <dl><dt>Isolation</dt><dd>lock 47, confirmed by the technician</dd>
          <dt>Requested by</dt><dd>Arjun (technician)</dd>
          <dt>Approved by</dt><dd>Meena (high-priority work on A-critical P-101)</dd>
          <dt>Read back aloud</dt><dd>Work order for P-101: vibration after restart. Replace the spacer element…</dd></dl>
        <div class="lb"><span>hunar</span><span>P-101</span></div>
        <div class="made">${ico('check')}Created by Hunar after the read-back, the “haan” and Meena’s approval</div></div>`);
    const held = q('.pop.held'), open = q('.pop.open'), jira = q('.jira'), popbg = q('.popbg');
    const tLock = X('lock'), tUn = X('unlock'), tJ = X('success') - 0.05, wo = S('wo');
    tl.fromTo(held, { opacity: 0, scale: 1.5 }, { opacity: 1, scale: 1, duration: 0.4, ease: 'back.out(2.2)' }, tLock - 0.04);
    tl.to(held, { opacity: 0, scale: 0.85, duration: 0.3, ease: 'power2.in' }, Math.min(tLock + 1.7, C('a_lock').start - 0.1));
    tl.fromTo(open, { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, duration: 0.45, ease: 'back.out(2.2)' }, tUn - 0.02);
    tl.to(open, { opacity: 0, scale: 0.9, duration: 0.3, ease: 'power2.in' }, tUn + 1.35);
    tl.fromTo(jira, { opacity: 0, x: 420, y: 60, scale: 0.55, rotation: 4 }, { opacity: 1, x: 0, y: 0, scale: 1, rotation: 0, duration: 0.6, ease: 'expo.out' }, tJ);
    tl.to(jira, { opacity: 0, y: -40, scale: 0.96, duration: 0.35, ease: 'power2.in' }, wo.end - 0.4);
    // dim the floor behind each pop-up
    const dim = [[tLock - 0.05, Math.min(tLock + 1.7, C('a_lock').start - 0.1) + 0.2], [tUn - 0.05, tUn + 1.55], [tJ, wo.end - 0.15]];
    frame((t) => {
      let v = 0;
      for (const [a, b] of dim) v = Math.max(v, clamp(prog(t, a, 0.25)) * (1 - clamp(prog(t, b - 0.25, 0.25))));
      popbg.style.opacity = String(v);
    });

    tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.3 }, START);
    tl.to(el, { opacity: 0, duration: 0.4 }, END - 0.4);
  } });
})();
