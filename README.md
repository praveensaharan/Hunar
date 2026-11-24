# Hunar (हुनर, "skill")

**The voice of your best technician, on every shift.**

**Build with Gemini, PS01** (Hack2skill × Google Cloud). Idea due **Thu Dec 3** (the form closes Dec 4, 03:29 IST), prototype and a 1–2 min video due **Sun Dec 6**, Demo Day Dec 18–19.

Renamed from "Ustaad" on 2026-11-23: a Meta-gallery project called "USTAD" (#3224) is the same idea from an Indian solo developer.

**The scene.** A maintenance technician stands at a pump on a noisy cement-plant floor, hands busy. They speak Hinglish or Tamil. The SOPs are English PDFs. The real know-how belongs to Ramesh-ji, who retires next year.

## What it does

Every row below has been verified live; see Tests.

| Area | What happens | Enforced in code |
|---|---|---|
| **Ask** | The technician speaks; Gemini 3.8 Live (Vertex AI, asia-south1 Mumbai) answers in the same language. It says a short "haan, dekhta hoon" first | — |
| **Know** | `research` checks the asset tag and returns SOP steps, seniors' approved tips and **past work orders** in one round trip. `cite` then shows them on screen, and Ramesh-ji's own recording plays | The tag must be in the register. Only approved tips are searchable. Cited ids must have come back from a search |
| **Stay safe** | `get_steps` walks the procedure. `confirm_isolation` records the lock | Steps on a live asset are withheld until the technician says their lock number and that the try-start failed |
| **Danger stop** | "Burning", "spark", "dhuan", "current laga" and similar words stop the job | Detected in code on the transcript, before the model answers. It alerts the senior and supervisor and tells the model to give a stop order |
| **Hand-off** | `escalate_to_senior` when nothing approved answers, or the technician asks for help | It doesn't page twice if a danger alert already went out |
| **Act** | `check_spares`, `draft_work_order`, then a read-back, then `confirm_work_order` | The model must say the asset tag aloud, *then* the technician must say yes (haan, sari, ஆமா…) with no "nahi/ruko" |
| **Exceptions** | **Duplicates** caught (an open order already exists); a **spoken correction** replaces the draft; **cancel** by voice; **supervisor approval** for critical work | `force_new` only counts after the technician answered the duplicate warning. Cancel needs the technician's own cancel words |
| **Roles** (from RoleSpace) | Trainee, technician, senior and supervisor ("Speaking as" / "Approving as") | A trainee can't confirm lock-out on A-critical equipment, and all trainee orders go to the supervisor. High-priority work on A-critical equipment goes to the supervisor. Only the senior approves know-how; only the supervisor approves orders |
| **Learn** | `capture_learning` saves the technician's finding with their own clip, for the senior | The quote must match what they said, even across Devanagari and Latin script ("बोल्ट लूज़" = "bolt loose") |
| **Approvals** | Alerts, work orders waiting for the supervisor, findings waiting for the senior. The senior records their own voice for each tip | Server-side role check (`X-Approver`), optional PIN. No tool can approve anything |

**Ops screen:**
- time to first word and time to a cited answer;
- cited vs uncited answers;
- duplicates caught, corrections and cancellations;
- supervisor approvals;
- danger alerts and help requests;
- role blocks;
- cost per answer.

## Run

```bash
cd ~/hackathons/hunar
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
gcloud auth application-default login      # once; Vertex AI, no API key in the repo
.venv/bin/uvicorn --factory hunar.app:create --port 8400
```

To use the app from your laptop, tunnel the port: `ssh -L 8400:localhost:8400 <vm>`. Then open <http://localhost:8400> and wear headphones.

**Before the demo:**
- Replace the people in `seed/people.json` and `seed/plant.json` with real ones.
- The senior records their own voice for each tip under Approvals → "Record my voice".
- Reset the demo data (Ops → Reset).

## Tests

| Command | What it checks | Last result (2026-11-23) |
|---|---|---|
| `.venv/bin/python -m pytest -q` | 29 offline tests: tags, Hindi/Tamil digits, yes/no, danger and cancel words, cross-script quotes, roles, LOTO gate, citation gate, history, duplicates and `force_new`, corrections, cancel, supervisor routing and approval, trainee limits, danger alert (once per utterance), escalation, time to a grounded answer, clip upload, reset | pass |
| `.venv/bin/python scripts/live_e2e.py --noise 0.03` | Real Gemini Live, Hinglish over pump noise. Ask (cites SOP + tip + past order), steps, LOTO with lock 47, spares, work order read-back, "haan", learning captured, duplicate caught, danger stop. Then a trainee session blocked from LOTO on P-101 | **PASS.** First word about 1.9 s (p50). A cited answer took 2.5–4.2 s across runs |
| `.venv/bin/python scripts/browser_check.py --noise 0.03` | The real UI in headless Chromium, with a fake mic playing the whole script | **PASS** |

The test voices are Gemini TTS, for testing only. **The demo needs a native Hindi or Tamil speaker:** Indian judges will hear fake Hinglish at once.

**Known live behaviour:**
- The model sometimes answers "steps batao" from SOP steps it already has, instead of calling `get_steps`. The lock-out gate still holds.
- The acknowledgement before tools isn't always spoken first.

## Layout

- `hunar/bridge.py`: browser ↔ Gemini Live, tool dispatch, danger hook, latency (first word and grounded answer), usage.
- `hunar/tools.py`: the 14 tools.
- `hunar/roles.py`: role permissions.
- `hunar/gates.py`: pure checks.
- `hunar/store.py`: plant data, work-order lifecycle, alerts and metrics.
- `hunar/prompts.py`: the system instruction.
- `web/`: the Floor, Approvals and Ops screens.
- `seed/`: sample plant data (assets, SOPs, spares, past work orders, people, two seed tips).
- `docs/`: the submission deck and PDF, the form answers (`SUBMISSION.md`) and the plan (`PLAN.md`).
- `scripts/build_deck.py`: regenerates the deck from the Hack2skill template.
