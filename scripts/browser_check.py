"""Drive the real UI in headless Chromium against real Gemini Live, with a fake mic.

The fake mic plays the whole Hinglish demo script (Gemini TTS, test only) with
pauses for Hunar to answer. Throwaway data folder; screenshots to --out.

    .venv/bin/python scripts/browser_check.py [--out DIR] [--noise 0.04]
"""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from hunar.audio import pcm_to_wav  # noqa: E402
from live_e2e import STEPS, add_noise, free_port, tts  # noqa: E402

GAP_S = 16  # silence after each line for Hunar to answer
ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--autoplay-policy=no-user-gesture-required",
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]


async def main(out: Path, noise: float) -> int:
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="hunar-browser-"))
    print("synthesising the demo script (test only)...")
    pcm = bytes(int(2.5 * 32000))
    for _, text, _ in STEPS:
        pcm += tts(text) + bytes(GAP_S * 32000)
    if noise:
        pcm = add_noise(pcm, noise)
    total_s = len(pcm) / 32000
    (work / "mic.wav").write_bytes(pcm_to_wav(pcm + bytes(60 * 32000), 16000))

    port = free_port()
    server = subprocess.Popen(
        [str(ROOT / ".venv/bin/uvicorn"), "--factory", "hunar.app:create", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env={**os.environ, "HUNAR_DATA": str(work / "data")},
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(50):
            try:
                httpx.get(base + "/api/health", timeout=1)
                break
            except httpx.HTTPError:
                time.sleep(0.2)
        async with async_playwright() as p:
            b = await p.chromium.launch(args=[*ARGS, f"--use-file-for-fake-audio-capture={work / 'mic.wav'}"])
            page = await b.new_page(viewport={"width": 1440, "height": 900})
            page.on("console", lambda m: m.type == "error" and print("  console:", m.text))
            await page.goto(base + "/app#floor")
            await page.click("#talk")
            print(f"  playing {total_s:.0f} s of script into the fake mic...")
            shots = {35: "1_floor_answer", 75: "2_floor_loto", int(total_s) + 4: "3_floor_end"}
            t0 = time.time()
            for at, name in sorted(shots.items()):
                await page.wait_for_timeout(max(0, int((t0 + at - time.time()) * 1000)))
                await page.screenshot(path=str(out / f"{name}.png"))
            await page.click("#talk")
            await page.click('[data-tab="senior"]')
            await page.wait_for_timeout(800)
            await page.screenshot(path=str(out / "4_senior.png"), full_page=True)
            btn = await page.query_selector('#pending [data-act="approve"]')
            if btn:
                await btn.click()
                await page.wait_for_timeout(1200)
            await page.click('[data-tab="ops"]')
            await page.wait_for_timeout(1000)
            await page.screenshot(path=str(out / "5_ops.png"), full_page=True)
            m = await b.new_page(viewport={"width": 430, "height": 932})
            await m.goto(base + "/app#floor")
            await m.wait_for_timeout(800)
            await m.screenshot(path=str(out / "6_phone.png"))
            await b.close()
        st = httpx.get(base + "/api/state").json()
        print("metrics:", st["metrics"])
        print("work orders:", [(w["key"], w["status"]) for w in st["work_orders"]])
    finally:
        server.terminate()
        server.wait(timeout=10)
    ok = st["metrics"]["work_orders_raised"] >= 1 and st["metrics"]["isolations_confirmed"] >= 1
    print("screens in", out)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "hunar-screens"))
    ap.add_argument("--noise", type=float, default=0.0)
    a = ap.parse_args()
    sys.exit(asyncio.run(main(Path(a.out), a.noise)))
