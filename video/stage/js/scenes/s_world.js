/* The night shift on the product: the Floor (tablet) and Approvals (Meena's phone), from "ask" to "danger".
   The screens are a recreation; the wording of every card, banner and activity row is the real app's (web/app.js,
   web/home.js STORY/ACT). Everything is a pure function of film time, computed in one frame function. */
(function () {
  const { C, S, B, X, W, frame, ico, LOGO, clamp, prog, ease, lerp, level } = window.K;
  const sAsk = S('ask'), sCite = S('cite'), sLoto = S('loto'), sWo = S('wo'), sDanger = S('danger');
  const START = sAsk.start - 0.45, END = sDanger.end;

  Film.scene({ id: 'world', start: START, end: END, build(tl, el, F) {
    const css = document.createElement('style');
    css.textContent = `
    #world .cam { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; transform-origin: 0 0; will-change: transform; }
    #world .tablet { position: absolute; left: 110px; top: 110px; width: 1140px; height: 690px; border-radius: 40px; background: #1c1c20;
      box-shadow: 0 0 0 2px #2a2a2f, 0 80px 140px -40px rgb(0 0 0 / .9); padding: 16px; }
    #world .scr { position: relative; width: 100%; height: 100%; border-radius: 26px; background: #0d0d0f; overflow: hidden; border: 1px solid #232327; }
    #world .top { position: absolute; left: 0; right: 0; top: 0; height: 66px; display: flex; align-items: center; gap: 14px; padding: 0 26px; border-bottom: 1px solid #1f1f23; }
    #world .top .mark { width: 34px; height: 34px; }
    #world .top b { font: 800 26px/1 var(--display); letter-spacing: -.02em; }
    #world .grow { flex: 1; }
    #world .pill { display: inline-flex; align-items: center; gap: 9px; padding: 8px 14px; border-radius: 999px; border: 1px solid #2f2f35; font: 600 17px/1 var(--font); color: var(--body); }
    #world .pill .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 0 4px rgb(140 196 166 / .18); }
    #world .pill.fw { color: var(--text); border-color: #3f3f46; }
    #world .tabs { position: absolute; left: 0; right: 0; top: 66px; height: 52px; display: flex; align-items: center; gap: 30px; padding: 0 26px; border-bottom: 1px solid #1f1f23; font: 600 19px/1 var(--font); color: var(--muted); }
    #world .tabs .on { color: var(--text); position: relative; }
    #world .tabs .on::after { content: ""; position: absolute; left: 0; right: 0; bottom: -17px; height: 2px; background: var(--text); }
    #world .tabs .clk { font: 600 19px/1 var(--mono); color: var(--body); }
    #world .lcol { position: absolute; left: 26px; top: 140px; width: 500px; bottom: 22px; }
    #world .rcol { position: absolute; left: 552px; top: 140px; right: 26px; bottom: 22px; }
    #world .who { font: 500 19px/1 var(--font); color: var(--muted); }
    #world .who b { color: var(--text); font-weight: 600; }
    #world .banner { position: absolute; left: 0; right: 0; top: 34px; padding: 14px 18px; border-radius: 14px; font: 600 19px/1.35 var(--font); display: flex; gap: 12px; align-items: flex-start; opacity: 0; }
    #world .banner .ic { font-size: 24px; margin-top: 1px; }
    #world .banner.req { background: var(--watch-s); border: 1px solid rgb(214 180 108 / .45); color: #ecd29a; }
    #world .banner.iso { background: var(--ok-s); border: 1px solid rgb(140 196 166 / .45); color: #bfe3cf; }
    #world .banner.danger { background: rgb(217 80 63 / .2); border: 1px solid rgb(239 90 72 / .7); color: #ffd2cb; }
    #world .microw { position: absolute; left: 0; right: 0; top: 136px; height: 120px; display: flex; align-items: center; gap: 22px; }
    #world .mic { position: relative; width: 112px; height: 112px; border-radius: 50%; background: #f4f4f5; color: #0a0a0a; display: grid; place-items: center; flex: none; }
    #world .mic .ic { font-size: 46px; }
    #world .mic .ring { position: absolute; inset: -10px; border-radius: 50%; border: 3px solid rgb(250 250 250 / .35); }
    #world .mic.ai { background: #c7d3ea; }
    #world .mic.stop { background: #ef5a48; color: #fff; }
    #world .mstate { font: 700 26px/1 var(--display); }
    #world .mstate small { display: block; margin-top: 8px; font: 500 17px/1 var(--font); color: var(--muted); }
    #world .bars { display: flex; align-items: center; gap: 6px; height: 60px; margin-left: auto; margin-right: 8px; }
    #world .bars i { display: block; width: 7px; height: 60px; border-radius: 4px; background: var(--text); transform-origin: 50% 50%; }
    #world .cap { position: absolute; left: 0; right: 0; top: 278px; height: 150px; }
    #world .you { font: 600 23px/1.38 var(--font); color: var(--text); }
    #world .ai { margin-top: 12px; font: 600 23px/1.38 var(--font); color: var(--model); }
    #world .cap .w { opacity: .18; }
    #world .act { position: absolute; left: 0; right: 0; bottom: 0; height: 232px; border-radius: 16px; border: 1px solid #232327; background: #111114; overflow: hidden; }
    #world .act .ah { display: flex; align-items: center; gap: 10px; padding: 14px 16px 10px; font: 700 17px/1 var(--font); }
    #world .act .ah small { color: var(--muted); font-weight: 500; }
    #world .act .ah .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ok); }
    #world .act ol { position: absolute; left: 0; right: 0; top: 44px; bottom: 0; margin: 0; padding: 0; list-style: none; }
    #world .act li { position: absolute; left: 12px; right: 12px; height: 42px; display: flex; align-items: center; gap: 12px; padding: 0 8px; opacity: 0; }
    #world .act li .ic { font-size: 22px; color: var(--body); }
    #world .act li.ok .ic { color: var(--ok); } #world .act li.warn .ic, #world .act li.blocked .ic { color: var(--watch); }
    #world .act li.alert .ic { color: var(--model); } #world .act li.danger .ic { color: #ef5a48; }
    #world .act li .tt { font: 600 17px/1.2 var(--font); white-space: nowrap; }
    #world .act li .tt em { font-style: normal; font: 600 12px/1 var(--mono); padding: 3px 6px; border-radius: 5px; background: #27272a; color: var(--body); margin-right: 8px; vertical-align: 2px; }
    #world .act li .ms { font: 600 15px/1 var(--mono); color: var(--ok); margin-left: 6px; }
    #world .act li .dd { font: 500 15px/1.2 var(--font); color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    #world .rcol h4 { margin: 0; font: 700 19px/1 var(--font); }
    #world .rcol h4 span { color: var(--muted); font-weight: 500; margin-left: 8px; }
    #world .empty { position: absolute; left: 0; right: 0; top: 40px; font: 500 19px/1.45 var(--font); color: var(--dim); }
    #world .card { position: absolute; left: 0; right: 0; top: 40px; padding: 16px 20px 18px 24px; border-radius: 14px; background: #141417; border: 1px solid #26262b; opacity: 0; }
    #world .card::before { content: ""; position: absolute; left: 0; top: 14px; bottom: 14px; width: 4px; border-radius: 0 4px 4px 0; background: var(--line2); }
    #world .card.sop::before { background: var(--model); } #world .card.kh::before { background: var(--ok); } #world .card.hist::before { background: #71717a; }
    #world .card.req::before, #world .card.wait::before { background: var(--watch); } #world .card.iso::before, #world .card.okc::before { background: var(--ok); }
    #world .card.alert::before { background: #ef5a48; } #world .card.spare::before { background: #71717a; }
    #world .card .k { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font: 700 18px/1.2 var(--font); color: var(--text); }
    #world .t { font: 600 14px/1 var(--mono); padding: 5px 8px; border-radius: 6px; background: #232327; color: var(--body); }
    #world .t.lock { background: var(--watch-s); color: var(--watch); } #world .t.ok { background: var(--ok-s); color: var(--ok); }
    #world .t.wait { background: var(--watch-s); color: var(--watch); } #world .t.stop { background: rgb(239 90 72 / .18); color: #ff9c90; }
    #world .card p { margin: 10px 0 0; font: 500 18px/1.45 var(--font); color: var(--body); }
    #world .card p b { color: var(--text); }
    #world .card .q { color: #d4d4d8; font-style: italic; }
    #world .withheld { color: var(--watch); }
    #world .play { display: flex; align-items: center; gap: 12px; margin-top: 14px; padding: 10px 14px; border-radius: 12px; background: var(--ok-s); color: var(--ok); font: 600 17px/1 var(--font); }
    #world .play .pb { width: 34px; height: 34px; border-radius: 50%; background: var(--ok); color: #0a0a0a; display: grid; place-items: center; }
    #world .play .pb .ic { font-size: 18px; }
    #world .wv { display: flex; align-items: center; gap: 4px; height: 30px; margin-left: auto; }
    #world .wv i { display: block; width: 5px; height: 30px; border-radius: 3px; background: var(--ok); }
    /* phone */
    #world .phone { position: absolute; left: 1330px; top: 92px; width: 420px; height: 760px; border-radius: 62px; background: #1c1c20; padding: 14px;
      box-shadow: 0 0 0 2px #2a2a2f, 0 80px 140px -40px rgb(0 0 0 / .9); }
    #world .pscr { position: relative; width: 100%; height: 100%; border-radius: 50px; background: #0d0d0f; overflow: hidden; border: 1px solid #232327; }
    #world .notch { position: absolute; left: 50%; top: 14px; width: 110px; height: 30px; margin-left: -55px; border-radius: 20px; background: #000; }
    #world .ph { position: absolute; left: 26px; right: 26px; top: 66px; }
    #world .ph b { display: block; font: 800 30px/1 var(--display); }
    #world .ph small { display: block; margin-top: 8px; font: 500 17px/1 var(--font); color: var(--muted); }
    #world .psub { position: absolute; left: 26px; right: 26px; top: 150px; font: 700 15px/1.2 var(--font); color: var(--muted); letter-spacing: .04em; text-transform: uppercase; }
    #world .pempty { position: absolute; left: 26px; right: 26px; top: 190px; padding: 22px; border-radius: 18px; border: 1px dashed #2f2f35; font: 500 17px/1.45 var(--font); color: var(--dim); }
    #world .pempty b { display: block; color: var(--body); font: 700 19px/1.3 var(--font); margin-bottom: 6px; }
    #world .pc { position: absolute; left: 18px; right: 18px; top: 186px; padding: 18px 18px 18px 22px; border-radius: 20px; background: #141417; border: 1px solid #2a2a2f; opacity: 0; }
    #world .pc::before { content: ""; position: absolute; left: 0; top: 16px; bottom: 16px; width: 4px; border-radius: 0 4px 4px 0; background: var(--watch); }
    #world .pc.okc::before { background: var(--ok); } #world .pc.alert::before { background: #ef5a48; }
    #world .pc .k { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font: 700 18px/1.25 var(--font); }
    #world .pc p { margin: 10px 0 0; font: 500 16px/1.45 var(--font); color: var(--body); }
    #world .pact { display: flex; gap: 10px; margin-top: 16px; }
    #world .pact span { padding: 12px 18px; border-radius: 12px; font: 700 17px/1 var(--font); border: 1px solid #3f3f46; color: var(--body); }
    #world .pact .ap { background: #fafafa; color: #0a0a0a; border-color: #fafafa; position: relative; }
    #world .pact .ack { background: #ef5a48; color: #fff; border-color: #ef5a48; }
    #world .tapr { position: absolute; width: 90px; height: 90px; margin: -45px 0 0 -45px; border-radius: 50%; background: rgb(255 255 255 / .35); border: 2px solid rgb(255 255 255 / .8); opacity: 0; pointer-events: none; }
    #world .tint { position: absolute; inset: 0; background: radial-gradient(1300px 900px at 50% 45%, rgb(239 90 72 / .0), rgb(217 50 40 / .5)); opacity: 0; mix-blend-mode: screen; }
    #world .flash { position: absolute; inset: 0; background: #fff; opacity: 0; }
    `;
    el.appendChild(css);

    el.insertAdjacentHTML('beforeend', `<div class="bg-night"></div><div class="grid"></div>
    <div class="cam">
      <div class="tablet"><div class="scr">
        <div class="top">${LOGO()}<b>Hunar</b><span class="grow"></span><span class="pill"><span class="dot"></span>Gemini Live · asia-south1</span><span class="pill fw">first word 0.98 s</span></div>
        <div class="tabs"><span class="on">Floor</span><span>Approvals</span><span>Ops</span><span class="grow"></span><span class="clk">02:14</span></div>
        <div class="lcol">
          <div class="who">Speaking as <b class="persona">Arjun, technician</b></div>
          <div class="banner"><span class="bi"></span><span class="bt"></span></div>
          <div class="microw"><div class="mic"><span class="ring"></span><span class="mi">${ico('mic')}</span></div>
            <div class="mstate"><span class="ms">Listening</span><small>push to talk · headphones</small></div>
            <div class="bars">${'<i></i>'.repeat(9)}</div></div>
          <div class="cap"><div class="you"></div><div class="ai"></div></div>
          <div class="act"><div class="ah"><span class="dot"></span>Agent activity<small>as it happens</small></div><ol></ol></div>
        </div>
        <div class="rcol"><h4>On screen<span>sources, safety, actions</span></h4>
          <div class="empty">Cards appear here: the SOP step and the senior’s tip behind each answer, lock-out status, spares, work orders.</div>
        </div>
      </div></div>
      <div class="phone"><div class="pscr"><div class="notch"></div>
        <div class="ph"><b>Approvals</b><small>Meena, shift supervisor</small></div>
        <div class="psub">Waiting for you</div>
        <div class="pempty"><b>Nothing waiting</b>Routine questions don’t page anyone.</div>
        <div class="tapr"></div>
      </div></div>
    </div>
    <div class="tint"></div><div class="flash"></div>`);
    const q = (s) => el.querySelector(s);
    const cam = q('.cam'), rcol = q('.rcol'), pscr = q('.pscr'), ol = q('.act ol');

    // ── cards on the Floor (right column): [id, class, key html, body html, in, out] ──
    const cite0 = sCite.start, apv = B('approve').start;
    const CARDS = [
      ['sop5', 'sop', 'SOP <span class="t">SOP-P101-02#5</span><span class="t lock">needs isolation</span>', '<b>Step 5.</b> <span class="withheld">Withheld until this equipment is isolated and the lock number is said.</span>', cite0 + 0.15, sLoto.start + 0.1],
      ['kh', 'kh', 'Senior know-how <span class="t ok">approved by Ramesh-ji</span>', 'If P-101 vibration jumps suddenly after a restart, check the spacer coupling alignment before the bearings.<div class="play"><span class="pb">' + ico('play') + '</span>Ramesh-ji’s own voice<span class="wv">' + '<i></i>'.repeat(14) + '</span></div>', cite0 + 0.45, sLoto.start + 0.2],
      ['hist', 'hist', 'Past work order <span class="t">MNT-0987</span>', 'Aug 14: vibration 9.2 mm/s right after a restart. Found: coupling bolts loose, spacer worn.', cite0 + 0.75, sLoto.start + 0.3],
      ['steps13', 'sop', 'SOP <span class="t">SOP-P101-02</span> steps 1 to 3', '1. Note the vibration reading. 2. Above 7.1 mm/s, start standby P-102. 3. Isolate at MCC panel 4, lock and tag, try-start.', C('h_iso').start + 0.1, sWo.start + 0.1],
      ['req', 'req', 'Lock-out / tag-out <span class="t lock">required</span>', 'Steps on P-101 are withheld by code until the technician confirms isolation and says their lock number.', X('lock') + 0.05, C('a_lock').end + 0.1],
      ['iso', 'iso', 'Lock-out / tag-out <span class="t ok">isolated</span>', 'P-101: lock <b>47</b>. Steps that need isolation are now unlocked.', C('a_lock').end + 0.15, sWo.start + 0.2],
      ['steps46', 'sop', 'SOP <span class="t">SOP-P101-02</span> steps 4 to 6 <span class="t ok">unlocked</span>', '4. Bearing housings: above 80 °C is abnormal. 5. Coupling alignment with a dial gauge, 0.05 mm. 6. Foundation bolts and pipe supports.', X('unlock') + 0.25, sWo.start + 0.3],
      ['spare', 'spare', 'Spares', 'CPL-SPC-45 spacer coupling element set, 45 kW: <b>1</b> in Store B-14', C('h_read').start + 0.25, sDanger.start],
      ['wo', 'wait', 'Work order <span class="t">MNT-1001</span><span class="t wait">waiting for supervisor</span>', '<b>P-101</b>: vibration after restart. Replace the spacer element and realign the coupling. CPL-SPC-45, high priority, lock 47.', C('a_haan').end + 0.1, apv + 1.75],
      ['woJira', 'okc', 'Work order <span class="t">MNT-7</span><span class="t ok">raised · in Jira</span>', '<b>P-101</b>: vibration after restart. Approved by Meena. Hunar’s own reference: MNT-1001.', apv + 1.8, sDanger.start],
      ['alert', 'alert', 'Danger alert <span class="t stop">sent</span>', 'Ravi said: “CV-204 ke motor se dhuan aa raha hai!”', X('alarm') + 0.2, END + 1],
    ].map(([id, cls, k, p, tin, tout]) => {
      rcol.insertAdjacentHTML('beforeend', `<div class="card ${cls}" data-id="${id}"><div class="k">${k}</div><p>${p}</p></div>`);
      return { id, el: rcol.lastElementChild, tin, tout, h: 120 };
    });
    const khBars = Array.from(q('.card.kh .wv').children);

    // ── Approvals cards on the phone ──
    const PCARDS = [
      ['pwo', '', 'MNT-1001 · P-101 <span class="t wait">high · for Meena</span>', 'Replace spacer element CPL-SPC-45 and realign the coupling. Lock 47, raised by Arjun.', '<span class="ap">Approve</span><span>Reject</span>', X('ping') - 0.05, apv + 1.3],
      ['pok', 'okc', 'MNT-7 · P-101 <span class="t ok">approved · in Jira</span>', 'Replace spacer element CPL-SPC-45 and realign the coupling. Lock 47, raised by Arjun.', '<span>Open MNT-7 in Jira</span>', apv + 1.32, sDanger.start],
      ['palert', 'alert', 'Danger at 03:05 <span class="t stop">urgent</span>', 'Ravi said: “CV-204 ke motor se dhuan aa raha hai!”', '<span class="ack">Acknowledge</span>', X('alarm') + 0.35, END + 1],
    ].map(([id, cls, k, p, act, tin, tout]) => {
      pscr.insertAdjacentHTML('beforeend', `<div class="pc ${cls}"><div class="k">${k}</div><p>${p}</p><div class="pact">${act}</div></div>`);
      return { id, el: pscr.lastElementChild, tin, tout };
    });

    // ── Agent activity rows: [time, icon, class, code?, title, ms, detail]; the list restarts at the danger cut ──
    const A = (at, i, c, g, t, ms, d) => ({ at, i, c, g, t, ms, d });
    const ACT = [
      A(C('a_ask').end + 0.05, 'ear', '', 0, 'Heard, in Hinglish', '0.98 s', 'to the first word'),
      A(C('h_ack').start + 0.35, 'search', '', 0, 'research · P-101', '', 'vibration right after a restart'),
      A(cite0 + 0.05, 'search', '', 0, 'Agent Search · 8 chunks', '0.59 s', 'mapped to SOP-P101-02 steps'),
      A(cite0 + 0.4, 'lock', 'warn', 1, 'Step 5 text held back', '', 'it needs isolation; P-101 isn’t locked out'),
      A(C('h_cite').start + 0.3, 'check', 'ok', 1, 'cite · 3 sources', '', 'every id came back from this search'),
      A(C('r_tip').start - 0.1, 'volume', 'alert', 0, 'Ramesh-ji’s own recording', '', 'his approved tip, in his voice'),
      A(C('a_steps').end + 0.05, 'search', '', 0, 'get_steps · SOP-P101-02', '', 'the pump’s own vibration SOP'),
      A(X('lock'), 'lock', 'blocked', 1, 'Steps 4 to 6 held', '', 'no lock number in Arjun’s own words yet'),
      A(C('a_lock').end + 0.05, 'shield', 'ok', 1, 'confirm_isolation · lock 47', '', 'his words: lock 47, the try-start failed'),
      A(X('unlock') + 0.2, 'doc', 'ok', 0, 'get_steps · steps 4 to 6', '', 'unlocked for P-101 only'),
      A(C('h_read').start + 0.1, 'search', '', 0, 'check_spares · CPL-SPC-45', '', '1 in Store B-14'),
      A(C('a_haan').end + 0.05, 'wrench', 'ok', 1, 'Read back, then “haan”', '', 'P-101 said aloud before the yes'),
      A(X('ping') - 0.1, 'users', 'alert', 1, 'Routed to Meena', '', 'high priority on A-critical P-101'),
      A(apv + 1.3, 'check', 'ok', 1, 'Approved by Meena', '', 'a supervisor’s role, checked on the server'),
      A(apv + 1.8, 'ticket', 'ok', 0, 'Jira Cloud · MNT-7 created', '', 'Task, High, labels hunar and P-101'),
      A(X('alarm') - 0.02, 'alert', 'danger', 1, 'Danger word: “dhuan”', '', 'caught in code, before the model answers'),
      A(X('alarm') + 0.35, 'bell', 'alert', 0, 'Ramesh-ji and Meena alerted', '', 'on their phones'),
    ];
    for (const a of ACT) {
      ol.insertAdjacentHTML('beforeend', `<li class="${a.c}">${ico(a.i)}<span class="tt">${a.g ? '<em>code</em>' : ''}${a.t}${a.ms ? `<span class="ms">${a.ms}</span>` : ''}</span><span class="dd">${a.d}</span></li>`);
      a.el = ol.lastElementChild;
    }

    // ── measure the card heights once the fonts are in ──
    F.measure(() => { for (const c of CARDS) c.h = c.el.offsetHeight; });

    // ── camera: [at, cx, cy, scale, dur] targets; the screen point (960, 470) looks at (cx, cy) ──
    const kh = () => CARDS[1];
    const CAM = [
      [START, 400, 360, 1.7, 0],
      [sAsk.start - 0.2, 520, 420, 1.24, 1.3],
      [C('a_ask').start + 0.5, 470, 410, 1.3, 3.5],
      [cite0 - 0.1, 905, 470, 1.26, 0.8],
      [C('r_tip').start - 0.45, 905, 505, 1.6, 0.7],
      [C('r_tip').end + 0.15, 700, 455, 1.02, 0.9],
      [C('h_iso').start, 470, 330, 1.34, 0.7],
      [C('a_lock').end - 0.1, 760, 420, 1.12, 0.8],
      [X('unlock') + 0.2, 905, 460, 1.28, 0.8],
      [sWo.start + 0.1, 760, 455, 1.0, 0.9],
      [X('ping') - 0.35, 1540, 460, 1.28, 0.8],
      [apv + 0.2, 1540, 430, 1.5, 0.8],
      [apv + 1.9, 1300, 455, 1.0, 1.0],
      [sDanger.start, 470, 380, 1.36, 0],
      [C('h_stop').start + 0.4, 820, 450, 1.04, 2.2],
    ];
    function camAt(t) {
      let cur = CAM[0];
      let st = { cx: cur[1], cy: cur[2], s: cur[3] };
      for (let k = 1; k < CAM.length; k++) {
        const [at, cx, cy, s, d] = CAM[k];
        if (t < at) break;
        const p = d ? ease.inOut(clamp((t - at) / d)) : 1;
        st = { cx: lerp(st.cx, cx, p), cy: lerp(st.cy, cy, p), s: lerp(st.s, s, p) };
      }
      return st;
    }

    const persona = q('.persona'), clk = q('.clk'), banner = q('.banner'), bi = q('.bi'), bt = q('.bt');
    const mic = q('.mic'), ms = q('.ms'), bars = Array.from(q('.bars').children), ring = q('.mic .ring'), mi = q('.mi');
    const youEl = q('.you'), aiEl = q('.ai'), empty = q('.empty'), pempty = q('.pempty'), psub = q('.psub'), tapr = q('.tapr');
    const tint = q('.tint'), flash = q('.flash');
    const YOU = ['a_ask', 'a_steps', 'a_lock', 'a_haan', 'v_dhuan'], AI = ['h_ack', 'h_cite', 'h_iso', 'h_unlock', 'h_read', 'h_raised', 'h_stop'];
    const spans = {};
    for (const id of [...YOU, ...AI]) {
      const d = document.createElement('span');
      d.dataset.id = id;
      spans[id] = window.K.words(d, id);
      spans[id].box = d;
    }
    let shownYou = null, shownAi = null, lastClock = '', lastBanner = '', lastMic = '';
    const CLOCK = [[START, '02:14'], [cite0 + 0.5, '02:15'], [sLoto.start, '02:17'], [C('a_lock').start, '02:19'], [sWo.start, '02:34'], [apv, '02:41'], [sDanger.start, '03:05']];
    const BAN = [
      [X('lock') + 0.05, 'req', 'lock', 'P-101: isolate first. Lock out at the MCC, try-start, say your lock number.'],
      [C('a_lock').end + 0.1, 'iso', 'shield', 'P-101 isolated under lock 47. Zero energy confirmed by the technician.'],
      [sDanger.start, '', '', ''],
      [X('alarm') - 0.02, 'danger', 'alert', 'STOP: “dhuan” reported. Senior and supervisor alerted.'],
    ];
    const latest = (t, ids) => { let r = null; for (const id of ids) if (C(id).start - 0.05 <= t) r = id; return r; };

    frame((t) => {
      if (t < START - 0.5 || t > END + 0.6) return;
      // camera + the danger shake
      const c = camAt(t);
      let sx = 0, sy = 0;
      const pa = t - X('alarm');
      if (pa > 0 && pa < 0.9) { const a = 16 * Math.exp(-pa * 6); sx = Math.sin(pa * 90) * a; sy = Math.cos(pa * 77) * a * 0.7; }
      cam.style.transform = `translate(${(960 - c.cx * c.s + sx).toFixed(2)}px, ${(470 - c.cy * c.s + sy).toFixed(2)}px) scale(${c.s.toFixed(4)})`;

      // clock, persona
      let ck = CLOCK[0][1];
      for (const [at, v] of CLOCK) if (t >= at) ck = v;
      if (ck !== lastClock) { clk.textContent = ck; lastClock = ck; }
      const dz = t >= sDanger.start;
      persona.textContent = dz ? 'Ravi, trainee' : 'Arjun, technician';

      // banner
      let bn = null;
      for (const b of BAN) if (t >= b[0]) bn = b;
      const key = bn ? bn[1] : '';
      if (key !== lastBanner) {
        lastBanner = key;
        banner.className = 'banner ' + key;
        bi.innerHTML = bn && bn[2] ? ico(bn[2]) : '';
        bt.textContent = bn ? bn[3] : '';
      }
      if (bn && key) {
        const p = ease.back(prog(t, bn[0], 0.4));
        banner.style.opacity = String(clamp(p * 1.4));
        banner.style.transform = `scale(${lerp(0.92, 1, clamp(p))})`;
      } else banner.style.opacity = '0';

      // mic
      const lu = Math.max(level(t, 'arjun'), level(t, 'ravi')), la = level(t, 'hunar');
      const stop = dz && t >= X('alarm');
      const mode = stop ? 'stop' : (la > 0.02 || window.K.speaking(t, AI)) ? 'ai' : 'you';
      if (mode !== lastMic) {
        lastMic = mode;
        mic.className = 'mic ' + (mode === 'you' ? '' : mode);
        ms.textContent = mode === 'stop' ? 'Stop' : mode === 'ai' ? 'Speaking' : 'Listening';
        mi.innerHTML = mode === 'stop' ? ico('stop') : ico('mic');
      }
      const lv = stop ? 0.25 + 0.2 * Math.abs(Math.sin(t * 9)) : Math.max(lu, la);
      ring.style.transform = `scale(${(1 + lv * 0.22).toFixed(3)})`;
      ring.style.opacity = String(0.25 + lv * 0.75);
      bars.forEach((b, k) => {
        const v = 0.12 + lv * (0.55 + 0.45 * Math.sin(t * 23 + k * 1.7)) * (1 - Math.abs(k - 4) / 6);
        b.style.transform = `scaleY(${clamp(v, 0.08, 1).toFixed(3)})`;
        b.style.background = mode === 'ai' ? 'var(--model)' : mode === 'stop' ? '#ef5a48' : 'var(--text)';
      });

      // transcript: the last thing said by each side, word by word as it is spoken
      const yid = dz ? (t >= C('v_dhuan').start - 0.05 ? 'v_dhuan' : null) : latest(t, YOU.slice(0, 4));
      const aid = dz ? (t >= C('h_stop').start - 0.05 ? 'h_stop' : null) : latest(t, AI.slice(0, 6));
      if (yid !== shownYou) { youEl.replaceChildren(...(yid ? [spans[yid].box] : [])); shownYou = yid; }
      if (aid !== shownAi) { aiEl.replaceChildren(...(aid ? [spans[aid].box] : [])); shownAi = aid; }
      for (const id of [yid, aid]) {
        if (!id) continue;
        const ws = C(id).words;
        spans[id].forEach((s, k) => { s.style.opacity = String(lerp(0.0, 1, clamp((t - ws[k].s + 0.06) / 0.14))); });
      }

      // cards: newest on top, the rest pushed down
      const live = CARDS.filter((cd) => t >= cd.tin && t < cd.tout + 0.4).sort((a, b) => b.tin - a.tin);
      let y = 40;
      let any = false;
      for (const cd of CARDS) if (!live.includes(cd)) cd.el.style.opacity = '0';
      for (const cd of live) {
        const pin = ease.out5(prog(t, cd.tin, 0.5)), pout = ease.in3(prog(t, cd.tout, 0.35));
        const w = pin * (1 - pout);
        cd.el.style.opacity = String(clamp(w * 1.15));
        cd.el.style.transform = `translate(${((1 - pin) * 60 + pout * 80).toFixed(1)}px, ${y.toFixed(1)}px) scale(${lerp(0.96, 1, pin).toFixed(4)})`;
        cd.el.style.top = '0px';
        y += (cd.h + 14) * w;
        any = any || w > 0.01;
      }
      empty.style.opacity = String(1 - clamp(prog(t, cite0 + 0.05, 0.25)) + (t > sDanger.start && t < X('alarm') + 0.2 ? 1 : 0));
      // Ramesh-ji's clip: the waveform plays while his own recording does
      const lr = level(t, 'ramesh');
      khBars.forEach((b, k) => { b.style.transform = `scaleY(${clamp(0.15 + lr * (0.6 + 0.4 * Math.sin(t * 19 + k * 1.3)), 0.12, 1).toFixed(3)})`; });

      // phone cards
      let anyP = false;
      for (const pc of PCARDS) {
        const pin = ease.back(prog(t, pc.tin, 0.5)), pout = clamp(prog(t, pc.tout, 0.25));
        const vis = t >= pc.tin && t < pc.tout + 0.25;
        pc.el.style.opacity = vis ? String(clamp(pin * (1 - pout) * 1.2)) : '0';
        pc.el.style.transform = `translateY(${((1 - clamp(pin)) * -40).toFixed(1)}px) scale(${lerp(0.9, 1, clamp(pin)).toFixed(4)})`;
        anyP = anyP || (vis && pout < 1);
      }
      pempty.style.opacity = anyP ? '0' : '1';
      psub.textContent = t >= X('alarm') ? 'Alerts' : 'Waiting for you';
      // the tap on Approve
      const tp = prog(t, X('tap') - 0.05, 0.45);
      tapr.style.opacity = tp > 0 && tp < 1 ? String((1 - tp) * 0.9) : '0';
      tapr.style.transform = `scale(${lerp(0.4, 1.4, ease.out3(tp)).toFixed(3)})`;
      const apBtn = PCARDS[0].el.querySelector('.ap');
      if (apBtn) {
        const r = { x: 18 + 22 + 50, y: 186 + apBtn.offsetTop + 22 };
        tapr.style.left = r.x + 'px'; tapr.style.top = r.y + 'px';
      }

      // activity rows: newest at the bottom, the list scrolls up; restart at the danger cut
      const rows = ACT.filter((a) => t >= a.at && (dz ? a.at >= sDanger.start : a.at < sDanger.start));
      const n = rows.length;
      for (const a of ACT) if (!rows.includes(a)) a.el.style.opacity = '0';
      rows.forEach((a, k) => {
        const fromEnd = n - 1 - k;
        const pin = ease.out5(prog(t, a.at, 0.45));
        // the rows above move up as a new one arrives
        let slot = 0;
        for (let j = k + 1; j < n; j++) slot += ease.out5(prog(t, rows[j].at, 0.45));
        const ty = 136 - slot * 44 + (1 - pin) * 24;
        a.el.style.transform = `translateY(${ty.toFixed(1)}px)`;
        a.el.style.opacity = String(clamp(pin) * clamp(1 - (slot - 2.6)));
        void fromEnd;
      });

      // the danger cut: a red tint and two flashes
      const pf = t - X('alarm');
      tint.style.opacity = dz ? String(clamp(0.25 + (pf > 0 ? 0.75 * Math.exp(-pf * 1.6) * (0.6 + 0.4 * Math.cos(pf * 14)) : 0))) : '0';
      const pc0 = t - sDanger.start;
      flash.style.opacity = pc0 >= 0 && pc0 < 0.25 ? String(0.5 * (1 - pc0 / 0.25)) : (pf >= 0 && pf < 0.18 ? String(0.35 * (1 - pf / 0.18)) : '0');
    });

    // in and out of the whole world
    tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.35, ease: 'power2.out' }, START);
    tl.to(el, { opacity: 0, duration: 0.45, ease: 'power2.in' }, END - 0.4);
  } });
})();
