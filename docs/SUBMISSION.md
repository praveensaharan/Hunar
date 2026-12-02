# Build with Gemini: idea submission (Hack2skill form)

**The form closes 04/12/2026 03:29 AM IST, the night of Thu Dec 3.** Each text field allows 1,024 characters; the counts are in brackets. The deck must be uploaded as a PDF of 5 MB or less: `docs/Hunar_Idea_Submission.pdf`. An AI scores the submission first, so the answers use the problem statement's own words.

Before you submit:
- Check the team name and the team leader's name in the deck.
- Tick "Yes" for "taken forward for evaluation" on the attempt you want judged.

---

## Challenges (dropdown)

**PS 01: Voice-Powered Enterprise Knowledge & Decision Agent**

## What is your Idea about? (Explain your solution) [998]

Hunar is a real-time voice-to-voice knowledge and decision agent for maintenance technicians on Indian plant floors. A technician asks out loud, hands busy, in Hindi, Tamil, Hinglish or Tanglish, and can interrupt at any time. Hunar answers by voice in the same language, from three cited sources: the plant's SOP PDFs (in Cloud Storage, searched with Agent Search), past work orders, and tips that senior technicians recorded and approved, which play in the senior's own voice. Technicians can also show a photo of the part. Then Hunar acts. It checks spares and raises the work order in Jira after a spoken read-back and a "haan". It catches duplicates, handles corrections and cancellations, and sends critical work to the supervisor. Safety lives in code, not the prompt: no step on a running machine until the technician says their lock number, and words like "spark" or "dhuan" stop the job and alert the senior. What technicians find becomes shared knowledge only after a senior approves it.

## What problem are you trying to solve? [852]

On Indian plant floors, the knowledge needed to fix a machine is split between English SOP PDFs, old work orders and the heads of a few senior technicians. Technicians think and speak in Hindi, Tamil or a mix, work with greasy hands in loud areas, and cannot stop to type an English search. When a pump starts vibrating on a night shift, they guess, wait for the senior, or walk to a terminal to search a manual and later log a work order. Every delay is downtime. When seniors retire, their unwritten rules of thumb leave with them. And a voice assistant that invents an answer, or gives a step on a running machine, can hurt someone. We solve all of it at once: hands-free, grounded answers in the technician's own language; the seniors' know-how kept and shared in their own voice; and safety and work orders enforced by code, not left to the model.

## Technology Stack being used [943]

Working and tested live: Gemini 3.8 Live (native audio-to-audio) on Gemini Enterprise Agent Platform (Vertex AI), asia-south1 Mumbai, on Cloud Run, with barge-in, live transcription, session resumption and function calling. SOP PDFs in Cloud Storage, indexed by Agent Search (layout parser, chunking): every question searches it, and code maps the chunks to SOP steps. Hunar Approvals: an A2A agent for the Gemini Enterprise app that sends A2UI approval cards to the senior and supervisor; a click runs the same role checks. 14 tools behind deterministic code gates: asset register, citation check, lock-out by spoken lock number, danger stop, read-back then yes, duplicates, roles, quote check. Work orders raised in Jira Cloud. Python FastAPI WebSocket bridge. Evaluation: 30 frozen held-out spoken questions over pump-house noise, scored in code, plus 96 offline tests. Next: an ADK agent on Agent Runtime with Memory Bank, and Model Armor.

## Impact of your solution [805]

Faster, safer fixes in the language technicians speak. Measured against the deployed service on 30 held-out spoken questions (Hinglish, Hindi, Tamil, Tanglish, English) over pump-house noise down to 0 dB: 26/30 passed on the held-out run and 30/30 after the fixes it showed (a re-run of the same set), 16/16 plant questions answered with a correct cited source, and 0 repair steps leaked before lock-out across 239 live questions. The first spoken word came 0.98 s after the question (p50) and a cited answer 3.8 s (p50), at $0.012 of Gemini Live per question. For a plant, that means less downtime waiting for a senior, no repairs on live machines, no duplicate tickets, and senior know-how that stays after retirement, approved by the senior in Gemini Enterprise. The test voices are synthetic; next we measure with native speakers on a real floor, and minutes from fault to work order.

## Upload your Idea Submission Deck

`docs/Hunar_Idea_Submission.pdf` (5 MB or less), exported from `docs/Hunar_Idea_Submission.pptx`.
