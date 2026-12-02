#!/usr/bin/env python3
"""Sound effects and the pump-house bed with ElevenLabs /v1/sound-generation -> audio/sfx/<name>.wav.

One generation per distinct prompt (pop1..pop3 share one), lead silence trimmed, peak -3 dBFS, 48 kHz stereo
(after takumi-no-koe's gen_sfx.py + process_sfx.py). The ambience is looped with crossfades to exactly the span
plan.json gives it, with 1 s fades. Run make_timeline.py first.

  sfx.py            everything missing
  sfx.py --force lock unlock
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import el  # noqa: E402

ROOT = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parents[2])
S = json.loads((ROOT / "script.json").read_text())
PLAN = json.loads((ROOT / "audio" / "plan.json").read_text())
RAW, OUT = ROOT / "audio" / "raw", ROOT / "audio" / "sfx"
SR = 48000


def gen(prompt: str, dur: float, loop: bool = False) -> Path:
    h = hashlib.sha1(f"{prompt}|{dur}|{loop}".encode()).hexdigest()[:10]
    p = RAW / f"sfx_{h}.mp3"
    if p.is_file():
        return p
    body = {"text": prompt, "duration_seconds": dur, "prompt_influence": 0.6}
    if loop:
        body["loop"] = True
    s, _, raw = el.call("POST", "/v1/sound-generation", body, query="output_format=mp3_44100_192", timeout=180)
    if s != 200 and loop:
        body.pop("loop")
        s, _, raw = el.call("POST", "/v1/sound-generation", body, query="output_format=mp3_44100_192", timeout=180)
    if s != 200:
        raise SystemExit(f"sound-generation {prompt[:40]!r}: {s} {raw[:300]!r}")
    RAW.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)
    return p


def load(p: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def save(x: np.ndarray, p: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", str(p)], input=x.astype(np.float32).tobytes(), check=True)


def hit(x: np.ndarray, maxlen: float, keep_swell: bool) -> np.ndarray:
    a = np.abs(x).max(axis=1)
    pk = float(a.max()) + 1e-9
    thr = pk * (10 ** ((-60 if keep_swell else -36) / 20))
    i0 = int(np.argmax(a > thr))
    y = x[i0: i0 + int(maxlen * SR)].copy()
    k, fo = int(0.002 * SR), int(min(0.06, maxlen * 0.2) * SR)
    y[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
    y[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
    return y * (10 ** (-3 / 20) / (float(np.abs(y).max()) + 1e-9))


def bed(x: np.ndarray, length: float) -> np.ndarray:
    """Loop x to `length` s with 0.5 s equal-power crossfades, 1 s fades at both ends, RMS -20 dBFS."""
    xf = int(0.5 * SR)
    n = int(length * SR)
    out = np.zeros((n, 2), np.float32)
    pos, L = 0, len(x)
    ramp = np.sin(np.linspace(0, np.pi / 2, xf, dtype=np.float32))[:, None]
    while pos < n:
        seg = x.copy()
        seg[:xf] *= ramp
        seg[-xf:] *= ramp[::-1]
        end = min(n, pos + L)
        out[pos:end] += seg[: end - pos]
        pos += L - xf
    f = int(1.0 * SR)
    out[:f] *= np.linspace(0, 1, f, dtype=np.float32)[:, None]
    out[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
    rms = float(np.sqrt(np.mean(out ** 2)) + 1e-9)
    return out * (10 ** (-20 / 20) / rms)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    items = {k: v for k, v in S["sfx"].items() if (not a.names or k in a.names) and v.get("prompt")}  # no prompt: made elsewhere
    todo = {k: v for k, v in items.items() if a.force or not (OUT / f"{k}.wav").is_file()}
    with cf.ThreadPoolExecutor(4) as ex:
        raws = dict(zip(todo, ex.map(lambda v: gen(v["prompt"], max(0.5, v["dur"])), todo.values())))
    for k, v in todo.items():
        swell = "riser" in k or "whoosh" in k
        save(hit(load(raws[k]), v["dur"], swell), OUT / f"{k}.wav")
        print(f"sfx {k:9s} {v['dur']:.1f}s  <- {raws[k].name}")
    amb = S.get("ambience")
    if amb and PLAN.get("ambience") and (not a.names or "ambience" in a.names) and (a.force or not (OUT / "ambience.wav").is_file()):
        span = PLAN["ambience"]["to"] - PLAN["ambience"]["from"]
        p = gen(amb["prompt"], amb["dur"], loop=True)
        save(bed(load(p), span), OUT / "ambience.wav")
        print(f"ambience {span:.1f}s  <- {p.name}")


if __name__ == "__main__":
    main()
