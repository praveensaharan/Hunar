"""FastAPI app: technician voice screen, senior approval, ops view.

    .venv/bin/uvicorn --factory hunar.app:create --port 8400
"""

from __future__ import annotations

import logging
import shutil
import threading
from dataclasses import asdict

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .audio import duration_s, resample, trim_silence, wav_to_pcm
from .bridge import LiveBridge
from .jira import JiraSync, from_settings as jira_from_settings
from .config import ROOT, Settings, load_settings, make_client
from . import roles
from .store import Store
from .tools import ToolBox

log = logging.getLogger("hunar")
WEB = ROOT / "web"
MAX_CLIP_BYTES = 2_000_000
MAX_CLIP_SECONDS = 30


class Decision(BaseModel):
    text: str | None = None


def create(settings: Settings | None = None, live_client=None, jira_client=None) -> FastAPI:
    s = settings or load_settings()
    store = Store(s.data_dir, s.seed_dir)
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

    app = FastAPI(title="Hunar")
    app.state.store = store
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

    @app.get("/api/health")
    def health():
        return {"ok": True, "live_model": s.live_model, "live_location": s.live_location if not s.api_key else "gemini-api",
                "auth": "api_key" if s.api_key else "vertex_adc", "project_set": bool(s.project),
                "jira": {"enabled": bool(jira), "project": jira.project if jira else None}}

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

    @app.post("/api/reset")
    def reset():
        if not s.allow_reset:
            raise HTTPException(403, "reset disabled")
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

        bridge = LiveBridge(client=live(), model=s.live_model, toolbox=ToolBox(store, person, jira=jira), store=store,
                            send=send, recv=recv, voice=s.voice, vad_threshold=s.vad_threshold)
        store.log("session_start", user=person["id"], role=person["role"])
        try:
            await bridge.run()
        finally:
            store.log("session_end")
            try:
                await websocket.close()
            except Exception:
                pass

    return app
