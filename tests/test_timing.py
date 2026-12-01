"""End-of-speech timing on a loud floor: the loudness timer adapts to the floor, and Gemini's own voice activity wins."""

import numpy as np
from google.genai import types

from hunar.audio import SpeechTimer
from hunar.bridge import LiveBridge


def chunk(level: float, seed: int, n: int = 1600) -> bytes:
    rng = np.random.default_rng(seed)
    return (rng.standard_normal(n) * level * 32767).clip(-32768, 32767).astype(np.int16).tobytes()


def test_loudness_timer_finds_speech_over_a_steady_floor():
    t, now, ends = SpeechTimer(threshold=0.015), 0.0, []
    script = [0.05] * 30 + [0.2] * 15 + [0.05] * 20  # floor well above the fixed threshold, then speech, then floor
    for i, level in enumerate(script):
        now += 0.1
        if t.feed(chunk(level, i), now) == "end":
            ends.append(now)
    assert ends and abs(t.last_end - 4.5) < 0.15  # the last loud chunk arrived at 4.5 s


def test_steady_floor_noise_alone_is_not_speech():
    t = SpeechTimer(threshold=0.015)
    for i in range(40):
        t.feed(chunk(0.05, i), i * 0.1)
    assert t.speaking is False


class _Store:
    def log(self, *a, **k):
        pass


class _Box:
    mode = "technician"


def test_gemini_voice_activity_end_maps_to_wall_time():
    b = LiveBridge(client=None, model="m", toolbox=_Box(), store=_Store(), send=None, recv=None)
    for k in range(1, 51):  # 5 s of audio, chunk k left at wall 1000 + k/10
        b.audio_clock.append((k / 10, 1000 + k / 10))
    b._speech_end_from_gemini(types.VoiceActivity(voice_activity_type=types.VoiceActivityType.ACTIVITY_END,
                                                  audio_offset="3.25s"))
    # Gemini fires after its silence window (800 ms by default), so the speech itself ended 0.8 s earlier
    assert abs(b.gemini_end - 1002.45) < 1e-6
    b.timer.last_end = 1004.0  # a clank kept the loudness timer going: Gemini's end still wins
    assert b._speech_end() == (b.gemini_end, "gemini")
    b.last_model_end = 1003.0  # but an end from before the model last spoke is stale
    assert b._speech_end() == (1004.0, "loudness")


def test_the_silence_window_is_sent_to_gemini():
    b = LiveBridge(client=None, model="m", toolbox=type("T", (), {"mode": "technician", "proactive": False,
                   "system_instruction": lambda self: "x", "declarations": lambda self: []})(), store=_Store(),
                   send=None, recv=None, silence_ms=600)
    cfg = b.live_config()
    assert cfg.realtime_input_config.automatic_activity_detection.silence_duration_ms == 600
