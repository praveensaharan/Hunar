"""Drive the onboarding wizard in headless Chromium, end to end, offline.

A throwaway data folder, a fake Jira (the one tests/test_onboarding.py uses) and a fake Gemini Live: nothing is
created on a real Jira site and no model is called. The script onboards a plant through all six steps the way a
person would (an Excel-style CSV import, a PDF SOP rendered by Chromium, the senior's checks, a Jira project, go
live), opens the plant's own Floor, and checks every step at phone width for horizontal scrolling. Screenshots go
to --out; console errors fail the run.

    .venv/bin/python scripts/onboard_check.py [--out DIR]
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from hunar.app import create  # noqa: E402
from hunar.config import load_settings  # noqa: E402
from live_e2e import free_port  # noqa: E402
from tests.fakes import FakeClient  # noqa: E402
from tests.test_onboarding import ProjectJira  # noqa: E402

PLANT = "Kotputli Works, Line 1"
CSV = """Equipment No,Description,Equipment Type,Location,ABC Class,Status
RM-101,Raw mill main drive,"Ball mill drive, 3.2 MW",Raw mill,A,running
BF-201,Raw mill bag filter,Pulse-jet bag filter,Raw mill,B,running
ID-301,Raw mill ID fan,"Centrifugal fan, 900 kW",Raw mill,A,running
K-401,Kiln main drive,"Rotary kiln drive, 400 kW",Kiln,A,running
BAD TAG,Not a machine,Thing,,,
"""
SOP_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>body{font:11pt Arial;margin:18mm}h1{font-size:15pt}</style></head><body>
<p>KOTPUTLI WORKS · MECHANICAL MAINTENANCE · CONTROLLED COPY</p>
<p>Doc No: MECH/SOP/021 &nbsp; Rev: 04 &nbsp; Date: 12.03.2025</p>
<h1>Title: Raw mill drive RM-101 high bearing temperature</h1>
<h2>1. Purpose</h2><p>To find and correct the cause of high bearing temperature on the raw mill main drive.</p>
<h2>2. Scope</h2><p>Applicable to raw mill main drive RM-101.</p>
<h2>3. Procedure</h2>
<p>3.1 Read the bearing temperature on the DCS and at the local RTD indicator. Above 85 °C is high; the trip is at 95 °C.</p>
<p>3.2 Check the lube oil pressure on the local gauge; it must be above 1.5 bar with both pumps healthy.</p>
<p>3.3 Isolate RM-101 at MCC panel 12, apply your personal lock and danger tag, and verify zero energy by a try-start from the local station.</p>
<p>3.4 Open the bearing inspection cover and check that the oil rings turn freely and the oil is not milky.</p>
<p>3.5 Replace the lube oil filter element and top up the lube tank to the upper mark.</p>
<p>3.6 Remove your lock, close the permit and restart the mill at low feed, watching the temperature for 30 minutes.</p>
<h2>4. Records</h2><p>Work permit, lube oil log.</p></body></html>"""


