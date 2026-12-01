"""Hunar Approvals for the Gemini Enterprise app: A2A turns, A2UI cards, buttons, roles and the caller check."""

import json

import pytest
from fastapi.testclient import TestClient

from hunar import a2a
from hunar.app import create
from hunar.config import ROOT, load_settings

URL = "https://hunar.example.run.app/a2a"


@pytest.fixture
def env(tmp_path):
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None, a2a_url=URL,
                               a2a_auth="none", a2a_as="ramesh"), live_client=object())
    store = app.state.store
    k = store.add_learning(asset_tag="P-101", text="Spacer worn and two bolts loose after the restart.",
                           quote="Spacer ghisa hua tha, do bolt loose the.", said_by="Arjun", quote_score=0.93, pcm=b"\x00\x01" * 16000)
    w = store.draft_order(asset_tag="P-101", problem="Vibration after restart", action="Replace spacer, realign",
                          parts=[{"code": "CPL-SPC-45", "part": "Spacer", "in_stock": 1}], priority="high",
                          readback="...", isolation_lock="47", requested_by="Arjun", requested_role="technician")
    store.set_order_status(w.id, "pending_approval", allowed_from=("draft",))
    a = store.add_alert("danger", "Arjun said: dhuan aa raha hai", "Arjun", "P-101")
    with TestClient(app) as client:
        yield client, store, k, w, a


def send(client, parts, method="message/send", headers=None):
    body = {"jsonrpc": "2.0", "id": "1", "method": method,
            "params": {"message": {"kind": "message", "role": "user", "messageId": "m1", "parts": parts}}}
    return client.post("/a2a", json=body, headers=headers or {})


def click(name, oid, surface="s"):
    return [{"kind": "data", "metadata": {"mimeType": a2a.MIME_V08},
             "data": {"userAction": {"name": name, "surfaceId": surface, "sourceComponentId": "b0",
                                     "timestamp": "2026-12-01T00:00:00Z", "context": {"id": oid}}}}]


def a2ui(parts):
    return [p["data"] for p in parts if p["kind"] == "data"]


def test_agent_card_declares_a2ui_and_the_url(env):
    client, *_ = env
    card = client.get("/.well-known/agent-card.json").json()
    assert card["url"] == URL and card["protocolVersion"] == "0.3.0"
    assert {e["uri"] for e in card["capabilities"]["extensions"]} == {a2a.A2UI_V08, a2a.A2UI_V10}
    assert card["skills"][0]["id"] == "approvals"


def test_whats_waiting_returns_one_card_per_item_as_a2ui_v08(env):
    client, store, k, w, a = env
    r = send(client, [{"kind": "text", "text": "What's waiting for me?"}]).json()
    parts = r["result"]["parts"]
    assert r["result"]["role"] == "agent" and parts[0]["kind"] == "text" and "waiting" in parts[0]["text"]
    msgs = a2ui(parts)
    assert all(p["metadata"]["mimeType"] == a2a.MIME_V08 for p in parts if p["kind"] == "data")
    surfaces = [m["beginRendering"]["surfaceId"] for m in msgs if "beginRendering" in m]
    assert surfaces == [f"al-{a.id}", f"wo-{w.id}", f"kh-{k.id}"]  # alerts first, then orders, then findings
    kh = next(m["surfaceUpdate"] for m in msgs if m.get("surfaceUpdate", {}).get("surfaceId") == f"kh-{k.id}")
    comps = {c["id"]: c["component"] for c in kh["components"]}
    assert comps["root"] == {"Card": {"child": "col"}}
    assert "Spacer ghisa hua tha" in json.dumps(comps, ensure_ascii=False)
    assert comps["clip"]["AudioPlayer"]["url"]["literalString"].startswith("https://hunar.example.run.app/api/clips/")
    assert comps["b0"]["Button"]["action"] == {"name": "approve_know_how", "context": [{"key": "id", "value": {"literalString": k.id}}]}
    # the senior sees no approve button on the work order (only the supervisor approves orders)
    wo = next(m["surfaceUpdate"] for m in msgs if m.get("surfaceUpdate", {}).get("surfaceId") == f"wo-{w.id}")
    assert not any("Button" in c["component"] for c in wo["components"])


def test_approve_click_runs_the_store_and_redraws_without_buttons(env):
    client, store, k, *_ = env
    parts = send(client, click("approve_know_how", k.id))
    parts = parts.json()["result"]["parts"]
    assert store.know_how[k.id].status == "approved" and store.know_how[k.id].approved_by == "Ramesh-ji"
    assert parts[0]["text"].startswith("Approved")
    upd = next(m["surfaceUpdate"] for m in a2ui(parts) if "surfaceUpdate" in m)
    assert not any("Button" in c["component"] for c in upd["components"])
    assert any(e["kind"] == "approved_in_gemini_enterprise" for e in store.events())
    # a second click (or the Approvals screen got there first) doesn't decide twice
    again = send(client, click("approve_know_how", k.id)).json()["result"]["parts"]
    assert again[0]["text"].startswith("Already handled")


