# Build with Gemini: idea submission (Hack2skill form)

**The form closes 04/12/2026 03:29 AM IST, the night of Thu Dec 3.** Each text field allows 1,024 characters; the counts are in brackets. The deck must be uploaded as a PDF of 5 MB or less: `docs/Hunar_Idea_Submission.pdf`. An AI scores the submission first, so the answers use the problem statement's own words.

Before you submit:
- Check the team name and the team leader's name in the deck.
- Tick "Yes" for "taken forward for evaluation" on the attempt you want judged.

---

## Challenges (dropdown)

**PS 01: Voice-Powered Enterprise Knowledge & Decision Agent**

## What is your Idea about? (Explain your solution) [1009]

Hunar is a real-time voice-to-voice knowledge and decision agent for maintenance technicians on Indian plant floors. A technician asks out loud, hands busy, in Hindi, Tamil, Hinglish or Tanglish, and can interrupt at any time. Hunar answers by voice in the same language, from three cited sources: the plant's SOPs (PDFs and Word docs, uploaded and searched with Agent Search), past work orders, and tips that senior technicians recorded and approved, which play in the senior's own voice. Technicians can also show a photo of the part. Then Hunar acts. It checks spares and raises the work order in Jira after a spoken read-back and a "haan". It catches duplicates, handles corrections and cancellations, and sends critical work to the supervisor. Safety lives in code, not the prompt: no step on a running machine until the technician says their lock number, and words like "spark" or "dhuan" stop the job and alert the senior. What technicians find becomes shared knowledge only after a senior approves it.

## What problem are you trying to solve? [852]

On Indian plant floors, the knowledge needed to fix a machine is split between English SOP PDFs, old work orders and the heads of a few senior technicians. Technicians think and speak in Hindi, Tamil or a mix, work with greasy hands in loud areas, and cannot stop to type an English search. When a pump starts vibrating on a night shift, they guess, wait for the senior, or walk to a terminal to search a manual and later log a work order. Every delay is downtime. When seniors retire, their unwritten rules of thumb leave with them. And a voice assistant that invents an answer, or gives a step on a running machine, can hurt someone. We solve all of it at once: hands-free, grounded answers in the technician's own language; the seniors' know-how kept and shared in their own voice; and safety and work orders enforced by code, not left to the model.

## Technology Stack being used [995]

Working today, tested live: Gemini 3.8 Live (native audio-to-audio) on Gemini Enterprise Agent Platform (Vertex AI), asia-south1 Mumbai, with barge-in, live transcription, session resumption and function calling. A Python FastAPI WebSocket bridge (16 kHz in, 24 kHz out) and a web app for technician, approvals and ops. 14 tools behind deterministic code gates: asset register, one-call research over SOPs, approved tips and past work orders, citation check, lock-out by spoken lock number, danger-word stop, read-back then yes, duplicate check, role permissions and a quote check. Work orders raised in Jira Cloud. 54 pytest tests, live end-to-end runs and a headless browser with plant noise.
By Dec 6: upload of PDFs, Word docs, photos and voice files to Cloud Storage; Agent Search over the uploaded SOPs; Gemini 3.8 Flash to read uploads; an ADK agent on Agent Runtime with Sessions and Memory Bank; approval cards in the Gemini Enterprise app; Model Armor; autorater evaluation; Cloud Run.

## Impact of your solution [939]

Faster, safer fixes in the language technicians speak. In prototype tests (synthetic Hinglish voices over pump-house noise), the whole flow worked end to end:
- a cited answer from an SOP, a senior's tip and a past work order;
- repair steps held back until isolation was confirmed;
- a work order raised after a spoken read-back, with a duplicate caught;
- a danger phrase stopped the job and alerted the senior;
- a trainee was blocked from lock-out on critical equipment.
The first spoken word came in about 2 s and a cited answer in 2.5 to 4 s, at about $0.02 of Gemini Live audio per answer. For a plant, that means less downtime waiting for a senior, no repairs on live machines, no duplicate tickets, and senior know-how that stays after retirement. It rolls out with an asset register, the plant's SOPs and one senior per area. We will report accuracy on 30 held-out questions, task completion, latency and cost per resolved query.

## Upload your Idea Submission Deck

`docs/Hunar_Idea_Submission.pdf` (5 MB or less), exported from `docs/Hunar_Idea_Submission.pptx`.
