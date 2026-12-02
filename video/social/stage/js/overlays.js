/* Above every scene: the disclosure (frame 0 to the end) and Ramesh-ji's retirement countdown, which ticks from
   364 days down while the film runs and pays off in the heart scene ("Retires in 0 days"). */
(function () {
  'use strict';
  const F = window.Film, tl = F.tl;
  const { C, S, B, frame, clamp } = window.K;
  const root = document.getElementById('overlay');

  F.after(() => {
    for (const s of F.scenes) {
      if (!s.el || s.start <= 0) continue;
      tl.set(s.el, { opacity: 0 }, 0);
      tl.set(s.el, { opacity: 1 }, s.start);
    }
  });

  const disc = document.createElement('div');
  disc.id = 'disc';
  disc.innerHTML = '<b>Dramatised.</b> Fictional people, AI voices (ElevenLabs). Every check shown runs in Hunar’s code; the phone screens at the end are captures of the live service.';
  root.appendChild(disc);

  const cnt = document.createElement('div');
  cnt.id = 'count';
  cnt.innerHTML = `<div class="av">${window.K2.person('ramesh')}</div><div><div class="lbl">Ramesh-ji retires in</div><div class="n"><b>364</b><span>days</span></div></div>`;
  root.appendChild(cnt);
  const av = cnt.querySelector('.av svg');
  av.setAttribute('viewBox', '96 40 208 250');
  av.querySelectorAll('.ol, .ink').forEach((g) => g.remove());
  const n = cnt.querySelector('.n b');
  const t0 = C('r_asli').start + 0.3, t1 = S('heart').start;
  const hide = [[S('stop').start, B('slam').start + 0.7], [t1, F.duration + 1]];
  tl.set(cnt, { opacity: 0, scale: 0 }, 0);
  tl.fromTo(cnt, { opacity: 1, scale: 0, rotation: -12 }, { opacity: 1, scale: 1, rotation: 2, duration: 0.4, ease: 'back.out(2.4)', immediateRender: false }, t0);
  tl.set(cnt, { opacity: 0 }, hide[0][0]);
  tl.fromTo(cnt, { opacity: 1, scale: 0 }, { opacity: 1, scale: 1, duration: 0.35, ease: 'back.out(2)', immediateRender: false }, hide[0][1]);
  tl.set(cnt, { opacity: 0 }, hide[1][0]);
  frame((t) => {
    const d = Math.max(1, Math.round(364 - 363 * clamp((t - t0) / (t1 - 0.2 - t0))));
    const s = String(d);
    if (n.textContent !== s) n.textContent = s;
  });
})();
