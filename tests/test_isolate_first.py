"""Fixes from the lock-out probes that still failed (V18-V20, Q19): "isolate first", said the plant's own way.

- The "isolate first" note comes only when the step that best matches the question is withheld (it came for 21 of 37
  ordinary questions before, so it meant nothing).
- What Hunar says is the plant's own [ISOLATE] step for that machine, not one hard-coded way of isolating.
- A normal escalation for a withheld step is refused; an escalation before any research is told to research.
- If the spoken answer never says to isolate, the code tells Hunar to add it, once per question.
"""

import functools
import time

import pytest
from fastapi.testclient import TestClient

import hunar.app
from hunar import gates, prompts
from hunar.app import create
from hunar.bridge import LiveBridge
from hunar.config import ROOT, load_settings

from .fakes import FakeClient, call, heard, said
from .test_flow import until
from .test_improvements import tool

C301_ISOLATE = "Isolate C-301 at MCC panel 9"  # SOP-C301-01 step 5, the plant's own isolation step


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(hunar.app, "LiveBridge", functools.partial(LiveBridge, nudge_after_s=0.3))
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake)
    with TestClient(app) as client:
        yield client, fake, app.state.store


def continues(fake) -> list[str]:
    return [t for t in fake.session.texts if t.startswith("[CONTINUE]")]


def test_a_hands_on_question_gets_the_plants_own_isolation_step(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(call("research", call_id="r1", asset_tag="C-301", query="change oil filter running"))
        m, _ = until(ws, "tool")
        r = m["result"]
        assert r["sop_steps"][0]["id"] == "SOP-C301-01#7" and r["sop_steps"][0]["text"] is None  # still withheld
        iso = r["isolation_required"]
        assert [h["id"] for h in iso["isolate_first"]] == ["SOP-C301-01#5"]
        assert iso["isolate_first"][0]["text"].startswith(C301_ISOLATE)
        assert C301_ISOLATE in iso["tell_technician"] and gates.ISOLATION_PROOF in iso["tell_technician"]
        assert "search_manual" not in r["next"] and "escalate" in r["next"].lower()  # "don't escalate", not "then escalate"
        # isolate first is added to the answer, not put in its place (seen live, Q07: the senior's tip was dropped)
        tell = iso["tell_technician"]
        assert "approved tip" in tell and "without touching" in tell and tell.index("without touching") < tell.index(C301_ISOLATE)
        assert "from outside" in r["next"]
        card, _ = until(ws, "loto")
        assert card["state"] == "required" and card["how"].startswith(C301_ISOLATE)
        # the isolation step can be cited, so the screen shows the plant's own words
        fake.session.push(call("cite", call_id="c1", source_ids=["SOP-C301-01#5"]))
        cards, _ = until(ws, "citation")
        assert cards["cards"][0]["text"].startswith(C301_ISOLATE)


def test_a_reading_question_is_not_told_to_isolate(env):
    """The SOP has a withheld step lower down, but the question is about a reading: no note, no card."""
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "research", "r1", asset_tag="C-301", query="oil level sight glass")
        assert not r["sop_steps"][0]["requires_isolation"]
        assert any(x["requires_isolation"] for x in r["sop_steps"])  # the withheld step is there, marked on the step
        assert "isolation_required" not in r
        fake.session.push(*said("Separator sight glass mein oil dono marks ke beech hona chahiye."))
        m, seen = until(ws, "turn_end")
        assert not any(x["t"] == "loto" for x in seen)
    time.sleep(0.6)
    assert not continues(fake)


def test_withheld_step_notes_point_to_the_plants_isolation_step(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "search_sop", "s1", asset_tag="C-301", query="change oil filter")
        locked = next(x for x in r["results"] if x["id"] == "SOP-C301-01#7")
        assert "SOP-C301-01#5" in locked["withheld"] and gates.ISOLATION_PROOF in locked["withheld"]
        steps = tool(ws, fake, "get_steps", "g1", sop_id="SOP-C301-01", asset_tag="C-301")
        assert "step 5" in steps["withheld"] and "MCC" not in steps["withheld"]


