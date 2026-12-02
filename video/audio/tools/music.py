#!/usr/bin/env python3
"""The score: ElevenLabs /v1/music with a composition plan whose sections end on the film's cuts -> audio/music.wav.

Section lengths come from audio/plan.json (make_timeline.py), so the drop lands on the title and the break on the
danger cut. Instrumental only. The track is levelled to -20 LUFS (the mix ducks it under speech) and cut or padded to
the film length with a 1.5 s fade. After takumi-no-koe's gen_music.py.

  music.py [--seed 7] [--force]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import el  # noqa: E402

ROOT = Path(os.environ.get("FILM_DIR") or Path(__file__).resolve().parents[2])
S = json.loads((ROOT / "script.json").read_text())
PLAN = json.loads((ROOT / "audio" / "plan.json").read_text())
RAW = ROOT / "audio" / "raw"
OUT = ROOT / "audio" / "music.wav"


def plan_body(seed: int, model: str) -> dict:
    m = S["music"]
    secs = PLAN["music_sections"]
    total = round(PLAN["duration"] * 1000)
    chunks, used = [], 0
    for k, s in enumerate(secs):
        ms = total - used if k == len(secs) - 1 else round((s["end"] - s["start"]) * 1000)
        ms = max(3000, ms)
        used += ms
        chunks.append({"text": f"[{s['name']}]", "duration_ms": ms,
                       "positive_styles": (m["global"] if k < 2 else m["global"][:4]) + s["styles"],
                       "negative_styles": m["avoid"], "context_adherence": "high"})
    return {"composition_plan": {"chunks": chunks}, "model_id": model, "seed": seed}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=2141)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    raw = RAW / f"music_{a.seed}.mp3"
    if a.force or not raw.is_file():
        for model in ("music_v2_5", "music_v1"):
            body = plan_body(a.seed, model)
            (ROOT / "audio" / "logs").mkdir(parents=True, exist_ok=True)
            (ROOT / "audio" / "logs" / f"music_{a.seed}_request.json").write_text(json.dumps(body, ensure_ascii=False, indent=1))
            s, h, data = el.call("POST", "/v1/music", body, query="output_format=mp3_48000_192", timeout=600)
            if s == 200:
                RAW.mkdir(parents=True, exist_ok=True)
                raw.write_bytes(data)
                print(f"music {model} seed {a.seed}: {len(data)} bytes")
                break
            print(f"WARN music {model}: {s} {data[:300]!r}", file=sys.stderr)
        else:
            raise SystemExit("no music model worked")
    dur = PLAN["duration"]
    # measure, then level to -20 LUFS, pad/cut to the film, fade the last 1.5 s
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(raw), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", r[r.rfind("Summary:"):]).group(1))
    g = -20.0 - I
    af = f"volume={g:.2f}dB,apad,atrim=0:{dur:.3f},afade=t=out:st={max(0, dur - 1.5):.3f}:d=1.5"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(raw), "-af", af, "-ar", "48000", "-ac", "2",
                    "-c:a", "pcm_s24le", str(OUT)], check=True)
    # gain ride per section (script.json music.sections[].gain), 0.15 s ramps at the cuts: the drop and the finale lift
    gains = {s["name"]: s.get("gain", 0) for s in S["music"]["sections"]}
    secs = PLAN["music_sections"]
    if any(gains.get(s["name"], 0) for s in secs):
        import numpy as np
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(OUT), "-f", "f32le", "-ac", "2", "-ar", "48000", "-"],
                           capture_output=True, check=True)
        x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()
        t = np.arange(len(x)) / 48000.0
        env = np.zeros(len(x))
        for s in secs:
            gdb = gains.get(s["name"], 0)
            if gdb:
                w = np.clip(np.minimum((t - s["start"] + 0.05) / 0.15, (s["end"] + 0.1 - t) / 0.15), 0, 1)
                env = np.maximum(env, w * gdb) if gdb > 0 else np.minimum(env, w * gdb)
        x *= (10 ** (env / 20)).astype(np.float32)[:, None]
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", "-",
                        "-c:a", "pcm_s24le", str(OUT)], input=x.tobytes(), check=True)
    print(f"music.wav {dur:.2f}s  (track {I:.1f} LUFS, {g:+.1f} dB, ride {gains})")


if __name__ == "__main__":
    main()
