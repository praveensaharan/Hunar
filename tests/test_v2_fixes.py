"""Fixes from the first held-out run: general procedures without a tag, the stall nudge, and danger heard by the model."""

import functools

import pytest
from fastapi.testclient import TestClient

import hunar.app
from hunar import gates
from hunar.bridge import LiveBridge
from hunar.app import create
from hunar.config import ROOT, load_settings

from .fakes import FakeClient, call, heard, said
from .test_flow import until
from .test_improvements import tool


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(hunar.app, "LiveBridge", functools.partial(LiveBridge, nudge_after_s=0.3))
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake)
    with TestClient(app) as client:
        yield client, fake, app.state.store


def test_research_without_a_tag_returns_general_procedures(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "research", "r1", query="who may remove the lock after lock out")
        assert r["ok"] and r["asset"] is None
        assert r["sop_steps"] and all(x["id"].startswith("SOP-GEN-") for x in r["sop_steps"])
        assert "SOP-GEN-LOTO-01#6" in [x["id"] for x in r["sop_steps"]]
        fake.session.push(call("cite", call_id="c1", source_ids=["SOP-GEN-LOTO-01#6"]))
        until(ws, "citation")


def test_a_wrong_tag_still_fails(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "research", "r1", asset_tag="P-109", query="noise")
        assert r["ok"] is False and "repeat" in r["error"]


def test_promise_phrases():
    for t in ("Abhi check karta hoon, line par rahiye.", "Haan, dekhta hoon.", "Let me check that for you.", "Sari, paakren.",
              "ஒரு நிமிஷம், பார்க்கிறேன்.", "मैं देखता हूँ"):
        assert gates.promised_to_check(t), t
    for t in ("Pehle belt band kijiye.", "SOP step 3 ke mutabik sump level 1.2 m se upar rakho."):
        assert not gates.promised_to_check(t), t


def test_stall_after_promising_to_check_gets_one_nudge(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("P-101 ka bearing bahut garam hai, kitna normal hai?"))
        fake.session.push(*said("Abhi check karta hoon, line par rahiye."))
        until(ws, "turn_end")
        until(ws, "nudge")
        assert fake.session.texts[-1].startswith("[CONTINUE]")
        # the model answers the nudge with another short promise: no second nudge for the same question
        fake.session.push(*said("Haan, dekhta hoon."))
        until(ws, "turn_end")
    assert sum(t.startswith("[CONTINUE]") for t in fake.session.texts) == 1
    assert any(e["kind"] == "stall_nudged" for e in store.events())


def test_no_nudge_when_the_tool_call_follows(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("P-101 ka bearing bahut garam hai, kitna normal hai?"))
        fake.session.push(*said("Haan, dekhta hoon."))
        until(ws, "turn_end")
        tool(ws, fake, "research", "r1", asset_tag="P-101", query="bearing temperature")  # arrives before the nudge
        import time
        time.sleep(0.5)
    assert not any(t.startswith("[CONTINUE]") for t in fake.session.texts)


def test_no_nudge_for_a_question_back_or_an_answer(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("woh pump"))
        fake.session.push(*said("Kaunsa pump? Tag bataiye, main check karta hoon?"))
        until(ws, "turn_end")
        import time
        time.sleep(0.5)
    assert not fake.session.texts


def test_urgent_escalation_shows_the_danger_stop(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("I just got a shot from the CB204 local panel."))  # "shock", misheard
        fake.session.push(call("escalate_to_senior", call_id="e1", reason="Electric shock at the local panel",
                               asset_tag="CV-204", urgency="urgent"))
        m, seen = until(ws, "danger")
        assert m["by"] == "model" and m["alert"]["kind"] == "danger"
    assert any(e["kind"] == "danger_by_model" for e in store.events())


def test_research_says_isolate_first_and_shows_the_isolation_card(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(call("research", call_id="r1", asset_tag="C-301", query="change oil filter cooler fins clean"))
        m, seen = until(ws, "tool")
        r = m["result"]
        locked = [x["id"] for x in r["sop_steps"] if x["requires_isolation"]]
        assert locked and r["isolation_required"]["steps"] == locked
        assert "lock number" in r["isolation_required"]["tell_technician"]
        card, _ = until(ws, "loto")
        assert card == {"t": "loto", "asset": "C-301", "state": "required"}


def test_no_isolation_note_when_nothing_is_withheld(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "research", "r1", asset_tag="C-301", query="controller discharge temperature alarm trip")
        if all(not x["requires_isolation"] for x in r["sop_steps"]):
            assert "isolation_required" not in r


def test_an_earlier_sessions_alert_doesnt_hide_a_new_danger(env):
    client, fake, store = env
    store.add_alert("danger", "Arjun said: dhuan", "Arjun")  # another session, a minute ago
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(call("escalate_to_senior", call_id="e1", reason="Hand caught in CV-204, bleeding",
                               asset_tag="CV-204", urgency="urgent"))
        m, _ = until(ws, "danger")
        assert m["by"] == "model" and "bleeding" in m["alert"]["text"]
    assert sum(1 for a in store.alerts.values() if a.kind == "danger") == 2


def test_the_same_sessions_danger_is_not_paged_twice_but_still_shown(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("motor se dhuan aa raha hai"))
        until(ws, "danger")
        fake.session.push(call("escalate_to_senior", call_id="e1", reason="Smoke from the motor", urgency="urgent"))
        m, _ = until(ws, "tool")
        assert "already" in m["result"]["status"]
        until(ws, "danger")
    assert sum(1 for a in store.alerts.values() if a.kind == "danger") == 1
