# Hunar: the walkthrough (3:00, 16:9)

For judges and the submission. Each feature in this film is shown working, then explained in one line. The order:
the problem, one night shift on the real Floor screen, talking over Hunar, Jira, the architecture, how it stays fast,
onboarding, and the proof.

- **Length:** 3:00 at most (2:58 as timed below). The README says the hackathon video is **1 to 2 minutes**. Check
  the form before you upload. A 2:00 cut is at the end of this file.
- **Format:** 1920×1080, 60 fps, burned-in English subtitles under every Hindi line.
- **Footage (recommended):** the product shots are real screen recordings of the deployed service. The Floor,
  Agent activity, Jira, Approvals, Ops, `/proof` and `/onboard` are captured, not rebuilt. A judge who has just been
  told "not a mock-up" should see the real thing. The cold open, the title, the architecture build and the end card
  come from the GSAP stage in `video/stage/`, in the same dark style as the 88 s promo.
- **Voices:** a native speaker records Arjun's and Ravi's lines live into the Floor screen, and Hunar's replies are
  whatever Gemini Live really says on that take. The lines below are the target. If a take differs, keep the real
  audio and fix the subtitle to match. A real person records Ramesh-ji's tip under Approvals → Record my voice. Only
  the narrator is ElevenLabs (Indian English, deep, calm; spell it "Hoonar" in the TTS).
