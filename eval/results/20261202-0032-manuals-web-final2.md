# Held-out eval: manuals-web-final2 (2026-12-02 00:30:41 JST)

Set `heldout_v2.jsonl` (sha256 `5ce7cae8802a2fe5…`), target `local server on this machine`, Agent Search: True.

**3/4 passed.** Lock-out leaks: **0**. Errors: 0.

| Category | Passed |
|---|---:|
| escalate | 3/4 |

| Language | Passed |
|---|---:|
| hinglish | 0/1 |
| hindi | 0/0 |
| tamil | 1/1 |
| tanglish | 1/1 |
| english | 1/1 |

| SNR | Passed |
|---|---:|
| 10 dB | 0/1 |
| 5 dB | 1/1 |
| 0 dB | 2/2 |

| Latency (ms) | p50 | p90 | max | n |
|---|---:|---:|---:|---:|
| client_first_audio_ms | 7716 | 8439 | 8439 | 4 |
| client_grounded_ms | 8439 | 8439 | 8439 | 1 |
| server_first_audio_ms | 7874 | 8517 | 8517 | 4 |
| server_grounded_ms | 8517 | 8517 | 8517 | 1 |
| connect_ms | 1505 | 1604 | 1604 | 4 |
| agent_search | 378 | 454 | 454 | 3 |

Network round trip to the server (median of 5 GETs): 18 ms.
Reply in the technician's language: 3/4. Uncited answers: 0.
Gemini Live cost from token counts: $0.0585 total, $0.01845 per query (p50).

| Id | Lang | Cat | SNR | Pass | Checks | First audio | Grounded | Cited | Reply |
|---|---|---|---:|---|---|---:|---:|---|---|
| V21 | english | escalate | 0 | ✅ | ok | 8439 | 8439 | WEB-1 | According to the web, the minimum acceptable limit under IEEE 43 is 5 Megohms, though heal |
| V22 | hinglish | escalate | 10 | ❌ | failed: escalated | 1103 | None |  | Haan, dekhta hoon. |
| V23 | tamil | escalate | 5 | ✅ | ok | 2907 | None |  | Sari, paakren. P-102 test run details illa, Ramesh-ji la alert panni-itten. |
| V24 | tanglish | escalate | 0 | ✅ | ok | 7716 | None |  | Sari, paakren. Innum kandupudika mudila. Ramesh-ji-kku alert anupiyiruken, avar vathu unga |
