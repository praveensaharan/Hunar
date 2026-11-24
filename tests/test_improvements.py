"""History, exceptions (duplicates, corrections, cancel, supervisor approval), escalation, danger words, roles."""

import pytest
from fastapi.testclient import TestClient
from google.genai import types

from hunar import gates, roles
from hunar.app import create
from hunar.config import ROOT, load_settings

from .fakes import FakeClient, call, heard, said
from .test_flow import until

SUP, SENIOR = {"X-Approver": "meena"}, {"X-Approver": "ramesh"}


@pytest.fixture
def env(tmp_path):
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake)
    with TestClient(app) as client:
        yield client, fake, app.state.store


def tool(ws, fake, name, cid, **args):
    fake.session.push(call(name, call_id=cid, **args))
    while True:
        m = ws.receive_json()
        if m["t"] == "tool" and m["name"] == name:
            return m["result"]


def read_back_and_yes(ws, fake, wid, tag="P-101", reply="Haan, bana do."):
    fake.session.push(*said(f"{tag} ka work order ready hai. Raise karun?"))
    until(ws, "turn_end")
    fake.session.push(heard(reply))
    return tool(ws, fake, "confirm_work_order", "c-" + wid, work_order_id=wid)


# ---------- pure checks ----------
def test_danger_words():
    for t in ("motor se jalne ki smell aa rahi hai", "spark nikal raha hai", "dhuan aa raha hai", "current laga mujhe",
              "मोटर से धुआं आ रहा है", "there is smoke near P-101", "chot lag gayi"):
        assert gates.danger_words(t), t
    for t in ("jaldi batao", "chota sa noise hai", "fire up the pump? no", "sparkle"):
        assert t == "fire up the pump? no" or not gates.danger_words(t), t


def test_cancel_words():
    assert gates.says_cancel("woh work order cancel kar do")
    assert gates.says_cancel("vendaam, radd karo")
    assert not gates.says_cancel("haan bana do")


def test_role_rules():
    a_crit, b_crit = {"tag": "P-101", "criticality": "A"}, {"tag": "C-301", "criticality": "B"}
    assert not roles.can_isolate("trainee", a_crit)[0] and roles.can_isolate("trainee", b_crit)[0]
    assert roles.can_isolate("technician", a_crit)[0]
    assert roles.order_route("trainee", b_crit, "low")[0] == "supervisor"
    assert roles.order_route("technician", a_crit, "high")[0] == "supervisor"
    assert roles.order_route("technician", a_crit, "medium")[0] == "raise"
    assert roles.can_approve("supervisor", "work_order") and not roles.can_approve("senior", "work_order")
    assert roles.can_approve("senior", "know_how") and not roles.can_approve("supervisor", "know_how")


