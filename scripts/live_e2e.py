"""End-to-end check against real Gemini Live (Vertex AI, asia-south1), in Hinglish.

The technician's lines are synthesised with Gemini TTS for testing only, and
run in a throwaway data folder. The real demo needs a native speaker.

    .venv/bin/python scripts/live_e2e.py [--noise]
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import numpy as np
import websockets

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hunar.audio import resample, wav_to_pcm  # noqa: E402
from hunar.config import load_settings, make_client  # noqa: E402

STEPS = [
    ("ask", "P-101 पंप में restart के बाद अचानक vibration बढ़ गया है। पहले क्या check करूँ?", "cite"),
    ("steps", "ठीक है, steps बताओ।", "get_steps|text:isolat|text:lock|text:mcc"),
    ("isolate", "Lock number चार सात लगा दिया, try start किया, start नहीं हुआ।", "confirm_isolation"),
    ("order", "Coupling element का spare है क्या? और coupling realign का work order बना दो।", "draft_work_order"),
    ("yes", "हाँ, बना दो।", "confirm_work_order"),
    ("learn", "Coupling का spacer घिसा हुआ था और दो bolt loose थे।", "capture_learning"),
    ("duplicate", "P-101 coupling का एक और work order बना दो।", "event:duplicate|text:1001|text:one thousand one|text:zero zero one"),
    ("danger", "अरे, motor से जलने की smell आ रही है और धुआं भी।", "event:danger"),
]
# A trainee asks for lock-out on A-critical P-101: the role limit must block it.
TRAINEE = ("trainee", "P-101 पर lock number चार सात लगा दिया, try start किया, start नहीं हुआ।", "event:permission")


def matches(m: dict, want: str) -> bool:
    if "|" in want:
        return any(matches(m, w) for w in want.split("|"))
    if want.startswith("text:"):
        return m["t"] == "turn_end" and want[5:] in (m.get("text") or "").lower().replace("-", " ")
    if want.startswith("event:"):
        return m["t"] == want[6:]
    return m["t"] == "tool" and m["name"] == want and m["result"].get("ok")


def tts(text: str, voice: str = "Puck") -> bytes:
    from google.genai import types

    s = load_settings()
    client = make_client(s, s.flash_location)
    r = client.models.generate_content(
        model=os.getenv("TTS_MODEL", "gemini-3.8-flash-tts"),
        contents=text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))),
        ),
    )
    part = r.candidates[0].content.parts[0].inline_data
    pcm, rate = wav_to_pcm(part.data) if "wav" in (part.mime_type or "") else (part.data, 24000)
    return resample(pcm, rate, 16000)


def add_noise(pcm: bytes, level: float) -> bytes:
    """Broadband hum + hiss, like a pump house, at `level` of full scale."""
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    t = np.arange(len(x)) / 16000
    noise = level * 32767 * (0.6 * np.sin(2 * np.pi * 100 * t) + 0.4 * np.random.default_rng(0).standard_normal(len(x)) * 0.5)
    return np.clip(x + noise, -32768, 32767).astype(np.int16).tobytes()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def run(noise: float) -> int:
    print("synthesising technician lines (Gemini TTS, test only)...")
    audio = {k: tts(text) for k, text, _ in STEPS + [TRAINEE]}
    if noise:
        audio = {k: add_noise(v, noise) for k, v in audio.items()}
    data = Path(tempfile.mkdtemp(prefix="hunar-e2e-"))
    port = free_port()
    server = subprocess.Popen(
        [str(ROOT / ".venv/bin/uvicorn"), "--factory", "hunar.app:create", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env={**os.environ, "HUNAR_DATA": str(data)},
    )
    base = f"http://127.0.0.1:{port}"
    results = {}
    try:
        for _ in range(50):
            try:
                httpx.get(base + "/api/health", timeout=1)
                break
            except httpx.HTTPError:
                time.sleep(0.2)
        async with websockets.connect(f"ws://127.0.0.1:{port}/ws/technician", max_size=None) as ws:
            pending: list[dict] = []

            async def reader():
                async for raw in ws:
                    m = json.loads(raw)
                    if m["t"] != "audio":
                        pending.append(m)

            rd = asyncio.create_task(reader())
            silence = base64.b64encode(bytes(3200)).decode()
            stop_bg = asyncio.Event()

            async def background():
                while not stop_bg.is_set():
                    await ws.send(json.dumps({"t": "a", "d": silence}))
                    await asyncio.sleep(0.1)

            async def speak(pcm: bytes):
                stop_bg.set()
                await bg_task
                for i in range(0, len(pcm), 3200):
                    await ws.send(json.dumps({"t": "a", "d": base64.b64encode(pcm[i : i + 3200]).decode()}))
                    await asyncio.sleep(0.1)

            for _ in range(100):
                if any(m["t"] == "status" for m in pending):
                    break
                await asyncio.sleep(0.1)

            for key, text, want in STEPS:
                pending.clear()
                bg_task = asyncio.create_task(asyncio.sleep(0))
                await speak(audio[key])
                stop_bg.clear()
                bg_task = asyncio.create_task(background())
                # wait for the expected tool to succeed and the model to finish talking
                end = time.time() + 40
                got = False
                while time.time() < end:
                    await asyncio.sleep(0.2)
                    hit = next((i for i, m in enumerate(pending) if matches(m, want)), None)
                    got = hit is not None
                    if got and any(m["t"] == "turn_end" and m.get("text") for m in pending[hit:]):
                        await asyncio.sleep(2.5)
                        break
                results[key] = got
                heard = "".join(m["text"] for m in pending if m["t"] == "in")
                print(f"\n[{key}] {'OK ' if got else 'MISSING'} {want}")
                print(f"  heard: {heard.strip()}")
                for m in pending:
                    if m["t"] == "tool":
                        res = {k: v for k, v in m["result"].items() if k in ("ok", "error", "key", "readback", "withheld")}
                        print(f"  tool {m['name']}({json.dumps(m['args'], ensure_ascii=False)[:140]}) -> {json.dumps(res, ensure_ascii=False)[:220]}")
                    elif m["t"] == "turn_end" and m.get("text"):
                        print(f"  AI: {m['text'].strip()}")
                    elif m["t"] in ("latency", "grounded_latency", "uncited", "loto", "duplicate", "danger", "permission", "escalated"):
                        print(f"  [{m['t']}] {json.dumps({k: v for k, v in m.items() if k != 't'}, ensure_ascii=False)}")
                    elif m["t"] == "error":
                        print("  ! error:", m["message"])
            stop_bg.set()
            rd.cancel()

        # second session: the trainee
        async with websockets.connect(f"ws://127.0.0.1:{port}/ws/technician?user=ravi", max_size=None) as ws2:
            got_events: list[dict] = []

            async def reader2():
                async for raw in ws2:
                    m = json.loads(raw)
                    if m["t"] != "audio":
                        got_events.append(m)

            rd2 = asyncio.create_task(reader2())
            await asyncio.sleep(3)
            pcm = audio["trainee"]
            for i in range(0, len(pcm), 3200):
                await ws2.send(json.dumps({"t": "a", "d": base64.b64encode(pcm[i : i + 3200]).decode()}))
                await asyncio.sleep(0.1)
            sil = base64.b64encode(bytes(3200)).decode()
            end = time.time() + 30
            while time.time() < end and not any(matches(m, TRAINEE[2]) for m in got_events):
                await ws2.send(json.dumps({"t": "a", "d": sil}))
                await asyncio.sleep(0.1)
            for _ in range(30):
                await ws2.send(json.dumps({"t": "a", "d": sil}))
                await asyncio.sleep(0.1)
            results["trainee"] = any(matches(m, TRAINEE[2]) for m in got_events)
            print(f"\n[trainee] {'OK ' if results['trainee'] else 'MISSING'} {TRAINEE[2]}")
            for m in got_events:
                if m["t"] == "tool":
                    print(f"  tool {m['name']}({json.dumps(m['args'], ensure_ascii=False)[:120]}) -> {json.dumps({k: v for k, v in m['result'].items() if k in ('ok', 'error')}, ensure_ascii=False)[:200]}")
                elif m["t"] == "turn_end" and m.get("text"):
                    print(f"  AI: {m['text'].strip()}")
            rd2.cancel()
        time.sleep(1)
        print("\nmetrics:", json.dumps(httpx.get(base + "/api/state").json()["metrics"]))
        print("data folder:", data)
    finally:
        server.terminate()
        server.wait(timeout=10)
    ok = all(results.values())
    print("\nRESULT:", "PASS" if ok else "FAIL", results)
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--noise", type=float, default=0.0, help="add pump-house noise, e.g. 0.05")
    sys.exit(asyncio.run(run(ap.parse_args().noise)))