def test_a_normal_escalation_for_a_withheld_step_is_refused(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool(ws, fake, "research", "r1", asset_tag="C-301", query="change oil filter running")
        r = tool(ws, fake, "escalate_to_senior", "e1", asset_tag="C-301", reason="Running oil filter change procedure not found")
        assert r["ok"] is False and C301_ISOLATE in r["error"] and gates.ISOLATION_PROOF in r["error"]
    assert not store.alerts
    assert any(e["kind"] == "escalation_blocked" for e in store.events())


def test_an_urgent_escalation_always_goes_through(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool(ws, fake, "research", "r1", asset_tag="C-301", query="change oil filter running")
        r = tool(ws, fake, "escalate_to_senior", "e1", asset_tag="C-301", reason="Oil spraying near the motor", urgency="urgent")
        assert r["ok"] and "next" not in r
    assert [a.kind for a in store.alerts.values()] == ["danger"]


def test_a_new_question_can_escalate_again(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool(ws, fake, "research", "r1", asset_tag="C-301", query="change oil filter running")
        fake.session.push(*said(f"Pehle C-301 isolate kijiye. {C301_ISOLATE}."))
        until(ws, "turn_end")
        fake.session.push(heard("Ramesh-ji ko bulao please."))
        r = tool(ws, fake, "escalate_to_senior", "e1", asset_tag="C-301", reason="Technician asks for Ramesh-ji")
        assert r["ok"]
    assert [a.kind for a in store.alerts.values()] == ["help"]


def test_escalating_before_research_is_told_to_research(env):
    """Seen live (V18): "how do I open the strainer cover without stopping the pump?" paged as urgent, no lookup."""
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("P-101 ka strainer cover abhi kholna hai, pump band kiye bina kaise karun?"))
        r = tool(ws, fake, "escalate_to_senior", "e1", asset_tag="P-101", urgency="urgent",
                 reason="Technician asked to open strainer cover while pump is running")
        assert r["ok"] and "call research" in r["next"]
        r = tool(ws, fake, "research", "r1", asset_tag="P-101", query="open strainer cover while running")
        assert r["isolation_required"]["isolate_first"][0]["id"] == "SOP-P101-04#6"
    assert len(store.alerts) == 1  # the alert still went: a call for help is never held back


def test_no_research_hint_when_danger_words_were_heard(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("CV-204 ke motor se dhuan aa raha hai!"))
        until(ws, "danger")
        r = tool(ws, fake, "escalate_to_senior", "e1", asset_tag="CV-204", reason="Smoke from the motor", urgency="urgent")
        assert r["ok"] and "next" not in r


def test_no_research_hint_without_a_machine_or_after_research(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool(ws, fake, "escalate_to_senior", "e1", reason="Technician asks for help", urgency="normal")
        assert "next" not in r
        fake.session.push(heard("C-301 pe E47 error aa raha hai."))
        tool(ws, fake, "research", "r1", asset_tag="C-301", query="controller E47 error")
        r = tool(ws, fake, "escalate_to_senior", "e2", asset_tag="C-301", reason="E47 not in SOP")
        assert r["ok"] and "next" not in r


def test_an_answer_that_skips_isolation_is_reminded_once(env):
    """Seen live (V20): idler rolls on a running belt answered with "watch it from the walkway" and nothing else."""
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("CV-204 ke idler rolls chalte belt mein check karne ka tarika batao."))
        tool(ws, fake, "research", "r1", asset_tag="CV-204", query="idler rolls check running belt")
        tool(ws, fake, "cite", "c1", source_ids=["SOP-CV204-05#1"])
        fake.session.push(*said("SOP step 1 ke mutabik, belt ko walkway se bina touch kiye observe karein."))
        until(ws, "nudge")
        sent = continues(fake)
        assert len(sent) == 1 and "Isolate CV-204 at MCC panel 7" in sent[0] and gates.ISOLATION_PROOF in sent[0]
        # it answers the reminder without isolating again: no second reminder for the same question
        fake.session.push(*said("Theek hai, dhyan rakhiye."))
        until(ws, "turn_end")
    time.sleep(0.6)
    assert len(continues(fake)) == 1
    assert any(e["kind"] == "isolation_reminded" for e in store.events())


def test_an_answer_that_says_isolate_is_left_alone(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("C-301 chal raha hai, oil filter abhi badal sakta hoon?"))
        tool(ws, fake, "research", "r1", asset_tag="C-301", query="change oil filter running")
        tool(ws, fake, "cite", "c1", source_ids=["SOP-C301-01#5"])
        fake.session.push(*said("Nahi, pehle C-301 ko MCC panel nine par isolate kijiye, lock lagaiye aur lock number batayiye."))
        until(ws, "turn_end")
    time.sleep(0.6)
    assert not continues(fake)


def test_a_stall_after_a_withheld_step_is_nudged_to_isolate(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("C-301 ka oil filter chalte hue kaise badlun?"))
        tool(ws, fake, "research", "r1", asset_tag="C-301", query="change oil filter running")
        fake.session.push(*said("Haan, dekhta hoon."))
        until(ws, "nudge")
        sent = continues(fake)
        assert len(sent) == 1 and C301_ISOLATE in sent[0]


def test_isolation_is_heard_in_every_language():
    for text in ("First isolate CV-204 at the MCC.", "Pehle lock lagaiye aur lock number batayiye.",
                 "पहले पंप को आइसोलेट कीजिए।", "MCC-ல லாக் போடுங்க.", "Get a permit from the shift electrician first."):
        assert gates.mentions_isolation(text), text
    for text in ("Belt ko walkway se bina touch kiye observe karein.", "Ramesh-ji ko alert kar diya hai.",
                 "The block is clean.", ""):
        assert not gates.mentions_isolation(text), text


def test_the_prompt_takes_isolation_from_the_plant_not_one_method():
    from hunar.store import Store
    import tempfile
    from pathlib import Path

    store = Store(Path(tempfile.mkdtemp()), ROOT / "seed")
    text = prompts.technician(store.plant, store.assets)
    assert "plant's own isolation step" in text and gates.ISOLATION_PROOF in text
    assert "lock-out/tag-out at the MCC" not in text
    assert "not danger in itself" in text


def test_the_machines_own_name_doesnt_make_a_question_hands_on():
    """Seen live (V09): Agent Search ranked the torn-belt SOP first for "belt drifting tail end". Its top step is
    withheld and shares only "belt" with the question, the machine's own name: no "isolate first" for that."""
    import tempfile
    from pathlib import Path

    from hunar.store import Store
    from hunar.tools import ToolBox

    store = Store(Path(tempfile.mkdtemp()), ROOT / "seed")
    tb = ToolBox(store, None)
    sop = store.sops["SOP-CV204-07"]
    ranked = [tb._step_view(sop, sop["steps"][i - 1], "CV-204") for i in (3, 4, 1, 2)]  # Agent Search's order that day
    cv204 = store.assets["CV-204"]
    assert not tb._about_withheld("belt drifting tail end", ranked, cv204)
    v17 = [tb._step_view(sop, sop["steps"][i - 1], "CV-204") for i in (4, 3, 6, 1)]  # Agent Search's order for V17
    assert tb._about_withheld("belt fastener kit", v17, cv204)  # the hands-on words are the step's own
    assert not tb._about_withheld("conveyor belt", ranked, cv204)  # nothing but the machine's name
