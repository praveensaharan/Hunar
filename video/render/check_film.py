#!/usr/bin/env python3
"""Post-render checks on the final film.

  check_film.py [VIDEO] [--stills 18.5 25.25 ...]

1. Per scene: how many frames are near-identical to the previous one, and the longest static run.
   In the footage scenes the camera drift should move the picture on every frame.
2. Frame-index cross-check. Re-render sample frames as independent stills (a fresh browser, seek + 2 rAF)
   and compare them with the same frame in the video. A matching frame scores PSNR > 35 dB; an off-by-one
   or skipped frame scores much lower against a moving picture.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

FILM = Path(__file__).resolve().parents[1]
WINDOW = 4.0  # seconds per motion-report row (scene times change between versions)


def decode(video: str, w: int, h: int, extra: list[str] | None = None, fmt: str = "gray") -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *(extra or []), "-i", video, "-vf", f"scale={w}:{h}:flags=area",
                        "-f", "rawvideo", "-pix_fmt", fmt, "-"], capture_output=True, check=True).stdout
    c = 3 if fmt == "rgb24" else 1
    return np.frombuffer(r, np.uint8).reshape(-1, h, w, c) if c == 3 else np.frombuffer(r, np.uint8).reshape(-1, h, w)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?", default=str(FILM / "out/takumi_no_koe_v3.mp4"))
    ap.add_argument("--skip-motion", action="store_true")
    ap.add_argument("--stills", type=float, nargs="*", default=[18.5, 24.25, 31.1, 36.6, 42.3, 46.75, 52.2, 58.6, 63.35, 77.9])
    a = ap.parse_args()

    fr = decode(a.video, 480, 270).astype(np.int16) if not a.skip_motion else np.zeros((2, 270, 480), np.int16)
    print(f"{len(fr)} frames decoded")
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    d = np.concatenate([[np.inf], d])
    total = len(fr) / 60
    rows = [] if a.skip_motion else [(f"{t:5.1f}s", t, min(t + WINDOW, total)) for t in np.arange(0, total, WINDOW)]
    for name, t0, t1 in rows:
        seg = d[int(t0 * 60) + 1:int(t1 * 60)]
        static = seg < 0.02
        run = best = 0
        for s in static:
            run = run + 1 if s else 0
            best = max(best, run)
        print(f"  {name:13s} {t0:5.1f}-{t1:4.1f}s  static frames {int(static.sum()):4d}/{len(seg)}  longest static run {best:3d}"
              f"  median motion {np.median(seg):.3f}")

    if a.stills:
        r = subprocess.run([sys.executable, str(FILM / "render/render.py"), "--still", *map(str, a.stills)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr[-800:]); sys.exit(1)
        print("frame-index cross-check (independent still vs video frame; neighbours for contrast):")
        for t in a.stills:
            i = round(t * 60)
            p = FILM / "out/stills" / f"still_{i/60:07.3f}.png"
            s = decode(str(p), 960, 540, fmt="rgb24")[0].astype(np.float64)
            v = decode_exact(a.video, i)  # frames i-1, i, i+1
            ps = []
            for k, f in enumerate(v):
                mse = ((f.astype(np.float64) - s) ** 2).mean()
                ps.append(99.0 if mse == 0 else 10 * np.log10(255 ** 2 / mse))
            ok = ps[1] >= max(ps[0], ps[2]) - 0.01 and ps[1] > 35
            print(f"  t={i/60:7.3f} frame {i}: PSNR prev {ps[0]:5.1f}  SAME {ps[1]:5.1f}  next {ps[2]:5.1f}  {'OK' if ok else 'CHECK'}")


def decode_exact(video: str, i: int) -> list[np.ndarray]:
    """frames i-1, i, i+1 (accurate input seek on the 60/1 CFR timeline), BT.709 limited -> RGB like a player."""
    k0 = max(0, i - 1)
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0.0, k0 / 60 - 0.002):.6f}", "-i", video,
                        "-frames:v", "3", "-vf", "scale=960:540:flags=area:in_color_matrix=bt709:in_range=tv",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    fr = list(np.frombuffer(r, np.uint8).reshape(-1, 540, 960, 3))
    if i == 0:
        fr = [fr[0]] + fr
    return fr


if __name__ == "__main__":
    main()
