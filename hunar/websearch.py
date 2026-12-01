"""The last resort: a web search with Gemini Flash and Grounding with Google Search, behind the same code gates.

Used only when the plant's own sources (research) and the makers' manuals (search_manual) had nothing for this
question. What comes back is unverified, and code keeps it that way:
- only sentences that Google's grounding ties to a web page are kept; anything Gemini added from memory is dropped;
- every hands-on sentence is withheld, even after lock-out: the web never gives hands-on instructions;
- the passage is labelled as web text and the model is told to escalate as well;
- nothing about the plant goes to Google: the query is the equipment type and the problem, never the plant or a person.
Google's search suggestions travel with the result so the screen can show them, as Grounding with Google Search asks.
"""

from __future__ import annotations

import asyncio
import re

from .manuals import HANDS_ON, clean

# On the web, also anything that defeats a protection ("bypass the high temperature switch"). A cause such as "a valve
# bypassing the cooler" is not advice and passes.
WEB_HANDS_ON = re.compile(
    HANDS_ON.pattern + r"|\b(?:bypass|overrid|jumper|defeat|disabl|short(?:ing)? out)\w*(?: [\w-]+){0,3} "
    r"(?:switch|switches|trip|trips|interlock|protection|safety|alarm|sensor|relay|guard|limit|shutdown|thermostat)\b",
    re.I)


def held_words(text: str, pattern: re.Pattern) -> list[str]:
    """The words that made sentences count as hands-on, for the screen and the log."""
    return sorted({" ".join(m.group(0).lower().split()[:3]) for m in pattern.finditer(text or "")})[:5]
WEB_MARKER = "[hands-on advice from the web withheld]"

INSTRUCTION = ("You help a maintenance technician at a cement plant. Answer only from the Google Search results, in at "
               "most three short sentences: likely causes, normal readings or limits, and what can be checked by looking, "
               "listening or reading a gauge. Do not give hands-on repair, adjustment or dismantling steps. If the results "
               "don't answer the question, say only: no clear answer.")


class WebSearch:
    """About one call in six stalls on Google's side for 15 s or more, so a call still running after `hedge_after`
    seconds gets a twin, and the first good answer wins. Past `timeout` the tool says so and the model escalates."""

    def __init__(self, settings=None, model: str = "", timeout: float = 10.0, hedge_after: float = 4.5, client=None):
        self.settings, self.model, self.timeout, self.hedge_after = settings, model, timeout, hedge_after
        self._client = client
        self.engine = f"Google Search via {model}"

    def client(self):
        if self._client is None:
            from google import genai
            from google.genai import types

            s = self.settings
            # No hidden retries: the hedged call below is the retry, and it keeps to the voice turn's deadline.
            opts = types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1))
            self._client = (genai.Client(api_key=s.api_key, http_options=opts) if s.api_key else
                            genai.Client(vertexai=True, project=s.project, location=s.flash_location, http_options=opts))
        return self._client

    async def answer(self, question: str) -> dict:
        """{text, sentences: [{text, sites}], queries, sites: [{domain, title, uri}], rendered}. Text holds only
        sentences that grounding ties to a page. Raises on errors and timeouts (the tool reports it)."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.timeout
        running = {asyncio.ensure_future(self._ask(question))}
        hedged, error = False, None
        try:
            while running:
                left = deadline - loop.time()
                if left <= 0:
                    break
                done, running = await asyncio.wait(running, timeout=left if hedged else min(left, self.hedge_after),
                                                   return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    if task.exception() is None:
                        return task.result()
                    error = task.exception()
                if not hedged:
                    hedged = True
                    running.add(asyncio.ensure_future(self._ask(question)))
            raise error or TimeoutError(f"no web answer in {self.timeout:.0f} s")
        finally:
            for task in running:
                task.cancel()

    async def _ask(self, question: str) -> dict:
        from google.genai import types

        cfg = types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())], system_instruction=INSTRUCTION, temperature=0.2,
            thinking_config=types.ThinkingConfig(thinking_level="LOW"))
        r = await self.client().aio.models.generate_content(model=self.model, contents=question[:400], config=cfg)
        cand = r.candidates[0] if r.candidates else None
        gm = getattr(cand, "grounding_metadata", None)
        if gm is None:
            return {"text": "", "sentences": [], "queries": [], "sites": [], "rendered": None}
        sites = []
        for ch in gm.grounding_chunks or []:
            w = ch.web
            if w is not None:
                sites.append({"domain": w.domain or w.title or "", "title": w.title or w.domain or "", "uri": w.uri or ""})
        sentences, seen = [], set()
        for sup in gm.grounding_supports or []:
            text = clean(getattr(sup.segment, "text", "") or "")
            idx = [i for i in (sup.grounding_chunk_indices or []) if 0 <= i < len(sites)]
            if text and idx and text not in seen:
                seen.add(text)
                text = text if text[-1] in ".!?…" else text + "."  # grounding segments drop the full stop
                sentences.append({"text": text, "sites": list(dict.fromkeys(sites[i]["domain"] for i in idx))})
        sentences = sentences[:4]  # a spoken answer: a few grounded sentences, not an article
        entry = getattr(gm, "search_entry_point", None)
        return {"text": " ".join(s["text"] for s in sentences), "sentences": sentences,
                "queries": list(gm.web_search_queries or []), "sites": sites,
                "rendered": getattr(entry, "rendered_content", None)}


def from_settings(s) -> WebSearch | None:
    """On when WEB_SEARCH=1 and Vertex (or a Gemini API key) is available."""
    if not s.web_search or not (s.project or s.api_key):
        return None
    return WebSearch(s, model=s.web_search_model or s.flash_model, timeout=s.web_search_timeout,
                     hedge_after=s.web_search_hedge)
