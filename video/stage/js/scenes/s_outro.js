/* The numbers (docs/SUBMISSION.md, measured on the deployed service) and the end card. */
(function () {
  const { C, S, W, ico, LOGO } = window.K;

  const nu = S('num');
  Film.scene({ id: 'num', start: nu.start, end: nu.end, build(tl, el, F) {
    const css = document.createElement('style');
    css.textContent = `
    #num .h { position: absolute; left: 120px; top: 110px; }
    #num .h .chip { font-size: 21px; }
    #num .h h2 { margin: 20px 0 0; font: 800 96px/1 var(--display); letter-spacing: -.035em; }
    #num .tiles { position: absolute; left: 120px; right: 120px; top: 410px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 26px; }
    #num .tile { position: relative; height: 330px; padding: 34px 34px 30px; border-radius: 26px; background: #121215; border: 1px solid #27272a; overflow: hidden; opacity: 0; }
    #num .tile::after { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 4px; background: var(--c, var(--ok)); }
    #num .big { font: 800 124px/1 var(--display); letter-spacing: -.045em; color: var(--text); white-space: nowrap; }
    #num .big small { font-size: 60px; color: var(--muted); letter-spacing: -.02em; margin-left: 6px; }
    #num .lb { position: absolute; left: 34px; right: 30px; bottom: 30px; font: 600 27px/1.32 var(--font); color: var(--body); }
    #num .lb b { color: var(--text); font-weight: 700; }
    #num .foot { position: absolute; right: 120px; top: 806px; font: 500 21px/1.4 var(--font); color: var(--muted); text-align: right; }
    `;
    el.appendChild(css);
    el.insertAdjacentHTML('beforeend', `<div class="bg-night"></div><div class="grid"></div>
      <div class="h"><span class="chip"><span class="dot"></span>Measured on the deployed service</span><h2><span class="mask"><span class="line" style="display:block">Measured, <span class="soft">not assumed.</span></span></span></h2></div>
      <div class="tiles">
        <div class="tile" style="--c:#a3b4d4"><div class="big"><span class="n1">0.00</span><small>s</small></div><div class="lb">to the <b>first spoken word</b> (median)</div></div>
        <div class="tile" style="--c:#d6b46c"><div class="big"><span class="n2">0</span></div><div class="lb"><b>repair steps leaked</b> before lock-out, in 134 live questions</div></div>
        <div class="tile" style="--c:#8cc4a6"><div class="big"><span class="n3">0</span><small>/30</small></div><div class="lb"><b>held-out spoken questions</b> passed, over pump noise to 0 dB</div></div>
        <div class="tile" style="--c:#8cc4a6"><div class="big"><span class="n4">0</span><small>/16</small></div><div class="lb">plant answers with a <b>correct cited source</b></div></div>
      </div>
      <div class="foot">Hinglish, Hindi, Tamil, Tanglish and English · the test voices are synthetic<br>Gemini 3.8 Live on Vertex AI, asia-south1 · 1 December 2026</div>`);
    const q = (s) => el.querySelector(s), qa = (s) => Array.from(el.querySelectorAll(s));
    const n1 = C('n_num1'), n2 = C('n_num2');
    tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.4 }, nu.start - 0.2);
    tl.fromTo(q('.h h2 .line'), { yPercent: 110 }, { yPercent: 0, duration: 0.7 }, nu.start - 0.05);
    tl.fromTo(q('.h .chip'), { opacity: 0, x: -24 }, { opacity: 1, x: 0, duration: 0.5 }, nu.start);
    const tiles = qa('.tile');
    const at = [n1.start - 0.1, W('n_num2', 0) - 0.05, n2.start + 0.75, n2.start + 1.1];
    tiles.forEach((tile, k) => tl.fromTo(tile, { opacity: 0, y: 50 }, { opacity: 1, y: 0, duration: 0.6 }, at[k]));
    F.count(q('.n1'), 0.98, at[0] + 0.1, 1.1, { decimals: 2 });
    F.count(q('.n2'), 0, at[1] + 0.1, 0.6, { from: 134 });
    F.count(q('.n3'), 26, at[2] + 0.1, 1.0);
    F.count(q('.n4'), 16, at[3] + 0.1, 1.0);
    tl.fromTo(q('.foot'), { opacity: 0 }, { opacity: 1, duration: 0.6 }, at[2]);
    tl.to(el, { opacity: 0, duration: 0.35, ease: 'power2.in' }, nu.end - 0.3);
  } });

  const cl = S('close');
  Film.scene({ id: 'close', start: cl.start, end: cl.end, build(tl, el) {
    const css = document.createElement('style');
    css.textContent = `
    #close .glow { position: absolute; left: 50%; top: 40%; width: 1600px; height: 1000px; margin: -500px 0 0 -800px; border-radius: 50%; background: radial-gradient(closest-side, rgb(163 180 212 / .16), transparent); }
    #close .lock { position: absolute; left: 50%; top: 250px; transform: translateX(-50%); display: flex; align-items: center; gap: 40px; }
    #close .mark { width: 190px; height: 190px; }
    #close .mark .m-bg { fill: #0a0a0a; stroke: #3f3f46; stroke-width: .4; }
    #close .name { font: 800 170px/1 var(--display); letter-spacing: -.045em; }
    #close .deva { font: 700 72px/1 var(--deva); color: var(--muted); margin-left: 6px; }
    #close .tag { position: absolute; left: 0; right: 0; top: 540px; text-align: center; font: 700 62px/1.2 var(--display); letter-spacing: -.02em; }
    #close .tag .soft { color: var(--muted); }
    #close .chips { position: absolute; left: 0; right: 0; top: 700px; display: flex; justify-content: center; gap: 14px; flex-wrap: wrap; }
    #close .chips .chip { font-size: 23px; }
    #close .end { position: absolute; inset: 0; background: #000; opacity: 0; }
    `;
    el.appendChild(css);
    el.insertAdjacentHTML('beforeend', `<div class="bg-night"></div><div class="grid"></div><div class="glow"></div>
      <div class="lock">${LOGO()}<div><span class="name">Hunar</span><span class="deva" lang="hi">हुनर</span></div></div>
      <div class="tag">The voice of your best technician, <span class="soft">on every shift.</span></div>
      <div class="chips"><span class="chip"><span class="dot"></span>Gemini Live</span><span class="chip">Gemini Enterprise</span><span class="chip">Agent Search</span><span class="chip">Cloud Run</span><span class="chip">Jira Cloud</span></div>
      <div class="end"></div>`);
    const q = (s) => el.querySelector(s), qa = (s) => Array.from(el.querySelectorAll(s));
    const c = C('n_close');
    tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.45 }, cl.start - 0.2);
    tl.fromTo(q('.mark'), { scale: 0.7, rotation: -6, opacity: 0 }, { scale: 1, rotation: 0, opacity: 1, duration: 0.8, ease: 'back.out(1.8)' }, c.start - 0.1);
    tl.fromTo(q('.name'), { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.6 }, c.start + 0.05);
    tl.fromTo(q('.deva'), { opacity: 0 }, { opacity: 1, duration: 0.6 }, c.start + 0.3);
    tl.fromTo(q('.tag'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.6 }, W('n_close', 1) - 0.1);
    tl.fromTo(qa('.chips .chip'), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.45, stagger: 0.07 }, c.end - 0.4);
    tl.fromTo(q('.end'), { opacity: 0 }, { opacity: 1, duration: 0.6, ease: 'power2.in' }, cl.end - 0.6);
  } });
})();
