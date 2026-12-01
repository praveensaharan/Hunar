"""PCM helpers: loudness, a tiny voice-activity detector, trimming and WAV I/O.

All audio here is mono signed 16-bit little-endian PCM. The browser sends 16 kHz;
Gemini Live answers at 24 kHz.
"""

from __future__ import annotations

import io
import wave

import numpy as np

IN_RATE = 16000


def rms(pcm: bytes) -> float:
    """Root-mean-square loudness of a chunk, 0.0 (silence) to 1.0 (full scale)."""
    if len(pcm) < 2:
        return 0.0
    x = np.frombuffer(pcm[: len(pcm) & ~1], dtype=np.int16).astype(np.float32) / 32768.0
    return float(np.sqrt(np.mean(x * x)))


class SpeechTimer:
    """Marks when the speaker stops talking, to measure time-to-first-audio.

    Feed it every incoming chunk; `last_end` is the wall-clock time the last
    loud chunk of the most recent finished utterance arrived. Speech and
    silence lengths are counted in audio time (from the chunk sizes), so the
    result doesn't depend on network jitter.
    """

    def __init__(self, threshold: float = 0.015, hangover_s: float = 0.7, min_speech_s: float = 0.3):
        self.threshold = threshold
        self.hangover_s = hangover_s
        self.min_speech_s = min_speech_s
        # A plant floor is never quiet: speech must stand out from the floor's own level (the 20th percentile of the
        # last 5 s of chunk loudness), not just from a fixed threshold.
        self.recent: list[float] = []
        self.speaking = False
        self.audio_t = 0.0  # seconds of audio received
        self.started = 0.0  # audio time speech started
        self.loud_t = 0.0  # audio time of the end of the last loud chunk
        self.loud_wall = 0.0  # wall-clock arrival of that chunk
        self.last_end: float | None = None

    def feed(self, pcm: bytes, now: float, rate: int = IN_RATE) -> str | None:
        """Returns "start" or "end" when the state changes, else None."""
        begin = self.audio_t
        self.audio_t += len(pcm) / 2 / rate
        level = rms(pcm)
        self.recent.append(level)
        if len(self.recent) > 50:
            del self.recent[0]
        floor = sorted(self.recent)[len(self.recent) // 5] if len(self.recent) >= 10 else 0.0
        if level > max(self.threshold, 1.8 * floor):
            self.loud_t, self.loud_wall = self.audio_t, now
            if not self.speaking:
                self.speaking, self.started = True, begin
                return "start"
        elif self.speaking and self.audio_t - self.loud_t > self.hangover_s:
            self.speaking = False
            if self.loud_t - self.started >= self.min_speech_s:
                self.last_end = self.loud_wall
                return "end"
        return None


def trim_silence(pcm: bytes, rate: int = IN_RATE, threshold: float = 0.01, pad_s: float = 0.25) -> bytes:
    """Cut leading and trailing quiet, keeping a little padding either side."""
    win = int(rate * 0.05) * 2  # 50 ms windows, in bytes
    if len(pcm) < win:
        return b""
    loud = [i for i in range(0, len(pcm) - win + 1, win) if rms(pcm[i : i + win]) > threshold]
    if not loud:
        return b""
    pad = int(rate * pad_s) * 2
    start = max(0, loud[0] - pad)
    end = min(len(pcm), loud[-1] + win + pad)
    return pcm[start : end & ~1]


def pcm_to_wav(pcm: bytes, rate: int = IN_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def wav_to_pcm(data: bytes) -> tuple[bytes, int]:
    with wave.open(io.BytesIO(data), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("only 16-bit WAV is supported")
        frames = w.readframes(w.getnframes())
        if w.getnchannels() == 2:
            x = np.frombuffer(frames, dtype=np.int16).reshape(-1, 2).mean(axis=1).astype(np.int16)
            frames = x.tobytes()
        return frames, w.getframerate()


def resample(pcm: bytes, src: int, dst: int) -> bytes:
    if src == dst or not pcm:
        return pcm
    x = np.frombuffer(pcm[: len(pcm) & ~1], dtype=np.int16).astype(np.float32)
    n = max(1, int(len(x) * dst / src))
    y = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    return np.clip(y, -32768, 32767).astype(np.int16).tobytes()


def duration_s(pcm: bytes, rate: int = IN_RATE) -> float:
    return len(pcm) / 2 / rate
