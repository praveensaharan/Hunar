"""FastAPI app: technician voice screen, senior approval, ops view.

    .venv/bin/uvicorn --factory hunar.app:create --port 8400
"""

from __future__ import annotations

import contextlib
import hmac
import logging
import shutil
import threading
import time
from dataclasses import asdict

from fastapi import FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .audio import duration_s, resample, trim_silence, wav_to_pcm
from .bridge import LiveBridge
from .jira import JiraSync, from_settings as jira_from_settings
from . import a2a, agent_search, gates, manuals, onboard_api, persist, websearch
from .config import ROOT, Settings, load_settings, make_client
from . import roles
from .store import Store
from .tools import ToolBox

log = logging.getLogger("hunar")
WEB = ROOT / "web"
MAX_CLIP_BYTES = 2_000_000
MAX_CLIP_SECONDS = 30


def _quietly(fn) -> None:
    try:
        fn()
    except Exception as e:  # no credentials yet: the first real search will say so
        log.info("warm-up skipped: %s", e)


class Decision(BaseModel):
    text: str | None = None


def create(settings: Settings | None = None, live_client=None, jira_client=None, search_client=None,
           manual_client=None, web_client=None, *, host_plants: bool = True) -> FastAPI:
    s = settings or load_settings()
    # HUNAR_STATE_MIRROR (Cloud Run: a Cloud Storage volume): put data/ back before anything reads it, then keep copying
    # it there in the background. Only the top-level app does this; data/plants/ is inside data/ already.
    mirror = persist.from_settings(s) if host_plants else None
    if mirror:
        mirror.restore()
        mirror.start()
    store = Store(s.data_dir, s.seed_dir)
    # Agent Search over the SOP documents in Cloud Storage: a client passed in (tests), or one from AGENT_SEARCH_ENGINE.
    search = search_client if search_client is not None else agent_search.from_settings(s)
    # The makers' manuals (search_manual): a client passed in (tests), or one from MANUAL_SEARCH_ENGINE. Same token.
    manual_search = manual_client if manual_client is not None else manuals.from_settings(s, token=getattr(search, "token", None))
    # The last-resort web search (search_web): a client passed in (tests), or Gemini Flash + Google Search when WEB_SEARCH=1.
    web = web_client if web_client is not None else websearch.from_settings(s)
    warm = search if hasattr(search, "token") else manual_search if hasattr(manual_search, "token") else None
    if warm is not None:
        # fetch the access token now, so the first question (and the first search on /proof) doesn't wait for it
        threading.Thread(target=lambda: _quietly(warm.token.get), daemon=True, name="search-token").start()
    # Jira Cloud work orders: a JiraClient passed in (tests), or one built from the four JIRA_* settings, or none.
    jira = JiraSync(store, jira_client) if jira_client is not None else jira_from_settings(store, s)
    if jira:
        threading.Thread(target=jira.retry_all, daemon=True, name="jira-retry").start()  # anything left from last run
    clients: dict = {}

    def live():
        if live_client is not None:
            return live_client
        if "live" not in clients:
            clients["live"] = make_client(s, s.live_location)
        return clients["live"]

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        yield
        if mirror:
            mirror.stop()  # the last copy before Cloud Run stops this revision

    app = FastAPI(title="Hunar", lifespan=lifespan)
    app.state.store = store
    app.state.mirror = mirror
    app.state.jira = jira
    app.mount("/web", StaticFiles(directory=WEB), name="web")

    @app.get("/")
    def home():
        """The product page."""
        return FileResponse(WEB / "home.html")

    @app.get("/app")
    def index():
        """The app: Floor, Approvals and Ops screens."""
        return FileResponse(WEB / "index.html")

    @app.get("/demo")
    def demo():
        """The demo view: the Floor and the Approvals phone side by side, with the script."""
        return FileResponse(WEB / "demo.html")

    @app.get("/proof")
    def proof():
        """Live proof for judges: Agent Search, Jira and the Gemini Enterprise approval cards, running now."""
        return FileResponse(WEB / "proof.html")

    @app.get("/api/health")
    def health():
        return {"ok": True, "live_model": s.live_model, "live_location": s.live_location if not s.api_key else "gemini-api",
                "auth": "api_key" if s.api_key else "vertex_adc", "project_set": bool(s.project),
                "jira": {"enabled": bool(jira), "project": jira.project if jira else None},
                "agent_search": {"enabled": bool(search), "engine": getattr(search, "engine", None)},
                "manual_search": {"enabled": bool(manual_search), "engine": getattr(manual_search, "engine", None)},
                "web_search": {"enabled": bool(web), "engine": getattr(web, "engine", None)},
                "a2a": {"enabled": bool(s.a2a_url), "gemini_enterprise_app": s.gemini_enterprise_app}}

    # ---- live proof: what Jira and Agent Search hold right now, readable without a Jira login or a Google account ----
    jira_seen: dict = {"at": 0.0, "data": None}
    jira_seen_lock = threading.Lock()

    @app.get("/api/jira/issues")
    def jira_issues():
        """The work orders Hunar raised, read back from Jira Cloud's REST API (at most every 20 s)."""
        if not jira:
            return {"enabled": False, "issues": []}
        with jira_seen_lock:
            if jira_seen["data"] is not None and time.time() - jira_seen["at"] < 20:
                return jira_seen["data"]
            base = {"enabled": True, "project": jira.project, "site": jira.client.base,
                    "board": f"{jira.client.base}/jira/software/projects/{jira.project}/boards"}
            try:
                data = {**base, "ok": True, "issues": jira.recent(12), "fetched_at": time.time()}
            except Exception as e:  # Jira down or the token expired: say so, never a 500 on a public page
                log.warning("jira: could not list issues: %s", e)
                data = {**base, "ok": False, "issues": [], "error": type(e).__name__, "fetched_at": time.time()}
            jira_seen.update(at=time.time(), data=data)
            return data

    tries: list[float] = []  # when the proof page last searched (a public page: at most 20 searches a minute)
    tried: dict = {}  # (question, asset) -> (time, answer), so the preset questions cost one search each

    @app.get("/api/search/try")
    async def search_try(q: str = "", asset: str = ""):
        """One live Agent Search over the SOP PDFs, as research runs it: the chunks that came back and the SOP steps
        Hunar maps them to. Step text that needs isolation stays withheld, here as in a voice turn."""
        q = q.strip()[:200]
        if not q:
            raise HTTPException(400, "ask something")
        if search is None:
            return {"enabled": False}
        tag = gates.canonical_tag(asset) or ""
        tag = tag if tag in store.assets else ""
        now = time.time()
        seen = tried.get((q.lower(), tag))
        if seen and now - seen[0] < 300:
            return {**seen[1], "cached": True}
        tries[:] = [t for t in tries if now - t < 60]
        if len(tries) >= 20:
            raise HTTPException(429, "a lot of searches this minute; try again in a moment")
        tries.append(now)
        a = store.assets.get(tag)
        query = f"{a['name']} ({a['type']}): {q}" if a else q  # the same query research sends
        t0 = time.perf_counter()
        try:
            chunks = await search.chunks(query)
        except Exception as e:
            return {"enabled": True, "ok": False, "engine": search.engine, "error": type(e).__name__,
                    "ms": round((time.perf_counter() - t0) * 1000)}
        ms = round((time.perf_counter() - t0) * 1000)
        view = ToolBox(store, None)  # nobody has locked anything out here, so isolation steps stay withheld
        rows = agent_search.preview(chunks, store.sops)  # nobody is locked out here: lock-out text stays withheld
        hits = agent_search.rank_steps(chunks, store.sops, tag, q)
        out = {"enabled": True, "ok": True, "engine": search.engine, "location": getattr(search, "location", ""), "query": query,
               "asset": tag, "ms": ms, "chunks": rows,
               "steps": [view._step_view(sop, st, ToolBox._step_asset(sop, tag)) for sop, st in hits]}
        if len(tried) > 64:
            tried.clear()
        tried[(q.lower(), tag)] = (now, out)
        return out

    @app.get("/api/state")
    def state():
        return {
            "jira": {"enabled": bool(jira), "project": jira.project if jira else None, "url": jira.client.base if jira else None},
            "plant": store.plant,
            "assets": list(store.assets.values()),
            "sops": [{"id": x["id"], "title": x["title"], "applies": x["applies"], "steps": len(x["steps"])} for x in store.sops.values()],
            "know_how": [asdict(k) for k in sorted(store.know_how.values(), key=lambda k: -k.created_at)],
            "work_orders": [asdict(w) for w in sorted(store.work_orders.values(), key=lambda w: -w.created_at)],
            "alerts": [asdict(a) for a in sorted(store.alerts.values(), key=lambda a: -a.created_at)],
            "people": [{**p, "role_label": roles.LABELS.get(p["role"], p["role"])} for p in store.people.values()],
            "history": store.history,
            "metrics": store.metrics(),
            "live": {"model": s.live_model, "location": s.live_location},
            "agent_search": {"enabled": bool(search), "engine": getattr(search, "engine", None),
                             "bucket": s.docs_bucket},
            "manual_search": {"enabled": bool(manual_search), "engine": getattr(manual_search, "engine", None)},
            "web_search": {"enabled": bool(web), "engine": getattr(web, "engine", None)},
        }

    def _pin(pin: str | None) -> None:
        if s.approver_pin and pin != s.approver_pin:
            raise HTTPException(403, "senior PIN required")

    def _approver(pid: str | None, what: str) -> dict:
        """Who is pressing the button, and may their role do this?"""
        if not pid or pid not in store.people:
            raise HTTPException(400, "say who is approving (X-Approver header)")
        person = store.people[pid]
        if not roles.can_approve(person["role"], what):
            store.log("permission_blocked", role=person["role"], reason=f"{person['role']} cannot approve {what}")
            raise HTTPException(403, f"a {roles.LABELS[person['role']].lower()} cannot approve this")
        return person

    def _kh(kid: str):
        if kid not in store.know_how:
            raise HTTPException(404, "no such know-how")
        return store.know_how[kid]

    @app.post("/api/know-how/{kid}/approve")
    def approve(kid: str, body: Decision, x_approver_pin: str | None = Header(default=None),
                x_approver: str | None = Header(default=None)):
        _pin(x_approver_pin)
        _approver(x_approver, "know_how")
        _kh(kid)
        try:
            return asdict(store.decide(kid, True, body.text))
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.post("/api/know-how/{kid}/reject")
    def reject(kid: str, x_approver_pin: str | None = Header(default=None), x_approver: str | None = Header(default=None)):
        _pin(x_approver_pin)
        _approver(x_approver, "know_how")
        _kh(kid)
        try:
            return asdict(store.decide(kid, False))
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.post("/api/know-how/{kid}/clip")
    async def record_clip(kid: str, request: Request, x_approver_pin: str | None = Header(default=None),
                          x_approver: str | None = Header(default=None)):
        """The senior records their own voice for a tip (an original recording, never a clone)."""
        _pin(x_approver_pin)
        _approver(x_approver, "know_how")
        _kh(kid)
        body = await request.body()
        if not body or len(body) > MAX_CLIP_BYTES:
            raise HTTPException(413, "clip must be a WAV under 2 MB")
        try:
            pcm, rate = wav_to_pcm(body)
        except Exception:
            raise HTTPException(400, "send 16-bit PCM WAV")
        pcm = trim_silence(resample(pcm, rate, 16000))
        if not 1.0 <= duration_s(pcm) <= MAX_CLIP_SECONDS:
            raise HTTPException(400, f"clip must be 1 to {MAX_CLIP_SECONDS} seconds of speech")
        return asdict(store.set_clip(kid, pcm, 16000))

    @app.post("/api/work-orders/{wid}/{decision}")
    def decide_order(wid: str, decision: str, x_approver_pin: str | None = Header(default=None),
                     x_approver: str | None = Header(default=None)):
        """The shift supervisor approves or rejects a routed work order."""
        _pin(x_approver_pin)
        person = _approver(x_approver, "work_order")
        if wid not in store.work_orders or decision not in ("approve", "reject"):
            raise HTTPException(404, "no such work order or decision")
        try:
            if decision == "approve":
                w = store.raise_order(wid, by=person["name"])
                if jira:
                    w = jira.sync(wid)  # the supervisor's yes is what sends a routed order to Jira
            else:
                w = store.set_order_status(wid, "rejected", by=person["name"], allowed_from=("pending_approval",))
        except ValueError as e:
            raise HTTPException(409, str(e))
        return asdict(w)

    @app.post("/api/jira/retry")
    def jira_retry():
        """Send again every raised order Jira has not taken yet, and close the issues of cancelled orders."""
        if not jira:
            raise HTTPException(404, "Jira is not configured")
        n = jira.retry_all()
        left = sum(1 for w in store.work_orders.values() if jira.needs_sync(w))
        return {"ok": left == 0, "tried": n, "still_pending": left}

    @app.post("/api/alerts/{aid}/ack")
    def ack_alert(aid: str, x_approver_pin: str | None = Header(default=None), x_approver: str | None = Header(default=None)):
        _pin(x_approver_pin)
        person = _approver(x_approver, "alert")
        if aid not in store.alerts:
            raise HTTPException(404, "no such alert")
        try:
            return asdict(store.ack_alert(aid, person["name"]))
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.get("/api/clips/{name}")
    def clip(name: str):
        path = (store.clips / name).resolve()
        if path.parent != store.clips.resolve() or not path.name.endswith(".wav") or not path.exists():
            raise HTTPException(404, "no such clip")
        return FileResponse(path, media_type="audio/wav")

    # ---- Hunar Approvals for the Gemini Enterprise app (A2A + A2UI approval cards) ----
    # the cards' links (the senior's clip) must be this service's public URL, not the private relay's
    approvals = a2a.Approvals(store, jira, public_base=s.public_url or (s.a2a_url or "").removesuffix("/a2a"))

    @app.get("/.well-known/agent-card.json")
    @app.get("/a2a/.well-known/agent-card.json")
    def agent_card():
        if not s.a2a_url:
            raise HTTPException(404, "set HUNAR_A2A_URL to this service's /a2a URL")
        return a2a.agent_card(s.a2a_url, store.plant["plant"])

    def _a2a_person(headers) -> dict:
        email = a2a.user_email(headers)
        by_email = dict(s.a2a_people)
        pid = by_email.get(email) if email else None
        return store.people.get(pid or s.a2a_as) or store.person(None)

    @app.post("/a2a")
    async def a2a_rpc(request: Request):
        """A2A v0.3 JSON-RPC from the Gemini Enterprise app."""
        if not s.a2a_url:
            raise HTTPException(404, "set HUNAR_A2A_URL to this service's /a2a URL")
        headers = {k.lower(): v for k, v in request.headers.items()}
        relay_key = headers.get("x-hunar-relay")
        if relay_key is not None:
            # From the private relay (hunar/relay.py): Cloud Run let only Gemini Enterprise's service agent reach it.
            if not s.a2a_relay_key or not hmac.compare_digest(relay_key.encode(), s.a2a_relay_key.encode()):
                store.log("a2a_denied", reason="bad relay key", headers=sorted(h for h in headers if "auth" in h))
                return JSONResponse(a2a.error(None, -32001, "unauthorized: bad relay key"), status_code=401)
            caller = "relay"
        elif s.a2a_auth != "none":
            try:
                caller = a2a.verify_caller(headers, s.a2a_url, set(s.a2a_callers))
            except PermissionError as e:
                store.log("a2a_denied", reason=str(e), headers=sorted(h for h in headers if "auth" in h))
                return JSONResponse(a2a.error(None, -32001, f"unauthorized: {e}"), status_code=401)
        else:
            caller = "local"
        try:
            body = await request.json()
        except Exception:
            return JSONResponse(a2a.error(None, -32700, "parse error"), status_code=400)
        rpc_id, method, params = body.get("id"), body.get("method"), body.get("params") or {}
        message = params.get("message") or {}
        if method not in ("message/send", "message/stream"):
            return JSONResponse(a2a.error(rpc_id, -32601, f"method {method} not supported"))
        person = _a2a_person(headers)
        version = a2a.a2ui_version(message, headers.get("x-a2a-extensions"))
        parts = approvals.turn(message, person, version)
        store.log("a2a_turn", caller=caller, person=person["id"], a2ui=version, action=bool(a2a.user_action(message)))
        out = a2a.reply(rpc_id, message, parts)
        if method == "message/stream":
            return StreamingResponse(iter([a2a.sse(out)]), media_type="text/event-stream")
        return out

    @app.get("/approvals-preview")
    def approvals_preview():
        """The A2UI cards Gemini Enterprise renders, drawn by a small v0.8 renderer, for local checks and the demo."""
        return FileResponse(WEB / "a2ui.html")

    @app.post("/api/a2a/preview")
    async def a2a_preview(request: Request, x_approver_pin: str | None = Header(default=None),
                          x_approver: str | None = Header(default=None)):
        """The same turn as /a2a, for the preview page: the approver and PIN come from the page, like Approvals.
        Seeing what waits needs no PIN (the Approvals screen shows it too); a button press does."""
        if not x_approver or x_approver not in store.people:
            raise HTTPException(400, "say who is approving (X-Approver header)")
        message = (await request.json()).get("message") or {}
        if a2a.user_action(message):
            _pin(x_approver_pin)
        return {"parts": approvals.turn(message, store.people[x_approver], "0.8")}

    @app.get("/api/a2a/sample")
    def a2a_sample(as_: str = Query("ramesh", alias="as")):
        """A sample finding card from the real A2UI renderer, not saved (for /proof when nothing is waiting)."""
        return {"parts": approvals.sample(store.people.get(as_) or store.person(None))}

    @app.post("/api/reset")
    def reset(x_approver_pin: str | None = Header(default=None)):
        """Wipe the demo's work orders, findings, alerts and numbers. Needs the approver PIN when one is set."""
        if not s.allow_reset:
            raise HTTPException(403, "reset disabled")
        _pin(x_approver_pin)
        # keep recorded senior clips for seed tips; drop everything the demo created
        keep = {k.clip for k in store.know_how.values() if k.source == "seed" and k.clip}
        seed_clips = {k.id: (k.clip, k.clip_seconds, k.synthetic_clip) for k in store.know_how.values() if k.source == "seed" and k.clip}
        for name in ("know_how.json", "work_orders.json", "events.jsonl", "alerts.json"):
            (s.data_dir / name).unlink(missing_ok=True)
        for f in store.clips.glob("*.wav"):
            if f.name not in keep:
                f.unlink()
        store.__init__(s.data_dir, s.seed_dir)
        for kid, (clip_name, secs, synth) in seed_clips.items():
            if kid in store.know_how:
                k = store.know_how[kid]
                k.clip, k.clip_seconds, k.synthetic_clip = clip_name, secs, synth
        store._save()
        return {"ok": True}

    @app.websocket("/ws/technician")
    async def ws(websocket: WebSocket, user: str | None = None):
        await websocket.accept()
        person = store.person(user)

        async def send(msg: dict) -> None:
            await websocket.send_json(msg)

        async def recv() -> dict | None:
            try:
                return await websocket.receive_json()
            except (WebSocketDisconnect, RuntimeError):
                return None

        bridge = LiveBridge(client=live(), model=s.live_model, toolbox=ToolBox(store, person, jira=jira, search=search, manuals=manual_search, web=web), store=store,
                            send=send, recv=recv, voice=s.voice, vad_threshold=s.vad_threshold,
                            silence_ms=s.live_silence_ms)
        store.log("session_start", user=person["id"], role=person["role"])
        try:
            await bridge.run()
        finally:
            store.log("session_end")
            try:
                await websocket.close()
            except Exception:
                pass

    # ---- onboarding a new plant (/onboard), and every live plant's own copy of this app at /p/<plant>/ ----
    if host_plants:
        onboard_api.install(app, s, jira=jira, web_dir=WEB, build=lambda ps, jira_client: create(
            ps, live_client=live_client, jira_client=jira_client, manual_client=manual_search, web_client=web,
            host_plants=False))

    return app
