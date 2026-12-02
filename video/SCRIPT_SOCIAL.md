# Hunar: "Unka hunar nahi" (1:05, social cut for X, 16:9 and 9:16)

For X first, then Reels, Shorts and LinkedIn. Fast, funny and loud, but it lands on the problem. Ravi, the trainee, hosts it
straight to camera like a creator. The structure is built to be watched more than once: the last line answers the
first, the loop is seamless, and there are hidden locks to find.

- **Built:** `video/social/` ([README](social/README.md)) renders `out/hunar_social_16x9.mp4` (1920×1080, for the X
  timeline) and `out/hunar_social_9x16.mp4` (1080×1920), both 60 fps. The differences from the plan below are
  listed under *What changed in the build* at the end.
- **Length:** 1:05.3. The power cuts land on the beat (90 bpm, 6 beats per power).
- **Vertical safe zones:** text stays clear of the top 220 px, the bottom 380 px and the right 140 px, where the
  Reels and Shorts buttons sit. The horizontal cut puts the drawing on the left and the title and words on the right.
- **Muted first.** Most people watch with the sound off, so every line also appears as big kinetic text that pops
  word by word on the beat. Hinglish is the main text, with a small English subtitle under it.
- **Footage:** stage animation in the brand style plus quick flashes of real screen recordings (0:44 to 0:52). The
  voices are ElevenLabs: the existing `ravi`, `hunar`, `arjun` and `ramesh` voices from `audio/voices.json`. There
  is no narrator.
- **Disclosure, from frame 0, small, in the safe zone:** *"Dramatised. Fictional people, AI voices. Every check shown
  runs in Hunar's code."*

## Tone

Cheeky, self-aware Hinglish meme energy, with Ravi as the lovable trainee who breaks the fourth wall. The jokes are
about the situation (English PDFs, greasy gloves, 2 a.m. shifts, a trainee trying his luck), never about the workers.
**One rule:** the deaths statistic is never a joke. The music cuts to silence, the stickers vanish, and there are
four seconds of plain white text. Then the drop comes back twice as hard. That change of gear is what makes the ad
stay with people.

**Look:** near-black and off-white with Hunar's coral, plus one acid accent: **safety yellow**, the colour of a
lock-out tag, for every sticker. Bold sans in big kinetic type, cut-out character stickers, phone-UI overlays,
split-screen color blocks, hard cuts on the beat, and a frame shake whenever the pump shakes.

## Music: desi funk, loop-ready

*As planned. As built, the track runs at 90 bpm; see* What changed in the build.

Instrumental: slap bass, dhol and an 808 kick, tight brass stabs, a tumbi hook, and handclaps. The sonic logo is
**Hunar's own "haan"**, chopped from the VO and used as a vocal stab on the drop. It comes from our voice track,
not from the music model, so the music stays instrumental.

| Bars | Time | Section | Direction |
|---|---|---|---|
| 1–1½ | 0:00 | **Wobble intro** | Slap bass riff alone, slightly detuned, the beat "shaking" with the pump |
| 1½–6 | 0:03 | **Groove** | Full groove, dhol plus 808, a brass stab on every cut. A record scratch on the freeze at 0:11 |
| — | 0:12 | **Hard stop** | A tape-stop into total silence, then a single low drone. Not on the grid: 4 seconds |
| 7–8 | 0:16 | **Drop** | "Haan!" vocal chop, then the biggest hit: brass, dhol fill, sub drop |
| 9–20 | 0:20 | **Montage groove** | Driving and playful. Each "power" gets its own ear candy (below) |
| 21–24 | 0:44 | **Double time** | Hi-hats double for the proof flashes. One hit per cut |
| 25–29 | 0:52 | **Heart** | Stripped to santoor and a soft dhol, warm, half the energy |
| 30–31 | 1:02 | **Loop bridge** | The groove returns. The last bar is a pickup that resolves into bar 1's slap riff, same key, so the loop restarts seamlessly |

**Ear candy:** a "boing" on the autocorrect, a door slam on "office mein", a snore on "so rahe hain", a padlock
*clack* on the beat, a record scratch when Hunar is talked over, an alarm stab and a red-flash whoosh on "dhuan", a
cash-register *ka-ching* on "₹1", and a soft chime when Ramesh-ji's voice plays.

---

## Script

The bar numbers keep every cut on the beat (1 bar = 2 s).

### HOOK (0:00 to 0:03, bars 1–1.5)

| Time | Picture | Sound |
|---|---|---|
| 0:00 | An extreme close-up of Ravi, headphones on, the whole frame shaking with the pump behind him. He holds up a phone with a 47-page English PDF flying past. Sticker: **POV: machine hil rahi hai 📳 aur manual English mein hai** | Slap bass wobble. **Ravi:** "Pehle kya check karun?!" *(sub: What do I check first?!)* |

🔒 **Lock H** on the MCC panel behind him, frames 20 to 30.

### PROBLEM (0:03 to 0:12, bars 1½–6): one cut per bar, a brass stab on each

