"""The equipment makers' manuals, searched with Agent Search (scripts/sync_reference.py builds the index).

These are general manuals for a type of equipment. They are not this plant's approved procedures and not any one
machine's own manual, and code keeps it that way:
- only documents listed in seed/manuals.json come back, and only those for the asked-about asset's type of equipment
  (a submersible pump's manual never answers for a horizontal pump);
- a sentence that describes hands-on work on the machine (remove, tighten, replace, align, grease...) is withheld until
  that asset is isolated in this session, the same rule as SOP isolation steps;
- each passage gets an id (MAN-PHL-p18) that the cite gate checks like any other source.
If the search is slow or down, the tool says so and the model escalates instead.
"""

from __future__ import annotations

import asyncio
import html
import json
import re
from pathlib import Path, PurePosixPath

from .agent_search import AgentSearch

# Hands-on work on the machine. Deliberately broad: a withheld sentence costs a lock-out, a leaked one could cost a hand.
HANDS_ON = re.compile(
    r"\b(?:remov|dismantl|disassembl|dismount|reassembl|re-assembl|unbolt|unscrew|loosen|slacken|tighten|torqu|replac|"
    r"renew|instal|refit|withdraw|uncoupl|decoupl|disconnect|realign|align|shim|repack|re-pack|regreas|re-?lubricat|"
    r"refill|top(?:ping)? up|flush|jack|hammer|lever|puller|spanner|wrench|screwdriver|insert|adjust|"
    r"clean(?:ing)? (?:the|out|it)|lift(?:ing)? (?:the|it|out)|rotate the shaft|turn the shaft|by hand|"
    r"fit(?:ting)? (?:the|a|new)|press(?:ing)? (?:on|off) the|heat(?:ing)? the)\w*"
    # lubricating and greasing as actions; "lubricating oil" or "lack of grease" describe a cause, not a step
    r"|\blubricate\b|\b(?:lubricat|greas)(?:es|ing) (?:the|it|them|every|each|bearings?|nipples?|with)\b"
    r"|\bgrease (?:the|it|them|every|each|bearings?|nipples?)\b|\bbe (?:re-?)?(?:lubricated|greased)\b|\bgrease gun\b",
    re.I,
)
_SENTENCE = re.compile(r"(?<=[.!?;])\s+|\s*[•▪]\s*|\n+")
_TAGS = re.compile(r"<[^>]+>")


_MARKDOWN = re.compile(r"\*\*|__|`|^\s*#+\s*|^\s*[*•-]\s+", re.M)


def clean(text: str) -> str:
    """Agent Search marks the answer with <b>...</b> and escapes &, and Gemini may answer in Markdown: plain text for
    speech and the screen."""
    return " ".join(_MARKDOWN.sub("", html.unescape(_TAGS.sub("", text or ""))).split())


def redact(text: str, pattern: re.Pattern = HANDS_ON,
           marker: str = "[hands-on step withheld until isolated]") -> tuple[str | None, int]:
    """(the text with hands-on sentences withheld, how many were withheld). None when nothing is left."""
    kept, withheld, gap = [], 0, False
    for s in (x.strip() for x in _SENTENCE.split(text or "")):
        if not s:
            continue
        if pattern.search(s):
            withheld += 1
            if not gap:
                kept.append(marker)
            gap = True
        else:
            kept.append(s)
            gap = False
    if not any(not k.startswith("[") for k in kept):
        return None, withheld
    return " ".join(kept), withheld


def load_catalog(path: Path) -> dict[str, dict]:
    """seed/manuals.json -> {document name (PDF stem): entry}."""
    if not path.exists():
        return {}
    return {m["doc"]: m for m in json.loads(path.read_text("utf-8"))["manuals"]}


def applies(entry: dict, asset: dict | None) -> bool:
    """Does this manual cover this asset's type of equipment? Any manual does when no asset was named."""
    if asset is None:
        return True
    kind = asset.get("type", "").lower()
    return any(f == "*" or f.lower() in kind for f in entry.get("for", []))


class ManualSearch(AgentSearch):
    """Extractive answers (verbatim, with page numbers) from the reference library's Enterprise-tier search app."""

    def __init__(self, project: str, engine: str = "hunar-reference-search", location: str = "global",
                 timeout: float = 4.0, **kw):
        super().__init__(project, engine=engine, location=location, timeout=timeout, **kw)

    async def passages(self, query: str, page_size: int = 5) -> list[dict]:
        """[{doc, page, text}] best first. Raises on HTTP errors and timeouts (the tool reports it)."""
        token = await asyncio.to_thread(self.token.get)
        body = {"query": query[:500], "pageSize": page_size,
                "spellCorrectionSpec": {"mode": "SUGGESTION_ONLY"},
                "queryExpansionSpec": {"condition": "DISABLED"},
                "contentSearchSpec": {"extractiveContentSpec": {"maxExtractiveAnswerCount": 2}}}
        r = await self.http().post(self.url, json=body, timeout=self.timeout,
                                   headers={"Authorization": f"Bearer {token}", "X-Goog-User-Project": self.project})
        r.raise_for_status()
        out = []
        for res in r.json().get("results", []):
            d = (res.get("document") or {}).get("derivedStructData") or {}
            doc = PurePosixPath(d.get("link", "")).stem
            for a in d.get("extractive_answers") or []:
                text = clean(a.get("content", ""))
                if text:
                    out.append({"doc": doc, "page": str(a.get("pageNumber") or ""), "text": text})
        return out


def from_settings(s, token=None) -> ManualSearch | None:
    """On when MANUAL_SEARCH_ENGINE is set (scripts/sync_reference.py builds it) and a project is known."""
    if not s.manual_search_engine or not s.project:
        return None
    return ManualSearch(s.project, engine=s.manual_search_engine, location=s.agent_search_location,
                        timeout=s.manual_search_timeout, token=token)
