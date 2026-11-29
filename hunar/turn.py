"""What the bridge has heard so far, handed to tools and gates.

A "segment" is everything the person said (text and audio) between two model
turns. Tools see the open segment plus the last few closed ones, which is
enough to verify a quote and cut the expert's own clip.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .gates import normalize, quote_score

MAX_SEGMENT_BYTES = 16000 * 2 * 90  # 90 s of 16 kHz audio


@dataclass
class Segment:
    text: str = ""
    pcm: bytearray = field(default_factory=bytearray)
    after_turn: int = 0  # how many model turns had finished when this person started speaking
    confirmed_isolation: bool = False  # these words already confirmed one lock-out; they can't confirm another


@dataclass
class Turn:
    mode: str
    open: Segment = field(default_factory=Segment)
    closed: deque = field(default_factory=lambda: deque(maxlen=6))
    model_text: str = ""  # output transcription of the current model turn
    tools: list[str] = field(default_factory=list)  # tools called in the current model turn
    # Tools called since the person last spoke. The Live API often ends a turn
    # after a tool call and speaks the answer in the next one, so grounding is
    # judged per exchange, not per model turn.
    exchange_tools: list[str] = field(default_factory=list)
    awaiting_person: bool = False
    _new_heard: str = ""
    offered: set[str] = field(default_factory=set)  # claim ids search returned this session
    model_turns: int = 0

    def add_audio(self, pcm: bytes) -> None:
        self.open.pcm.extend(pcm)
        if len(self.open.pcm) > MAX_SEGMENT_BYTES:
            del self.open.pcm[: len(self.open.pcm) - MAX_SEGMENT_BYTES]

    def add_heard(self, text: str) -> None:
        # A new exchange starts when the person really says something, not on
        # a one-syllable blip that noise turned into text.
        if self.awaiting_person:
            self._new_heard += text
            if len(normalize(self._new_heard)) >= 6:
                self.exchange_tools = []
                self.awaiting_person = False
                self._new_heard = ""
        self.open.text += text

    def add_tool(self, name: str) -> None:
        self.tools.append(name)
        self.exchange_tools.append(name)

    def heard_recent(self) -> str:
        return "".join(s.text for s in self.closed) + self.open.text

    def segments(self) -> list[Segment]:
        return [*self.closed, self.open]

    def best_segment(self, quote: str) -> tuple[Segment | None, float]:
        """The segment where the expert said `quote` (newest wins ties)."""
        best, score = None, 0.0
        for seg in self.segments():
            s = quote_score(quote, seg.text)
            if s >= score and seg.text:
                best, score = seg, s
        return best, score

    def close(self) -> None:
        """Called when the model finishes a turn."""
        if self.open.text.strip() or len(self.open.pcm) > 16000:
            self.closed.append(self.open)
        self.model_turns += 1
        self.open = Segment(after_turn=self.model_turns)
        self.model_text = ""
        self.tools = []
        self.awaiting_person = True

    def heard_after(self, model_turn: int) -> str:
        """Everything the person said after model turn `model_turn` finished."""
        return " ".join(s.text for s in self.segments() if s.after_turn > model_turn)