| Time | Picture | Sound |
|---|---|---|
| 0:03 | A PDF printout drops onto an empty office desk. Smash cut to the office door slamming. Sticker: **English PDF. Office mein. 🏢** | **Ravi:** "Manual? English mein. Office mein." |
| 0:05 | Ravi typing with greasy gloved thumbs. Autocorrect turns "coupling" into **"cuddling"** *(boing)*. Sticker: **Gloves ≠ typing** | **Ravi:** "Type karun? Gloves mein?" |
| 0:07 | A cut-out of Ramesh-ji with chai, a halo sticker: **the real manual 🧠 · 22 saal, Line 2**. A countdown sticker appears top-left: **Retires in 364 days** | **Ravi:** "Asli manual toh Ramesh-ji hain…" |
| 0:09 | A clock at 2:07 a.m. Ramesh-ji asleep, a "Zzz" sticker *(snore)* | **Ravi:** "…aur woh so rahe hain." |
| 0:11 | Ravi's gloved hand reaches for the running coupling guard. **FREEZE FRAME** *(record scratch)* | — |

🔒 **Lock U** on Ramesh-ji's chai mug at 0:07.

### HARD STOP (0:12 to 0:16, off the grid)

| Time | Picture | Sound |
|---|---|---|
| 0:12 | Black. No stickers, no emoji. White text, one line at a time: **Every day, 3 workers die in India's factories.** · **At least 1 in 10, during maintenance.** The source line is small: DGFASLI via RTI, 2017–2020 · EU-OSHA | Tape-stop into silence, then one low drone |

### DROP (0:16 to 0:20, bars 7–8)

| Time | Picture | Sound |
|---|---|---|
| 0:16 | The freeze frame unfreezes and Ravi's hand pulls back. The Hunar logo smashes in on a coral block: **HUNAR हुनर**. Sticker: **Bolo. Bas.** *(Just say it.)* | **Hunar:** "Haan, dekhti hoon." → "Haan!" chopped onto the drop |

### SIX POWERS (0:20 to 0:44, bars 9–20, 2 bars each)

Each power opens with a big yellow counter (**01/06**) and a two-word title that slams in on beat 1. Split-screen
colour blocks.

| Time | Power | Picture | Sound |
|---|---|---|---|
| 0:20 | **01 · BOLO HINGLISH** | Ravi asks out loud, both hands on a wrench. A chip pops up: **first word 0.98 s ⚡** | **Ravi:** "P-101 restart ke baad hil raha hai!" **Hunar:** "Pehle coupling dekho, bearing nahi." |
| 0:24 | **02 · RAMESH-JI KI AWAAZ** | A tip card plays with a waveform, and a Ramesh-ji cut-out nods along. Sticker: **Asli awaaz. Clone nahi.** *(Real voice. Not a clone.)* | **Ramesh-ji (recorded):** "Pehle coupling dekho, beta." *(chime)* |
| 0:28 | **03 · PEHLE LOCK** | Ravi: "Lock 47 laga diya!" A giant padlock slams down on the beat… and bounces him back. Sticker: **Trainee? Nice try 😅** | **Hunar:** "Ravi, trainee A-critical machine pe lock-out nahi karte. Arjun ko bulao." *(clack)* |
| 0:32 | **04 · BEECH MEIN BOLO** | Hunar is mid-sentence, with a long caption scrolling. Arjun cuts in. The waveform snaps flat in one frame, and the caption smashes like glass. Sticker: **Beech mein bolo. Turant chup.** *(Talk over it. Instant silence.)* | **Hunar:** "Pehle MCC panel 4 pe isolate karo, phir…" **Arjun:** "Ruko!" *(record scratch, a one-beat gap in the music)* |
| 0:36 | **05 · BOLKE WORK ORDER** | Arjun says yes, and a Jira ticket card flies across the screen and slaps onto a Jira board column. Sticker: **No typing. Seedha Jira.** | **Arjun:** "Haan, bana do." **Hunar:** "Ban gaya." |
| 0:40 | **06 · DHUAN = STOP** | Ravi spots smoke. The screen floods red and every sticker freezes mid-air. Sticker: **Danger word → job stops. Code mein.** | **Ravi:** "Dhuan!" *(alarm stab)* **Hunar:** "Ruko! Machine band karo!" |

🔒 **Lock N** on the corner of the Jira card at 0:37.

### PROOF FLASH (0:44 to 0:52, bars 21–24): one real capture per second, double-time hats

| Time | Picture |
|---|---|
| 0:44 | Agent activity scrolling (real) · Agent Search chunks (real) · the Jira board (real) · an A2UI approval card (real) |
| 0:48 | Stat stickers slam in one per beat: **30/30** spoken questions on today's build (26/30 held out) · **0** repair steps before lock-out, in 239 · **₹1** a question *(ka-ching)* · **Live on Gemini 3.8 Live** |

