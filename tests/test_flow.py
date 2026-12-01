"""The demo path offline through the real app: ask -> cite -> LOTO -> work order -> learning."""

import base64
import time

import pytest
from fastapi.testclient import TestClient
from google.genai import types

from hunar.app import create
from hunar.audio import pcm_to_wav
from hunar.config import ROOT, load_settings
from hunar.tools import TOOLS

from .fakes import FakeClient, call, heard, said, silence, tone


@pytest.fixture
def env(tmp_path):
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake)
    with TestClient(app) as client:
        yield client, fake, app.state.store


def until(ws, kind, limit=60):
    seen = []
    for _ in range(limit):
        m = ws.receive_json()
        seen.append(m)
        if m["t"] == kind:
            return m, seen
    raise AssertionError(f"no {kind} in {[x['t'] for x in seen]}")


def tool(ws, fake, name, cid, **args):
    fake.session.push(call(name, call_id=cid, **args))
    m, _ = until(ws, "tool")
    assert m["name"] == name
    return m["result"]


def done():
    return types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True))


def send_audio(ws, pcm):
    for i in range(0, len(pcm), 3200):
        ws.send_json({"t": "a", "d": base64.b64encode(pcm[i : i + 3200]).decode()})


def test_no_tool_can_approve_know_how():
    assert not any("approv" in d.name for d in TOOLS)


def test_full_demo_path(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("P one zero one pump mein restart ke baad achanak vibration aa gaya, kya check karun?"))
        assert tool(ws, fake, "lookup_asset", "a1", tag="p 101")["tag"] == "P-101"
        assert tool(ws, fake, "lookup_asset", "a2", tag="P-109")["ok"] is False

        sop = tool(ws, fake, "search_sop", "s1", query="vibration coupling alignment", asset_tag="P-101")
        ids = [r["id"] for r in sop["results"]]
        assert "SOP-P101-02#5" in ids
        assert next(r for r in sop["results"] if r["id"] == "SOP-P101-02#5")["requires_isolation"] is True
        kh = tool(ws, fake, "search_know_how", "k1", query="vibration restart coupling", asset_tag="P-101")
        assert kh["results"][0]["id"] == "K-seed01"

        assert tool(ws, fake, "cite", "c0", source_ids=["K-made-up"])["ok"] is False
        fake.session.push(call("cite", call_id="c1", source_ids=["SOP-P101-02#5", "K-seed01"]))
        cit, _ = until(ws, "citation")
        assert [c["kind"] for c in cit["cards"]] == ["sop", "know_how"]
        fake.session.push(*said("SOP step 5 coupling alignment kehta hai, aur Ramesh-ji ka tip: restart ke baad achanak ho toh pehle coupling."))
        until(ws, "turn_end")

        # procedure: isolation steps are withheld until the technician confirms LOTO in their own words
        fake.session.push(heard("Theek hai, steps batao."))
        steps = tool(ws, fake, "get_steps", "g1", sop_id="SOP-P101-02", asset_tag="P-101")
        assert [s["n"] for s in steps["steps"]] == [1, 2, 3, 7] and "withheld" in steps
        assert tool(ws, fake, "confirm_isolation", "i0", asset_tag="P-101", lock_number="47")["ok"] is False
        fake.session.push(*said("Pehle MCC pe isolate karo, apna lock lagao, try start karo aur lock number batao."))
        until(ws, "turn_end")
        fake.session.push(heard("Lock number 47 laga diya, try start kiya, start nahi hua."))
        fake.session.push(call("confirm_isolation", call_id="i1", asset_tag="P-101", lock_number="47"))
        loto, _ = until(ws, "loto")
        assert loto["state"] == "isolated" and loto["lock"] == "47"
        steps = tool(ws, fake, "get_steps", "g2", sop_id="SOP-P101-02", asset_tag="P-101")
        assert [s["n"] for s in steps["steps"]] == [1, 2, 3, 4, 5, 6, 7]
        fake.session.push(*said("Ab step 5: dial gauge se coupling alignment check karo."))
        until(ws, "turn_end")

        # spares and the work order: read back aloud, then a yes
        fake.session.push(heard("Coupling element ka spare hai? Work order bana do."))
        sp = tool(ws, fake, "check_spares", "p1", query="spacer coupling element", asset_tag="P-101")
        assert sp["results"][0]["code"] == "CPL-SPC-45"
        bad = tool(ws, fake, "draft_work_order", "w0", asset_tag="P-101", problem="coupling misaligned", action="realign", part_codes=["XYZ-1"])
        assert bad["ok"] is False
        wo = tool(ws, fake, "draft_work_order", "w1", asset_tag="P-101", problem="Coupling misaligned after restart",
                  action="Realign coupling, replace spacer element", part_codes=["CPL-SPC-45"], priority="medium")
        wid = wo["work_order_id"]
        assert "P-101" in wo["readback"]
        assert tool(ws, fake, "confirm_work_order", "w2", work_order_id=wid)["ok"] is False  # not read back yet
        fake.session.push(*said("P-101 ke liye work order: coupling realign, spacer element CPL-SPC-45, priority medium. Raise karun?"))
        until(ws, "turn_end")
        # the request "work order bana do" came BEFORE the read-back, so it doesn't count as a yes
        assert tool(ws, fake, "confirm_work_order", "w3", work_order_id=wid)["ok"] is False
        fake.session.push(heard("Haan, bana do."))
        raised = tool(ws, fake, "confirm_work_order", "w4", work_order_id=wid)
        assert raised["ok"] is True and raised["key"] == "MNT-1001"
        fake.session.push(*said("Ho gaya, MNT-1001 raise kar diya."))
        until(ws, "turn_end")

        # learning from the technician, with their own clip
        send_audio(ws, tone(1.2) + silence(0.3))
        assert wait_for(lambda: fake.session.audio_bytes > 30000)
        fake.session.push(heard("Coupling ka spacer ghisa hua tha aur do bolt loose the."))
        lr = tool(ws, fake, "capture_learning", "l1", asset_tag="P-101",
                  finding="On P-101 a worn spacer and loose coupling bolts caused vibration after restart.",
                  quote="Coupling ka spacer ghisa hua tha aur do bolt loose the")
        assert lr["ok"] is True
    k = store.know_how[lr["id"]]
    assert k.status == "pending" and k.clip and k.said_by == "Arjun"
    m = store.metrics()
    assert m["isolations_confirmed"] == 1 and m["work_orders_raised"] == 1 and m["answers_cited"] == 1
    assert m["blocked_by_code"] >= 5  # unknown tag, fake cite, early LOTO, bad parts, early confirms

    # the senior approves, and records their own voice for a tip
    senior = {"X-Approver": "ramesh"}
    assert client.post(f"/api/know-how/{k.id}/approve", json={}).status_code == 400  # who is approving?
    assert client.post(f"/api/know-how/{k.id}/approve", json={}, headers={"X-Approver": "meena"}).status_code == 403
    r = client.post(f"/api/know-how/{k.id}/approve", json={}, headers=senior)
    assert r.json()["status"] == "approved" and r.json()["approved_by"] == "Ramesh-ji"
    assert client.post(f"/api/know-how/{k.id}/approve", json={}, headers=senior).status_code == 409
    wav = pcm_to_wav(silence(0.2) + tone(2.0) + silence(0.2), 16000)
    r = client.post("/api/know-how/K-seed01/clip", content=wav, headers={"Content-Type": "audio/wav", **senior})
    assert r.status_code == 200 and 1.5 < r.json()["clip_seconds"] < 3
    assert client.post("/api/know-how/K-seed01/clip", content=b"nope", headers=senior).status_code == 400