def test_roles_hold_in_gemini_enterprise_too(env, tmp_path):
    client, store, k, w, a = env
    r = send(client, click("approve_work_order", w.id)).json()["result"]["parts"]
    assert "can't" in r[0]["text"] and store.work_orders[w.id].status == "pending_approval"


def test_supervisor_raises_the_order(tmp_path):
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None, a2a_url=URL,
                               a2a_auth="none", a2a_as="meena"), live_client=object())
    store = app.state.store
    w = store.draft_order(asset_tag="P-101", problem="x problem", action="y action", parts=[], priority="high",
                          readback="", requested_by="Ravi", requested_role="trainee")
    store.set_order_status(w.id, "pending_approval", allowed_from=("draft",))
    with TestClient(app) as client:
        r = send(client, click("approve_work_order", w.id)).json()["result"]["parts"]
    assert store.work_orders[w.id].status == "raised" and store.work_orders[w.id].approved_by == "Meena"
    assert "raised" in r[0]["text"]


def test_v10_when_the_client_offers_it(env):
    client, *_ = env
    body = {"jsonrpc": "2.0", "id": "1", "method": "message/send", "params": {"message": {
        "kind": "message", "role": "user", "messageId": "m1", "parts": [{"kind": "text", "text": "hi"}],
        "metadata": {"a2uiRendererCapabilities": {"1.0": {"supportedCatalogIds": [a2a.CATALOG_V10]}}}}}}
    parts = client.post("/a2a", json=body).json()["result"]["parts"]
    data = [p for p in parts if p["kind"] == "data"]
    assert data and all(p["metadata"]["mimeType"] == a2a.MIME_V10 for p in data)
    assert data[0]["data"][0] == {"version": "1.0", "createSurface": {"surfaceId": data[0]["data"][0]["createSurface"]["surfaceId"],
                                                                      "catalogId": a2a.CATALOG_V10}}
    # a v1.0 click comes back as an "action" in an array
    act = [{"kind": "data", "metadata": {"mimeType": a2a.MIME_V10}, "data": [{"version": "1.0", "action": {
        "name": "ack_alert", "surfaceId": "s", "sourceComponentId": "b0", "timestamp": "t",
        "context": {"id": next(iter(client.app.state.store.alerts))}}}]}]
    assert send(client, act).json()["result"]["parts"][0]["text"] == "Alert acknowledged."


def test_stream_returns_one_sse_event(env):
    client, *_ = env
    r = send(client, [{"kind": "text", "text": "hi"}], method="message/stream")
    assert r.headers["content-type"].startswith("text/event-stream")
    payload = json.loads(r.text.split("data: ", 1)[1])
    assert payload["result"]["kind"] == "message"


def test_unknown_method(env):
    client, *_ = env
    assert send(client, [], method="tasks/cancel").json()["error"]["code"] == -32601


def test_caller_must_present_a_google_id_token(tmp_path):
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None, a2a_url=URL,
                               a2a_auth="google"), live_client=object())
    with TestClient(app) as client:
        r = send(client, [{"kind": "text", "text": "hi"}])
        assert r.status_code == 401 and "no Google ID token" in r.json()["error"]["message"]
        r = send(client, [{"kind": "text", "text": "hi"}], headers={"X-Serverless-Authorization": "Bearer a.b.c"})
        assert r.status_code == 401 and "bad ID token" in r.json()["error"]["message"]
    assert any(e["kind"] == "a2a_denied" for e in app.state.store.events())


def test_off_without_a_url(tmp_path):
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=object())
    with TestClient(app) as client:
        assert client.get("/.well-known/agent-card.json").status_code == 404
        assert send(client, []).status_code == 404


def test_preview_endpoint_uses_the_approvals_role_check(env):
    client, store, k, *_ = env
    body = {"message": {"parts": click("approve_know_how", k.id)}}
    r = client.post("/api/a2a/preview", json=body, headers={"X-Approver": "arjun"}).json()
    assert "can't" in r["parts"][0]["text"] and store.know_how[k.id].status == "pending"
    r = client.post("/api/a2a/preview", json=body, headers={"X-Approver": "ramesh"}).json()
    assert store.know_how[k.id].status == "approved"
    assert client.get("/approvals-preview").status_code == 200


def test_a_valid_token_from_an_unlisted_caller_is_refused(monkeypatch):
    from google.oauth2 import id_token
    claims = {"email": "someone@example.iam.gserviceaccount.com", "email_verified": True, "aud": URL}
    monkeypatch.setattr(id_token, "verify_oauth2_token", lambda tok, req, audience: claims)
    h = {"x-serverless-authorization": "Bearer a.b.c"}
    with pytest.raises(PermissionError, match="set HUNAR_A2A_CALLERS"):
        a2a.verify_caller(h, URL, set())
    with pytest.raises(PermissionError, match="not allowed"):
        a2a.verify_caller(h, URL, {"service-1@gcp-sa-discoveryengine.iam.gserviceaccount.com"})
    claims["email"] = "service-1@gcp-sa-discoveryengine.iam.gserviceaccount.com"
    assert a2a.verify_caller(h, URL, {claims["email"]}) == claims["email"]
    claims["email_verified"] = False
    with pytest.raises(PermissionError):
        a2a.verify_caller(h, URL, {claims["email"]})