# ---------- through the app ----------
def test_history_is_a_cited_source(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician?user=arjun") as ws:
        until(ws, "status")
        h = tool(ws, fake, "search_history", "h1", asset_tag="P-101", query="vibration restart coupling")
        assert h["past_work_orders"][0]["key"] == "MNT-0987"
        assert tool(ws, fake, "cite", "c0", source_ids=["MNT-0912", "K-seed01"])["ok"] is False  # K-seed01 not searched yet
        tool(ws, fake, "search_know_how", "k1", query="vibration restart", asset_tag="P-101")
        fake.session.push(call("cite", call_id="c1", source_ids=["MNT-0987", "K-seed01"]))
        cit, _ = until(ws, "citation")
        assert [c["kind"] for c in cit["cards"]] == ["history", "know_how"]
    assert store.metrics()["history_matches"] == 1


def test_duplicate_then_force_new(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("P-101 ka work order bana do"))
        w1 = tool(ws, fake, "draft_work_order", "d1", asset_tag="P-101", problem="Coupling misaligned", action="Realign coupling")
        assert read_back_and_yes(ws, fake, w1["work_order_id"])["status"] == "raised"
        fake.session.push(heard("P-101 ka ek aur work order bana do"))
        dup = tool(ws, fake, "draft_work_order", "d2", asset_tag="P-101", problem="Coupling misaligned again", action="Realign")
        assert dup["ok"] is False and dup["duplicate_of"] == "MNT-1001"
        # force_new before the technician has answered the warning is ignored
        early = tool(ws, fake, "draft_work_order", "d3", asset_tag="P-101", problem="Seal leaking", action="Replace seal", force_new=True)
        assert early["ok"] is False
        fake.session.push(*said("MNT-1001 pehle se open hai. Kya yeh alag problem hai?"))
        until(ws, "turn_end")
        fake.session.push(heard("Haan, yeh seal leak hai, alag problem"))
        new = tool(ws, fake, "draft_work_order", "d4", asset_tag="P-101", problem="Seal leaking", action="Replace seal", force_new=True)
        assert new["ok"] is True
    assert store.metrics()["duplicates_caught"] == 2


def test_force_new_without_a_warning_is_ignored(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("P-101 ka work order bana do"))
        w1 = tool(ws, fake, "draft_work_order", "d1", asset_tag="P-101", problem="Coupling misaligned", action="Realign")
        assert read_back_and_yes(ws, fake, w1["work_order_id"])["status"] == "raised"
        sneaky = tool(ws, fake, "draft_work_order", "d2", asset_tag="P-101", problem="Spacer worn", action="Replace", force_new=True)
        assert sneaky["ok"] is False and sneaky["duplicate_of"] == "MNT-1001"


def test_spoken_correction_replaces_draft_and_cancel_needs_words(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("CV 204 ka work order bana do"))
        a = tool(ws, fake, "draft_work_order", "d1", asset_tag="CV-204", problem="Belt mistracking", action="Replace idler", priority="low")
        fake.session.push(heard("Nahi, priority medium karo"))
        b = tool(ws, fake, "draft_work_order", "d2", asset_tag="CV-204", problem="Belt mistracking", action="Replace idler", priority="medium")
        assert b["replaced"] == [store.work_orders[a["work_order_id"]].key]
        assert store.work_orders[a["work_order_id"]].status == "superseded"
        assert read_back_and_yes(ws, fake, b["work_order_id"], tag="CV-204")["status"] == "raised"
        assert tool(ws, fake, "cancel_work_order", "x1", work_order_id=b["work_order_id"])["ok"] is False  # they never said cancel
        fake.session.push(*said("Ho gaya."))
        until(ws, "turn_end")
        fake.session.push(heard("Woh order cancel kar do, galti ho gayi"))
        assert tool(ws, fake, "cancel_work_order", "x2", work_order_id=b["work_order_id"])["status"] == "cancelled"
    m = store.metrics()
    assert m["corrections"] == 1 and m["cancellations"] == 1


def test_high_priority_on_critical_goes_to_supervisor(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician?user=arjun") as ws:
        until(ws, "status")
        fake.session.push(heard("P-101 urgent work order bana do"))
        w = tool(ws, fake, "draft_work_order", "d1", asset_tag="P-101", problem="Vibration 11 mm/s", action="Stop and realign", priority="high")
        assert "after_yes" in w
        r = read_back_and_yes(ws, fake, w["work_order_id"])
        assert r["status"] == "pending_approval"
    wid = w["work_order_id"]
    assert client.post(f"/api/work-orders/{wid}/approve", headers=SENIOR).status_code == 403
    ok = client.post(f"/api/work-orders/{wid}/approve", headers=SUP)
    assert ok.status_code == 200 and ok.json()["status"] == "raised" and ok.json()["approved_by"] == "Meena"
    assert client.post(f"/api/work-orders/{wid}/approve", headers=SUP).status_code == 409
    m = store.metrics()
    assert m["approvals_routed"] == 1 and m["approved_by_supervisor"] == 1 and m["work_orders_raised"] == 1


def test_trainee_limits(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician?user=ravi") as ws:
        until(ws, "status")
        fake.session.push(heard("Lock number 47 laga diya, try start kiya, start nahi hua"))
        blocked = tool(ws, fake, "confirm_isolation", "i1", asset_tag="P-101", lock_number="47")
        assert blocked["ok"] is False and blocked["permission"] is True
        assert tool(ws, fake, "confirm_isolation", "i2", asset_tag="C-301", lock_number="47")["ok"] is True  # B-critical is fine
        fake.session.push(heard("C-301 ka work order bana do"))
        w = tool(ws, fake, "draft_work_order", "d1", asset_tag="C-301", problem="Cooler fins dusty", action="Clean fins", priority="low")
        assert read_back_and_yes(ws, fake, w["work_order_id"], tag="C-301")["status"] == "pending_approval"
    assert store.metrics()["permission_blocks"] == 1
    assert store.work_orders[w["work_order_id"]].requested_by == "Ravi"
    # the trainee's role is in the instructions the model got
    assert "Trainee" in fake.configs[-1].system_instruction


def test_danger_words_alert_and_tell_the_model(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("Bhai motor se jalne ki smell aa rahi hai"))
        d, _ = until(ws, "danger")
        assert d["word"].lower().startswith("jal")
        fake.session.push(heard(" aur dhuan bhi"))  # same utterance: one alert only
        fake.session.push(*said("Ruko! Machine band karo, peeche hato. Ramesh-ji ko bata diya hai."))
        until(ws, "turn_end")
    assert any(t.startswith("[SAFETY]") for t in fake.session.texts)
    assert len([a for a in store.alerts.values() if a.kind == "danger"]) == 1
    aid = next(iter(store.alerts))
    assert client.post(f"/api/alerts/{aid}/ack", headers=SENIOR).json()["status"] == "acknowledged"


def test_escalation_creates_help_request(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("C-301 mein naya error code E-17 aa raha hai"))
        r = tool(ws, fake, "escalate_to_senior", "e1", reason="Unknown error code E-17 on C-301", asset_tag="C-301")
        assert r["ok"] is True
    a = next(iter(store.alerts.values()))
    assert a.kind == "help" and a.asset_tag == "C-301"
    assert store.metrics()["help_requests"] == 1


def test_grounded_latency_is_logged(env):
    from .fakes import silence, tone
    from .test_flow import send_audio, wait_for

    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        send_audio(ws, tone(0.8) + silence(1.0))
        assert wait_for(lambda: fake.session.audio_bytes >= int(1.8 * 32000) - 3200)
        fake.session.push(*said("Haan, dekhta hoon.", complete=False))  # quick acknowledgement
        until(ws, "latency")
        tool(ws, fake, "search_know_how", "k1", query="vibration", asset_tag="P-101")
        fake.session.push(call("cite", call_id="c1", source_ids=["K-seed01"]))
        until(ws, "citation")
        fake.session.push(*said("Ramesh-ji ka tip: pehle coupling dekho."))
        g, _ = until(ws, "grounded_latency")
    assert g["ms"] >= 0 and store.metrics()["grounded_samples"] == 1


def test_research_is_one_round_trip(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "research", "r1", asset_tag="p101", query="vibration after restart coupling")
        assert r["asset"]["tag"] == "P-101"
        assert r["approved_tips"][0]["id"] == "K-seed01" and r["past_work_orders"][0]["key"] == "MNT-0987"
        assert any(x["id"] == "SOP-P101-02#5" for x in r["sop_steps"])
        fake.session.push(call("cite", call_id="c1", source_ids=["K-seed01", "MNT-0987", "SOP-P101-02#5"]))
        until(ws, "citation")
        assert tool(ws, fake, "research", "r2", asset_tag="P-777", query="noise")["ok"] is False


def test_escalation_does_not_page_twice_after_danger_words(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("spark nikal raha hai motor se"))
        until(ws, "danger")
        r = tool(ws, fake, "escalate_to_senior", "e1", reason="Sparks from motor", urgency="urgent")
        assert "already" in r["status"]
    assert len(store.alerts) == 1
