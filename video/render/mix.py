#!/usr/bin/env python3
"""Build video/out/mix.wav (Hunar promo; from takumi-no-koe/film/render/mix.py) (48 kHz stereo, exactly manifest.duration s) from film/out/manifest.json.

  music  at gain_db, ducked -14 dB over duck ranges (250 ms ramps; derived from dialog if absent)
  sfx    each at `at` with gain_db               (film/audio/sfx/<name>.wav)
  dialog src_in..src_out of film/audio/dialog/<clip>.wav, 15 ms fades, at film_at, gain_db
Then loudnorm two-pass to -14 LUFS integrated, true peak <= -1 dBTP. Missing files warn + skip.

  mix.py [--manifest film/out/manifest.json] [--out film/out/mix.wav] [--duck-db -14]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

FILM = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parents[1])
SR = 48000


def warn(msg: str) -> None:
    print("WARN: " + msg, file=sys.stderr)


def load(path: Path) -> np.ndarray | None:
    """Any audio file -> float32 (n, 2) at 48 kHz via ffmpeg."""
    if not path.is_file():
        warn(f"missing {path} - skipped")
        return None
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       capture_output=True)
    if r.returncode != 0:
        warn(f"cannot decode {path}: {r.stderr.decode()[:200]} - skipped")
        return None
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def db(g: float) -> float:
    return float(10 ** (g / 20))


def place(buf: np.ndarray, x: np.ndarray, t: float) -> None:
    i = int(round(t * SR))
    if i < 0:
        x, i = x[-i:], 0
    end = min(len(buf), i + len(x))
    if end > i:
        buf[i:end] += x[: end - i]


def fade(x: np.ndarray, ms: float) -> np.ndarray:
    n = min(len(x) // 2, int(SR * ms / 1000))
    if n > 0:
        r = np.linspace(0, 1, n, dtype=np.float32)[:, None]
        x[:n] *= r
        x[-n:] *= r[::-1]
    return x


def merge(ranges: list[list[float]], gap: float) -> list[list[float]]:
    out: list[list[float]] = []
    for a, b in sorted(ranges):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def duck_env(n: int, ranges: list[list[float]], depth_db: float, ramp: float = 0.25) -> np.ndarray:
    """Gain envelope: 0 dB outside, depth_db inside [t0, t1]; ramps down over [t0-ramp, t0] and up over [t1, t1+ramp]."""
    t = np.arange(n, dtype=np.float64) / SR
    d = np.zeros(n)
    for t0, t1 in ranges:
        tri = np.clip(np.minimum((t - (t0 - ramp)) / ramp, ((t1 + ramp) - t) / ramp), 0, 1)
        d = np.maximum(d, tri)
    return (10 ** (depth_db * d / 20)).astype(np.float32)[:, None]


def loudnorm(pre: Path, out: Path, I: float = -14.0, TP: float = -1.5, LRA: float = 20.0, _retry: int = 4,
             _src: Path | None = None, _margin: float = 1.0) -> None:
    af = f"loudnorm=I={I}:TP={TP}:LRA={LRA}:print_format=json"
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(pre), "-af", af, "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(re.findall(r"\{[^{}]*\}", r.stderr)[-1])
    print(f"pass1 measured: I={m['input_i']} LUFS  TP={m['input_tp']} dBTP  LRA={m['input_lra']}  thresh={m['input_thresh']}")
    gain = I - float(m["input_i"])
    if _retry and float(m["input_tp"]) + gain > TP - 0.1:
        # linear gain would push peaks over TP and loudnorm would fall back to dynamic (pumping) mode:
        # peak-limit the ORIGINAL pre-mix so that (gain + true peak) fits, re-measure, repeat if needed
        src = _src or pre
        lim_db = TP - gain - _margin
        lim = min(1.0, max(0.0625, 10 ** (lim_db / 20)))
        pl = src.with_name(src.stem + "_lim.wav")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-af",
                        f"alimiter=limit={lim:.5f}:attack=3:release=80:level=disabled", "-c:a", "pcm_f32le", str(pl)], check=True)
        print(f"pre-limit at {20*np.log10(lim):.1f} dBFS (needed gain {gain:+.1f} dB, TP target {TP})")
        return loudnorm(pl, out, I, TP, LRA, _retry - 1, src, _margin + 0.4)
    af2 = (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
           f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:"
           f"linear=true:print_format=json")
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-y", "-i", str(pre), "-af", af2, "-ar", str(SR), "-ac", "2",
                        "-c:a", "pcm_s24le", str(out)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("loudnorm pass 2 failed: " + r.stderr[-500:])
    m2 = json.loads(re.findall(r"\{[^{}]*\}", r.stderr)[-1])
    print(f"pass2: normalization_type={m2['normalization_type']}  (dynamic = target not reachable linearly)")


def measure(path: Path) -> tuple[float, float, float]:
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    summ = r[r.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summ).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summ).group(1))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                               capture_output=True, text=True).stdout)
    return I, tp, dur


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(FILM / "out/manifest.json"))
    ap.add_argument("--out", default=str(FILM / "out/mix.wav"))
    ap.add_argument("--duck-db", type=float, default=-10.0)
    a = ap.parse_args()
    man = json.loads(Path(a.manifest).read_text())
    if "duration" not in man:
        sys.exit("manifest has no duration")
    dur = float(man["duration"])
    print(f"mix length {dur:.3f} s (from manifest)")
    n = int(round(dur * SR))
    bus = np.zeros((n, 2), np.float32)

    # dialog
    dia = np.zeros((n, 2), np.float32)
    ranges = []
    cache: dict[str, np.ndarray | None] = {}
    for d in man.get("dialog", []):
        clip = d["clip"]
        if clip not in cache:
            cache[clip] = load(FILM / "audio/vo" / f"{clip}.wav")
        x = cache[clip]
        if x is None:
            continue
        i0, i1 = int(round(d["src_in"] * SR)), int(round(d["src_out"] * SR))
        if i1 > len(x):
            warn(f"dialog {clip} src_out {d['src_out']} beyond file ({len(x)/SR:.2f}s) - truncated")
        seg = x[max(0, i0):min(i1, len(x))].copy()
        if not len(seg):
            warn(f"dialog {clip} {d['src_in']}..{d['src_out']} empty - skipped"); continue
        place(dia, fade(seg, 15) * db(d.get("gain_db", 0)), d["film_at"])
        ranges.append([d["film_at"], d["film_at"] + len(seg) / SR])
        print(f"dialog {clip:10s} src {d['src_in']:7.3f}-{d['src_out']:7.3f} @ {d['film_at']:6.3f}  {d.get('gain_db', 0):+.1f} dB")

    # music
    mus = man.get("music") or {}
    if mus.get("file"):
        x = load(FILM / mus["file"])
        if x is not None:
            m = np.zeros((n, 2), np.float32)
            if len(x) / SR + mus.get("at", 0.0) < dur - 0.01:
                warn(f"music {mus['file']} is {len(x)/SR:.3f}s, shorter than the film ({dur:.3f}s)")
            place(m, x * db(mus.get("gain_db", 0)), mus.get("at", 0.0))
            duck = mus.get("duck")
            if duck is None:
                duck = merge(ranges, 0.6)
                print(f"music duck derived from dialog: {[[round(p, 2), round(q, 2)] for p, q in duck]}")
            bus += m * duck_env(n, duck, a.duck_db)
            print(f"music {mus['file']} {len(x)/SR:.2f}s  {mus.get('gain_db', 0):+.1f} dB  duck {len(duck)} ranges @ {a.duck_db} dB")

    # sfx
    for s in man.get("sfx", []):
        x = load(FILM / "audio/sfx" / f"{s['name']}.wav")
        if x is None:
            continue
        place(bus, x * db(s.get("gain_db", 0)), s["at"])
        print(f"sfx   {s['name']:16s} @ {s['at']:6.3f}  {s.get('gain_db', 0):+.1f} dB")

    bus += dia
    # 10 ms fade-out at the very end so the final cut never clicks
    k = int(0.01 * SR)
    bus[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None]
    peak = float(np.abs(bus).max()) if n else 0.0
    print(f"pre-norm sample peak {20*np.log10(peak+1e-12):.1f} dBFS")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pre = out.with_name(out.stem + "_pre.wav")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_f32le", str(pre)], input=bus.tobytes(), check=True)
    if peak < 1e-6:
        warn("mix is silent - copying without loudnorm")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pre), "-c:a", "pcm_s24le", str(out)], check=True)
        return
    loudnorm(pre, out)
    I, tp, d = measure(out)
    ok = abs(I + 14) <= 1.0 and tp <= -1.0 and abs(d - dur) < 0.002
    print(f"final {out}: I={I:.1f} LUFS  true peak={tp:.1f} dBTP  duration={d:.3f}s  {'OK' if ok else 'CHECK'}")


if __name__ == "__main__":
    main()
