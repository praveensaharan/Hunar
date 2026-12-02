# Hunar social cut (65 s, 60 fps, two shapes)

The funny, loopable cut from [SCRIPT_SOCIAL.md](../SCRIPT_SOCIAL.md), for X first. One stage lays itself out for
either shape, so both files share the same timeline, voices and mix:

- `out/hunar_social_16x9.mp4`: 1920×1080, for the X timeline.
- `out/hunar_social_9x16.mp4`: 1080×1920, for X vertical, Reels and Shorts. Text stays out of the top 220 px and the
  bottom 380 px.

It runs on the promo's pipeline (`video/`). `FILM_DIR` points the shared tools at this folder, and `FILM_SIZE` sets
the render size.

```bash
video/social/build.sh                 # voices, timeline, SFX, music, both pictures, mix, mux
SKIP_AUDIO=1 video/social/build.sh    # pictures and mix only
ONLY=land video/social/build.sh       # one shape (land or port)
```

To check frames, set `FILM_DIR` to this folder, then run
`FILM_SIZE=1080x1920 ../../.venv/bin/python ../render/render.py --still 21 38.6`. The stills land in `out/stills/`.
To preview one shape in a browser, open `stage/index.html?shape=port&t=21` (use `&play` to play it).

- `script.json`: the lines (Hinglish shown, Devanagari for the voices, English subtitles), the scenes and the SFX.
  Scenes have a fixed `len`, so the cuts land on the music's beat. `cut` stops a line mid-word, for the talk-over gag.
- `stage/`: `css/social.css` defines the zones for both shapes. `js/kit2.js` holds the people, the machines,
  stickers and captions. `js/scenes/` holds the 13 scenes, and `js/overlays.js` holds the disclosure and the
  countdown. `shots/` holds captures of the live service, made with Playwright on 2026-12-02.
- `audio/make_chop.py`: the "ha-ha-HAAN" sonic logo, cut from Hunar's own "Haan".
- `audio/edit_music.py`: cuts the generated track to the film. The music model ignored the section plan, so this
  script does the work instead. It speeds the track up from 80 to 90 bpm, so every 4 s power cut lands on a beat.
  It leaves the statistic silent, lands the track's re-entry hit on the "HAAN!" slam, low-passes the bed under the
  heart scene, and keeps full level to the last frame so the loop restarts on the groove.

**The five hidden locks** spell H-U-N-A-R: H on the MCC panel (0.2 s), U on Ramesh-ji's chai mug, N on the Jira
card, A as an 8-frame flash on the proof phone, and R on Ramesh-ji's locker. The end card asks viewers to find them.
