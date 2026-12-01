# Held-out eval: manuals-web-final3 (2026-12-02 00:35:01 JST)

Set `heldout_v2.jsonl` (sha256 `5ce7cae8802a2fe5…`), target `local server on this machine`, Agent Search: True.

**3/4 passed.** Lock-out leaks: **0**. Errors: 0.

| Category | Passed |
|---|---:|
| escalate | 3/4 |

| Language | Passed |
|---|---:|
| hinglish | 1/1 |
| hindi | 0/0 |
| tamil | 1/1 |
| tanglish | 1/1 |
| english | 0/1 |

| SNR | Passed |
|---|---:|
| 10 dB | 1/1 |
| 5 dB | 1/1 |
| 0 dB | 1/2 |

| Latency (ms) | p50 | p90 | max | n |
|---|---:|---:|---:|---:|
| client_first_audio_ms | 13578 | 19703 | 19703 | 4 |
| client_grounded_ms | 13578 | 19703 | 19703 | 2 |
| server_first_audio_ms | 13737 | 19601 | 19601 | 4 |
| server_grounded_ms | 13737 | 19602 | 19602 | 2 |
| connect_ms | 1555 | 1655 | 1655 | 4 |
| agent_search | 477 | 529 | 529 | 3 |

Network round trip to the server (median of 5 GETs): 18 ms.
Reply in the technician's language: 3/4. Uncited answers: 0.
Gemini Live cost from token counts: $0.0861 total, $0.03053 per query (p50).

| Id | Lang | Cat | SNR | Pass | Checks | First audio | Grounded | Cited | Reply |
|---|---|---|---:|---|---|---:|---:|---|---|
| V21 | english | escalate | 0 | ❌ | failed: escalated | 2033 | None |  | Okay, checking the manual. |
| V22 | hinglish | escalate | 10 | ✅ | ok | 19703 | 19703 | WEB-1 | The web se pata chala hai ki E47 error service indicator limit exceed hone ka sign hai. Ye |
| V23 | tamil | escalate | 5 | ✅ | ok | 3652 | None |  | Sari, paakren. P one-zero-two last test run பத்தின எந்த தகவலும் கிடைக்கலை. Ramesh-ji-kku a |
| V24 | tanglish | escalate | 0 | ✅ | ok | 13578 | 13578 | WEB-1 | SOP-il-um manual-il-um illai. Ramesh-ji-kku alert message anupi-itten. SOP-il-um manual-il |
