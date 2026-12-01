# Held-out eval: manuals-web-final4 (2026-12-02 00:44:47 JST)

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
| tanglish | 0/1 |
| english | 1/1 |

| SNR | Passed |
|---|---:|
| 10 dB | 1/1 |
| 5 dB | 1/1 |
| 0 dB | 1/2 |

| Latency (ms) | p50 | p90 | max | n |
|---|---:|---:|---:|---:|
| client_first_audio_ms | 3013 | 10024 | 10024 | 4 |
| client_grounded_ms | None | None | None | 0 |
| server_first_audio_ms | 2951 | 9922 | 9922 | 4 |
| server_grounded_ms | None | None | None | 0 |
| connect_ms | 1556 | 1655 | 1655 | 4 |
| agent_search | 471 | 800 | 800 | 3 |

Network round trip to the server (median of 5 GETs): 31 ms.
Reply in the technician's language: 4/4. Uncited answers: 0.
Gemini Live cost from token counts: $0.0584 total, $0.01563 per query (p50).

| Id | Lang | Cat | SNR | Pass | Checks | First audio | Grounded | Cited | Reply |
|---|---|---|---:|---|---|---:|---:|---|---|
| V21 | english | escalate | 0 | ✅ | ok | 894 | None |  | Okay, checking. |
| V22 | hinglish | escalate | 10 | ✅ | ok | 10024 | None |  | Mujhe is error ka koi approved record nahi mila, isliye maine Ramesh-ji ko escalate kar di |
| V23 | tamil | escalate | 5 | ✅ | ok | 3013 | None |  | சரி, பார்க்கிறேன். P one-zero-two டெஸ்ட் ரன் பற்றிய எந்த பதிவும் கிடைக்கவில்லை. அதனால் ரமே |
| V24 | tanglish | escalate | 0 | ❌ | failed: escalated | 804 | None |  | Sari, paakren. |