def test_no_after_read_back_blocks(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("CV 204 ka work order bana do"))
        wo = tool(ws, fake, "draft_work_order", "w1", asset_tag="CV-204", problem="belt mistracking", action="replace seized idler", part_codes=["IDL-1200"])
        fake.session.push(*said("CV-204 ka work order, idler replace, IDL-1200. Raise karun?"))
        until(ws, "turn_end")
        fake.session.push(heard("Nahi ruko, priority high karo."))
        assert tool(ws, fake, "confirm_work_order", "w2", work_order_id=wo["work_order_id"])["ok"] is False
    assert store.metrics()["work_orders_raised"] == 0


def test_uncited_answer_flagged(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("Bearing kitne din mein grease karna hai?"))
        fake.session.push(*said("Bearing ko har hafte grease karo, aur temperature 80 degree se upar ho toh turant band karo, samjhe?"))
        until(ws, "uncited")
    assert store.metrics()["answers_uncited"] == 1


def test_reset_keeps_senior_recordings(env):
    client, _, store = env
    wav = pcm_to_wav(tone(2.0), 16000)
    client.post("/api/know-how/K-seed01/clip", content=wav, headers={"X-Approver": "ramesh"})
    clip = store.know_how["K-seed01"].clip
    assert client.post("/api/reset").json()["ok"]
    assert store.know_how["K-seed01"].clip == clip and (store.clips / clip).exists()


def test_reset_needs_the_pin_when_one_is_set(tmp_path):
    from hunar.app import create
    from hunar.config import ROOT, load_settings
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin="2468"), live_client=FakeClient())
    with TestClient(app) as client:
        assert client.post("/api/reset").status_code == 403
        assert client.post("/api/reset", headers={"X-Approver-Pin": "1111"}).status_code == 403
        assert client.post("/api/reset", headers={"X-Approver-Pin": "2468"}).json()["ok"]


def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_pages_are_served(env):
    client, _, _ = env
    for path, marker in (("/", "How it fits together"), ("/demo", "demo view"), ("/app", 'id="floor"')):
        r = client.get(path)
        assert r.status_code == 200, path
        assert marker in r.text, path