def serve(port: int, data: Path) -> uvicorn.Server:
    s = load_settings(data_dir=data, approver_pin=None, admin_pin=None, agent_search_engine=None, manual_search_engine=None,
                      web_search=False, a2a_url=None, jira_base_url=None, jira_email=None, jira_api_token=None,
                      jira_project_key=None)
    app = create(s, live_client=FakeClient(), jira_client=ProjectJira().client())
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1).status_code == 200:
                return server
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise SystemExit("the server didn't start")


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="hunar-onboard-"))
    port = free_port()
    server = serve(port, work / "data")
    base = f"http://127.0.0.1:{port}"
    files = work / "files"
    files.mkdir()
    (files / "equipment-register.csv").write_text(CSV, "utf-8")
    shutil.copy(ROOT / "seed" / "sops" / "SOP-GEN-LOTO-01.md", files / "SOP-GEN-LOTO-01.md")
    problems: list[str] = []
    shots = 0

    def shot(page, name: str, full: bool = True) -> None:
        nonlocal shots
        shots += 1
        page.screenshot(path=str(out / f"{shots:02d}-{name}.png"), full_page=full)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        maker = browser.new_page()
        maker.set_content(SOP_HTML)
        maker.pdf(path=str(files / "MECH-SOP-021 raw mill bearing.pdf"), format="A4")
        maker.close()

        ctx = browser.new_context(viewport={"width": 1366, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.on("console", lambda m: m.type == "error" and problems.append(f"console: {m.text}"))
        page.on("pageerror", lambda e: problems.append(f"page error: {e}"))

        page.goto(f"{base}/onboard")
        page.wait_for_selector("#plant-list .ob-empty")
        shot(page, "landing")

        # 1. the plant
        page.fill("#new-name", PLANT)
        page.click("#new-form button[type=submit]")
        page.wait_for_selector("#f-plant")
        page.fill("#p-site", "Kotputli, Rajasthan")
        page.select_option("#p-industry", "Cement")
        page.click("label.ob-chip:has-text('Hindi')")
        page.fill("#p-key", "ktp")
        assert page.input_value("#p-key") == "KTP", "the key is upper-cased as it is typed"
        shot(page, "plant")
        page.click("#f-plant button[type=submit]")

        # 2. people
        page.wait_for_selector("#f-people")
        names = page.locator('#f-people .ob-row:not(.head) input[data-f="name"]')
        for i, name in enumerate(["Suresh", "Kavita", "Imran"]):
            names.nth(i).fill(name)
        page.click("#add-person")
        page.locator('#f-people .ob-row:not(.head) input[data-f="name"]').nth(3).fill("Divya")
        page.locator('#f-people .ob-row:not(.head) select[data-f="role"]').nth(3).select_option("trainee")
        shot(page, "people")
        page.click("#f-people button[type=submit]")

        # 3. equipment, from the register
        page.wait_for_selector("#f-assets")
        page.set_input_files("#asset-file", str(files / "equipment-register.csv"))
        page.wait_for_selector(".ob-import")
        assert "Read 4 machines" in page.inner_text(".ob-import"), page.inner_text(".ob-import")
        page.locator('#f-assets .ob-row:not(.head) input[data-f="tag"]').first.wait_for()
        first = page.locator('#f-assets .ob-row:not(.head) input[data-f="tag"]').first.input_value()
        if not first:  # the empty starter row: drop it
            page.locator("#f-assets [data-del]").first.click()
        shot(page, "equipment")
        page.click("#f-assets button[type=submit]")

        # 4. SOPs: a PDF in the plant's own layout, and the lock-out procedure
        page.wait_for_selector("#sop-file")
        page.set_input_files("#sop-file", [str(files / "MECH-SOP-021 raw mill bearing.pdf"), str(files / "SOP-GEN-LOTO-01.md")])
        page.wait_for_function("document.querySelectorAll('.ob-doc').length === 2 && !document.querySelector('.ob-queue .ob-spin')", timeout=20000)
        card = page.locator(".ob-doc", has_text="MECH-SOP-021")
        text = card.inner_text()
        assert "RM-101" in card.locator("select").input_value() and "6 steps" in text, text
        assert card.locator(".ob-steplist li.isolate").count() == 1 and card.locator(".ob-steplist li.loto").count() == 2
        shot(page, "sops-read")
        # the senior marks step 6 as needing lock-out too, then puts it back: the check stays open until confirmed
        card.locator('.ob-seg button[data-n="6"][data-mark="loto"]').click()
        page.wait_for_function("document.querySelectorAll('.ob-doc')[0].querySelectorAll('.ob-steplist li.loto').length === 3")
        page.locator(".ob-doc", has_text="MECH-SOP-021").locator('.ob-seg button[data-n="6"][data-mark="none"]').click()
        page.wait_for_function("document.querySelectorAll('.ob-doc')[0].querySelectorAll('.ob-steplist li.loto').length === 2")
        for _ in range(2):
            page.locator("[data-review]").first.click()
            page.wait_for_timeout(300)
        page.wait_for_function("document.querySelectorAll('.ob-checked').length === 2")
        shot(page, "sops-checked")
        page.click("text=Continue to Jira")

        # 5. Jira: the key check, then the project
        page.wait_for_selector("#j-key")
        page.wait_for_selector(".ob-keyline.ok", timeout=10000)
        shot(page, "jira")
        page.click("#j-create")
        page.wait_for_selector(".ob-jira-key")
        assert "KTP" in page.inner_text(".ob-jira-key")
        shot(page, "jira-created")
        page.click("text=Continue to go live")

        # 6. go live
        page.wait_for_selector("#go-live:not([disabled])")
        shot(page, "readiness")
        page.click("#go-live")
        page.wait_for_selector(".ob-live")
        shot(page, "live")
        floor = page.locator(".ob-linkcard").first.get_attribute("href")

        # every step at phone width: no sideways scrolling
        phone = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
        mp = phone.new_page()
        mp.on("pageerror", lambda e: problems.append(f"page error (phone): {e}"))
        pid = floor.split("/")[2]
        for name, url in [("landing", "/onboard"), *[(s, f"/onboard#/{pid}/{s}") for s in ("plant", "people", "equipment", "documents", "jira", "live")]]:
            mp.goto(base + url)
            mp.wait_for_timeout(700)
            wide = mp.evaluate("document.documentElement.scrollWidth")
            if wide > 390:
                problems.append(f"phone: /{name} scrolls sideways ({wide}px wide)")
            if name in ("landing", "documents", "live"):
                shot(mp, f"phone-{name}")
        # the plant's own Floor, from the link on the go-live step
        page.goto(base + floor)
        page.wait_for_function(f"document.querySelector('#plant')?.textContent.includes({PLANT!r})", timeout=10000)
        speakers = page.locator("#speaker option").all_inner_texts()
        assert "Imran" in speakers[0] and not any("Arjun" in x for x in speakers), speakers  # a technician first
        shot(page, "plant-floor", full=False)

        # and the sample plant's own app is untouched
        page.goto(f"{base}/app#floor")
        page.wait_for_function("document.querySelector('#plant')?.textContent.includes('Sample Cement Works')", timeout=10000)
        assert any("Arjun" in x for x in page.locator("#speaker option").all_inner_texts())

        browser.close()
    server.should_exit = True
    shutil.rmtree(work, ignore_errors=True)
    for x in problems:
        print("PROBLEM", x)
    print(f"{'PASS' if not problems else 'FAIL'}: {shots} screenshots in {out}")
    return 0 if not problems else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "hunar-onboard-shots")
    sys.exit(main(ap.parse_args().out))
