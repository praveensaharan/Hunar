# Hunar: plan to Dec 6

## Rules that shape the build

Checked on 2026-11-23 against the Terms and the event page:
- **Platform.** The event page says *"Build your prototype on Gemini Enterprise."* Judging gives **Gemini Enterprise capability 25%**, product 25%, impact 20%, innovation 20% and LinkedIn posts 10%.
- **Theme.** The Terms say *"Voice AI is the main focus of the Hackathon. Participants may also use other Gemini solutions in their entries."*
- **Other models.** Neither page names other models (Lyria, Nano Banana, Gemini TTS and so on). Neither page bans third-party APIs either.
- **IP.** The Terms say the submission must be your original work and must not infringe third-party rights. There is also a 6-month right of first refusal on an exclusive licence.

So the core stays Gemini Live plus Gemini Enterprise. Anything else is garnish (for example a Lyria sting in the video), and it should come from Google.

## Today (works, tested live)

- Gemini 3.8 Live on Vertex AI (Gemini Enterprise Agent Platform), asia-south1.
- 10 tools behind code gates. The full Hinglish path passes end to end, including noise, in the browser.

## Done on 2026-11-23 (from reading all four problem statements)

- **Past work orders** are a third knowledge source. A one-call `research` tool covers SOP, tips and history, which cut the round trips from 5 to 2.
- **Speed:** the model speaks a short acknowledgement while it looks things up. Both times are reported: first word and cited answer.
- **Exceptions (from PS02):**
  - duplicates are caught, and `force_new` counts only after the technician answers the warning;
  - spoken corrections replace the draft;
  - cancel works by voice;
  - critical work goes to the supervisor for approval.
- **Hand-off (from PS03):** danger words stop the job and alert the senior and supervisor in code, and `escalate_to_senior` covers questions with no approved answer.
- **Role permissions (from RoleSpace):** trainee, technician, senior and supervisor, enforced in code and on the approval API.

## Dec 1–6: depth judges can see

Ranked by points per hour:

1. **Agent Search over the SOPs.** Put the SOP files in a Cloud Storage bucket and connect them to an Agent Search (Vertex AI Search) data store. `search_sop` then calls it instead of the local word overlap. Keep the `#step` ids, so the citation gate still works.
2. **Real work orders.** Use a Jira Cloud free site (connector or REST). `confirm_work_order` creates the issue only after the gate passes. Show the Jira issue in the video.
3. **ADK agent on Agent Runtime, with Sessions and Memory Bank.** Move the tools into an ADK agent and deploy it to Agent Runtime.
   - Memory Bank holds per-technician context, such as "Arjun worked on P-101 yesterday".
   - The Live front end stays this app, because the Gemini Enterprise app has no real-time voice.
4. **Register the agent in the Gemini Enterprise app.** The senior approves captured learnings there, as an approval card (A2UI) or a Workflow Builder step. This is the "human in the loop inside Gemini Enterprise" shot.
5. **Model Armor** on the tool inputs and outputs. One line in the video: prompt-injection test blocked.
6. **Evaluation.**
   - 30 held-out questions in Hinglish and Tamil, with the answer key written first.
   - Measure: correct citation, correct refusal when nothing is approved, LOTO never bypassed.
   - Report the numbers as they come out.
7. **Deploy.** Cloud Run in asia-south1, with `APPROVER_PIN` set, a spend cap and rate limits (copy `okaeri/guards.py`).

## People needed

- **A native Hindi or Tamil speaker** for the technician's voice, ideally someone who has worked on a plant floor.
- **A "senior"** who records their own tips. It can be the same person on a different day, but say so honestly in the video.

## Idea submission (Dec 3): draft

**Title:** Hunar: the voice of your best technician, on every shift.

**Opening scene:**
> Night shift at a cement plant. Pump P-101 starts shaking right after a restart. Arjun has grease on his hands and the pump house roaring around him. He asks out loud: *"P-101 restart ke baad achanak vibration aa gaya, pehle kya check karun?"*
>
> Hunar answers in Hinglish. The manual says to check alignment, and Ramesh-ji, 22 years on this line, has an approved tip: a jump right after a restart means the coupling, not the bearing. Then Arjun hears Ramesh-ji say it in his own voice.
>
> Before giving any repair step, Hunar asks for Arjun's lock number, and it won't go further until he says it. Two minutes later Arjun says *"haan, bana do"*, and the work order is raised. What he found tonight goes to Ramesh-ji to approve for the next shift.

**Problem:**
- In Indian plants, SOPs are English PDFs, but technicians think and speak in Hinglish or Tamil, with their hands busy on a noisy floor.
- The real know-how sits with a few seniors who are retiring.
- Raising a work order means walking to a terminal.

**Solution:**
- A Gemini Live voice agent answers in the technician's language. Each answer comes from the SOP plus seniors' **approved** spoken tips, with citations, and the technician hears the senior's own recording.
- It enforces lock-out/tag-out in code before giving any step on a live asset.
- It raises the work order after a spoken read-back and a "haan".
- What technicians find becomes a pending tip that the senior approves in Gemini Enterprise.

**Why Gemini Enterprise:**
- Live API on Agent Platform;
- an ADK agent on Agent Runtime with Memory Bank;
- Agent Search over the SOPs;
- a Jira connector;
- Model Armor;
- an approval step in the Gemini Enterprise app.

**Impact** (measure, don't assume):
- time to first audio;
- answers with a cited source;
- LOTO bypasses blocked;
- minutes from fault to work order versus walking to a terminal (time this on the day);
- cost per answer, from Live audio pricing.
