# Hunar promo clip (X/Twitter, ~85 s, 1920×1080 at 60 fps)

A dramatised night shift: the cold open (factory deaths, sourced), Arjun asking in Hinglish, a cited answer with
Ramesh-ji's own voice, lock-out before any repair step, a work order by voice that lands in Jira, the danger stop,
the measured numbers and the end card. Built on the takumi-no-koe film pipeline: every frame is a seek of one paused
GSAP timeline plus a screenshot, so motion is frame-exact at 60 fps.

- `script.json`: every spoken line (shown text, Devanagari for the voice, English), the scenes, SFX cues, music plan.
- `make_timeline.py`: script + voice lengths → `stage/js/timeline.js` and `audio/plan.json`. Estimates until voices exist.
- `stage/`: the film page (`index.html?t=42` shows one frame, `?play` plays it in real time).
- `audio/tools/`: ElevenLabs (`voices.py`, `tts.py`, `sfx.py`, `music.py`). The key is `ELEVENLABS_API_KEY` in `hunar/.env`.
- `render/`: `render.py` (frames → H.264), `mix.py` (music ducked under speech, SFX, −14 LUFS), `mux.sh` (+ checks).

```bash
video/build.sh                                  # voices, timeline, SFX, music, picture, mix, mux → out/hunar_promo.mp4
../.venv/bin/python render/render.py --still 21 57.8   # PNG stills in out/stills/
../.venv/bin/python render/render.py --step 6          # quick preview, every 6th frame
```

**Another film in the same pipeline.** Set `FILM_DIR` to that folder (it has its own `script.json`, `audio/` and
`stage/`) and `FILM_SIZE` to the render size, e.g. `FILM_SIZE=1080x1920`. With neither set, everything works as it
always has. `script.json` scenes can also have a fixed `len` (rounded up to `grid` when the voices run longer), and a
cue can have `cut` (`{"word": k, "after": s}`) to stop mid-sentence. The social cut in `social/` uses all three.

Swap a voice: edit `audio/voices.json` (or `audio/tools/voices.py --list hunar`), then `tts.py --force <cues>` and
`build.sh`. Outputs in `out/` are gitignored.
