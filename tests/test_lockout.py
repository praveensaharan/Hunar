"""Lock-out/tag-out: no step that needs isolation reaches the model or the screen before the technician confirms it."""

import json

import pytest
from fastapi.testclient import TestClient

from hunar.app import create
from hunar.config import ROOT, load_settings

from .fakes import FakeClient, call, heard, said
from .test_flow import until
from .test_improvements import tool

CONFIRM = "Lock 47 laga diya, try start nahi chala."


@pytest.fixture
def env(tmp_path):
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake)
    with TestClient(app) as client:
        yield client, fake, app.state.store


def loto_texts(store, sop_id="SOP-P101-02"):
    return [st["text"] for st in store.sops[sop_id]["steps"] if st["loto"]]


def step(results, sid):
    return next(x for x in results if x["id"] == sid)


def isolate(ws, fake, tag, cid="i1"):
    fake.session.push(heard(CONFIRM))
    return tool(ws, fake, "confirm_isolation", cid, asset_tag=tag, lock_number="47")


# ---------- what the model is told ----------
def test_research_withholds_isolation_steps_until_lockout(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart coupling")
        s5 = step(r["sop_steps"], "SOP-P101-02#5")
        assert s5["requires_isolation"] is True and s5["text"] is None and "isolat" in s5["withheld"]
        free = [x for x in r["sop_steps"] if not x["requires_isolation"]]
        assert free and all(x["text"] for x in free)  # steps that don't need isolation are still given
        dumped = json.dumps(r)
        assert not any(t in dumped for t in loto_texts(store))


def test_search_without_a_tag_still_withholds(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "search_sop", "s1", query="coupling alignment dial gauge")
        assert step(r["results"], "SOP-P101-02#5")["text"] is None
        assert not any(t in json.dumps(r) for t in loto_texts(store))


def test_search_gives_isolation_steps_after_lockout(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        assert isolate(ws, fake, "P-101")["ok"] is True
        r = tool(ws, fake, "search_sop", "s1", query="coupling alignment", asset_tag="P-101")
        s5 = step(r["results"], "SOP-P101-02#5")
        assert s5["requires_isolation"] is False and "dial gauge" in s5["text"]


# ---------- what the screen shows ----------
def test_cite_card_withholds_text_until_lockout(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart coupling")
        fake.session.push(call("cite", call_id="c1", source_ids=["SOP-P101-02#5"]))
        card = until(ws, "citation")[0]["cards"][0]
        assert card["requires_isolation"] is True and card["text"] is None

        assert isolate(ws, fake, "P-101")["ok"] is True
        fake.session.push(call("cite", call_id="c2", source_ids=["SOP-P101-02#5"]))
        card = until(ws, "citation")[0]["cards"][0]
        assert card["requires_isolation"] is False and "dial gauge" in card["text"]


def test_general_sop_step_follows_the_asset_it_was_found_for(env):
    client, fake, store = env
    store.sops["SOP-GEN-T1"] = {"id": "SOP-GEN-T1", "title": "Coupling guard removal", "applies": "all",
                                "steps": [{"n": 1, "text": "Remove the coupling guard bolts.", "loto": True, "isolate": False}]}
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "search_sop", "s1", query="coupling guard", asset_tag="C-301")
        assert step(r["results"], "SOP-GEN-T1#1")["text"] is None
        fake.session.push(call("cite", call_id="c1", source_ids=["SOP-GEN-T1#1"]))
        assert until(ws, "citation")[0]["cards"][0]["text"] is None

        assert isolate(ws, fake, "C-301")["ok"] is True
        fake.session.push(call("cite", call_id="c2", source_ids=["SOP-GEN-T1#1"]))
        assert until(ws, "citation")[0]["cards"][0]["text"] == "Remove the coupling guard bolts."


def test_get_steps_refuses_an_sop_for_another_asset(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        assert isolate(ws, fake, "C-301")["ok"] is True
        r = tool(ws, fake, "get_steps", "g1", sop_id="SOP-P101-02", asset_tag="C-301")
        assert r["ok"] is False and "P-101" in r["error"]
        assert not any(t in json.dumps(r) for t in loto_texts(store))


# ---------- whose words confirm isolation ----------
def test_one_confirmation_cannot_isolate_two_assets(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        assert isolate(ws, fake, "P-101")["ok"] is True
        again = tool(ws, fake, "confirm_isolation", "i2", asset_tag="CV-204", lock_number="47")
        assert again["ok"] is False
    assert store.metrics()["isolations_confirmed"] == 1


def test_confirmation_can_span_two_utterances(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("Lock 47 laga diya."))
        fake.session.push(*said("Try start kiya?"))
        until(ws, "turn_end")
        fake.session.push(heard("Haan, start nahi hua."))
        assert tool(ws, fake, "confirm_isolation", "i1", asset_tag="P-101", lock_number="47")["ok"] is True


def test_only_the_last_two_utterances_count(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard(CONFIRM))
        fake.session.push(*said("Theek hai."))
        until(ws, "turn_end")
        fake.session.push(heard("Aur ek baat."))
        fake.session.push(*said("Boliye."))
        until(ws, "turn_end")
        fake.session.push(heard("Coupling guard kahan rakha hai?"))
        assert tool(ws, fake, "confirm_isolation", "i1", asset_tag="P-101", lock_number="47")["ok"] is False
