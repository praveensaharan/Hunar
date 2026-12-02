"""HTTP for onboarding a plant (/onboard and /api/onboard/...), and serving every live plant at /p/<plant>/.

A live plant runs its own copy of the app (hunar.app.create), mounted at /p/<plant>/: its own Store over its own
seed and state folders, its own Jira project, and the same tools, gates, roles and screens as the sample plant. Its
technicians open /p/<plant>/app. The sample plant stays at /app, untouched.

Every onboarding call needs the admin PIN when one is set (ADMIN_PIN, or APPROVER_PIN when that is unset): it holds
people's names and creates projects on the Jira site.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
from pathlib import Path
from typing import Callable

from fastapi import Body, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.routing import Mount

from . import gates, roles
from .onboarding import (INDUSTRIES, LANGUAGES, MAX_DOC_BYTES, MAX_TABLE_BYTES, Invalid, NotFound, Onboarding,
                         import_assets, jira_check, jira_connect, jira_create)

log = logging.getLogger("hunar.onboard")


def install(app: FastAPI, s, *, jira, web_dir: Path, build: Callable) -> Onboarding:
    """build(settings, jira_client or None) -> the FastAPI app for one plant."""
    ob = Onboarding(s.data_dir / "plants", s.seed_dir)
    hosted: dict[str, tuple[FastAPI, str | None]] = {}  # plant id -> (its app, its Jira project key)
    pin = s.admin_pin or s.approver_pin
    reserved = jira.project if jira else None  # the sample plant's project: never handed to another plant
    app.state.onboarding = ob
    app.state.plants = hosted

    def serve(rec: dict) -> None:
        """Mount (or refresh) a live plant's app. Its runtime state on disk is kept; the published seed is re-read."""
        pid, p = rec["id"], ob.paths(rec["id"])
        key = rec["jira"].get("key") if rec["jira"].get("mode") in ("created", "existing") else None
        if pid in hosted and hosted[pid][1] == key:
            hosted[pid][0].state.store.__init__(p.state, p.seed)
            return
        ps = dataclasses.replace(s, data_dir=p.state, seed_dir=p.seed, agent_search_engine=None, docs_bucket=None,
                                 jira_project_key=None, a2a_url=None, gemini_enterprise_app=None, onboarding=False)
        sub = build(ps, jira.client.for_project(key) if jira and key else None)
        path = f"/p/{pid}"
        app.router.routes[:] = [r for r in app.router.routes if not (isinstance(r, Mount) and r.path == path)]
        app.mount(path, sub, name=f"plant-{pid}")
        hosted[pid] = (sub, key)

    for rec in ob.live():
        try:
            serve(rec)
        except Exception as e:  # one broken plant folder must not stop the server
            log.warning("onboarding: could not serve %s: %s", rec.get("id"), e)

    if not s.onboarding:
        return ob

    def admin(given: str | None) -> None:
        if pin and given != pin:
            raise HTTPException(403, "admin PIN required")

    def view(rec: dict) -> dict:
        return {**ob.view(rec), "serving": rec["id"] in hosted}

    def guarded(fn, *args):
        try:
            return fn(*args)
        except Invalid as e:
            raise HTTPException(422, {"message": e.message, "errors": e.errors})
        except NotFound:
            raise HTTPException(404, "no such plant or document")

    async def body(request: Request, limit: int) -> bytes:
        size = request.headers.get("content-length")
        if size and size.isdigit() and int(size) > limit:
            raise HTTPException(413, f"files up to {limit // 1_000_000} MB")
        data = await request.body()
        if len(data) > limit:
            raise HTTPException(413, f"files up to {limit // 1_000_000} MB")
        return data

    def need_jira():
        if not jira:
            raise HTTPException(409, "Jira isn't connected on this server")
        return jira.client

    @app.get("/onboard")
    def onboard_page():
        """The onboarding wizard for a new plant."""
        return FileResponse(web_dir / "onboard.html")

    @app.get("/api/onboard/config")
    def onboard_config():
        """What the wizard needs before the PIN: whether it needs one, and whether Jira is connected."""
        return {"pin_required": bool(pin), "languages": LANGUAGES, "industries": INDUSTRIES,
                "isolation_methods": [{"id": k, **{f: m[f] for f in ("label", "noun", "help", "example")}}
                                      for k, m in gates.ISOLATION_METHODS.items()],
                "roles": [{"id": r, "label": roles.LABELS[r]} for r in roles.ROLES],
                "jira": {"enabled": bool(jira), "site": jira.client.base if jira else None, "reserved": reserved},
                "limits": {"doc_mb": MAX_DOC_BYTES // 1_000_000, "table_mb": MAX_TABLE_BYTES // 1_000_000}}

    @app.get("/api/onboard")
    def onboard_list(x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        return {"plants": [ob.summary(r) for r in ob.all()]}

    @app.post("/api/onboard")
    def onboard_create(data: dict = Body(...), x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        return view(guarded(ob.create, str(data.get("plant") or "")))

    @app.get("/api/onboard/{pid}")
    def onboard_get(pid: str, x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        return view(guarded(ob.get, pid))

    @app.delete("/api/onboard/{pid}")
    def onboard_delete(pid: str, x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        guarded(ob.delete, pid)
        return {"ok": True}

    @app.put("/api/onboard/{pid}/profile")
    def onboard_profile(pid: str, data: dict = Body(...), x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        return view(guarded(ob.set_profile, pid, data))

    @app.put("/api/onboard/{pid}/people")
    def onboard_people(pid: str, data: dict = Body(...), x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        return view(guarded(ob.set_people, pid, data.get("people")))

    @app.put("/api/onboard/{pid}/equipment")
    def onboard_equipment(pid: str, data: dict = Body(...), x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        return view(guarded(ob.set_assets, pid, data.get("assets")))

    @app.post("/api/onboard/{pid}/equipment/import")
    async def onboard_equipment_import(pid: str, request: Request, name: str = "", x_admin_pin: str | None = Header(default=None)):
        """Read an equipment list (.csv or .xlsx). Nothing is saved: the wizard shows the rows first."""
        admin(x_admin_pin)
        guarded(ob.get, pid)
        data = await body(request, MAX_TABLE_BYTES)
        return guarded(import_assets, name, data)

    @app.post("/api/onboard/{pid}/docs")
    async def onboard_doc_add(pid: str, request: Request, name: str = "", kind: str = "sop",
                              x_admin_pin: str | None = Header(default=None)):
        """Upload one document (the file is the request body). An SOP is read at once: its steps and suggested
        lock-out marks come back for a senior to check."""
        admin(x_admin_pin)
        data = await body(request, MAX_DOC_BYTES)
        doc = await asyncio.to_thread(guarded, ob.add_doc, pid, name, kind, data)
        return {"doc": doc, "plant": view(ob.get(pid))}

    @app.patch("/api/onboard/{pid}/docs/{did}")
    def onboard_doc_update(pid: str, did: str, data: dict = Body(...), x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        guarded(ob.update_doc, pid, did, data)
        return view(ob.get(pid))

    @app.delete("/api/onboard/{pid}/docs/{did}")
    def onboard_doc_delete(pid: str, did: str, x_admin_pin: str | None = Header(default=None)):
        admin(x_admin_pin)
        guarded(ob.delete_doc, pid, did)
        return view(ob.get(pid))

    @app.get("/api/onboard/{pid}/jira/check")
    def onboard_jira_check(pid: str, key: str = "", x_admin_pin: str | None = Header(default=None)):
        """Is this project key free on the Jira site? Read-only."""
        admin(x_admin_pin)
        guarded(ob.get, pid)
        if not jira:
            return {"enabled": False, "key": key.upper(), "ok": False, "message": "Jira isn't connected on this server."}
        try:
            return {"enabled": True, **jira_check(jira.client, key, reserved)}
        except Exception as e:
            log.warning("onboarding: jira check failed: %s", e)
            return {"enabled": True, "key": key.upper(), "ok": False, "message": "Jira didn't answer. Try again in a moment."}

    @app.post("/api/onboard/{pid}/jira")
    def onboard_jira(pid: str, data: dict = Body(...), x_admin_pin: str | None = Header(default=None)):
        """mode "create" makes a new Jira project for the plant, "existing" connects one, "skip" keeps work orders in
        Hunar only, and "reset" undoes "skip" (or a project choice, before the plant goes live)."""
        admin(x_admin_pin)
        rec = guarded(ob.get, pid)
        mode, current = data.get("mode"), rec["jira"].get("mode")
        if mode not in ("create", "existing", "skip", "reset"):
            raise HTTPException(400, "mode is create, existing, skip or reset")
        if current in ("created", "existing") and (mode != "reset" or rec["status"] == "live"):
            raise HTTPException(409, f"this plant already has its Jira project, {rec['jira'].get('key')}")
        if mode == "reset":
            jira_state = {"mode": ""}
        elif mode == "skip":
            jira_state = {"mode": "skipped"}
        else:
            client = need_jira()
            key = str(data.get("key") or rec["profile"]["key"])
            try:
                if mode == "create":
                    jira_state = jira_create(client, key, str(data.get("name") or ""), rec["profile"]["plant"], reserved)
                else:
                    jira_state = jira_connect(client, key, reserved)
            except Invalid as e:
                raise HTTPException(422, {"message": e.message, "errors": e.errors})
            except Exception as e:  # Jira refused (permissions, a name in use) or is down: say what it said
                log.warning("onboarding: jira %s failed: %s", mode, e)
                raise HTTPException(502, {"message": f"Jira said no: {str(e)[:300]}", "errors": []})
        rec = ob.set_jira(pid, jira_state)
        if rec["status"] == "live":
            serve(rec)  # a live plant that skipped Jira gets its project straight away
        return view(rec)

    @app.post("/api/onboard/{pid}/live")
    def onboard_live(pid: str, x_admin_pin: str | None = Header(default=None)):
        """Go live (or publish changes to a live plant): the readiness checks, the plant's seed folder, its app."""
        admin(x_admin_pin)
        rec = guarded(ob.go_live, pid)
        try:
            serve(rec)
        except Exception as e:
            log.warning("onboarding: could not start %s: %s", pid, e)
            raise HTTPException(500, {"message": f"The plant was saved but its app didn't start: {e}", "errors": []})
        return view(rec)

    return ob
