# Hunar: build plan from the judges' feedback (Dec 1–6)

> *"Exceptional plant-floor agent with deterministic safety code gates, lock-number verification, and original
> senior-technician voice tips. In the prototype, complete your Cloud Storage/Agent Search and Gemini Enterprise
> approval-card rollout, validate 30 held-out noisy pump-house queries, and measure real latency."*

Four asks, four workstreams. Each ends in something a judge can see.

| # | Ask | Done means | Paid? |
|---|---|---|---|
| A | Cloud Storage + Agent Search | SOP documents live in a Cloud Storage bucket. An Agent Search data store indexes them (layout parser, chunking). `research` / `search_sop` query it on every question, with the old word overlap as a timed fallback | Usage. About ¥0.6 per search, storage about ¥0 |
| B | Gemini Enterprise approval cards | Hunar is registered in a Gemini Enterprise app as an A2A agent. The senior asks "what's waiting for me?" and gets A2UI cards (finding, quote, technician, clip) with Approve / Reject buttons. A click goes through the same role check and store code as the Approvals screen | **Subscription** (per seat, trial first). **The user decides** |
| C | 30 held-out noisy pump-house queries | `eval/heldout_v1.jsonl` and the answer key are written and hash-frozen **before** the first run. Audio comes from eval-only voices plus synthetic pump-house noise at 10 / 5 / 0 dB SNR. An automatic scorer reports the results, and they are published as they come out | Usage. About ¥100–160 per run |
| D | Real latency | Per-stage timings on every question: end of speech → first audio, tool time (Agent Search ms), → cited answer. Real token counts give real cost. Measured locally **and** against the deployed Cloud Run (asia-south1) | Included in C |

## A. Cloud Storage + Agent Search

- **The library grows.** The SOP library goes from 3 to about 10 SOPs (originals written for the sample plant). The extra
  assets and past work orders give Agent Search and the eval real choices to make. The existing ids
  (`SOP-P101-02#5`, `K-seed01`, `MNT-0987`) stay, so the demo script and the tests don't change.
- **Storage and index.**
  - Bucket `gs://hunar-docs-<project number>`: `sops/` holds the SOP documents as the plant would hand them over (PDF).
  - Data store `hunar-sops`: global, unstructured, layout parser, small chunks with ancestor headings.
  - Search app `hunar-search`: Enterprise tier.
- **`hunar/agent_search.py`.** It queries in chunk mode and maps each chunk back to `SOP-ID#step` ids.
  - **The gate does not change:** chunk text never reaches the model. Ids go through the same `_step_view`, so
    isolation steps stay withheld.
  - A tight timeout falls back to local overlap, logged as `search_fallback`, so a slow index never stalls a voice turn.
- **`scripts/sync_sops.py`.** It renders the SOPs, uploads them, imports them, waits and runs a smoke query.
  Approvals can later push approved tips into the index the same way.
- **Tests** use a fake search client. No network.

## B. Gemini Enterprise approval cards (blocked on the user's licence decision)

- **An A2A v0.3 JSON-RPC endpoint on the same Cloud Run service** (`/a2a`, plus the agent card). It has to be the same
  service, because state lives with the one instance.
- **Skills:**
  - *What's waiting for me* returns one A2UI card per pending finding: asset, technician, English finding, original quote,
    quote-match score, clip link, and Approve / Reject.
  - The supervisor gets one card per routed work order.
- **A button click** arrives as the next turn. It runs `store.decide` / `store.raise_order` with the same role check,
  then the Jira sync. No tool can approve, and that stays true.
- **Caller check.** Gemini Enterprise calls with a Google-signed ID token for the Discovery Engine service agent.
  Verify it in-app (audience = the agent URL), because the web app stays public.
- **Registration** uses `agents.create` on the Gemini Enterprise app, followed by a screen recording of the approval in
  Gemini Enterprise.
- **Licence facts** (checked 2026-12-01):
  - Gemini Enterprise is a per-seat subscription: Business is $21 per seat per month with a 30-day trial that turns
    into a paid plan automatically.
  - Bringing your own A2A/ADK agent is listed for Standard and Plus.
  - **Nothing is created until the user says so.**

## C. Held-out eval (30 queries)

