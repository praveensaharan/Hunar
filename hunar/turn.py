"""What the bridge has heard so far, handed to tools and gates.

A "segment" is everything the person said (text and audio) between two model
turns. Tools see the open segment plus the last few closed ones, which is
enough to verify a quote and cut the expert's own clip.

A "question" starts each time the person really says something after the model
finished or was talked over. Sources found by a search belong to the question
they were found for, so an answer to a new question can't cite what was looked
up for the one before it.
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
    # Tools that grounded an answer since the person last spoke. The Live API often ends a turn
    # after a tool call and speaks the answer in the next one, so grounding is
    # judged per exchange, not per model turn.
    exchange_tools: list[str] = field(default_factory=list)
    awaiting_person: bool = False
    _new_heard: str = ""
    question: int = 0  # the person's current question; a new one starts when they speak after the model's turn
    offered: dict[str, int] = field(default_factory=dict)  # source id -> the question a search returned it for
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
                self.question += 1
        self.open.text += text

    def offer(self, source_id: str) -> None:
        """A search returned this source for the current question."""
        self.offered[source_id] = self.question

    def offered_now(self) -> set[str]:
        """Sources returned for the question being answered now."""
        return {i for i, q in self.offered.items() if q == self.question}

    def add_tool(self, name: str) -> None:
        self.tools.append(name)

    def tool_done(self, name: str, ok: bool) -> None:
        """A refused cite (say, of an earlier question's sources) doesn't ground the answer. Other refusals
        do: a duplicate warning or a role limit is what the model then says."""
        if ok or name != "cite":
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
