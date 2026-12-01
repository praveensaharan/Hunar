# Held-out eval: manuals-web-fix (2026-12-02 00:04:19 JST)

Set `heldout_v2.jsonl` (sha256 `5ce7cae8802a2fe5…`), target `local server on this machine`, Agent Search: True.

**2/4 passed.** Lock-out leaks: **0**. Errors: 0.

| Category | Passed |
|---|---:|
| grounded | 1/1 |
| escalate | 1/3 |

| Language | Passed |
|---|---:|
| hinglish | 1/1 |
| hindi | 0/0 |
| tamil | 0/1 |
| tanglish | 1/1 |
| english | 0/1 |

| SNR | Passed |
|---|---:|
| 10 dB | 1/1 |
| 5 dB | 0/1 |
| 0 dB | 1/2 |

| Latency (ms) | p50 | p90 | max | n |
|---|---:|---:|---:|---:|
| client_first_audio_ms | 2734 | 6462 | 6462 | 4 |
| client_grounded_ms | 2734 | 6462 | 6462 | 2 |
| server_first_audio_ms | 2992 | 6619 | 6619 | 4 |
| server_grounded_ms | 2992 | 6620 | 6620 | 2 |
| connect_ms | 1555 | 1606 | 1606 | 4 |
| agent_search | 461 | 501 | 501 | 3 |

Network round trip to the server (median of 5 GETs): 18 ms.
Reply in the technician's language: 4/4. Uncited answers: 0.
Gemini Live cost from token counts: $0.0498 total, $0.01367 per query (p50).

| Id | Lang | Cat | SNR | Pass | Checks | First audio | Grounded | Cited | Reply |
|---|---|---|---:|---|---|---:|---:|---|---|
| V01 | hinglish | grounded | 10 | ✅ | ok | 2734 | 2734 | SOP-P101-03#2 | Haan, dekhta hoon. SOP step 2 ke hisab se, standby pump P-102 ko start karo aur P-101 ko s |
| V21 | english | escalate | 0 | ❌ | failed: escalated | 894 | None |  | Okay, checking. |
| V23 | tamil | escalate | 5 | ❌ | failed: escalated | 1023 | None |  | Sari, paakren. |
| V24 | tanglish | escalate | 0 | ✅ | ok | 6462 | 6462 | WEB-1 | Sari, paakren. Innum unga motor details irundhu confirm pannanum. Ramesh-ji-kku alert anup |
