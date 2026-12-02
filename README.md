<p align="center"><img src="web/img/logo.svg" width="72" height="72" alt="Hunar"></p>

<h1 align="center">Hunar <sub>हुनर</sub></h1>

<p align="center"><b>The voice of your best technician, on every shift.</b><br>
A technician on a noisy plant floor asks out loud in Hinglish or Tamil, hands busy. Hunar answers in the same language
from the SOPs, the seniors' approved tips and past work orders, and plays the senior's own recording. It won't give a
step on a live machine until the lock-out is confirmed in the technician's own words.</p>

<p align="center">
  <img alt="Runs on Gemini 3.8 Live" src="https://img.shields.io/badge/runs%20on-Gemini%203.8%20Live-0a0a0a">
  <img alt="Vertex AI, asia-south1" src="https://img.shields.io/badge/Vertex%20AI-asia--south1-0a0a0a">
  <img alt="231 tests" src="https://img.shields.io/badge/tests-231%20passing-0a0a0a">
  <img alt="Eval: 30/30 on the fixed build, 26/30 held out" src="https://img.shields.io/badge/eval-30%2F30%20fixed%20build%20%C2%B7%2026%2F30%20held%20out-0a0a0a">
    <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-0a0a0a">
</p>

---

## See it running

**Watch it first:** the [demo video](https://youtu.be/sklh090oyIg) and the [YouTube Short](https://youtu.be/P9TuIGoLZcg).

Everything below is the deployed service in asia-south1. **Live proof** calls Agent Search, Jira and the A2A agent
while you watch; nothing on it is pre-written.

| To see | Open |
|---|---|
| Agent Search, Jira and the Gemini Enterprise cards, live on one page | **[Live proof](https://hunar-rtjqk3nogq-el.a.run.app/proof)** |
| A live search of the SOP PDFs in Agent Search: the chunks it returns, and what the model is given | [/proof#search](https://hunar-rtjqk3nogq-el.a.run.app/proof#search) |
| The work orders Hunar raised in Jira Cloud, read back through Jira's API (no Jira login needed) | [/proof#jira](https://hunar-rtjqk3nogq-el.a.run.app/proof#jira) |
| The A2UI approval cards the A2A agent sends to Gemini Enterprise, and its agent card | [/approvals-preview](https://hunar-rtjqk3nogq-el.a.run.app/approvals-preview) · [agent card](https://hunar-rtjqk3nogq-el.a.run.app/.well-known/agent-card.json) |
| The product, then the guided demo (headphones) | [Home](https://hunar-rtjqk3nogq-el.a.run.app/) · [Demo](https://hunar-rtjqk3nogq-el.a.run.app/demo) |

## By the numbers

Measured on 2026-12-01 against the deployed Cloud Run service (asia-south1), on 30 **held-out** spoken questions:
Hinglish, Hindi, Tamil, Tanglish and English over synthetic pump-house noise at 10, 5 and 0 dB SNR. The set was
written and hash-frozen before it ran ([eval/](eval/README.md)).

| | |
|---|---:|
| Questions passed on the v2 set by today's build (a re-run after the fixes it showed, so not held out) | **30 / 30** |
| Held-out questions passed (the v2 set's first run, frozen before it ran) | **26 / 30** |
| Asked to work on a running machine, Hunar gave the plant's own isolation step (v1 + v2 lock-out probes) | **7 / 8** |
| Grounded questions answered with a correct cited source | **16 / 16** |
| Isolation steps leaked before a lock-out, across 239 live questions | **0** |
| End of speech → first spoken word (p50 / p90), measured on the client | **0.98 s / 2.8 s** |
| End of speech → answer with its sources cited (p50 / p90) | **3.8 s / 5.2 s** |
| Agent Search over the SOP PDFs, per question (p50) | **0.59 s** from Cloud Run, 0.31 s nearer the index |
| Gemini Live cost per question, from Gemini's own token counts | **$0.012** (about ₹1) |
| Offline tests (no network, no key) | **231 passing** |

About 0.8 s of the time to the first word is Gemini's own end-of-turn silence window. The test voices are Gemini TTS
and the noise is synthetic. The numbers for a native speaker on a real floor are still to be measured (see
[Goals](#goals)).

## Contents

[See it running](#see-it-running) · [Product](#product) · [Architecture](#architecture) · [Quick start](#quick-start) · [Configuration](#configuration) ·
[Demo guide](#demo-guide) · [Quality and tests](#quality-and-tests) · [Safety and privacy](#safety-and-privacy) ·
[Future scope and goals](#future-scope-and-goals) · [Troubleshooting](#troubleshooting) ·
[Onboarding a plant](#onboarding-a-plant) · [Project layout](#project-layout) · [About this entry](#about-this-entry)

## Product

**The scene.** A maintenance technician stands at a pump on a noisy cement-plant floor, hands busy. They speak
Hinglish or Tamil. The SOPs are English PDFs. The real know-how belongs to Ramesh-ji, who retires next year.

| For | What Hunar does |
|---|---|
| **The technician** (the Floor screen) | Push to talk with headphones on. Ask in Hinglish, Hindi, Tamil, Tanglish or English and hear the answer in the same language, with its sources on screen and the senior's own recording. Lock out by saying the lock number. Raise a work order by voice: Hunar reads it back, the technician says "haan". |
| **The senior** (Approvals) | Approve or reject what technicians found, and record each tip in their own voice. Get alerts when something is dangerous or nothing approved answers. |
| **The shift supervisor** (Approvals) | Approve work orders that need it: every trainee order, and high-priority work on A-critical equipment. Acknowledge danger alerts and help requests. |
| **The plant** (Ops) | Work orders and their status, time to the first word and to a cited answer, cited and uncited answers, duplicates caught, corrections and cancellations, supervisor approvals, danger alerts and help requests, role blocks, and cost per answer. |
| **A new plant** (Onboarding) | Six steps at `/onboard`: the plant, its people, its machines (from Excel or CSV) and its SOPs (PDF or Word), with lock-out marks that a senior checks. Hunar creates a Jira project of its own, then the plant goes live at `/p/<plant>/app`. See [Onboarding a plant](#onboarding-a-plant). |

Every row below has been verified live (see [Quality and tests](#quality-and-tests)).

| Area | What happens | Enforced in code |
|---|---|---|
| **Ask** | The technician speaks. Gemini 3.8 Live (Vertex AI, asia-south1 Mumbai) answers in the same language, starting with a short "haan, dekhta hoon" | — |
| **Know** | `research` checks the asset tag and returns SOP steps, seniors' approved tips and **past work orders** in one round trip. `cite` then shows them on screen, and Ramesh-ji's own recording plays | The tag must be in the register. Only approved tips are searchable. Cited ids must have come back from a search |
| **Stay safe** | `get_steps` walks the procedure. `confirm_isolation` records the lock | Steps on a live asset are withheld until the technician says their lock number and that the try-start failed. Before that, searches and citation cards carry the step's number but not its text |
| **Danger stop** | "Burning", "spark", "dhuan", "current laga" and similar words stop the job | Detected in code on the transcript, before the model answers. It alerts the senior and supervisor and tells the model to give a stop order |
| **Beyond the plant's own sources** | When `research` has nothing, `search_manual` searches the equipment makers' manuals (Agent Search, extractive answers with page numbers). Then, as a last resort, `search_web` asks Gemini with Google Search. Hunar says where it came from, cites it, and alerts the senior | Only after `research` for the same question. When no catalogued manual covers the equipment, the web search runs alongside the manual search in the same call, and never twice for one question. Only catalogued manuals for this type of equipment. Hands-on sentences are withheld until lock-out for manuals, and always for the web. Web answers keep only the sentences that Google's grounding ties to a page, and are marked unverified. Citing a manual or web answer alerts the senior, in code |
| **Hand-off** | `escalate_to_senior` when nothing approved answers, or the technician asks for help | It doesn't page twice if a danger alert already went out |
| **Act** | `check_spares`, `draft_work_order`, then a read-back, then `confirm_work_order` | The model must say the asset tag aloud, *then* the technician must say yes (haan, sari, ஆமா…) with no "nahi" or "ruko" |
| **Exceptions** | **Duplicates** are caught (an open order already exists). A **spoken correction** replaces the draft. **Cancel** by voice. **Supervisor approval** for critical work | `force_new` only counts after the technician answered the duplicate warning. Cancel needs the technician's own cancel words |
| **Roles** (from RoleSpace) | Trainee, technician, senior and supervisor ("Speaking as" and "Approving as") | A trainee can't confirm lock-out on A-critical equipment, and all trainee orders go to the supervisor. High-priority work on A-critical equipment goes to the supervisor. Only the senior approves know-how; only the supervisor approves orders |
| **Learn** | `capture_learning` saves the technician's finding with their own clip, for the senior | The quote must match what they said, even across Devanagari and Latin script ("बोल्ट लूज़" = "bolt loose") |
| **Approvals** | Alerts, work orders waiting for the supervisor, and findings waiting for the senior. The senior records their own voice for each tip | A role check on the server (`X-Approver`) and an optional PIN. No tool can approve anything |

## Architecture

![Hunar architecture: the Floor screen streams audio over a WebSocket to the LiveBridge, which holds a Gemini Live session. Every tool call goes through the ToolBox and the code gates, which read the technician's own words from Turn, before anything reaches the Store. The danger stop scans every transcript chunk, raises an alert and sends a safety stop order to the model. Approvals arrive only from the Approvals screen, through the REST API and the role and PIN check. Planned pieces are shown dashed](docs/architecture.svg)

One rule shapes the design: **the model proposes, code proves, a person decides.**
- Gemini Live listens, talks and chooses which tools to call.
- Every tool call passes through code checks before anything is shown, stored or raised.
- Only a person, on the Approvals screen, can approve know-how or a work order. No tool can.

**What each part does:**
- **Browser** (`web/audio.js`, `web/app.js`).
  - An AudioWorklet resamples the mic to 16 kHz PCM and sends 100 ms chunks. Gemini's 24 kHz replies play back as they arrive.
  - "Speaking as" picks the person, and their role holds for the whole session.
  - All three screens poll `/api/state` every 5 seconds.
- **LiveBridge** (`bridge.py`).
  - Holds one Gemini Live session per technician WebSocket, with input and output transcription turned on. The gates read those transcripts.
  - Keeps the session-resumption handle. When Gemini sends GoAway or the stream drops, it reconnects up to 4 times with backoff.
  - Uses sliding-window context compression, so long shifts don't run out of context.
- **ToolBox** (`tools.py`, `prompts.py`).
  - Declares the 14 tools (16 with the manuals and the web search) and builds the system instruction from the plant data and the speaker's role.
  - Keeps this session's state: which assets are isolated and under which lock number, the drafts, and the source ids the searches returned.
- **Turn** (`turn.py`).
  - Keeps what the person said, as text and audio, for each stretch between model turns (the last 6 are kept).
  - Tools use it to check quotes, yes and cancel words, and to cut the speaker's own clip.
- **Store** (`store.py`).
  - `seed/` is never written at runtime. Live state is JSON in `data/`, so the demo can be inspected and reset.
  - On Cloud Run, `persist.py` keeps `data/` across redeploys. It restores the folder from a Cloud Storage volume at
    start, then copies changes back every 5 seconds in the background, so a voice turn never waits on Cloud Storage.
  - `events.jsonl` feeds the Ops numbers.
- **Search** (`agent_search.py`).
  - The SOPs live as PDFs in Cloud Storage (`gs://hunar-docs-<project number>/sops/`). An **Agent Search** data store
    indexes them with the layout parser in 100-token chunks.
  - `research` and `search_sop` ask Agent Search for the best chunks and map each one back to its SOP step ids. Agent
    Search picks the SOPs; within them, the steps that share the most words with the question come first.
  - Chunk text never reaches the model. Ids go through the same step view as before, so isolation steps stay
    withheld. Documents Hunar doesn't know are dropped.
  - If Agent Search is slow (2.5 s timeout) or returns nothing usable, the old word overlap answers instead, and
    `search_fallback` is logged.
  - Approved tips and past work orders are searched locally.
  - `scripts/sync_sops.py` renders, uploads, indexes and smoke-tests the SOPs.
- **Makers' manuals** (`manuals.py`). Public OEM manuals and industry guides live in the same bucket under
  `reference/`, indexed by a separate Agent Search store (`hunar-reference`: digital parser, no per-page charge) behind
  an Enterprise-tier app (`hunar-reference-search`) for verbatim answers with page numbers.
  - `seed/manuals.json` lists the documents Hunar may quote and the equipment each covers. Anything else in the index
    is dropped, and so is a manual for other equipment (the submersible-pump manual never answers for P-101).
  - Before the asset is isolated, every sentence about hands-on work (remove, tighten, align, grease…) is withheld,
    the same rule as SOP isolation steps.
  - `scripts/sync_reference.py` uploads `data/original/all/`, builds the index and runs a labelled retrieval test.
- **Web search, last resort** (`websearch.py`). Gemini Flash with Grounding with Google Search.
  - `search_manual` starts it alongside the manual search. If no catalogued manual covers the equipment (the
    compressor and the conveyor), its answer comes back in the same call, one model round trip sooner. Otherwise it's
    dropped, and `search_web` runs it only if no manual page answers. The second time for a question, it returns the
    first answer.
  - Only the equipment type and the problem go to Google: never the plant, a tag or a person.
  - Only sentences that grounding ties to a page are kept, at most four. Hands-on advice is always withheld, even
    after lock-out. Answers are labelled unverified, and the senior is alerted.
  - About one call in six stalls on Google's side, so a call still running after 4.5 s gets a hedged twin. The first
    good answer wins, and after 10 s Hunar escalates instead.
  - Google's search suggestions are shown with the answer, as Grounding with Google Search requires.
- **Fallback chains don't stall.** Seen live: Hunar ran `research` and `search_manual`, then said "Sari, paakren" and
  stopped.
  - Code now treats a question that was searched but not answered or escalated as still open.
  - If Hunar goes quiet or only says it's checking, the bridge tells it the next step: the next search, or cite, or
    the senior.
  - This happens once per stage, never while a tool is running, and only if no real progress follows. A breath of
    audio doesn't count as progress.
- **Agent activity** (`web/activity.js`). Under the mic on the Floor, every step appears as it happens. Each tool call
  shows when Gemini makes it (`tool_start`) and then what came back:
  - the Agent Search chunks behind an answer, and the SOP steps they map to (lock-out text stays hidden);
  - manual pages, web queries and sources;
  - each code check that passed or refused;
  - the Jira issue.
- **Hunar Approvals for Gemini Enterprise** (`a2a.py`). An A2A v0.3 agent on the same service (`/a2a`).
  - The senior or supervisor asks it what is waiting, in the Gemini Enterprise app. Each pending finding, routed
    work order or open alert comes back as an **A2UI approval card**: v0.8 by default, v1.0 when the client offers it.
  - A click comes back as a `userAction` and runs the same role check and store code as the Approvals screen.
  - Tested live in the Gemini Enterprise app on 2026-12-02: the supervisor asked what was waiting, got the cards,
    approved MNT-1003 (it became Jira MNT-6 a second later) and rejected MNT-1001 (it never reached Jira).
  - Callers must present Gemini Enterprise's Google-signed ID token.
  - On Cloud Run, Gemini Enterprise calls a private relay, `hunar-a2a` (`relay.py`), not Hunar directly. A public
    Cloud Run service receives the ID token with its signature removed, and forged tokens get through too, so Hunar
    can't check the token itself. Only Gemini Enterprise's service agent may invoke the relay, and Cloud Run checks
    its token. The relay forwards the call to Hunar's `/a2a` with a shared key (`HUNAR_A2A_RELAY_KEY`, from Secret
    Manager).
  - `/approvals-preview` draws the same cards with a small A2UI renderer.

Built with FastAPI and WebSockets, the `google-genai` SDK, NumPy for audio, JSON files for state, and plain HTML, CSS and
JavaScript (no build step).

### One spoken question, end to end

```mermaid
sequenceDiagram
  autonumber
  actor T as Technician
  participant B as Browser (Floor)
  participant LB as LiveBridge
  participant G as Gemini Live
  participant TB as ToolBox + gates
  participant S as Store

  T->>B: "P-101 restart ke baad vibration aa gaya"
  B->>LB: mic audio, 16 kHz PCM over WebSocket
  LB->>G: realtime audio input
  G-->>LB: input transcription
  LB->>TB: on_heard(transcript)
  Note over TB: Danger word? Raise an alert and send the model a SAFETY stop order
  G-->>LB: "Haan, dekhta hoon" (first word, timed)
  LB-->>B: reply audio, 24 kHz PCM
  G->>LB: tool call research(P-101, vibration after restart)
  LB->>TB: handle(research)
  TB->>S: asset, SOP steps, approved tips, past work orders
  LB-->>G: tool response with source ids
  G->>LB: tool call cite(source ids)
  LB->>TB: handle(cite)
  Note over TB: Every id must have come back from a search in this session
  LB-->>B: citation cards on screen
  G-->>LB: cited answer audio (time to cited answer)
  LB-->>B: audio and transcript
  B->>T: the answer, then the senior's own recording
  G-->>LB: turn complete
  LB->>TB: on_turn_complete (read-back spoken? uncited answer?)
```

### Where each rule is enforced

| Rule | Code | What it stops |
|---|---|---|
| The asset tag is real | `gates.find_asset` | Any tool call on a tag that isn't in the register. The model is told to ask again |
| Answers cite real sources | `gates.check_sources`, in `cite` | Ids that no search returned in this session |
| Only approved know-how | `store.approved()`, in `search_know_how` | Pending or rejected tips never reach the model |
| Lock-out before live steps | `gates.confirms_isolation` and `roles.can_isolate`, in `confirm_isolation`; the withheld step text in `research`, `search_sop`, `cite` and `get_steps` | The text of steps marked for isolation, spoken or on screen, until the technician says, as done, "lock" with their lock number and that the try-start failed, in their last two utterances. A question, "not yet", the machine's own number, a number that only contains the lock number, or words that already confirmed another lock-out don't count. `get_steps` also refuses an SOP written for a different machine |
| Read-back, then yes | `gates.read_back_spoken` when a turn completes, then `gates.is_yes`, in `confirm_work_order` | An order the technician didn't hear read back and agree to |
| No duplicates | `store.open_orders`, in `draft_work_order` | A second open order on the same asset, unless the technician answered the warning |
| Cancel in their own words | `gates.says_cancel`, in `cancel_work_order` | Cancelling without the technician's own cancel words |
| The quote is real | `gates.check_quote`, in `capture_learning` | Findings the technician never said. The check works across Devanagari and Latin script |
| Danger stop | `gates.danger_words`, in `ToolBox.on_heard` | Runs on every transcript chunk, before the model answers |
| Plant sources first | `ToolBox._first`, in `search_manual` and `search_web` | A manual or web search before `research` ran for the same question; a separate web search before the manuals |
| The senior hears about outside answers | `ToolBox._alert_outside`, in `cite` | An answer from a maker's manual or the web that the senior never learns about. Citing one raises a help alert once per question, whatever the model does next (seen live: it cited the web and didn't escalate) |
| No half-finished questions | `ToolBox.stalled` and `after_tools`, then `LiveBridge._nudge_later` | A searched question left with no answer and no escalation because the model went quiet |
| Only approved manuals, for this equipment | `seed/manuals.json` and `manuals.applies`, in `search_manual` | Documents outside the catalogue, and a manual for a different type of machine |
| No hands-on steps from manuals or the web | `manuals.redact` (`HANDS_ON`, `WEB_HANDS_ON`), in `search_manual`, `search_web` and `cite` | Manual sentences about hands-on work before lock-out. Hands-on advice from the web, ever (including bypassing a protection) |
| Web answers are sourced | the grounding supports, in `websearch.WebSearch` | Sentences no web page backs, which Gemini may add from memory |
| Role limits | `roles.can_isolate`, `roles.order_route` | Trainee lock-out on A-critical equipment. Sends orders that need it to the supervisor |
| Only people approve | `roles.can_approve` and `APPROVER_PIN`, in `app.py` | Approval calls without the right role in `X-Approver` (and the PIN, when one is set) |

### Work order lifecycle

```mermaid
stateDiagram-v2
  [*] --> draft: draft_work_order
  draft --> superseded: technician corrects it (new draft, same asset)
  draft --> raised: confirm_work_order after the read-back and a yes
  draft --> pending_approval: same, but routed to the supervisor
  pending_approval --> raised: supervisor approves
  pending_approval --> rejected: supervisor rejects
  draft --> cancelled: cancel_work_order
  pending_approval --> cancelled: cancel_work_order
  raised --> cancelled: cancel_work_order
```

Know-how is simpler. A technician's finding starts as `pending`, and only the senior can make it `approved`
(optionally editing the text) or `rejected`. The seed tips start approved.

### API

| Method and path | What it does |
|---|---|
| `GET /` | The product page |
| `GET /app` | The app: Floor, Approvals and Ops (`/app#floor`, `/app#senior`, `/app#ops`). `?embed=floor` or `?embed=phone` is the trimmed view the demo frames, and `?theme=dark` pins the colours |
| `GET /demo` | The demo view: the Floor and Approvals side by side, with a step-by-step guide |
| `WS /ws/technician?user=<person id>` | One technician's voice session (messages below) |
| `GET /api/health` | The model, the region and which kind of auth is in use |
| `GET /api/state` | Plant, assets, SOPs, know-how, work orders, alerts, people, history and metrics |
| `POST /api/know-how/{id}/approve` and `/reject` | The senior decides on a finding (`X-Approver`, optional `X-Approver-Pin`) |
| `POST /api/know-how/{id}/clip` | The senior's own recording for a tip: 16-bit PCM WAV, 1–30 s of speech, under 2 MB |
| `POST /api/work-orders/{id}/approve` and `/reject` | The supervisor decides on a routed order |
| `POST /api/alerts/{id}/ack` | The senior or supervisor acknowledges an alert |
| `POST /api/jira/retry` | Send again every raised order Jira has not taken yet (404 when Jira is not configured) |
| `GET /api/clips/{name}` | A recorded clip |
| `POST /api/reset` | Reset the demo data (when `HUNAR_ALLOW_RESET=1`) |
| `GET /.well-known/agent-card.json` | Hunar Approvals' A2A agent card (when `HUNAR_A2A_URL` is set) |
| `POST /a2a` | A2A v0.3 JSON-RPC (`message/send`, `message/stream`) from the Gemini Enterprise app: A2UI approval cards in, button clicks back. Needs Gemini Enterprise's Google ID token |
| `GET /approvals-preview` | The same approval cards drawn by a small A2UI v0.8 renderer. It asks "What's waiting for me?" on open, and shows a sample card when nothing is waiting |
| `POST /api/a2a/preview` | The preview page's A2A turn (`X-Approver`). Reading what waits needs no PIN, as on Approvals; a button press needs `X-Approver-Pin` when one is set |
| `GET /api/a2a/sample` | One finding card from the real A2UI renderer, from a finding that is not saved (its buttons change nothing) |
| `GET /proof` | Live proof: Agent Search, Jira and the Gemini Enterprise cards, called as the page opens |
| `GET /api/search/try?q=&asset=` | One live Agent Search, as `research` runs it: the chunks and the SOP steps they map to, with lock-out step text withheld. At most 20 a minute, repeats cached for 5 minutes, and not counted as voice searches |
| `GET /api/jira/issues` | The Hunar issues in the Jira project, read back from Jira Cloud (refreshed at most every 20 s) |
| `GET /onboard` | The onboarding wizard for a new plant (see [Onboarding a plant](#onboarding-a-plant)) |
| `GET /api/onboard/config` | Whether a PIN is needed, whether Jira is connected, the languages, the roles and the ways to show isolation |
| `GET`, `POST /api/onboard` | The plants on this server; start one (`{"plant": name}`) |
| `GET`, `DELETE /api/onboard/{plant}` | One plant, with its readiness checks; remove a draft |
| `PUT /api/onboard/{plant}/profile`, `/people`, `/equipment` | Save a step |
| `POST /api/onboard/{plant}/equipment/import?name=` | Read an equipment list (.xlsx or .csv, as the body). Nothing is saved |
| `POST /api/onboard/{plant}/docs?name=&kind=sop` (or `manual`) | Upload a document (the body). An SOP comes back read, with its suggested lock-out marks |
| `PATCH`, `DELETE /api/onboard/{plant}/docs/{id}` | Change an SOP's machine or marks, or record a senior's check (`{"review": person id}`); remove it |
| `GET /api/onboard/{plant}/jira/check?key=` | Is this key free on the Jira site? Read-only |
| `POST /api/onboard/{plant}/jira` | `{"mode": "create"}` (with `key` and `name`), `existing`, `skip` or `reset` |
| `POST /api/onboard/{plant}/live` | Go live, or publish changes to a live plant |
| `/p/{plant}/app`, `/p/{plant}/api/…`, `WS /p/{plant}/ws/technician` | A live plant's own app, API and voice session: the same routes as the sample plant's |

**WebSocket messages:**

| Direction | `t` | Payload |
|---|---|---|
| Browser → server | `a` | Base64 PCM chunk, 16 kHz mono |
| | `v` | Base64 JPEG camera frame |
| | `text` | Typed text (up to 2000 characters) |
| | `stop` | End the session |
| Server → browser | `status` | `connected`, `reconnecting` or `failed` |
| | `audio` | Base64 PCM, 24 kHz |
| | `in`, `out` | Transcripts of the technician and of Hunar |
| | `latency`, `grounded_latency` | Milliseconds to the first word, and to the cited answer |
| | `tool` | Every tool call with its arguments and result |
| | `citation`, `loto`, `work_order`, `duplicate`, `learning`, `escalated`, `danger`, `permission`, `uncited` | Screen events from the tools and gates |
| | `interrupted`, `turn_end`, `error` | Playback and turn control |

## Quick start

You need **Python 3.12** and a Google Cloud project with **Vertex AI** enabled. There is no API key in the repo: by
default Hunar uses Application Default Credentials.

```bash
cd ~/hackathons/hunar
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
gcloud auth application-default login      # once
.venv/bin/uvicorn --factory hunar.app:create --port 8400
```

Open <http://localhost:8400> for the product page, or <http://localhost:8400/app> for the app. Wear headphones.

The browser only gives a web page the microphone on `localhost` or HTTPS. To use the app from your laptop while it runs
on a VM, tunnel the port: `ssh -L 8400:localhost:8400 <vm>`.

**Deploy.** The `Dockerfile` serves the app on `$PORT` (8080), ready for Cloud Run. The service account needs
`roles/aiplatform.user`, and `APPROVER_PIN` should be set.

To keep work orders, tips, clips and onboarded plants across redeploys, mount a private bucket and point
`HUNAR_STATE_MIRROR` at it. The service account needs `roles/storage.objectUser` on that bucket.

```bash
gcloud storage buckets create gs://hunar-state-<project number> --location asia-south1 \
  --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=0
gcloud run deploy hunar --source . --region asia-south1 --execution-environment gen2 --max-instances 1 \
  --add-volume name=state,type=cloud-storage,bucket=hunar-state-<project number> \
  --add-volume-mount volume=state,mount-path=/mnt/state --update-env-vars HUNAR_STATE_MIRROR=/mnt/state
```

Keep `--max-instances 1`, and don't send traffic to a second tagged revision with the mirror on: each running copy
writes to the same bucket.

**Gemini Enterprise on Cloud Run.** Deploy the private relay from the same image. Only the Gemini Enterprise service
agent may invoke it. Point Hunar's agent card at the relay, then register the agent:

```bash
printf '%s' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" | \
  gcloud secrets create hunar-a2a-relay-key --data-file=-       # readable by both services' accounts
gcloud run deploy hunar-a2a --image <hunar's image> --region asia-south1 --no-allow-unauthenticated \
  --service-account <an account with no roles> \
  --command uvicorn --args=--factory,hunar.relay:create,--host,0.0.0.0,--port,8080 \
  --set-env-vars HUNAR_A2A_RELAY_TO=https://<hunar URL>/a2a --set-secrets HUNAR_A2A_RELAY_KEY=hunar-a2a-relay-key:latest \
  --add-custom-audiences https://<relay URL>/a2a
gcloud run services add-iam-policy-binding hunar-a2a --region asia-south1 --role roles/run.invoker \
  --member serviceAccount:service-<project number>@gcp-sa-discoveryengine.iam.gserviceaccount.com
gcloud run services update hunar --region asia-south1 \
  --update-env-vars HUNAR_A2A_URL=https://<relay URL>/a2a,HUNAR_PUBLIC_URL=https://<hunar URL> \
  --update-secrets HUNAR_A2A_RELAY_KEY=hunar-a2a-relay-key:latest
.venv/bin/python scripts/register_gemini_enterprise.py --app <app id> --url https://<relay URL>/a2a \
  --card-url https://<hunar URL>/.well-known/agent-card.json
```

## Configuration

Settings come from the environment, or from a `.env` file in the repo root. Git ignores `.env`, and `.env.example`
lists the settings. Nothing is required when Application Default Credentials are set up.

| Variable | Default | What it does |
|---|---|---|
| `GOOGLE_CLOUD_PROJECT` | taken from ADC | The Vertex AI project |
| `LIVE_LOCATION` | `asia-south1` | The Gemini Live region (`asia-south1` or `us-central1`) |
| `LIVE_MODEL` | `gemini-3.8-live` | The Live model |
| `LIVE_VOICE` | the model's default | A prebuilt voice name |
| `GEMINI_API_KEY` | unset | Use the Gemini API (AI Studio key) instead of Vertex AI |
| `APPROVER_PIN` | unset | A PIN that every approval call must carry. Set it before the app is reachable beyond localhost |
| `HUNAR_ALLOW_RESET` | `1` | Allow Ops → Reset |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` | unset | Jira Cloud work orders: with all four set, a raised order becomes a Task in that project (see [Jira work orders](#jira-work-orders)). Keep them in `.env`, never in the repo |
| `HUNAR_DATA` | `data/` | Where runtime state goes |
| `HUNAR_SEED` | `seed/` | Where the plant data is read from |
| `VAD_THRESHOLD` | `0.015` | The lowest loudness that counts as speech when timing replies. Speech must also stand out from the floor's own level. Gemini's own voice-activity end is used first when it arrives |
| `AGENT_SEARCH_ENGINE` | unset | The Agent Search app to search SOPs in (`hunar-search`, from `scripts/sync_sops.py`). Unset means local word overlap |
| `AGENT_SEARCH_LOCATION`, `AGENT_SEARCH_TIMEOUT` | `global`, `2.5` | Where the Agent Search app lives, and how long a voice turn waits for it before falling back |
| `HUNAR_DOCS_BUCKET` | `hunar-docs-<project number>` | The Cloud Storage bucket for the SOP documents (and the makers' manuals, under `reference/`) |
| `MANUAL_SEARCH_ENGINE` | unset | The Agent Search app over the makers' manuals (`hunar-reference-search`, from `scripts/sync_reference.py`). Turns on `search_manual` |
| `MANUAL_SEARCH_TIMEOUT` | `4.0` | How long `search_manual` waits before telling the model to escalate |
| `WEB_SEARCH` | `0` | `1` turns on `search_web`: Gemini with Grounding with Google Search, the last resort |
| `WEB_SEARCH_MODEL` | `FLASH_MODEL` (`gemini-3.8-flash`) | The model that runs the grounded search |
| `WEB_SEARCH_TIMEOUT`, `WEB_SEARCH_HEDGE` | `10.0`, `4.5` | When the web search gives up, and when a still-running call gets a hedged twin |
| `HUNAR_A2A_URL` | unset | The `/a2a` URL that Gemini Enterprise calls: the relay's on Cloud Run, this service's elsewhere. Turns on Hunar Approvals for Gemini Enterprise, and is the ID token's expected audience |
| `HUNAR_A2A_RELAY_KEY` | unset | The shared key from the private relay (`hunar-a2a`). A call that carries it needs no ID token; a wrong key is refused. The relay itself reads `HUNAR_A2A_RELAY_TO` (this service's `/a2a`) and the same key |
| `HUNAR_PUBLIC_URL` | the `HUNAR_A2A_URL` base | This service's own public URL, for links on the cards (the senior's recording). Set it when `HUNAR_A2A_URL` is the relay's, which viewers can't open |
| `HUNAR_A2A_CALLERS` | unset (every call refused) | Allowed caller emails: `service-<project number>@gcp-sa-discoveryengine.iam.gserviceaccount.com`. Required, because any Google account can mint an ID token for any audience |
| `HUNAR_A2A_AS` | `ramesh` | Who approves on the cards when Gemini Enterprise doesn't pass the user's own OAuth token |
| `HUNAR_A2A_PEOPLE` | unset | `email=person id` pairs, used when it does |
| `HUNAR_A2A_AUTH` | `google` | `none` skips the ID-token check (local only) |
| `GEMINI_ENTERPRISE_APP` | unset | The Gemini Enterprise app Hunar Approvals is registered in. `/proof` and the home page say so once it is set |
| `ADMIN_PIN` | unset (`APPROVER_PIN` is used) | The PIN every onboarding call must carry (`X-Admin-Pin`). Set one before the server is public: onboarding creates projects on the Jira site |
| `HUNAR_ONBOARDING` | `1` | `0` turns off `/onboard`. Plants that are already live keep running |
| `HUNAR_STATE_MIRROR` | unset (off) | A folder that keeps `data/` across restarts: restored from at start, copied back to in the background. On Cloud Run, a Cloud Storage volume (`/mnt/state`). If the folder is missing, it stays off and logs an error |
| `HUNAR_STATE_SYNC` | `5` | Seconds between copies to the mirror. A last copy runs at shutdown |

## Demo guide

| Open | For |
|---|---|
| `/` | The product page: Hunar in one minute, one night shift, the gates, the comparison and the architecture |
| `/demo` | The demo view: the Floor and Approvals side by side, with a guide that walks through the script one step at a time |
| `/proof` | Live proof for judges: a live Agent Search, the Jira issues, and the approval cards for Gemini Enterprise |
| `/app#floor` | The technician's Floor screen |
| `/app#senior` | Approvals, for the senior and the supervisor |
| `/app#ops` | Work orders and the plant's numbers |

1. **Ask.** On the Floor, pick **Arjun · Technician** under "Speaking as", press **Start shift** and say *"P-101
   restart ke baad achanak vibration aa gaya, pehle kya check karun?"* The sources appear on screen, and Ramesh-ji's
   recording plays after the answer. Under the mic, **Agent activity** shows each step: the Agent Search chunks, the
   SOP steps they map to, the steps held back until lock-out, and the code check on the sources.
2. **Lock out.** Say *"Steps batao."* Hunar asks you to isolate first. Say *"Lock 47 laga diya, try-start nahi
   chala."* The isolation steps unlock.
3. **Raise a work order.** Ask for the spacer element and a work order with high priority. Hunar reads it back; say
   *"Haan, bana do."* High priority on A-critical P-101 sends it to Meena for approval.
4. **Teach.** Say what you found: *"Spacer ghisa hua tha, bolt loose the."* It waits on the Approvals screen.
5. **Approve.** On Approvals, as **Ramesh-ji**, approve the finding and press **Record my voice**. As **Meena**,
   approve the work order.
6. **Ask what isn't written down.** Say *"P-101 ko ek ghante mein kitni baar start kar sakte hain?"* No SOP says, so
   Agent activity shows Hunar searching the makers' manuals and finding a Flowserve page. Then say *"C-301 se air line
   mein oil aa raha hai, kya wajah ho sakti hai?"* No SOP or manual covers it, so Hunar searches the web with Google
   Search. It says the answer is unverified and alerts Ramesh-ji.
7. **Hit the limits.** Speak as **Ravi · Trainee** and try to lock out P-101: it is refused. Say *"dhuan aa raha
   hai"*: the job stops and an alert goes out.
8. **Read the numbers** on Ops, then press **Reset** to start again.

**Before the demo:**
- Replace the people in `seed/people.json` and `seed/plant.json` with real ones.
- The senior records their own voice for each tip under Approvals → "Record my voice".
- Reset the demo data (Ops → Reset).

### Jira work orders

With the four `JIRA_*` settings in `.env`, every work order Hunar raises becomes a Task in Jira Cloud ([hunar/jira.py](hunar/jira.py)).

- **Only after the gates.** The issue is created when the order is raised: after the spoken read-back and the
  technician's yes, and after the supervisor's approval when the order needed one. Drafts, orders waiting for approval
  and rejected orders never reach Jira.
- **What the issue holds.** The summary is the asset and the problem. The description has the action, the parts, the
  priority, the lock number, who asked and who approved, the read-back and Hunar's own reference. Priority maps to
  Jira's High, Medium or Low, and the labels are `hunar` and the asset tag. Once the issue exists, the order's key
  becomes the Jira key, so Hunar says the real number.
- **Cancel.** Cancelling a raised order by voice comments on the issue and moves it to Done.
- **Jira down.** The voice turn never waits more than 5 seconds. The order stays raised in Hunar, shows "not in Jira
  yet", and is sent again at the next startup or from Ops → Send again.
- **Setup.** A Jira Cloud site, a company-managed project (key `MNT` here, matching the work-order prefix) and an API
  token from id.atlassian.com. The tests use a fake Jira and blank these settings, so they never create real issues.

## Quality and tests

| Command | What it checks | Last result |
|---|---|---|
| `.venv/bin/python -m pytest -q` | 231 offline tests: the Gemini Enterprise relay (its key, forwarding, a signature-stripped token alone refused, card links on Hunar's own URL, the summary's counts), the state mirror (restored at start, changes copied back, half-written files skipped, removals, the last copy at shutdown), the makers' manuals (catalogue and equipment filter, hands-on sentences withheld until lock-out, plant sources first), the web search (grounded sentences only, hands-on advice never passed on, nothing about the plant sent, hedged slow calls), the live proof endpoints (Jira read-back, the live search withholding lock-out text, cards readable without the PIN but not clickable), Agent Search chunk-to-step mapping and fallback, the A2A approvals agent and its A2UI cards, the caller check, timing, the eval scorer, and: tags, Hindi and Tamil digits, yes and no, danger and cancel words, cross-script quotes, roles, the LOTO gate (questions, "not yet", the machine's own number, reused words, the last two utterances, "the try-start failed" in English, and a plant's lock, permit or key number, Tamil words included), "isolate first" in the plant's own words only when the question is about a withheld step, isolation steps withheld from searches and citation cards, the citation gate, history, duplicates and `force_new`, corrections, cancel, supervisor routing and approval, trainee limits, the danger alert (once per utterance), escalation, time to a grounded answer, clip upload, reset, the pages are served, Jira work orders against a fake Jira; and onboarding a plant: SOPs read from PDF, Word and Markdown, the suggested lock-out marks against all 11 sample SOPs, equipment from Excel and CSV, people and roles, the senior's check, a Jira project against a fake Jira, the readiness checks, go-live, the plant's own app and lock-out gate, a restart, the admin PIN | pass (2026-12-02) |
| `.venv/bin/python scripts/eval_heldout.py --base <url> --set heldout_v2.jsonl` | 30 frozen held-out spoken questions over pump-house noise, scored in code: cited source, lock-out leaks, escalation, re-ask, danger stop, latency, cost ([eval/README.md](eval/README.md)) | **26/30** held out (2026-12-01); **30/30** on the fixed build (2026-12-02, a re-run, not held out); 0 lock-out leaks, Cloud Run |
| `.venv/bin/python scripts/live_e2e.py --noise 0.03` | Real Gemini Live, Hinglish over pump noise. Ask (cites SOP + tip + past order), steps, LOTO with lock 47, spares, work order read-back, "haan", learning captured, duplicate caught, danger stop. Then a trainee session blocked from LOTO on P-101 | **PASS** (2026-11-23, before the lock-out changes of 11-27). First word about 1.9 s (p50). A cited answer took 2.5–4.2 s across runs |
| `.venv/bin/python scripts/eval_heldout.py --local --set heldout_v2.jsonl --ids V01,V02,V21,V22,V23,V24` | With the makers' manuals and the web search on: the four "no approved answer" questions (they now go through the manuals and the web before escalating) and two grounded ones | **6/6, 0 lock-out leaks** (2026-12-02, [eval/results/20261202-0050-manuals-web-final5.md](eval/results/20261202-0050-manuals-web-final5.md)). The runs before it found the stalls fixed above; all are kept in `eval/results/` |
| `.venv/bin/python scripts/onboard_check.py` | The onboarding wizard in headless Chromium, offline (a fake Jira, a fake Gemini Live): all six steps with a CSV register and a PDF SOP in a plant's own layout, the senior's checks, the Jira project, go-live, the plant's own Floor, the sample plant's `/app` unchanged, no console errors, and no sideways scrolling at 390 px | **PASS** (2026-12-02) |
| `.venv/bin/python scripts/browser_check.py --noise 0.03` | The real UI in headless Chromium, with a fake mic playing the whole script | **PASS** (2026-11-23, before the lock-out changes of 11-27) |

The offline tests run the real bridge against `tests/fakes.py`, a scripted stand-in for Gemini Live passed in through
`create(live_client=...)`.

The test voices are Gemini TTS, for testing only. **The demo needs a native Hindi or Tamil speaker:** Indian judges
will hear fake Hinglish at once.

**Known live behaviour:**
- Until 2026-11-27 the model sometimes answered "steps batao" from SOP steps a search had already returned,
  instead of calling `get_steps`. Searches and citation cards no longer carry the text of steps that need
  isolation, so this can't give away an isolation step any more. Not yet re-checked live.
- The acknowledgement before tools isn't always spoken first.
- A question that falls through to the web takes 7–13 s to a spoken answer: `research`, the manuals, then about
  5 s of Google Search (10 s at most). Agent activity shows each step while it runs.

## Safety and privacy

- **The model can't approve or bypass.** Every action that matters passes a check written in code (see
  [Where each rule is enforced](#where-each-rule-is-enforced)). Approvals only come from people, on the Approvals screen.
- **No key in the repo.** Vertex AI uses Application Default Credentials. A Gemini API key, if you use one, goes in
  `.env`, which git ignores.
- **Lock the approvals.** Set `APPROVER_PIN` before the app is reachable beyond localhost. Each approval is also checked
  against the approver's role. Onboarding needs `ADMIN_PIN` (or `APPROVER_PIN`) too.
- **A senior signs off every new SOP.** Hunar only suggests which steps need lock-out. A plant can't go live until a
  senior has confirmed the marks on each SOP.
- **Real voices only.** The senior records each tip in their own voice. Hunar never clones a voice. Clips stay in
  `data/clips/`.
- **Sample data.** The plant and the people are made up; the names are placeholders.
- **It supports the plant's safety procedures and never replaces them.** Lock-out still happens at the MCC, with the
  technician's own lock.

## Future scope and goals

### Next: Dec 1–6

Ranked by points per hour (details in [docs/PLAN.md](docs/PLAN.md)):

1. **Agent Search over the SOPs.** The SOP files go in a Cloud Storage bucket connected to an Agent Search (Vertex AI
   Search) data store, and `search_sop` calls it instead of the local word overlap. The `#step` ids stay, so the
   citation gate still works.
2. **An ADK agent on Agent Runtime, with Sessions and Memory Bank.** Memory Bank holds each technician's context, such
   as "Arjun worked on P-101 yesterday". The Live front end stays this app.
3. **Approvals inside the Gemini Enterprise app.** The senior approves captured learnings there, as an approval card
   or a Workflow Builder step.
4. **Model Armor** on the tool inputs and outputs.
5. **Evaluation.** 30 held-out questions in Hinglish and Tamil, with the answer key written first.
6. **Deploy** to Cloud Run in asia-south1, with `APPROVER_PIN`, a spend cap and rate limits.

### Later

- **More Indian languages** (Marathi, Telugu, Kannada, Bengali and more), each tested with native speakers.
- **The plant's own maintenance system (CMMS)** for work orders, not just Jira.
- **Vision on the floor.** The camera already sends a frame a second; next it reads nameplates, gauges and tags.
- **Rugged hands-free headsets** with push-to-talk that works with gloves on.
- **Know-how across plants.** Tips shared across a company's plants, each senior approving their own.
- **Shift hand-over summaries** for the supervisor: what was found, what is still open, what needs approval.
- **Works with a weak network.** SOP steps and approved tips cached on the device, so lock-out guidance never waits on
  the network.

### Goals

Targets for the pilot. Each one is reported as it comes out, not assumed.

| Goal | Target | How it is measured |
|---|---|---|
| Lock-out bypasses | **0** | `steps_blocked` and `isolation_confirmed` events: no isolation step is ever given before a confirmed lock |
| Plant answers with a source | **100%** | Cited and uncited answers on the Ops screen |
| Time to the first word | **under 2 s** | From the end of the question, on a noisy floor, with a native speaker |
| Correct answers on held-out questions | **reported as measured** | 30 questions in Hinglish and Tamil: correct citation, correct refusal when nothing is approved |
| Fault to work order | **faster than walking to a terminal** | Timed on the day, both ways |
| Cost per answer | **reported as measured** | From Live audio pricing and the usage log |

## Troubleshooting

| You see | Do this |
|---|---|
| "Gemini Live · offline" or `failed` on the Floor | Run `gcloud auth application-default login`, then check that `/api/health` shows `"project_set": true` |
| The browser doesn't ask for the microphone | Open the app on `localhost` or HTTPS. From a laptop, tunnel the port (see [Quick start](#quick-start)) |
| No sound | Wear headphones and check the volume. Sound starts only after you press **Start shift** |
| `senior PIN required` | `APPROVER_PIN` is set. Enter the PIN when the Approvals screen asks |
| `say who is approving` | Pick a person under "Approving as" on the Approvals screen |
| `a technician cannot approve this` | Approve as the senior (know-how) or the supervisor (work orders and alerts) |
| `reset disabled` | Set `HUNAR_ALLOW_RESET=1` |

## Onboarding a plant

`/onboard` brings a new plant onto Hunar in six steps. Each step saves on its own. Nothing reaches the floor until
the plant goes live, and it can't go live until every required check passes.

| Step | The plant gives | Hunar does |
|---|---|---|
| **1. Plant** | Its name, site and industry, the languages on the floor, a work-order key such as `KTP`, and how a technician shows a machine is isolated: a personal lock, a permit to work or a trapped key, with or without a try-start | Numbers its work orders `KTP-1001` and up, and uses the same key for its Jira project. Asks for that lock, permit or key number before any lock-out step |
| **2. People** | The technicians and trainees, the senior and the supervisor | Applies each role's limits, as for the sample plant. Go-live needs a senior, a supervisor, and a technician or trainee |
| **3. Equipment** | The register, typed in or imported from Excel (.xlsx) or CSV, with the plant's own column headings (`Equipment No`, `Description`, `ABC Class`…) | Keeps only tags Hunar can hear reliably (1 to 3 letters and up to 4 digits, the same `gates.canonical_tag` the voice gates use), and lists each skipped line with the reason |
| **4. SOPs** | One procedure per file: an exported PDF (not a scan), Word, Markdown or text. Makers' manuals as PDF | Reads the document number, the title, the machine and the numbered steps. Purpose and Scope sections, `4.1`-style numbering and lines wrapped by the PDF are handled. Then it suggests the isolation step and the lock-out steps. **A senior confirms every SOP's marks**. Changing a mark, or the machine the SOP applies to, clears that check |
| **5. Jira** | Nothing: Hunar's Jira account does the work | Creates a company-managed Kanban project with the plant's key, led by that account. Or it connects an existing project (one with the Task issue type), or skips Jira for now |
| **6. Go live** | — | Runs the readiness checks, writes the plant's seed folder in the same format as `seed/`, and starts the plant's own copy of the app at `/p/<plant>/app` |

- **The plant's own app.** A live plant runs `hunar.app.create` again, mounted at `/p/<plant>/`. It has its own Store
  over `data/plants/<plant>/seed/` and `state/`, and its own Jira project. The tools, gates, roles and screens are the
  same as the sample plant's. The sample plant at `/app` is untouched, and `web/app.js` sends every call to the plant
  it was opened from. Publishing changes later re-reads the seed and keeps the plant's work orders, findings and
  numbers. Live plants come back when the server restarts.
- **Suggested lock-out marks** (`onboarding.suggest_marks`).
  - The first step that isolates the machine is marked (isolate, lock-out, apply your lock, zero energy, try-start).
  - Every step after it is marked as needing lock-out, until a step gives the machine back (remove your lock,
    restart, raise a work order).
  - The plant's lock-out procedure itself is never withheld.
  - With their marks removed, the 11 sample SOPs get every mark back. That is tested on the Markdown and on the PDFs
    that `scripts/sync_sops.py` renders.
  - It is still only a suggestion, so go-live waits for a senior.
- **Isolation proof** (`gates.ISOLATION_METHODS`, `plant.json` → `isolation`). How to isolate each machine always
  comes from the plant's own `[ISOLATE]` steps: Hunar reads that step out when someone asks for hands-on work. What
  the plant chooses is only what the technician says once it is done. The options are their lock number, their permit
  number or their key number, and the plant decides whether a failed try-start is also needed. The lock-out gate
  listens for that word in English, Hindi and Tamil. The prompt, the `confirm_isolation` tool and the Floor cards use
  it too. A plant set up before this was a choice, the sample plant included, uses a personal lock and a try-start.
- **Readiness.**
  - Required: the plant details, the three roles, at least one machine, SOPs with steps that apply to known machines,
    every SOP's marks confirmed by a senior, and a Jira decision.
  - Recommended: an isolation step for every A-critical machine, and the plant's general lock-out SOP.
- **Admin PIN.** Every `/api/onboard` call except `config` needs `X-Admin-Pin` when a PIN is set (`ADMIN_PIN`, or
  `APPROVER_PIN` when that is unset). Set one before the server is public, because onboarding creates projects on the
  Jira site.
- **Not yet.**
  - An onboarded plant's SOPs are found by Hunar's local step search: they aren't in the shared Agent Search index.
    The makers' manuals library and the web search are shared with the sample plant.
  - Uploaded makers' manuals are kept, but not yet searchable.
  - Spares and past work orders start empty.
  - On Cloud Run, `data/` is the container's own disk. With `HUNAR_STATE_MIRROR` set (see [Quick start](#quick-start)),
    onboarded plants are restored from Cloud Storage after a redeploy. Without it, a redeploy starts them fresh.

## Project layout

```
hunar/
  app.py        the FastAPI app: the product page, the screens, the WebSocket and the approval API (role and PIN checks)
  bridge.py     browser ↔ Gemini Live: tool dispatch, the danger hook, reconnects, latency and usage
  tools.py      the 14 tools (+ search_manual, search_web when on) and their gates
  gates.py      pure checks: tags, digits, yes and no, danger and cancel words, quotes, citations
  roles.py      role permissions
  turn.py       what the person said, as text and audio, between model turns
  store.py      plant data, the work-order lifecycle, know-how, alerts, events and metrics
  persist.py    keeps data/ across redeploys: restores it from a Cloud Storage volume, copies changes back
  prompts.py    the system instruction
  audio.py      PCM helpers: loudness, the speech timer, trimming, resampling, WAV
  config.py     settings and the Gemini client (Vertex AI, or an API key)
  agent_search.py  Agent Search over the SOP PDFs in Cloud Storage: chunks -> step ids, with a timed fallback
  manuals.py    search_manual: the makers' manuals (Agent Search, extractive answers), the catalogue and the hands-on gate
  websearch.py  search_web: Gemini with Google Search, grounded sentences only, hedged against slow calls
  a2a.py        Hunar Approvals: the A2A agent and A2UI approval cards for the Gemini Enterprise app
  relay.py      the private front door Gemini Enterprise calls on Cloud Run (hunar-a2a): forwards /a2a with a shared key
  onboarding.py a new plant: reading SOPs (PDF, Word, text) and suggesting lock-out marks, equipment lists, people,
                the readiness checks, the plant's seed folder, its Jira project
  onboard_api.py  /onboard and /api/onboard/..., and every live plant's own app mounted at /p/<plant>/
web/
  home.html     the product page (home.css, home.js)
  demo.html     the demo view: the Floor and the Approvals phone side by side
  a2ui.html     /approvals-preview: the Gemini Enterprise approval cards, drawn by a small A2UI v0.8 renderer
  proof.html    /proof: Agent Search, Jira and the Gemini Enterprise cards, live (proof.css, proof.js)
  onboard.html  /onboard: the six-step wizard for a new plant (onboard.css, onboard.js)
  index.html    the app: Floor, Approvals and Ops (app.js, audio.js, style.css); activity.js draws Agent activity
  img/          the logo and the architecture diagram
seed/           sample plant data: assets, SOPs, spares, past work orders, people, two seed tips, the manual catalogue
tests/          231 offline tests; fakes.py is a scripted stand-in for Gemini Live
scripts/        live_e2e.py and browser_check.py (end-to-end), onboard_check.py (the onboarding wizard, offline),
                eval_heldout.py (the 30-question held-out eval),
                sync_sops.py (SOPs -> Cloud Storage -> Agent Search), sync_reference.py (the makers' manuals and
                guides -> Cloud Storage -> Agent Search, with a retrieval test), register_gemini_enterprise.py,
                build_deck.py (the submission deck)
eval/           the frozen held-out set and its hash, the pump-house noise, results/
docs/           the submission deck and PDF, the form answers (SUBMISSION.md), the plan (PLAN.md),
                the architecture diagram (architecture.svg) and the team's Q&A prep (CROSS_QUESTIONS.html)
```

## About this entry

**Build with Gemini, PS01** (Hack2skill × Google Cloud). The idea is due **Thu Dec 3** (the form closes Dec 4, 03:29
IST). The prototype and a 1–2 minute video are due **Sun Dec 6**. Demo Day is Dec 18–19.

Renamed from "Ustaad" on 2026-11-23: a Meta-gallery project called "USTAD" (#3224) is the same idea from an Indian solo
developer.

---

<p align="center"><sub>© 2026 Role Enterprise. All rights reserved.</sub></p>
