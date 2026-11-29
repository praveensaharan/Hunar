"""A new question replaces the one before it: no sources, captions or grounding carry over from the old one."""

import pytest
from fastapi.testclient import TestClient
from google.genai import types

from hunar import gates
from hunar.app import create
from hunar.config import ROOT, load_settings

from .fakes import FakeClient, call, cancelled, heard, interrupted, said
from .test_flow import until
from .test_improvements import tool

Q1 = "P one zero one pump mein restart ke baad vibration aa gaya, kya check karun?"
Q2 = "Chhodo woh, C three zero one compressor ka temperature badh raha hai, kya karun?"


@pytest.fixture
def env(tmp_path):
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake)
    with TestClient(app) as client:
        yield client, fake, app.state.store


def ids_of(r):
    return [x["id"] for x in r["sop_steps"] + r["approved_tips"]] + [h["key"] for h in r["past_work_orders"]]


def test_earlier_sources_get_their_own_message():
    ok, why = gates.check_sources(["K-1"], {"K-1"}, offered=set(), earlier={"K-1"})
    assert not ok and "earlier question" in why
    ok, why = gates.check_sources(["K-1"], {"K-1"}, offered=set())
    assert not ok and "search first" in why


def test_a_new_question_cannot_cite_the_last_ones_sources(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard(Q1))
        r1 = tool(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart")
        assert "K-seed01" in ids_of(r1)
        assert tool(ws, fake, "cite", "c1", source_ids=["K-seed01"])["ok"] is True
        fake.session.push(*said("Ramesh-ji ka tip: restart ke baad pehle coupling dekho."))
        until(ws, "turn_end")

        fake.session.push(heard(Q2))
        stale = tool(ws, fake, "cite", "c2", source_ids=["K-seed01"])
        assert stale["ok"] is False and "earlier question" in stale["error"]
        r2 = tool(ws, fake, "research", "r2", asset_tag="C-301", query="temperature high")
        fresh = ids_of(r2)
        assert fresh and "K-seed01" not in fresh
        assert tool(ws, fake, "cite", "c3", source_ids=fresh[:1])["ok"] is True
    assert store.metrics()["answers_cited"] == 2


def test_talking_over_the_answer_starts_a_new_question(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard(Q1))
        tool(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart")
        assert tool(ws, fake, "cite", "c1", source_ids=["K-seed01"])["ok"] is True
        fake.session.push(*said("Ramesh-ji ka tip: pehle", complete=False))  # the answer has started...
        fake.session.push(interrupted())  # ...and the technician talks over it
        until(ws, "interrupted")
        cut, _ = until(ws, "turn_end")  # the old answer ends at the interruption
        assert cut["text"] == "Ramesh-ji ka tip: pehle"

        fake.session.push(heard(Q2))
        fake.session.push(types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True)))  # late, for the cut answer
        assert tool(ws, fake, "cite", "c2", source_ids=["K-seed01"])["ok"] is False

        # Answering the new question from memory of the old research is flagged, not counted as cited.
        fake.session.push(*said("Compressor ka temperature badh raha hai toh pehle cooling water flow aur oil level check karo, phir filter."))
        end, seen = until(ws, "turn_end")
        assert end["text"].startswith("Compressor")  # one fresh answer, not joined to the cut one
        assert any(m["t"] == "uncited" for m in seen)
    assert store.metrics()["answers_uncited"] == 1


def test_cancelled_research_gives_back_its_sources(env):
    client, fake, store = env
    with client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard(Q1))
        tool(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart")
        fake.session.push(cancelled("r1"))  # the technician talked over the research call
        r = tool(ws, fake, "cite", "c1", source_ids=["K-seed01"])
        assert r["ok"] is False and "search first" in r["error"]
        tool(ws, fake, "research", "r2", asset_tag="P-101", query="vibration after restart")
        assert tool(ws, fake, "cite", "c2", source_ids=["K-seed01"])["ok"] is True
