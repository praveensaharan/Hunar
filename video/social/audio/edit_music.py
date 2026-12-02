#!/usr/bin/env python3
"""Cut the generated track to the film -> audio/music.wav (48 kHz stereo, exactly the film's length).

The music model did not follow the section plan (its silence landed 7 s late and the "heart" was as loud as the rest),
so the score is edited here instead, on the track's own beat grid:
  1. rubberband to 90 bpm (the source is 80 bpm: a beat every 0.75 s, first beat at 0.72 s), so 4 s = 6 beats and the
     power cuts (20, 24, ... 52 s) land on beats;
  2. film 0 .. the freeze      <- the track from 0 (the record scratch stops it);
  3. the freeze .. the slam    <- nothing (the statistic, then Hunar's first words over silence);
  4. the slam ..               <- the track's big re-entry hit (23.97 s in the source), then on, with one splice back
                                  by 24 beats, on a beat, to reach the end;
  5. the heart scene           <- the same bed, low-passed and quieter (his last shift);
  6. the end                   <- full level to the last frame, so the loop restarts on the groove.
Then levelled to -20 LUFS like music.py. Times come from stage/js/timeline.js.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parents[1])
SR = 48000
SRC = ROOT / "audio/raw/music_4120.mp3"
OUT = ROOT / "audio/music.wav"
TEMPO = 1.125            # 80 -> 90 bpm
BEAT = 0.75 / TEMPO      # 0.6667 s
HIT = 23.97 / TEMPO      # the re-entry hit, in the stretched track
TL = json.loads((ROOT / "stage/js/timeline.js").read_text().split("window.TL = ", 1)[1].rstrip().rstrip(";"))


def pcm(args: list[str], data: bytes | None = None) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *args, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       input=data, capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def ramp(n: int) -> np.ndarray:
    return np.sin(np.linspace(0, np.pi / 2, n, dtype=np.float32))[:, None] ** 2


def main() -> None:
    x = pcm(["-i", str(SRC), "-af", f"rubberband=tempo={TEMPO}:pitchq=quality:transients=crisp"])
    dur = TL["duration"]
    n = int(round(dur * SR))
    out = np.zeros((n, 2), np.float32)
    freeze = TL["beats"]["freeze"]["start"] + 0.04
    slam = TL["beats"]["slam"]["start"]
    hs, he = TL["scenes"]["heart"]["start"], TL["scenes"]["heart"]["end"]
    i = lambda t: int(round(t * SR))
    xf = i(0.04)

    # 2 · the opening, cut at the record scratch
    a = x[: i(freeze)].copy()
    a[-xf:] *= ramp(xf)[::-1]
    out[: len(a)] += a
    # 4 · the drop: the hit lands on the slam; one splice back by 24 beats, on a beat, before the source runs out
    src0 = HIT
    usable = len(x) / SR - 1.6                        # the source fades out in its last ~1.5 s
    k = int((usable - src0) / BEAT)                   # beats available from the hit
    splice_film = slam + (k - 1) * BEAT               # a beat, safely inside the source
    seg1 = x[i(src0): i(src0 + (splice_film - slam)) + xf].copy()
    seg1[: i(0.006)] *= ramp(i(0.006))
    jump = 24 * BEAT
    src2 = src0 + (splice_film - slam) - jump
    seg2 = x[i(src2): i(src2 + (dur - splice_film))].copy()
    if src2 + (dur - splice_film) > usable:
        raise SystemExit(f"splice reaches {src2 + dur - splice_film:.2f} s, past the usable source ({usable:.2f} s)")
    seg1[-xf:] *= ramp(xf)[::-1]
    seg2[:xf] *= ramp(xf)
    p1 = i(slam)
    out[p1: p1 + len(seg1)] += seg1[: n - p1]
    p2 = i(splice_film)
    out[p2: p2 + len(seg2)] += seg2[: n - p2]
    # 5 · the heart: low-passed and 4 dB down, with 0.5 s blends
    lp = pcm(["-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "lowpass=f=900:p=2,lowpass=f=900"], out.tobytes())[:n]
    t = np.arange(n) / SR
    w = np.clip(np.minimum((t - hs) / 0.5, (he - t) / 0.35), 0, 1).astype(np.float32)[:, None]
    out = out * (1 - w) + lp * w * 10 ** (-4 / 20)
    # level to -20 LUFS (like music.py), 10 ms at the very end only
    tmp = OUT.with_name("music_edit_pre.wav")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_f32le", str(tmp)], input=out.tobytes(), check=True)
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(tmp), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", r[r.rfind("Summary:"):]).group(1))
    g = 10 ** ((-20.0 - I) / 20)
    out *= g
    k10 = i(0.01)
    out[-k10:] *= np.linspace(1, 0, k10, dtype=np.float32)[:, None]
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", str(OUT)], input=out.tobytes(), check=True)
    tmp.unlink()
    print(f"music.wav {dur:.3f}s: opening 0-{freeze:.2f}, silence to {slam:.2f}, hit {src0:.2f}s -> {slam:.2f}, "
          f"splice at {splice_film:.2f} (back {jump:.2f}s), heart {hs:.2f}-{he:.2f} low-passed; {I:.1f} LUFS -> -20")


if __name__ == "__main__":
    main()
