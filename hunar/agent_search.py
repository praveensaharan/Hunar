"""Agent Search (formerly Vertex AI Search) over the plant's SOP documents in Cloud Storage.

The SOP PDFs sit in a Cloud Storage bucket and an Agent Search data store indexes them with the layout parser and
small chunks (scripts/sync_sops.py builds all of it). On each question `research` / `search_sop` ask Agent Search
for the best chunks and this module maps every chunk back to the SOP steps it contains, by document and by step text.

The gates don't change: chunk text never reaches the model. Only step ids leave this module, and tools.py turns
them into the same step views as before, so isolation steps stay withheld until a confirmed lock. If Agent Search
is slow or down, tools.py falls back to the local word overlap and logs it.

REST with Application Default Credentials, so no extra client library.
"""

from __future__ import annotations

import asyncio
import re
import threading
import time
from pathlib import PurePosixPath

import httpx

API = "https://discoveryengine.googleapis.com/v1"
SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]
_WORDS = re.compile(r"[a-z0-9]+")


class Token:
    """An ADC access token, refreshed when it is about to expire. Safe to share across threads."""

    def __init__(self, credentials=None):
        self._creds = credentials
        self._lock = threading.Lock()

    def get(self) -> str:
        with self._lock:
            if self._creds is None:
                import google.auth

                self._creds, _ = google.auth.default(scopes=SCOPES)
            if not self._creds.valid or (self._creds.expiry and self._creds.expiry.timestamp() - time.time() < 120):
                import google.auth.transport.requests

                self._creds.refresh(google.auth.transport.requests.Request())
            return self._creds.token


def norm(text: str) -> str:
    return " ".join(_WORDS.findall((text or "").lower()))


def sop_id_from_uri(uri: str) -> str:
    """gs://bucket/sops/SOP-P101-02.pdf -> SOP-P101-02"""
    return PurePosixPath(uri or "").stem


def step_key(text: str, words: int = 9) -> str:
    """The start of a step, normalised: enough to find it in a chunk however the layout parser broke the lines."""
    return " ".join(norm(text).split()[:words])


def _overlap(a: str, b: str) -> float:
    wa, wb = set(norm(a).split()), set(norm(b).split())
    return len(wa & wb) / len(wa) if wa and wb else 0.0


def rank_steps(chunks: list[dict], sops: dict[str, dict], tag: str = "", query: str = "",
               limit: int = 6) -> list[tuple[dict, dict]]:
    """Agent Search chunks, best first -> [(sop, step)] best first, for SOPs that apply to this asset.

    A step counts when its opening words appear in a returned chunk. Agent Search decides which SOPs answer the
    question (the best SOP's steps get +1, the next +1/2, ...); within them, the steps that share the most words with
    the question come first. Documents Hunar doesn't know (not in seed/sops) are skipped, so the index can never
    introduce a source the gates haven't seen.
    """
    sop_rank: dict[str, int] = {}
    found: dict[str, tuple[dict, dict]] = {}
    for ch in chunks:
        sop = sops.get(ch.get("sop_id", ""))
        if not sop or (tag and sop["applies"] not in ("all", tag)):
            continue
        body = norm(ch.get("content", ""))
        for st in sop["steps"]:
            sid = f"{sop['id']}#{st['n']}"
            if sid not in found and step_key(st["text"]) in body:
                sop_rank.setdefault(sop["id"], len(sop_rank))
                found[sid] = (sop, st)
    scored = sorted(found.values(), key=lambda h: (-(1 / (1 + sop_rank[h[0]["id"]]) + _overlap(query, h[1]["text"])),
                                                   sop_rank[h[0]["id"]], h[1]["n"]))
    return scored[:limit]


class AgentSearch:
    """Chunk-mode search on one Agent Search app (engine)."""

    def __init__(self, project: str, engine: str = "hunar-search", location: str = "global", timeout: float = 2.5,
                 token: Token | None = None, http: httpx.AsyncClient | None = None):
        self.project, self.engine, self.location, self.timeout = project, engine, location, timeout
        self.token = token or Token()
        self._http = http
        host = "discoveryengine.googleapis.com" if location == "global" else f"{location}-discoveryengine.googleapis.com"
        self.url = (f"https://{host}/v1/projects/{project}/locations/{location}/collections/default_collection/"
                    f"engines/{engine}/servingConfigs/default_search:search")

    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self.timeout)
        return self._http

    async def chunks(self, query: str, page_size: int = 8) -> list[dict]:
        """[{sop_id, content, uri}] best first. Raises on HTTP errors and timeouts (the caller falls back)."""
        token = await asyncio.to_thread(self.token.get)
        body = {"query": query[:500], "pageSize": page_size,
                # Keywords come from the model already in English: no spelling fixes or query expansion (faster).
                "spellCorrectionSpec": {"mode": "SUGGESTION_ONLY"},
                "queryExpansionSpec": {"condition": "DISABLED"},
                "contentSearchSpec": {"searchResultMode": "CHUNKS", "chunkSpec": {"numPreviousChunks": 0, "numNextChunks": 0}}}
        r = await self.http().post(self.url, json=body, timeout=self.timeout,
                                   headers={"Authorization": f"Bearer {token}", "X-Goog-User-Project": self.project})
        r.raise_for_status()
        out = []
        for res in r.json().get("results", []):
            ch = res.get("chunk") or {}
            uri = (ch.get("documentMetadata") or {}).get("uri", "")
            out.append({"sop_id": sop_id_from_uri(uri), "content": ch.get("content", ""), "uri": uri})
        return out


def from_settings(s) -> AgentSearch | None:
    """On when AGENT_SEARCH_ENGINE is set (scripts/sync_sops.py prints it) and a project is known."""
    if not s.agent_search_engine or not s.project:
        return None
    return AgentSearch(s.project, engine=s.agent_search_engine, location=s.agent_search_location,
                       timeout=s.agent_search_timeout)