**Ravi (over it):** "Aur haan, sab live hai. Mock-up nahi." *(sub: And yes, it's all live. Not a mock-up.)*

🔒 **Lock A**, an 8-frame flash at 0:46, readable only if paused.

### HEART (0:52 to 1:02, bars 25–29): the music strips down to santoor and a soft dhol

| Time | Picture | Sound |
|---|---|---|
| 0:52 | The countdown sticker rolls down to **Retires in 0 days**. Ramesh-ji's last shift: he holds his phone up and records, eyes crinkling | **Ramesh-ji:** "Restart ke baad vibration badhe, toh pehle coupling dekho, beta." |
| 0:57 | The next night. Ravi at P-101 hears it in his headphones, then grins at the camera | *(soft chime)* |
| 0:59 | Big text: **Ramesh-ji retire ho gaye. Unka hunar nahi.** Small under it: *Ramesh-ji retired. His skill didn't. (hunar = skill)* | — |

🔒 **Lock R** on Ramesh-ji's locker door at 0:53.

### LOOP BRIDGE (1:02 to 1:06, bars 30–31)

| Time | Picture | Sound |
|---|---|---|
| 1:02 | End card: **Hunar** · *The voice of your best technician, on every shift.* · *Built with Gemini*. Two yellow stickers: **5 🔒 chhupe hain. Naam bolo 👇** *(5 locks are hidden. Spell the name)* and **Aapke plant mein "dhuan" ko kya bolte hain? 👇** | The groove comes back |
| 1:05 | The last 30 frames match-cut back to the shaking pump close-up from 0:00 | The pickup bar resolves into the opening slap riff, and the loop restarts |

---

## Why people will watch it again

1. **The ending answers the opening.** Ravi asks "Pehle kya check karun?", and the last line is Ramesh-ji saying
   "pehle coupling dekho". When the platform loops, the answer runs straight back into the question, so the second
   watch feels like part of the story.
2. **The hidden locks, H-U-N-A-R.** Each one is on screen for a fraction of a second, so almost nobody finds all
   five the first time. The end card asks for them in the comments.
3. **The countdown.** "Retires in 364 days" ticks down in the corner the whole way through and only pays off at the
   end, which rewards watching to the last frame.
4. **Pause frames.** The proof flashes go by in a second each, so the numbers reward a pause.
5. **A comment prompt.** "What does your plant call smoke?" Hunar's danger words are on screen to answer it: dhuan,
   smoke, புகை, chingari, aag. People who work on a floor will answer, and the answers feed the algorithm.

**On upload:** add an Instagram poll sticker ("Would you trust voice AI near a live machine?") and pin a YouTube
comment that links to the live demo.

**Post caption:** *Machine hil rahi hai, manual English mein hai, aur Ramesh-ji so rahe hain. 😅 Hunar answers in
Hinglish, plays the senior's own voice, and won't give a repair step until your lock is on. Find all 5 🔒.*
`#BuildWithGemini #Hunar #MakeInIndia #Safety`

## Production notes

- **Done: both shapes from one stage.** `video/social/` has its own `script.json` and `stage/`, which lays itself out
  for 1920×1080 or 1080×1920 (`FILM_SIZE`), so the 88 s promo keeps working unchanged.
- **"Dekhti", not "dekhta".** Hunar has a female voice, so she says *dekhti hoon*. The old script had *dekhta*.
- **Power 03 is real.** A trainee can't confirm lock-out on A-critical equipment (`roles.can_isolate`), and P-101 is
  A-critical. The joke shows a real gate. Hunar's exact wording is dramatised.
- **Write the Devanagari for the TTS** (Ravi, Hunar, Arjun, Ramesh-ji) when the lines go into `script.json`, as the
  promo does, and check every line with Scribe STT.

## What changed in the build

- **Shapes.** One stage lays itself out for both 16:9 and 9:16, from the same timeline and the same mix.
- **Lines.** "Dhuan!" alone was heard as "dua" by speech-to-text, so Ravi says "Arre, dhuan aa raha hai!". "Ban
  gaya" came out as a question, so it is now "Ban gaya!". The trainee's refusal is shorter: "Trainee ho, Ravi.
  Arjun ko bulao." Ravi ends on "Thank you, Ramesh-ji." Every line was checked with Scribe.
- **Music.** The music model ignored the section plan: its silence came 7 s late and the heart was as loud as the
  rest. `social/audio/edit_music.py` cuts the score on the track's own beat grid instead:
  - the track is sped up from 80 to 90 bpm;
  - the music stops at the freeze with the record scratch;
  - the statistic and Hunar's first words play over silence;
  - the track's big re-entry hit lands on the "HAAN!" slam;
  - the heart scene is low-passed;
  - the groove runs at full level to the last frame, so the loop restarts on the beat.
- **Timing.** Hunar's "Haan, dekhti hoon" now comes after a beat of silence, so the slam lands on the grid at
  18.67 s.
- **Proof.** The phone shows four captures of the live service: `/proof`, the Agent Search panel, a sample A2UI
  approval card, and the measured numbers on the home page. The Floor and Ops screens showed "offline" and zeros
  (no traffic since the last deploy), so they were left out.
- **Not used:** the Instagram poll and the post caption are for upload time, not the film.

