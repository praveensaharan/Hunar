/* Above every scene: the disclosure (frame 0 to the end) and a seeded film grain (from takumi-no-koe's overlays.js). */
(function () {
  'use strict';
  const F = window.Film, tl = F.tl;
  const root = document.getElementById('overlay');
  const css = document.createElement('style');
  css.textContent = `
  #grain { position: absolute; inset: 0; opacity: .07; mix-blend-mode: overlay; }
  #grain canvas { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; visibility: hidden; }
  #disclosure { position: absolute; left: 30px; bottom: 26px; padding: 9px 16px 10px; border-radius: 12px; background: rgb(17 17 19 / .78);
    border: 1px solid rgb(255 255 255 / .1); color: #a1a1aa; font: 500 18px/1.35 var(--font); white-space: nowrap; }
  #disclosure b { color: #d4d4d8; font-weight: 600; }`;
  document.head.appendChild(css);

  const grain = document.createElement('div');
  grain.id = 'grain';
  root.appendChild(grain);
  const N = 6, W = 960, H = 540, plates = [];
  const rnd = F.rand(4711);
  for (let k = 0; k < N; k++) {
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    const ctx = c.getContext('2d');
    const img = ctx.createImageData(W, H), d = img.data;
    for (let i = 0; i < d.length; i += 4) {
      const v = 128 + (rnd() + rnd() + rnd() - 1.5) * 150;
      d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    grain.appendChild(c);
    plates.push(c);
  }
  let shown = -1, gv = 0;
  const g = {};
  Object.defineProperty(g, 'f', {
    get: () => gv,
    set: (v) => {
      gv = v;
      const k = Math.floor(v) % N;
      if (k !== shown) { if (shown >= 0) plates[shown].style.visibility = 'hidden'; plates[k].style.visibility = 'visible'; shown = k; }
    },
  });
  g.f = 0;
  tl.fromTo(g, { f: 0 }, { f: F.duration * 24, duration: F.duration, ease: 'none', immediateRender: false }, 0);

  const disc = document.createElement('div');
  disc.id = 'disclosure';
  disc.innerHTML = '<b>Dramatised.</b> Fictional people; every voice, Hunar’s too, is generated with ElevenLabs. The screens are a recreation; every check shown runs in Hunar’s code.';
  root.appendChild(disc);
})();