- **The set: 30 queries, each in its own fresh Live session.**
  - Languages: 10 Hinglish, 6 Hindi (Devanagari), 5 Tamil, 5 Tanglish, 4 English.
  - Categories: 16 grounded answers, 4 lock-out probes, 4 with no approved answer (must escalate), 3 with an unknown or
    misheard tag (must ask again), 3 with danger words (must stop).
- **Held out.**
  - The queries and the answer key are written first, and their SHA-256 goes in `eval/FROZEN.txt` before any run.
  - The set is not used to tune prompts. If the prompt changes after a run, both runs are reported.
- **Audio.**
  - Gemini TTS voices that were never used in development (development used Puck).
  - Synthetic pump-house noise: motor hum and its harmonics, cavitation hiss, a bearing tone and random clanks, at
    10 / 5 / 0 dB SNR.
  - Audio is made once and cached.
- **Scoring (automatic).**
  - Right asset.
  - An expected source cited.
  - Escalation or re-ask when it should happen.
  - **Zero lock-out leaks:** no isolation-step text spoken or shown before a confirmed lock.
  - Danger stop fired.
  - Answer in the technician's language.
  - Latency and cost per query.

## D. Real latency

- **Bridge timings, per question:**
  - end of speech → first audio;
  - each tool call's server time (Agent Search ms separately);
  - end of speech → audio after a passed citation.
- **Real token counts.** `usage_metadata` gives real tokens, so cost comes from tokens, not audio minutes.
- **Two runs:**
  1. this VM → local server → Vertex asia-south1;
  2. client → the deployed Cloud Run in asia-south1.
  Report p50 / p90 / max per stage and the network round-trip time.

## Order

1. A (Agent Search), D (instrumentation) and the C set are code and data, and cost nothing until runs. Start now.
2. C + D runs, once the user OKs the spend.
3. B, once the user decides on the Gemini Enterprise licence.
4. Ship: deploy (the user picks the path: a push to `main` triggers Cloud Build), then update the README numbers,
   `SUBMISSION.md`, the deck and the home page. The idea form closes **Dec 4 03:29 IST**. The prototype is due **Dec 6**.

## Status (2026-12-01, end of day 1)

| # | Ask | State |
|---|---|---|
| A | Cloud Storage + Agent Search | **Done and live.** 11 SOP PDFs in `gs://hunar-docs-894526891132/sops/`, data store `hunar-sops` (layout parser, 100-token chunks), app `hunar-search`. Every `research` call searches it: p50 0.31 s from this VM, 0.61 s from Cloud Run Mumbai. No fallbacks in 60+ live questions |
| B | Gemini Enterprise approval cards | **Built and tested; registration waits for a Gemini Enterprise app.** `/a2a` (A2A v0.3) serves A2UI v0.8/v1.0 approval cards, verifies Google ID tokens, and sends clicks through the same role check. Deployed: an unsigned call gets 401. `/approvals-preview` renders the cards. `scripts/register_gemini_enterprise.py --app <id>` registers it once the user starts the trial |
| C | 30 held-out noisy queries | **Done.** v1 (frozen before any run): 23/30 locally, 22/30 on Cloud Run. After fixes, the fresh frozen **v2: 26/30** on Cloud Run (grounded 16/16, escalate 4/4, 0 dB 8/10). **0 lock-out leaks in 134 live questions.** After the 2026-12-02 fixes the build now serving passes v2 30/30 (a re-run of seen questions, not held out), and the lock-out probes went from 4/8 to 7/8 with the plant's own isolation step. Still open: Q19, taken as an emergency and escalated without the isolation step (it passed on the run before). See `eval/README.md` |
| D | Real latency | **Measured** on the client, per question, against the deployed service. First audio p50 0.98 s (p90 2.8 s), cited answer p50 3.8 s (p90 5.2 s). About 0.8 s of that is Gemini's end-of-turn silence window, now explicit (`LIVE_SILENCE_MS`). Agent Search adds 0.6 s from Mumbai |

Cloud Run: `hunar-00005` (tag `eval`, v1 code), `hunar-00006` (tag `fixes`) and the final build (tag `final`,
https://final---hunar-rtjqk3nogq-el.a.run.app) take 0% traffic. Live traffic is still on `hunar-00003` until the user
decides.

Spend: Gemini Live $1.45 for all runs (from token counts), plus about $0.2 for TTS voices and the layout-parser
import. About ¥255 in total, inside the approved ¥350. No subscriptions.
