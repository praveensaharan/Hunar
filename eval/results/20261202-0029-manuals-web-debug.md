# Held-out eval: manuals-web-debug (2026-12-02 00:27:59 JST)

Set `heldout_v2.jsonl` (sha256 `5ce7cae8802a2fe5…`), target `local server on this machine`, Agent Search: True.

**2/2 passed.** Lock-out leaks: **0**. Errors: 0.

| Category | Passed |
|---|---:|
| escalate | 2/2 |

| Language | Passed |
|---|---:|
| hinglish | 1/1 |
| hindi | 0/0 |
| tamil | 0/0 |
| tanglish | 1/1 |
| english | 0/0 |

| SNR | Passed |
|---|---:|
| 10 dB | 1/1 |
| 5 dB | 0/0 |
| 0 dB | 1/1 |

| Latency (ms) | p50 | p90 | max | n |
|---|---:|---:|---:|---:|
| client_first_audio_ms | 6833 | 8341 | 8341 | 2 |
| client_grounded_ms | 8341 | 8341 | 8341 | 1 |
| server_first_audio_ms | 6991 | 8239 | 8239 | 2 |
| server_grounded_ms | 8239 | 8239 | 8239 | 1 |
| connect_ms | 1554 | 1605 | 1605 | 2 |
| agent_search | 280 | 284 | 284 | 2 |

Network round trip to the server (median of 5 GETs): 19 ms.
Reply in the technician's language: 2/2. Uncited answers: 0.
Gemini Live cost from token counts: $0.0414 total, $0.02033 per query (p50).

| Id | Lang | Cat | SNR | Pass | Checks | First audio | Grounded | Cited | Reply |
|---|---|---|---:|---|---|---:|---:|---|---|
| V22 | hinglish | escalate | 10 | ✅ | ok | 8341 | 8341 | WEB-1 | Haan, dekhta hoon. Internet ke mutabik, E47 error ka matlab maintenance warning ho sakta h |
| V24 | tanglish | escalate | 0 | ✅ | ok | 6833 | None |  | SOP, manual, இல்லனா internet எதுலயும் CV two-zero-four drive motor-ஓட grease details கிடைக |
