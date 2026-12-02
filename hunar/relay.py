"""Hunar Approvals' front door for Gemini Enterprise: a private Cloud Run service that relays /a2a to Hunar.

Why it exists: Gemini Enterprise calls the agent with a Google-signed ID token in X-Serverless-Authorization. Hunar's
own service is public (the screens, /proof), and on a public service Cloud Run removes the token's signature before the
container sees it, yet passes forged tokens through too. So Hunar can't tell a real call from a forged one by itself.

This relay runs as its own Cloud Run service with the invoker check on, and only the Gemini Enterprise service agent
may invoke it, so Cloud Run checks every token before a request gets here. The relay forwards the call to Hunar's
/a2a with a shared key (HUNAR_A2A_RELAY_KEY, from Secret Manager), and Hunar accepts it only with that key.

    uvicorn --factory hunar.relay:create --host 0.0.0.0 --port 8080      (Hunar's own image, another command)

Settings: HUNAR_A2A_RELAY_TO (Hunar's public /a2a URL) and HUNAR_A2A_RELAY_KEY.
"""

from __future__ import annotations

import os

import httpx
from fastapi import FastAPI, Request, Response

# Gemini Enterprise's ID token (X-Serverless-Authorization) stops here: Cloud Run has already checked it.
# Authorization is passed on: with end-user OAuth it carries the user's own access token (a2a.user_email).
FORWARD = ("content-type", "accept", "x-a2a-extensions", "authorization")


def create(target: str | None = None, key: str | None = None, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    target = target or os.environ["HUNAR_A2A_RELAY_TO"]
    key = key or os.environ["HUNAR_A2A_RELAY_KEY"]
    base = target.removesuffix("/a2a")
    client = httpx.AsyncClient(timeout=30, transport=transport)
    app = FastAPI(title="Hunar Approvals relay")

    async def relay(method: str, url: str, request: Request) -> Response:
        headers = {k: v for k, v in request.headers.items() if k.lower() in FORWARD}
        headers["x-hunar-relay"] = key
        r = await client.request(method, url, headers=headers, content=await request.body())
        return Response(r.content, status_code=r.status_code, media_type=r.headers.get("content-type"))

    @app.post("/a2a")
    async def a2a(request: Request):
        return await relay("POST", target, request)

    @app.get("/.well-known/agent-card.json")
    @app.get("/a2a/.well-known/agent-card.json")
    async def card(request: Request):
        return await relay("GET", f"{base}/.well-known/agent-card.json", request)

    @app.get("/")
    def health():
        return {"ok": True, "relays_to": target}

    return app