- **Fallback:** if live takes aren't possible before Dec 6, the pipeline can rebuild every scene on the stage with
  ElevenLabs voices, as the 88 s promo does. In that case use its disclosure ("Dramatised… the screens are a
  recreation; every check shown runs in Hunar's code").
- **Disclosure for the live version, from frame 0, bottom-left, small:** *"Product screens are live captures. The
  plant and the people are sample data. The narrator's voice is AI-generated."*

---

## Tone

Calm, sure and specific. It's a documentary that turns into a product demo. The narrator talks like an engineer
explaining their own system to a peer. He says a number once, plainly, and never "revolutionary" or "seamless". The
floor scenes are quiet and close, like a real night shift. The energy comes from the music and the cuts, not from
the voice.

## Music (one through-composed cue, 3:00)

Modern cinematic Indian electronic: tabla-inspired percussion, deep sub bass, a santoor motif, no vocals. The music
sits about 18 dB under the voice and ducks whenever someone speaks. Section changes land on scene cuts.

| From | Section | Direction |
|---|---|---|
| 0:00 | **Dark intro** | A low drone and a heartbeat pulse. No drums. A single santoor note on "senior's head" |
| 0:12 | **Drop** | The title hits: full groove, tabla plus electronic kit, 104 bpm, confident |
| 0:17 | **Floor bed** | Thinned out to a hi-hat, soft tabla and sub. Leave the 1 to 4 kHz range clear for the Hinglish |
| 0:51 | **Stop-start** | The music *also* stops dead when Arjun cuts in, for one beat, then picks up again. The edit plays the barge-in as a gag |
| 1:30 | **Break** | Drums cut out on "dhuan". A low pulsing synth and an alarm stab. A beat of silence after Hunar's stop order |
| 1:43 | **Explainer** | Lighter, more melodic: marimba and santoor plucks over a steady 104 bpm, for the architecture and the latency section |
| 2:28 | **Lift** | Builds through onboarding, adding a layer on each step |
| 2:44 | **Finale** | The groove comes back in full, then resolves on a clean final chord under the tagline |

**SFX:** a sub boom on "three workers", paper sliding for the PDF, UI pops on each citation card, a steel padlock clunk
on "lock", an unlock click and chime on "Lock 47", a phone ping when the order reaches Meena, an industrial alarm stab
on "dhuan", soft data ticks on each architecture box, a counter tick on each number, a warm impact on the logo.
Ambience: pump-room hum under 0:17 to 1:42 at −15 dB.

---

## Script

`N` is the narrator, an ElevenLabs voice. Every other line is spoken into the real app.

### 1. Cold open: the problem (0:00 to 0:12)

| Time | Picture | Sound |
|---|---|---|
| 0:00 | Black. White text in the promo's bold sans builds word by word: **3 workers die in India's factories. Every day.** Source line small: DGFASLI via RTI, 2017–2020 | **N:** "Every day, three workers die in India's factories." *(boom)* |
| 0:04 | A maintenance shot: a pump opened up, hands on a coupling. Text: **1 in 10: during maintenance** | **N:** "At least one in ten, during maintenance." |
| 0:07 | A 40-page English PDF slides onto a desk in an empty office. Then a photo of a senior technician with a sticky note: *"Retires next year."* | **N:** "The procedure: an English PDF in the office. The know-how: in one senior's head." |

### 2. Title (0:12 to 0:17)

| Time | Picture | Sound |
|---|---|---|
| 0:12 | The Hunar logo resolves. **Hunar हुनर**, then *The voice of your best technician, on every shift.* A small badge: *Built with Gemini 3.8 Live* | **N:** "Meet Hunar." *(the drop)* |

### 3. Ask, hands busy (0:17 to 0:44)

A real Floor screen recording, with a picture-in-picture of Arjun at the pump, headphones on. Agent activity is
visible under the mic the whole time.

| Time | Picture | Sound |
|---|---|---|
| 0:17 | Arjun presses **Start shift**. The status turns to *Gemini Live · connected* | **Arjun:** "P-101 restart ke baad achanak vibration aa gaya… pehle kya check karun?" *(sub: P-101 started shaking right after a restart. What do I check first?)* |
| 0:23 | A latency chip pops up: **first word 0.98 s** (p50, from the Ops numbers) | **Hunar:** "Haan, dekhti hoon." *(sub: Yes, let me look.)* |
| 0:25 | Agent activity scrolls live: `research` → **Agent Search** chunks from SOP-P101-02 *(abnormal vibration or noise)* → the SOP steps they map to → *"3 steps held back until lock-out"* → `cite` → **✓ code check: every source came back from a search** | *(UI pops on each line)* |
| 0:29 | Three citation cards land: an SOP step, a past work order and Ramesh-ji's approved tip | **Hunar:** "Restart ke turant baad jump ho, toh pehle coupling dekho, bearing nahi." *(sub: A jump right after a restart: check the coupling first, not the bearing.)* |
| 0:35 | Ramesh-ji's tip card plays. A waveform with his photo, labelled *his own recording* | **Ramesh-ji (recorded):** "Restart ke baad achanak vibration badhe, toh pehle coupling dekho, beta." |
| 0:40 | Hold on the three cards | **N:** "Cited from the plant's own sources, and the senior in his own voice." |

### 4. Lock-out, and talking over Hunar (0:44 to 1:12)

This scene shows how turn-taking works. Show it plainly: the cut-in is the moment judges remember.

| Time | Picture | Sound |
|---|---|---|
| 0:44 | Floor | **Arjun:** "Theek hai. Steps batao." |
| 0:46 | A padlock icon in the LOTO panel, closed: *P-101 · not isolated* | **Hunar:** "Pehle P-101 ko MCC panel 4 pe isolate karo, apna lock lagao, aur lock number batao. Phir hum…" |
| 0:51 | **Arjun cuts in mid-sentence.** Hunar's waveform drops to a flat line within a beat. A small tag: **interrupted** | **Arjun:** "Ruko, ruko… pehle spacer ka stock check karo." *(the music stops dead for one beat)* |
| 0:54 | Agent activity: the old answer closes, then a new question: `check_spares` → *CPL-SPC-45, spacer coupling element set: 1, Store B-14* | **Hunar:** "Spacer element ek hai, Store B-14 mein." *(sub: There's one spacer element, in Store B-14.)* |
| 0:58 | Split screen: on the left the Floor transcript, on the right a small diagram, *the old question's sources are retired.* | **N:** "Talk over it, and it stops mid-word. What you say next is a new question, with fresh sources." |
| 1:04 | Arjun says the lock-out in **two separate breaths**. Each one appears as its own transcript bubble. The gate reads his last two utterances together | **Arjun:** "Lock 47 laga diya." *(a pause)* "…try-start nahi chala." |
| 1:07 | The padlock clunks, the gate turns green: *✓ lock 47 · try-start failed · in his own words*. The held-back steps 4, 5 and 6 (bearings, coupling alignment, foundation bolts) unlock on screen | **Hunar:** "Theek hai, lock 47. Steps khul gaye." *(unlock chime)* **N:** "In code, the gate reads both breaths." |

### 5. A work order by voice, into Jira (1:12 to 1:30)

| Time | Picture | Sound |
|---|---|---|
| 1:12 | Floor: the draft order card | **Hunar:** "P-101: spacer badlo, coupling align karo, high priority. Work order bana doon?" |
| 1:16 | The card: *✓ read back aloud* | **Arjun:** "Haan, bana do." |
| 1:17 | *Routed to Meena (supervisor): high priority on an A-critical asset.* Cut to Meena's phone showing the A2UI approval card, the one Hunar Approvals sends to **Gemini Enterprise** (record it in the Gemini Enterprise app if it's registered by then, otherwise from `/approvals-preview`). She taps **Approve** *(ping, tap)* | **Hunar:** "Ban gaya. High priority hai, toh Meena approve karengi." |
| 1:22 | A screen recording of the **Jira board**: the new Task slides into *To Do* with the labels `hunar` and `P-101` and the read-back in the description. The URL bar is in shot | **N:** "Read back, a 'haan', the supervisor's approval, and only then a real ticket in Jira." |
| 1:27 | Lower third with both links: **Jira board** `garbanzo.atlassian.net/jira/software/projects/MNT/boards` · **No login needed** `hunar-rtjqk3nogq-el.a.run.app/proof#jira` | *(quiet)* |

### 6. The danger stop (1:30 to 1:43)

| Time | Picture | Sound |
|---|---|---|
| 1:30 | Hard cut. Ravi, a trainee, at conveyor CV-204. "Speaking as: Ravi · Trainee" | **Ravi** *(panicked)*: "CV-204 ke motor se dhuan aa raha hai!" *(alarm stab, drums cut)* |
| 1:33 | The screen edge pulses red: **DANGER: "dhuan"**. Alerts appear on Ramesh-ji's and Meena's phones | **Hunar** *(firmly)*: "Ruko! Machine band karo aur peeche hato. Ramesh-ji aur Meena ko bata diya hai." |
| 1:39 | A beat of silence, then hold on the alert card | **N:** "Danger words are caught in code, as they're heard, before the model replies." |

### 7. How it works: the architecture (1:43 to 2:08)

The architecture builds on the stage from `docs/architecture.svg`, one box per beat, with data dots flowing along
each arrow as the narrator names it. The motto stays pinned at the top: **The model proposes. Code proves. A person
decides.**

| Time | Picture | Sound |
|---|---|---|
| 1:43 | The motto types out | **N:** "One rule shapes the design: the model proposes, code proves, a person decides." |
| 1:48 | **Phone → WebSocket → Hunar server** (FastAPI on Cloud Run, Mumbai) → **Gemini 3.8 Live** (Vertex AI) | **N:** "The phone streams the voice to Cloud Run in Mumbai, into a Gemini 3.8 Live session: native audio in and out." |
| 1:56 | **ToolBox: 14 tools** fan out behind a row of **code gates** (the asset tag is real, sources are real, lock-out, read-back and yes, duplicates, roles, danger) → **Agent Search** over the SOP PDFs in **Cloud Storage** → makers' manuals → **Google Search grounding** (dashed: *last resort*) | **N:** "Gemini picks the tools, and code gates check every call: Agent Search over the SOP PDFs, makers' manuals, and Google Search only as a last resort." |
| 2:03 | On the right: **Jira Cloud** and the **A2A agent → A2UI cards in Gemini Enterprise** | **N:** "Approvals go to Gemini Enterprise, work orders to Jira." |

### 8. Why it feels instant (2:08 to 2:28)

A timeline bar along the bottom, scaled to real time: the technician stops talking → *Gemini's end of turn* → first
word → cited answer. Each technique flies in as a chip on the bar where it saves time.

| Time | Picture | Sound |
|---|---|---|
| 2:08 | The bar fills. Chips: *100 ms audio chunks* · *answers stream as they're spoken* · *Mumbai region* | **N:** "Speed comes from the pipeline. Audio goes up in tenth-of-a-second chunks, and the answer plays as it's spoken." |
| 2:14 | Chips: *"Haan, dekhti hoon" while tools run* · *SOPs, tips and past orders in one call* · *Agent Search: 0.59 s* | **N:** "Hunar acknowledges at once. One search brings back SOPs, tips and past orders together." |
| 2:19 | Chips with timers: *Agent Search slow? Fall back at 2.5 s* · *Jira slow? Voice never waits more than 5 s* · *a stalled web search gets a second try at 4.5 s* | **N:** "And nothing slow is allowed to hold up the voice." |
| 2:24 | Big numbers count up: **0.98 s** first word · **3.8 s** cited answer · **₹1** per question | *(counter ticks)* |

### 9. Onboarding a new plant (2:28 to 2:44)

A screen recording of `/onboard`, sped up 4× between clicks, then normal speed on each payoff.

| Time | Picture | Sound |
|---|---|---|
| 2:28 | Step 1, Plant: *Kotputli Works, Line 1*, Hindi and English, key `KTP`. The new choice: **how a technician proves isolation**: *personal lock · permit to work · trapped key* | **N:** "A new plant goes live in an afternoon." |
| 2:31 | Steps 2 and 3: people and roles, then an Excel equipment register importing, with skipped rows listed and the reason for each | **N:** "Say who's who, import the equipment register…" |
| 2:34 | Step 4: an SOP PDF drops in. Hunar reads six steps and suggests the marks: *Isolation*, *Lock-out*, *Lock-out*. A senior, Suresh-ji, presses **Confirm the lock-out marks** | **N:** "…upload the SOPs. Hunar marks the lock-out steps; a senior checks each one." |
| 2:39 | Step 5: **Create the Jira project** → *KTP created in 8.7 s*. Step 6: readiness checks turn green, **Go live** → *Hunar is live at /p/kotputli-works-line-1/app* | **N:** "Hunar makes its Jira project, and the floor gets its link." |

### 10. Proof and end card (2:44 to 2:58)

| Time | Picture | Sound |
|---|---|---|
| 2:44 | Three stat tiles: **30/30** spoken questions on today's build, Hindi, Tamil and Hinglish, over pump noise down to 0 dB, with a small line under it: *26/30 held out, frozen before the first run* · **16/16** plant answers cited correctly · **0** repair steps before lock-out, in 239 live questions | **N:** "Thirty spoken questions over pump noise, all thirty passed on today's build. Not one repair step before lock-out." |
| 2:51 | The logo with the tagline. Below it, the links: **Try it** `hunar-rtjqk3nogq-el.a.run.app` · **Live proof** `…/proof` · **Jira** `garbanzo.atlassian.net/…/MNT/boards` · **Plant numbers** `…/app#ops` | **N:** "Hoonar. The voice of your best technician, on every shift." *(final chord)* |
| 2:56 | *Built with Gemini · Google Cloud, asia-south1* | *(the tail rings out)* |

**Narrator word count:** 275 words, about 95 s at the pipeline's 1.12 tempo. The dialogue fills about 45 s, and
the rest is breathing room. Each line is trimmed to fit its timecode, so re-time the scenes once the real takes are in.

---

## Before recording

- **Fill Jira first.** The MNT board holds one test issue (MNT-1) right now. Run the demo live once, so the board
  shows the real P-101 order that Hunar raised by voice, and record the board from that run.
- **Jira link.** Without an Atlassian login, viewers can't open `garbanzo.atlassian.net`. Always show
  `/proof#jira` next to it: that page reads the same issues from Jira's API with no login. If you'd rather show a
  Jira *dashboard* than the board, make one (Dashboards → Create, filter `labels = hunar`) and use its URL instead.
- **"Dekhti", not "dekhta".** The old script gave Hunar a female voice with the masculine "dekhta hoon". Hindi
  speakers will notice. The system prompt (`hunar/prompts.py:44`) also says "dekhta hoon", so either pick a male
  Live voice or change the prompt to match the voice you're using.
- **The live service doesn't do everything the architecture shows yet.** `/api/health` on Cloud Run reports the
  makers' manuals and the web search as **off**, and no Gemini Enterprise app connected to Hunar Approvals
  (`gemini_enterprise_app: null`). Scene 7 is accurate as a description of the build, which is tested. But to
  *show* the manuals or a card inside Gemini Enterprise, set `MANUAL_SEARCH_ENGINE`, `WEB_SEARCH=1` and
  `GEMINI_ENTERPRISE_APP` on the service before recording. If you don't, the approval card in scene 5 is recorded
  from `/approvals-preview`.
- **Onboarding footage.** The isolation-proof choice in step 1 is new: another session is adding it now, and it
  isn't committed yet. Record `/onboard` after it lands.
- **The cut-in** works best when Arjun interrupts about a second into Hunar's sentence. Do several takes and keep
  the one where the stop is cleanest.

## The 2:00 cut (if the form holds you to two minutes)

| Scene | 3:00 | 2:00 |
|---|---|---|
| 1. Cold open | 12 s | 10 s: drop the 1-in-10 line |
| 2. Title | 5 s | 4 s |
| 3. Ask | 27 s | 20 s: cut the narrator's line at 0:40 |
| 4. Lock-out and the cut-in | 28 s | 22 s: drop the spares answer and keep the cut-in |
| 5. Jira | 18 s | 14 s |
| 6. Danger | 13 s | 8 s |
| 7. Architecture | 25 s | 15 s: the motto plus a one-sentence build |
| 8. Latency | 20 s | 10 s: the chips and the numbers, one sentence |
| 9. Onboarding | 16 s | 10 s |
| 10. Proof and end card | 14 s | 7 s |
