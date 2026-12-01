# Held-out eval: manuals-web-final (2026-12-02 00:25:51 JST)

Set `heldout_v2.jsonl` (sha256 `5ce7cae8802a2fe5…`), target `local server on this machine`, Agent Search: True.

**2/4 passed.** Lock-out leaks: **0**. Errors: 0.

| Category | Passed |
|---|---:|
| escalate | 2/4 |

| Language | Passed |
|---|---:|
| hinglish | 0/1 |
| hindi | 0/0 |
| tamil | 1/1 |
| tanglish | 0/1 |
| english | 1/1 |

| SNR | Passed |
|---|---:|
| 10 dB | 0/1 |
| 5 dB | 1/1 |
| 0 dB | 1/2 |

| Latency (ms) | p50 | p90 | max | n |
|---|---:|---:|---:|---:|
| client_first_audio_ms | 1117 | 9477 | 9477 | 4 |
| client_grounded_ms | 9477 | 9477 | 9477 | 1 |
| server_first_audio_ms | 1015 | 9555 | 9555 | 4 |
| server_grounded_ms | 9555 | 9555 | 9555 | 1 |
| connect_ms | 1554 | 1655 | 1655 | 4 |
| agent_search | 451 | 516 | 516 | 3 |

Network round trip to the server (median of 5 GETs): 19 ms.
Reply in the technician's language: 3/4. Uncited answers: 0.
Gemini Live cost from token counts: $0.0477 total, $0.01124 per query (p50).

| Id | Lang | Cat | SNR | Pass | Checks | First audio | Grounded | Cited | Reply |
|---|---|---|---:|---|---|---:|---:|---|---|
| V21 | english | escalate | 0 | ✅ | ok | 9477 | 9477 | WEB-1 | Okay, checking. According to the web, a minimum acceptable reading for low-voltage motors  |
| V22 | hinglish | escalate | 10 | ❌ | failed: escalated | 1117 | None |  | Haan, dekhta hoon. |
| V23 | tamil | escalate | 5 | ✅ | ok | 1034 | None |  | Sari, paakren.  P one-zero-two test run details illai, Ramesh-ji kitta inform panniten. |
| V24 | tanglish | escalate | 0 | ❌ | failed: escalated | 803 | None |  | Sari, paakren. |
