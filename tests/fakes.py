"""A scripted stand-in for the Gemini Live client, so the bridge runs offline."""

from __future__ import annotations

import asyncio
import math
import queue
import struct
from contextlib import asynccontextmanager

from google.genai import types


class FakeSession:
    def __init__(self):
        self.batches: queue.Queue = queue.Queue()
        self.audio_bytes = 0
        self.video_frames = 0
        self.texts: list[str] = []
        self.tool_responses: list[types.FunctionResponse] = []

    # what the bridge sends
    async def send_realtime_input(self, audio=None, video=None, text=None):
        if audio is not None:
            self.audio_bytes += len(audio.data)
        if video is not None:
            self.video_frames += 1

    async def send_client_content(self, turns=None, turn_complete=True):
        self.texts.append(turns.parts[0].text)

    async def send_tool_response(self, function_responses):
        self.tool_responses.extend(function_responses)

    # what the test scripts
    def push(self, *messages: types.LiveServerMessage):
        self.batches.put(list(messages))

    async def receive(self):
        while True:
            try:
                batch = self.batches.get_nowait()
                break
            except queue.Empty:
                await asyncio.sleep(0.01)
        for m in batch:
            yield m


class FakeClient:
    def __init__(self):
        self.session = FakeSession()
        self.configs: list[types.LiveConnectConfig] = []
        self.aio = self
        self.live = self

    @asynccontextmanager
    async def connect(self, model, config):
        self.configs.append(config)
        yield self.session


# ---- message builders ----
def heard(text: str) -> types.LiveServerMessage:
    return types.LiveServerMessage(
        server_content=types.LiveServerContent(input_transcription=types.Transcription(text=text))
    )


def said(text: str, audio: bytes = b"\x00\x01" * 2400, complete: bool = True) -> list[types.LiveServerMessage]:
    return [
        types.LiveServerMessage(
            server_content=types.LiveServerContent(
                model_turn=types.Content(
                    role="model", parts=[types.Part(inline_data=types.Blob(data=audio, mime_type="audio/pcm;rate=24000"))]
                ),
                output_transcription=types.Transcription(text=text),
            )
        ),
        types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=complete)),
    ]


def call(name: str, call_id: str = "c1", **args) -> types.LiveServerMessage:
    return types.LiveServerMessage(
        tool_call=types.LiveServerToolCall(function_calls=[types.FunctionCall(id=call_id, name=name, args=args)])
    )


def tone(seconds: float, amp: float = 0.3, rate: int = 16000) -> bytes:
    n = int(seconds * rate)
    return b"".join(struct.pack("<h", int(amp * 32767 * math.sin(2 * math.pi * 220 * i / rate))) for i in range(n))


def silence(seconds: float, rate: int = 16000) -> bytes:
    return bytes(int(seconds * rate) * 2)


def interrupted() -> types.LiveServerMessage:
    """The person talked over the model (Gemini's barge-in signal)."""
    return types.LiveServerMessage(server_content=types.LiveServerContent(interrupted=True))


def cancelled(*call_ids: str) -> types.LiveServerMessage:
    """Gemini cancelled tool calls because the person talked over them."""
    return types.LiveServerMessage(tool_call_cancellation=types.LiveServerToolCallCancellation(ids=list(call_ids)))
