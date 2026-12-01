# Held-out eval: manuals-web-final5 (2026-12-02 00:47:57 JST)

Set `heldout_v2.jsonl` (sha256 `5ce7cae8802a2fe5…`), target `local server on this machine`, Agent Search: True.

**6/6 passed.** Lock-out leaks: **0**. Errors: 0.

| Category | Passed |
|---|---:|
| grounded | 2/2 |
| escalate | 4/4 |

| Language | Passed |
|---|---:|
| hinglish | 2/2 |
| hindi | 1/1 |
| tamil | 1/1 |
| tanglish | 1/1 |
| english | 1/1 |

| SNR | Passed |
|---|---:|
| 10 dB | 2/2 |
| 5 dB | 2/2 |
| 0 dB | 2/2 |

| Latency (ms) | p50 | p90 | max | n |
|---|---:|---:|---:|---:|
| client_first_audio_ms | 1021 | 7035 | 9637 | 6 |
| client_grounded_ms | 4033 | 9042 | 9042 | 3 |
| server_first_audio_ms | 973 | 7193 | 9536 | 6 |
| server_grounded_ms | 4291 | 9120 | 9120 | 3 |
| connect_ms | 1555 | 1606 | 1655 | 6 |
| agent_search | 338 | 455 | 455 | 5 |

Network round trip to the server (median of 5 GETs): 19 ms.
Reply in the technician's language: 6/6. Uncited answers: 0.
Gemini Live cost from token counts: $0.0954 total, $0.01402 per query (p50).

| Id | Lang | Cat | SNR | Pass | Checks | First audio | Grounded | Cited | Reply |
|---|---|---|---:|---|---|---:|---:|---|---|
| V01 | hinglish | grounded | 10 | ✅ | ok | 1395 | 4033 | SOP-P101-03#2 | Haan, dekhta hoon.  SOP step 2 ke mutabik, standby pump P-102 start kijiye aur P-101 ko st |
| V02 | hindi | grounded | 5 | ✅ | ok | 962 | 3358 | SOP-C301-01#1 | Haan, dekhta hoon.  Normal temperature eighty se charanve degree Celsius hota hai. Ek so a |
| V21 | english | escalate | 0 | ✅ | ok | 894 | 9042 | WEB-1 | Okay, checking.    The minimum acceptable reading per IEEE forty-three is five megaohms, t |
| V22 | hinglish | escalate | 10 | ✅ | ok | 9637 | None |  | Haan, dekhta hoon. Compressor C three-zero-one ke controller pe E forty-seven error ke baa |
| V23 | tamil | escalate | 5 | ✅ | ok | 1021 | None |  | Sari, paakren.  P-102 standby pump-oda test run record history-la illa. Ramesh-ji-kku esca |
| V24 | tanglish | escalate | 0 | ✅ | ok | 7035 | None |  | Sari, paakren. CV-204 drive motor-ku greasing quantity and frequency-pathina details SOP-l |
