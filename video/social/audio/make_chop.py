#!/usr/bin/env python3
"""The sonic logo: Hunar's own "Haan" from h_ack, stuttered (ha-ha-HAAN) with a short echo -> audio/sfx/haan.wav."""
import json, os, subprocess
from pathlib import Path
import numpy as np
ROOT = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parents[1])
SR = 48000
m = json.loads((ROOT / "audio/vo/h_ack.json").read_text())
w = m["words"][0]
r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(ROOT / "audio/vo/h_ack.wav"), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                   capture_output=True, check=True)
x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2)
a, b = int(max(0, w["s"] - 0.02) * SR), int((w["e"] + 0.05) * SR)
word = x[a:b].copy()
k = int(0.006 * SR)
word[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]; word[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None]
stub = word[: int(0.09 * SR)].copy(); stub[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None]
gap = np.zeros((int(0.03 * SR), 2), np.float32)
y = np.concatenate([stub * 0.7, gap, stub * 0.8, gap, word * 1.0, np.zeros((int(0.6 * SR), 2), np.float32)])
out = ROOT / "audio/sfx/haan.wav"
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                "-af", "aecho=0.8:0.6:90|180:0.35|0.2,alimiter=limit=0.9", "-c:a", "pcm_s24le", str(out)], input=y.tobytes(), check=True)
print(f"haan.wav {len(y)/SR:.2f}s from h_ack word 0 ({w['s']:.2f}-{w['e']:.2f}s)")
