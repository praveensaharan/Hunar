"""Hunar Approvals: an A2A agent for the Gemini Enterprise app, with A2UI approval cards.

The senior (or the shift supervisor) asks Hunar Approvals in Gemini Enterprise what is waiting. Each pending item
comes back as an A2UI card: a technician's finding with their own words and recording, a work order routed for
approval, or a danger / help alert. Approve, Reject or Acknowledge is a button on the card. The click comes back to
this agent as an A2UI userAction and runs the same role check and the same store code as Hunar's own Approvals
screen. Nothing else can approve: the voice agent has no tool for it, and this agent only acts on a person's click.

Protocol: A2A v0.3 JSON-RPC (`message/send`, and `message/stream` as a single server-sent event). A2UI v0.8 by
default (what the Gemini Enterprise app renders when the client sends no A2UI version), or v1.0 when the client offers
it in `a2uiRendererCapabilities` or the X-A2A-Extensions header.

Callers: Gemini Enterprise calls with a Google-signed ID token (audience = this agent's URL) for the Discovery Engine
service agent, in X-Serverless-Authorization (Cloud Run) or Authorization. It is verified here, because the rest of
the app stays public. Who approves: the person HUNAR_A2A_AS (default the senior), or, when Gemini Enterprise passes
the user's own OAuth token, the person whose email matches in seed/people.json.
"""

from __future__ import annotations

import json
import secrets
import time
from dataclasses import asdict
from datetime import datetime, timezone

from . import roles

A2UI_V08 = "https://a2ui.org/a2a-extension/a2ui/v0.8"
A2UI_V10 = "https://a2ui.org/a2a-extension/a2ui/v1.0"
MIME_V08 = "application/json+a2ui"
MIME_V10 = "application/a2ui+json"
CATALOG_V08 = "https://a2ui.org/specification/v0_8/standard_catalog_definition.json"
CATALOG_V10 = "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"
ACTIONS = {"approve_know_how", "reject_know_how", "approve_work_order", "reject_work_order", "ack_alert"}


def agent_card(url: str, plant: str) -> dict:
    return {
        "protocolVersion": "0.3.0",
        "name": "Hunar Approvals",
        "description": (f"Approve what technicians at {plant} found on the floor, and the work orders and alerts that "
                        "need a senior or the shift supervisor. Hunar is the plant-floor voice agent; this is where its "
                        "humans decide."),
        "url": url,
        "version": "1.0.0",
        "preferredTransport": "JSONRPC",
        "capabilities": {
            "streaming": True,
            "pushNotifications": False,
            "extensions": [
                {"uri": A2UI_V08, "description": "Approval cards in A2UI v0.8", "required": False,
                 "params": {"supportedCatalogIds": [CATALOG_V08], "acceptsInlineCatalogs": False}},
                {"uri": A2UI_V10, "description": "Approval cards in A2UI v1.0", "required": False,
                 "params": {"supportedCatalogIds": [CATALOG_V10], "acceptsInlineCatalogs": False}},
            ],
        },
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text", MIME_V08],
        "skills": [{
            "id": "approvals",
            "name": "What's waiting for me",
            "description": ("Shows each pending finding, routed work order and open alert as a card with Approve, "
                            "Reject or Acknowledge buttons."),
            "tags": ["approvals", "maintenance", "human-in-the-loop", "safety"],
            "examples": ["What's waiting for me?", "Kya approve karna baaki hai?", "Show open alerts"],
        }],
    }


