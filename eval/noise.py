"""Synthetic pump-house noise, and mixing it under speech at a chosen signal-to-noise ratio.

Not a recording (no third-party audio): a 45 kW centrifugal pump at 1480 rpm in a concrete room, built from
  - motor hum: 50 Hz mains and harmonics (100, 150, 300 Hz), slowly beating;
  - blade-pass tone: 6 vanes x 24.7 Hz = 148 Hz, plus its second harmonic;
  - broadband flow noise: pink noise (1/f), the bulk of the energy;
  - cavitation crackle: sparse high-passed clicks;
  - a faint bearing tone near 3.2 kHz;
  - clanks: a decaying metallic burst every 3 to 9 s (a valve, a dropped tool).
All at 16 kHz mono, deterministic for a given seed.
"""

from __future__ import annotations

import numpy as np

RATE = 16000


def _pink(n: int, rng: np.random.Generator) -> np.ndarray:
    white = rng.standard_normal(n)
    spec = np.fft.rfft(white)
    f = np.fft.rfftfreq(n, 1 / RATE)
    f[0] = f[1]
    spec /= np.sqrt(f)
    x = np.fft.irfft(spec, n)
    return x / (np.std(x) + 1e-9)


def pump_house(seconds: float, seed: int = 0) -> np.ndarray:
    """Float32 noise, unit RMS."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    beat = 1 + 0.15 * np.sin(2 * np.pi * 0.7 * t + rng.uniform(0, 6))
    hum = beat * (np.sin(2 * np.pi * 50 * t) + 0.6 * np.sin(2 * np.pi * 100 * t + 1.0)
                  + 0.3 * np.sin(2 * np.pi * 150 * t + 2.0) + 0.2 * np.sin(2 * np.pi * 300 * t + 0.5))
    blade = 0.8 * np.sin(2 * np.pi * 148 * t) + 0.3 * np.sin(2 * np.pi * 296 * t + 0.7)
    flow = 2.2 * _pink(n, rng)
    crackle = np.zeros(n)
    idx = rng.choice(n, size=max(1, int(seconds * 40)), replace=False)
    crackle[idx] = rng.standard_normal(len(idx)) * 6
    crackle = np.diff(crackle, prepend=0)  # high-pass the clicks
    bearing = 0.08 * np.sin(2 * np.pi * 3200 * t) * (1 + 0.5 * np.sin(2 * np.pi * 24.7 * t))
    clank = np.zeros(n)
    pos = int(rng.uniform(1, 4) * RATE)
    while pos < n:
        m = min(n - pos, int(0.4 * RATE))
        tt = np.arange(m) / RATE
        f0 = rng.uniform(800, 2000)
        clank[pos:pos + m] += 4 * np.exp(-tt * 14) * (np.sin(2 * np.pi * f0 * tt) + 0.5 * np.sin(2 * np.pi * 2.7 * f0 * tt))
        pos += int(rng.uniform(3, 9) * RATE)
    x = hum + blade + flow + crackle + bearing + clank
    return (x / (np.sqrt(np.mean(x ** 2)) + 1e-9)).astype(np.float32)


def speech_rms(pcm: np.ndarray, frame: int = 320) -> float:
    """RMS over the frames that carry speech (louder than 10% of the loudest), so pauses don't count."""
    x = pcm.astype(np.float32)
    frames = x[: len(x) // frame * frame].reshape(-1, frame)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    active = rms[rms > 0.1 * rms.max()] if rms.size else rms
    return float(np.sqrt(np.mean(active ** 2))) if active.size else 0.0


def mix(speech: bytes, snr_db: float, lead_s: float = 1.0, tail_s: float = 0.0, seed: int = 0) -> tuple[bytes, np.ndarray, int]:
    """Speech (16-bit 16 kHz PCM) over pump-house noise at `snr_db`.

    Returns (mixed pcm with `lead_s` of noise before the speech, the noise level to keep streaming after it as
    float32 at the same gain, the sample index where the speech ends).
    """
    s = np.frombuffer(speech, dtype=np.int16).astype(np.float32)
    gain = speech_rms(s) / (10 ** (snr_db / 20))
    total = len(s) + int((lead_s + tail_s) * RATE)
    noise = pump_house(total / RATE + 60, seed) * gain  # 60 s more for streaming after the question
    lead = int(lead_s * RATE)
    out = noise[:total].copy()
    out[lead:lead + len(s)] += s
    out = np.clip(out, -32768, 32767).astype(np.int16)
    return out.tobytes(), noise[total:], lead + len(s)
