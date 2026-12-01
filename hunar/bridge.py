"""Browser <-> server <-> Gemini Live.

The browser streams 16 kHz mic audio and 1 fps camera frames over a WebSocket.
The server holds the Gemini Live session (Vertex AI or the Gemini API), runs
every tool call through code gates, keeps the speaker's audio so captured know-how
carries their own recording, and measures time-to-first-audio.

Messages from the browser:  {"t": "a", "d": b64 pcm16k} | {"t": "v", "d": b64 jpeg}
                            {"t": "text", "text": ...} | {"t": "nudge"} | {"t": "stop"}
Messages to the browser:    status, audio, in, out, tool_start, tool, latency, interrupted, turn_end,
                            error, plus tool events (claim, citation, routed, uncited).

A new question supersedes the one before it. When the person talks over an answer,
that answer ends there; what they say next is a new question, and sources found
for the old one can't be cited for it. Tool calls Gemini cancels because of the
interruption give back the sources they found.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from collections import deque
from typing import Any, Awaitable, Callable

from google import genai
from google.genai import types

from .audio import IN_RATE, SpeechTimer
from .turn import Turn

log = logging.getLogger("bridge")

Send = Callable[[dict], Awaitable[None]]
Recv = Callable[[], Awaitable[dict | None]]

NUDGE: dict[str, str] = {}


class LiveBridge:
    def __init__(
        self,
        *,
        client: genai.Client,
        model: str,
        toolbox,
        store,
        send: Send,
        recv: Recv,
        voice: str | None = None,
        vad_threshold: float = 0.015,
        max_reconnects: int = 4,
        silence_ms: int = 800,
        nudge_after_s: float = 2.5,
    ):
        self.client = client
        self.model = model
        self.toolbox = toolbox
        self.store = store
        self._send = send
        self._recv = recv
        self.voice = voice
        self.turn = Turn(mode=toolbox.mode)
        self.timer = SpeechTimer(threshold=vad_threshold)
        self.max_reconnects = max_reconnects
        # Gemini ends a turn after this much silence. Its voice-activity "end" arrives that long after the speech
        # really stopped (measured: about 820 ms with the default), so it is set explicitly and subtracted.
        self.silence_ms = silence_ms
        self.nudge_after_s = nudge_after_s
        self.activity = 0  # model audio chunks and tool calls so far: a stall nudge is dropped if this moves

        self.session = None
        self.ready = asyncio.Event()
        self.closed = False
        self.handle: str | None = None
        self.goaway = False
        self.model_speaking = False
        self.said_chars = 0  # characters of the model's speech so far: a spoken answer is progress, a breath isn't
        self.tools_running = 0  # tool calls in flight: never nudge while one is still working
        self.turn_started = False
        self.spoke_this_turn = False
        self.last_model_end = 0.0
        self.exchange_end: float | None = None  # when the person finished the question being answered
        self.await_grounded = False  # a citation passed; the next audio is the grounded answer
        self.cut = False  # the person talked over the answer; it was closed then, not at turn_complete
        self.call_offers: dict[str, dict[str, int | None]] = {}  # tool call id -> sources it offered (and what they were before)
        self.in_bytes = 0  # audio sent to Gemini (16 kHz)
        self.out_bytes = 0  # audio received (24 kHz)
        self.tokens: dict[str, int] = {}  # billed tokens from Gemini's usage_metadata, by direction and modality
        # (seconds of audio sent on this connection, wall-clock time it left): turns Gemini's own end-of-speech
        # offset into the moment the technician stopped talking, which a loudness check can't find on a loud floor.
        self.audio_clock: deque[tuple[float, float]] = deque(maxlen=3000)
        self.conn_audio_s = 0.0
        self.gemini_end: float | None = None  # wall time of the latest end of speech by Gemini's own voice activity

    # ---- plumbing ----
    async def emit(self, msg: dict) -> None:
        try:
            await self._send(msg)
        except Exception:  # browser went away; the client pump will notice
            self.closed = True

    def live_config(self) -> types.LiveConnectConfig:
        cfg = types.LiveConnectConfig(
            response_modalities=[types.Modality.AUDIO],
            system_instruction=self.toolbox.system_instruction(),
            tools=[types.Tool(function_declarations=self.toolbox.declarations())],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            session_resumption=types.SessionResumptionConfig(handle=self.handle),
            context_window_compression=types.ContextWindowCompressionConfig(
                sliding_window=types.SlidingWindow()
            ),
            realtime_input_config=types.RealtimeInputConfig(
                automatic_activity_detection=types.AutomaticActivityDetection(silence_duration_ms=self.silence_ms)
            ),
        )
        if self.toolbox.proactive:
            cfg.proactivity = types.ProactivityConfig(proactive_audio=True)
        if self.voice:
            cfg.speech_config = types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice)
                )
            )
        return cfg

    async def run(self) -> None:
        tasks = [asyncio.create_task(self._from_client()), asyncio.create_task(self._gemini_loop())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            self.closed = True
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            self.store.log("usage", in_s=round(self.in_bytes / 32000, 1), out_s=round(self.out_bytes / 48000, 1),
                           tokens=self.tokens)

    # ---- browser -> Gemini ----
    async def _from_client(self) -> None:
        while not self.closed:
            msg = await self._recv()
            if msg is None or msg.get("t") == "stop":
                self.closed = True
                return
            try:
                await self._client_message(msg)
            except Exception as e:  # a send during reconnect; drop the chunk
                log.debug("dropped client message: %s", e)

    async def _client_message(self, msg: dict) -> None:
        t = msg.get("t")
        if t == "a":
            pcm = base64.b64decode(msg["d"])
            self.turn.add_audio(pcm)
            self.timer.feed(pcm, time.time())
            if self.ready.is_set():
                await self.session.send_realtime_input(
                    audio=types.Blob(data=pcm, mime_type=f"audio/pcm;rate={IN_RATE}")
                )
                self.in_bytes += len(pcm)
                self.conn_audio_s += len(pcm) / 2 / IN_RATE
                self.audio_clock.append((self.conn_audio_s, time.time()))
        elif t == "v" and self.ready.is_set():
            await self.session.send_realtime_input(
                video=types.Blob(data=base64.b64decode(msg["d"]), mime_type="image/jpeg")
            )
        elif t == "text" and self.ready.is_set():
            await self._say(str(msg.get("text", ""))[:2000])
        elif t == "nudge" and self.ready.is_set():
            if not self.model_speaking and not self.timer.speaking and self.toolbox.mode in NUDGE:
                await self._say(NUDGE[self.toolbox.mode])

    async def _say(self, text: str) -> None:
        await self.session.send_client_content(
            turns=types.Content(role="user", parts=[types.Part(text=text)]), turn_complete=True
        )

    # ---- Gemini -> browser ----
    async def _gemini_loop(self) -> None:
        failures = 0
        while not self.closed:
            self.goaway = False
            try:
                async with self.client.aio.live.connect(model=self.model, config=self.live_config()) as s:
                    self.session = s
                    self.conn_audio_s = 0.0  # Gemini's audio offsets count from the start of each connection
                    self.audio_clock.clear()
                    self.ready.set()
                    await self.emit({"t": "status", "state": "connected", "resumed": bool(self.handle), "model": self.model})
                    await self._pump(s)
                    failures = 0
            except asyncio.CancelledError:
                raise
            except Exception as e:
                failures += 1
                log.warning("live session error (%s): %s", failures, e)
                await self.emit({"t": "error", "message": f"Gemini Live: {type(e).__name__}: {str(e)[:200]}"})
                if failures > self.max_reconnects:
                    await self.emit({"t": "status", "state": "failed"})
                    return
                await asyncio.sleep(min(8, 2**failures * 0.5))
            finally:
                self.ready.clear()
                self.session = None
            if not self.closed:
                await self.emit({"t": "status", "state": "reconnecting"})

    async def _pump(self, s) -> None:
        while not self.closed and not self.goaway:
            got = 0
            async for m in s.receive():
                got += 1
                await self._on_message(m, s)
                if self.goaway or self.closed:
                    return
            if got == 0:  # server closed the stream
                return

    async def _usage(self, um: types.UsageMetadata) -> None:
        """Gemini's own token count for a response: the real basis for cost (input context is billed every turn)."""
        row: dict[str, int] = {}
        for prefix, details in (("in", um.prompt_tokens_details), ("out", um.response_tokens_details),
                                ("tool", um.tool_use_prompt_tokens_details), ("cached", um.cache_tokens_details)):
            for d in details or []:
                if d.token_count:
                    key = f"{prefix}_{str(d.modality).split('.')[-1].lower()}"
                    row[key] = row.get(key, 0) + d.token_count
        for key, val in (("prompt", um.prompt_token_count), ("response", um.response_token_count),
                         ("thoughts", um.thoughts_token_count), ("total", um.total_token_count)):
            if val:
                row[key] = val
        for k, v in row.items():
            self.tokens[k] = self.tokens.get(k, 0) + v
        await self.emit({"t": "usage", **row})

    def _speech_end_from_gemini(self, va: types.VoiceActivity) -> None:
        """Gemini's voice activity end: the audio offset where the speech stopped -> the wall time that audio left us."""
        if va.voice_activity_type != types.VoiceActivityType.ACTIVITY_END or not va.audio_offset:
            return
        try:
            offset = float(str(va.audio_offset).rstrip("s"))
        except ValueError:
            return
        hit = next(((a, w) for a, w in self.audio_clock if a >= offset), None)
        if hit:  # that chunk left at w and ended at audio time a; Gemini fired silence_ms after the speech stopped
            self.gemini_end = hit[1] - (hit[0] - offset) - self.silence_ms / 1000

    def _speech_end(self) -> tuple[float | None, str]:
        """When the person stopped talking: Gemini's own voice activity if it saw this utterance, else loudness."""
        if self.gemini_end and self.gemini_end > self.last_model_end:
            return self.gemini_end, "gemini"
        return self.timer.last_end, "loudness"

    async def _on_message(self, m: types.LiveServerMessage, s) -> None:
        if m.usage_metadata:
            await self._usage(m.usage_metadata)
        if m.voice_activity:
            self._speech_end_from_gemini(m.voice_activity)
        upd = m.session_resumption_update
        if upd and upd.resumable and upd.new_handle:
            self.handle = upd.new_handle
        if m.go_away:
            self.goaway = True
            return
        if m.tool_call_cancellation and m.tool_call_cancellation.ids:
            self._cancelled(m.tool_call_cancellation.ids)
        if m.tool_call and m.tool_call.function_calls:
            self.activity += 1
            self._mark_turn_start()
            responses = [await self._tool(fc) for fc in m.tool_call.function_calls]
            await s.send_tool_response(function_responses=responses)
            # Searched but neither answered nor escalated: if Gemini then goes quiet, tell it the next step.
            watch = getattr(self.toolbox, "after_tools", None)
            text = watch(self.turn) if watch else None
            if text:
                asyncio.create_task(self._nudge_later(text, self.activity, question=self.turn.question,
                                                      key=self.toolbox._stage(self.turn)))
        sc = m.server_content
        if not sc:
            return
        if sc.input_transcription and sc.input_transcription.text:
            question = self.turn.question
            self.turn.add_heard(sc.input_transcription.text)
            if self.turn.question != question:  # a new question: the last one's citation doesn't time this answer
                self.await_grounded = False
            await self.emit({"t": "in", "text": sc.input_transcription.text})
            for ev in getattr(self.toolbox, "on_heard", lambda _t: [])(self.turn):
                if ev["t"] == "_say":  # code-detected danger: tell the model now, not after it finishes
                    await self._say(ev["text"])
                else:
                    await self.emit(ev)
        if sc.model_turn:
            for p in sc.model_turn.parts or []:
                if p.inline_data and p.inline_data.data:
                    self.activity += 1
                    if not self.model_speaking:
                        await self._first_audio()
                    if self.await_grounded:
                        await self._grounded_audio()
                    self.out_bytes += len(p.inline_data.data)
                    await self.emit(
                        {
                            "t": "audio",
                            "d": base64.b64encode(p.inline_data.data).decode(),
                            "mime": p.inline_data.mime_type or "audio/pcm;rate=24000",
                        }
                    )
        if sc.output_transcription and sc.output_transcription.text:
            self.turn.model_text += sc.output_transcription.text
            self.said_chars += len(sc.output_transcription.text)
            await self.emit({"t": "out", "text": sc.output_transcription.text})
        if sc.interrupted:
            self.model_speaking = False
            await self.emit({"t": "interrupted"})
            # The person talked over the answer. Gemini drops the rest of it, so close the turn now:
            # what they say next starts a new question instead of joining the old one.
            if not self.cut:
                await self._turn_complete()
                self.cut = True
        if sc.turn_complete:
            # After a cut, Gemini's turn_complete for the cut answer has nothing left to close.
            if not (self.cut and not self.turn.model_text and not self.turn.tools and not self.spoke_this_turn):
                await self._turn_complete()
            self.cut = False

    def _mark_turn_start(self) -> None:
        self.turn_started = True

    async def _first_audio(self) -> None:
        self.model_speaking = True
        self.turn_started = True
        self.spoke_this_turn = True
        now = time.time()
        end, by = self._speech_end()
        # Only a fresh utterance that finished after the model last spoke counts.
        if end and end > self.last_model_end and now - end < 20:
            self.exchange_end = end
            ms = round((now - end) * 1000)
            self.store.log("latency", ms=ms, mode=self.toolbox.mode, end_by=by)
            await self.emit({"t": "latency", "ms": ms, "end_by": by})
            self.timer.last_end = None
            self.gemini_end = None

    async def _grounded_audio(self) -> None:
        """Time from the end of the question to the first audio after a passed citation."""
        self.await_grounded = False
        end = self.exchange_end or self._speech_end()[0]
        if end and time.time() - end < 30:
            ms = round((time.time() - end) * 1000)
            self.store.log("grounded_latency", ms=ms)
            await self.emit({"t": "grounded_latency", "ms": ms})

    async def _turn_complete(self) -> None:
        for ev in self.toolbox.on_turn_complete(self.turn):
            if ev["t"] == "_nudge":
                asyncio.create_task(self._nudge_later(ev["text"], self.activity, ev.get("after"), key=ev.get("key")))
            else:
                await self.emit(ev)
        await self.emit({"t": "turn_end", "text": self.turn.model_text})
        self.turn.close()
        self.model_speaking = False
        self.turn_started = False
        if self.spoke_this_turn:  # a tool-only turn doesn't end the wait for audio
            self.last_model_end = time.time()
        self.spoke_this_turn = False

    async def _nudge_later(self, text: str, activity: int, after: float | None = None, question: int | None = None,
                           key: tuple | None = None) -> None:
        """The model promised to check, or searched and went quiet. If it hasn't moved on after a moment, tell it the
        next step. With a `key` (the question's stage), only real progress cancels the nudge: another search, an
        answer or escalation, a spoken answer, a new question. A breath of audio doesn't (seen live)."""
        delay = self.nudge_after_s if after is None else min(after, self.nudge_after_s)
        said = self.said_chars
        for _ in range(4):
            await asyncio.sleep(delay)
            if self.closed or not self.ready.is_set():
                return
            why = None
            if question is not None and self.turn.question != question:
                why = "new question"
            elif key is None:
                why = "model moved" if self.activity != activity else None
            elif not self.toolbox.still_open(self.turn, key):
                why = "progress"
            elif self.said_chars - said > 40:
                why = "answered aloud"
            if why:
                if key is not None:
                    self.store.log("nudge_dropped", reason=why)
                return
            if self.model_speaking or self.timer.speaking or self.tools_running:  # talking or working: look again soon
                continue
            due = getattr(self.toolbox, "nudge_due", None)
            if key is not None and due is not None and not due(key):
                return
            await self._say(text)
            await self.emit({"t": "nudge", "reason": "stalled after promising to check"})
            return

    def _cancelled(self, ids: list[str]) -> None:
        """Gemini cancelled these calls (the person talked over them): their sources can't be cited."""
        for cid in ids:
            for sid, before in self.call_offers.pop(cid, {}).items():
                if before is None:
                    self.turn.offered.pop(sid, None)
                else:
                    self.turn.offered[sid] = before
        self.store.log("tool_cancelled", ids=list(ids))

    async def _tool(self, fc: types.FunctionCall) -> types.FunctionResponse:
        name, args = fc.name or "", dict(fc.args or {})
        self.turn.add_tool(name)
        before = dict(self.turn.offered)
        # The screen shows each step as it starts (searching..., checking the lock-out...), then how it ended.
        await self.emit({"t": "tool_start", "id": fc.id, "name": name, "args": args})
        t0 = time.perf_counter()
        self.tools_running += 1
        try:
            result: dict[str, Any] = await self.toolbox.handle(name, args, self.turn)
        except Exception as e:
            log.exception("tool %s failed", name)
            result = {"ok": False, "error": f"tool failed: {type(e).__name__}"}
        finally:
            self.tools_running -= 1
        tool_ms = round((time.perf_counter() - t0) * 1000)
        search = result.pop("_search", None)  # where the SOP steps came from (Agent Search or local) and how long it took
        self.store.log("tool_ms", name=name, ms=tool_ms, search=(search or {}).get("source"))
        offered = {sid: before.get(sid) for sid, q in self.turn.offered.items() if before.get(sid) != q}
        if offered and fc.id:
            self.call_offers[fc.id] = offered
            if len(self.call_offers) > 32:  # only calls still in flight can be cancelled
                self.call_offers.pop(next(iter(self.call_offers)))
        self.turn.tool_done(name, result.get("ok") is not False)
        events = result.pop("_events", [])
        if result.pop("_grounded", False):
            self.await_grounded = True
            end = self._speech_end()[0]
            if end:  # no audio yet for this question: it ended then
                self.exchange_end = end
        await self.emit({"t": "tool", "id": fc.id, "name": name, "args": args, "result": result, "ms": tool_ms, "search": search})
        for ev in events:
            await self.emit(ev)
        return types.FunctionResponse(id=fc.id, name=name, response=result)