def _ago(ts: float) -> str:
    m = int((time.time() - ts) // 60)
    return "just now" if m < 1 else f"{m} min ago" if m < 60 else f"{m // 60} h ago" if m < 1440 else f"{m // 1440} d ago"


# ---------- cards (one neutral shape, rendered as A2UI v0.8 or v1.0) ----------
def card(surface: str, title: str, lines: list[str], buttons: list[tuple[str, str, dict, bool]] = (),
         audio: str | None = None, status: str | None = None) -> dict:
    return {"surface": surface, "title": title, "lines": [x for x in lines if x], "buttons": list(buttons),
            "audio": audio, "status": status}


def render_v08(c: dict) -> list[dict]:
    """A2UI v0.8 messages: one surfaceUpdate with the whole card, then beginRendering."""
    sid, comps, kids = c["surface"], [], []

    def add(cid: str, component: dict) -> str:
        comps.append({"id": cid, "component": component})
        return cid

    kids.append(add("title", {"Text": {"text": {"literalString": c["title"]}, "usageHint": "h3"}}))
    for i, line in enumerate(c["lines"]):
        kids.append(add(f"line{i}", {"Text": {"text": {"literalString": line}, "usageHint": "body"}}))
    if c.get("audio"):
        kids.append(add("clip", {"AudioPlayer": {"url": {"literalString": c["audio"]},
                                                 "description": {"literalString": "Their own words, as recorded on the floor"}}}))
    if c.get("status"):
        kids.append(add("status", {"Text": {"text": {"literalString": c["status"]}, "usageHint": "caption"}}))
    if c["buttons"]:
        kids.append(add("div", {"Divider": {"axis": "horizontal"}}))
        row = []
        for i, (label, name, ctx, primary) in enumerate(c["buttons"]):
            add(f"b{i}_label", {"Text": {"text": {"literalString": label}}})
            row.append(add(f"b{i}", {"Button": {"child": f"b{i}_label", "primary": primary, "action": {
                "name": name, "context": [{"key": k, "value": {"literalString": str(v)}} for k, v in ctx.items()]}}}))
        kids.append(add("buttons", {"Row": {"children": {"explicitList": row}, "distribution": "end"}}))
    add("col", {"Column": {"children": {"explicitList": kids}}})
    add("root", {"Card": {"child": "col"}})
    return [{"surfaceUpdate": {"surfaceId": sid, "components": comps}},
            {"beginRendering": {"surfaceId": sid, "root": "root", "catalogId": CATALOG_V08}}]


def render_v10(c: dict) -> list[dict]:
    """A2UI v1.0 messages: createSurface, then updateComponents."""
    sid, comps, kids = c["surface"], [], []

    def add(comp: dict) -> str:
        comps.append(comp)
        return comp["id"]

    kids.append(add({"id": "title", "component": "Text", "text": f"### {c['title']}"}))
    for i, line in enumerate(c["lines"]):
        kids.append(add({"id": f"line{i}", "component": "Text", "text": line}))
    if c.get("audio"):
        kids.append(add({"id": "clip", "component": "Text", "text": f"[▶ Their own words]({c['audio']})"}))
    if c.get("status"):
        kids.append(add({"id": "status", "component": "Text", "text": c["status"], "variant": "caption"}))
    if c["buttons"]:
        kids.append(add({"id": "div", "component": "Divider", "axis": "horizontal"}))
        row = []
        for i, (label, name, ctx, primary) in enumerate(c["buttons"]):
            add({"id": f"b{i}_label", "component": "Text", "text": label})
            row.append(add({"id": f"b{i}", "component": "Button", "child": f"b{i}_label",
                            "variant": "primary" if primary else "default",
                            "action": {"event": {"name": name, "context": dict(ctx)}}}))
        kids.append(add({"id": "buttons", "component": "Row", "children": row, "justify": "end"}))
    add({"id": "col", "component": "Column", "children": kids})
    add({"id": "root", "component": "Card", "child": "col"})
    return [{"version": "1.0", "createSurface": {"surfaceId": sid, "catalogId": CATALOG_V10}},
            {"version": "1.0", "updateComponents": {"surfaceId": sid, "components": comps}}]


def parts_for(c: dict, version: str) -> list[dict]:
    if version == "1.0":
        return [{"kind": "data", "data": render_v10(c), "metadata": {"mimeType": MIME_V10}}]
    return [{"kind": "data", "data": m, "metadata": {"mimeType": MIME_V08}} for m in render_v08(c)]


def a2ui_version(message: dict, extensions_header: str | None) -> str:
    caps = (message.get("metadata") or {}).get("a2uiRendererCapabilities") or {}
    if "1.0" in caps or (extensions_header and A2UI_V10 in extensions_header and A2UI_V08 not in extensions_header):
        return "1.0"
    return "0.8"


def user_action(message: dict) -> dict | None:
    """The button click inside an incoming message: v0.8 {"userAction": ...} or v1.0 [{"version": "1.0", "action": ...}]."""
    for p in message.get("parts") or []:
        if p.get("kind") != "data":
            continue
        data = p.get("data")
        for m in data if isinstance(data, list) else [data]:
            if isinstance(m, dict):
                act = m.get("userAction") or m.get("action")
                if isinstance(act, dict) and act.get("name"):
                    return act
    return None


def text_of(message: dict) -> str:
    return " ".join(p.get("text", "") for p in message.get("parts") or [] if p.get("kind") == "text").strip()


class Approvals:
    """What the cards show and what the buttons do. Uses the store and role rules the Approvals screen uses."""

    def __init__(self, store, jira=None, public_base: str = ""):
        self.store, self.jira, self.base = store, jira, public_base.rstrip("/")

    # ---- cards ----
    def _kh_card(self, k, person) -> dict:
        may = roles.can_approve(person["role"], "know_how")
        clip = f"{self.base}/api/clips/{k.clip}" if k.clip and self.base else None
        lines = [f"**{k.text}**", f"“{k.quote}” — {k.said_by}" if k.quote else "",
                 f"Quote matches what they said: {round(k.quote_score * 100)}% · {_ago(k.created_at)}",
                 "Approved findings reach every technician, in the senior's name. Rejected ones never do."]
        buttons = [("Approve", "approve_know_how", {"id": k.id}, True), ("Reject", "reject_know_how", {"id": k.id}, False)] if may else []
        status = None if may else f"Only the senior can approve know-how ({roles.LABELS[person['role']]} view)."
        return card(f"kh-{k.id}", f"New finding · {k.asset_tag}", lines, buttons, clip, status)

    def _wo_card(self, w, person) -> dict:
        may = roles.can_approve(person["role"], "work_order")
        parts = ", ".join(f"{p['code']} ({p['in_stock']} in stock)" for p in w.parts) or "no parts"
        lines = [f"**{w.problem}**", f"Action: {w.action}", f"Parts: {parts}",
                 f"Asked by {w.requested_by} ({roles.LABELS.get(w.requested_role, w.requested_role)})"
                 + (f" · isolated under lock {w.isolation_lock}" if w.isolation_lock else ""),
                 f"Needs approval: {w.approval_reason}" if w.approval_reason else ""]
        buttons = ([("Approve and raise", "approve_work_order", {"id": w.id}, True),
                    ("Reject", "reject_work_order", {"id": w.id}, False)] if may else [])
        status = None if may else "Only the shift supervisor approves work orders."
        return card(f"wo-{w.id}", f"Work order {w.key} · {w.asset_tag} · {w.priority}", lines, buttons, None, status)

    def _alert_card(self, a, person) -> dict:
        may = roles.can_approve(person["role"], "alert")
        title = f"{'⚠ Danger' if a.kind == 'danger' else 'Help asked'}" + (f" · {a.asset_tag}" if a.asset_tag else "")
        lines = [a.text, f"Reported by {a.reported_by} · {_ago(a.created_at)}"]
        buttons = [("Acknowledge", "ack_alert", {"id": a.id}, True)] if may else []
        return card(f"al-{a.id}", title, lines, buttons)

    def sample(self, person, version: str = "0.8") -> list[dict]:
        """One finding card as Gemini Enterprise would get it, for the proof page when nothing is waiting. Rendered by
        the same code as a real card, from a finding that is not in the store, so its buttons change nothing."""
        from .store import KnowHow

        k = KnowHow(id="K-sample", asset_tag="P-101", said_by="Arjun", quote_score=0.92, created_at=time.time() - 600,
                    text="If P-101 vibrates right after a restart and the spacer is worn, check the coupling bolts for looseness too.",
                    quote="Spacer ghisa hua tha, aur bolt loose the.")
        return [{"kind": "text", "text": "Sample: this is how a waiting finding arrives in Gemini Enterprise. It isn't saved anywhere."},
                *parts_for(self._kh_card(k, person), version)]

    def pending(self, person) -> list[dict]:
        s = self.store
        alerts = [self._alert_card(a, person) for a in sorted(s.alerts.values(), key=lambda a: -a.created_at) if a.status == "open"]
        orders = [self._wo_card(w, person) for w in sorted(s.work_orders.values(), key=lambda w: -w.created_at)
                  if w.status == "pending_approval"]
        kh = [self._kh_card(k, person) for k in sorted(s.know_how.values(), key=lambda k: -k.created_at) if k.status == "pending"]
        return alerts + orders + kh

    def summary(self, person) -> str:
        s = self.store
        a = sum(1 for x in s.alerts.values() if x.status == "open")
        w = sum(1 for x in s.work_orders.values() if x.status == "pending_approval")
        k = sum(1 for x in s.know_how.values() if x.status == "pending")
        if not (a or w or k):
            return f"Nothing is waiting, {person['name']}. Hunar will have new findings here after the next shift."
        bits = [f"{n} {one if n == 1 else many}" for n, one, many in (
            (a, "open alert", "open alerts"), (w, "work order to approve", "work orders to approve"),
            (k, "finding to review", "findings to review")) if n]
        return f"{person['name']}, waiting for you: " + ", ".join(bits) + "."

    # ---- buttons ----
    def act(self, name: str, ctx: dict, person) -> tuple[str, dict | None]:
        """Run one button click. Returns (what to say, the card redrawn without buttons)."""
        s, oid = self.store, str(ctx.get("id", ""))
        what = {"approve_know_how": "know_how", "reject_know_how": "know_how", "approve_work_order": "work_order",
                "reject_work_order": "work_order", "ack_alert": "alert"}[name]
        if not roles.can_approve(person["role"], what):
            s.log("permission_blocked", role=person["role"], reason=f"{person['role']} cannot approve {what}", via="gemini_enterprise")
            return f"A {roles.LABELS[person['role']].lower()} can't do that. It needs the {'senior' if what == 'know_how' else 'shift supervisor'}.", None
        try:
            if what == "know_how":
                if oid not in s.know_how:
                    return "That finding no longer exists.", None
                k = s.decide(oid, name == "approve_know_how")
                s.log("approved_in_gemini_enterprise", id=oid, by=person["name"], decision=k.status)
                c = self._kh_card(k, person)
                c["buttons"], c["status"] = [], (f"Approved by {k.approved_by}. Technicians hear it from the next question."
                                                 if k.status == "approved" else "Rejected. It will never be offered to a technician.")
                return (f"Approved: “{k.text}”" if k.status == "approved" else f"Rejected the finding on {k.asset_tag}."), c
            if what == "work_order":
                if oid not in s.work_orders:
                    return "That work order no longer exists.", None
                if name == "approve_work_order":
                    w = s.raise_order(oid, by=person["name"])
                    if self.jira:
                        w = self.jira.sync(oid)
                else:
                    w = s.set_order_status(oid, "rejected", by=person["name"], allowed_from=("pending_approval",))
                s.log("approved_in_gemini_enterprise", id=oid, by=person["name"], decision=w.status)
                c = self._wo_card(w, person)
                jira = f" Jira {w.jira_key}." if getattr(w, "jira_key", None) else ""
                c["buttons"], c["status"] = [], (f"Raised by {person['name']}.{jira}" if w.status == "raised" else f"Rejected by {person['name']}.")
                return (f"Work order {w.key} is raised.{jira}" if w.status == "raised" else f"Work order {w.key} rejected."), c
            if oid not in s.alerts:
                return "That alert no longer exists.", None
            a = s.ack_alert(oid, person["name"])
            s.log("approved_in_gemini_enterprise", id=oid, by=person["name"], decision="acknowledged")
            c = self._alert_card(a, person)
            c["buttons"], c["status"] = [], f"Acknowledged by {person['name']}."
            return "Alert acknowledged.", c
        except ValueError as e:  # already decided elsewhere (the Approvals screen, or another click)
            return f"Already handled: {e}.", None

    # ---- one A2A turn ----
    def turn(self, message: dict, person, version: str) -> list[dict]:
        act = user_action(message)
        if act:
            name = str(act.get("name", ""))
            if name not in ACTIONS:
                return [{"kind": "text", "text": f"Unknown action {name}."}]
            ctx = act.get("context") or {}
            if isinstance(ctx, list):  # unresolved v0.8 context, just in case
                ctx = {x.get("key"): (x.get("value") or {}).get("literalString") for x in ctx if isinstance(x, dict)}
            said, redrawn = self.act(name, ctx, person)
            out = [{"kind": "text", "text": said}]
            if redrawn:
                out += parts_for(redrawn, version)
            return out
        cards = self.pending(person)
        out = [{"kind": "text", "text": self.summary(person)}]
        for c in cards[:10]:
            out += parts_for(c, version)
        return out


def reply(rpc_id, message: dict, parts: list[dict]) -> dict:
    ctx = message.get("contextId") or f"ctx-{secrets.token_hex(6)}"
    msg = {"kind": "message", "role": "agent", "messageId": f"m-{secrets.token_hex(8)}", "contextId": ctx, "parts": parts}
    if message.get("taskId"):
        msg["taskId"] = message["taskId"]
    return {"jsonrpc": "2.0", "id": rpc_id, "result": msg}


def error(rpc_id, code: int, text: str) -> dict:
    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": code, "message": text}}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------- who is calling ----------
def verify_caller(headers: dict, audience: str, allowed: set[str]) -> str:
    """The Google-signed ID token Gemini Enterprise sends -> the caller's email. Raises PermissionError."""
    from google.auth.transport import requests as greq
    from google.oauth2 import id_token

    for h in ("x-serverless-authorization", "authorization"):
        raw = headers.get(h) or ""
        if not raw.lower().startswith("bearer "):
            continue
        token = raw.split(" ", 1)[1].strip()
        if token.count(".") != 2:  # an OAuth access token, not an ID token
            continue
        try:
            claims = id_token.verify_oauth2_token(token, greq.Request(), audience=audience)
        except Exception as e:  # expired, wrong audience, bad signature
            raise PermissionError(f"bad ID token: {type(e).__name__}")
        email = claims.get("email", "")
        # Anyone with a Google account can mint an ID token for any audience, so the caller list is required.
        if not allowed:
            raise PermissionError("set HUNAR_A2A_CALLERS (the Gemini Enterprise service agent's email)")
        if email not in allowed or not claims.get("email_verified", False):
            raise PermissionError(f"caller {email or 'unknown'} is not allowed")
        return email
    raise PermissionError("no Google ID token")


def user_email(headers: dict) -> str | None:
    """With end-user OAuth configured in Gemini Enterprise, Authorization carries the user's access token."""
    raw = headers.get("authorization") or ""
    if not raw.lower().startswith("bearer "):
        return None
    token = raw.split(" ", 1)[1].strip()
    if token.count(".") == 2:  # that's the service agent's ID token, not the user
        return None
    try:
        import httpx

        r = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"access_token": token}, timeout=3)
        return r.json().get("email") if r.status_code == 200 else None
    except Exception:
        return None


def sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


__all__ = ["agent_card", "Approvals", "reply", "error", "a2ui_version", "verify_caller", "user_email", "sse",
           "render_v08", "render_v10", "asdict"]
