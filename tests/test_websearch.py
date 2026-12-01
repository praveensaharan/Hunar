"""The last-resort web search: only after the plant's sources and the manuals, only grounded sentences, never hands-on
advice (even after lock-out), nothing about the plant sent to Google, and citable like any other source."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import types

from hunar import websearch
from hunar.app import create
from hunar.config import ROOT, load_settings

from .fakes import FakeClient, call, heard
from .test_flow import until
from .test_manuals import FakeManuals, p

CAUSES = ("Likely causes include degraded lubricating oil and a clogged oil filter. A stuck thermostatic valve can also "
          "keep oil away from the cooler.")
HANDS_ON = "Replace the oil filter element and bypass the thermostatic valve to test."


def answer(text=CAUSES + " " + HANDS_ON, sites=("compressorworld.com", "atlascopco.com")):
    return {"text": text, "sentences": [{"text": text, "sites": list(sites)}], "queries": ["screw compressor high discharge temperature causes"],
            "sites": [{"domain": d, "title": d, "uri": f"https://vertexaisearch.cloud.google.com/redirect/{d}"} for d in sites],
            "rendered": "<div class='chip'>screw compressor high discharge temperature</div>"}


class FakeWeb:
    engine = "fake-web"

    def __init__(self, result=None, fail: Exception | None = None):
        self.result, self.fail = result if result is not None else answer(), fail
        self.queries: list[str] = []

    async def answer(self, question: str):
        self.queries.append(question)
        if self.fail:
            raise self.fail
        return self.result


@pytest.fixture
def make_env(tmp_path):
    def _make(web, manuals=None):
        fake = FakeClient()
        app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake,
                     web_client=web, manual_client=manuals)
        return TestClient(app), fake, app.state.store
    return _make


def tool_msg(ws, fake, name, cid, **args):
    fake.session.push(call(name, call_id=cid, **args))
    while True:
        m = ws.receive_json()
        if m["t"] == "tool" and m["name"] == name:
            return m


def test_no_manual_for_the_machine_brings_the_web_answer_in_the_same_call(make_env):
    web = FakeWeb()
    client, fake, store = make_env(web, FakeManuals([p("puiom00079593_en_a4", "21", "A pump passage.")]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        q = {"asset_tag": "C-301", "query": "high discharge temperature trip"}
        tool_msg(ws, fake, "research", "r1", **q)
        assert "search_manual" in tool_msg(ws, fake, "search_web", "w1", **q)["result"]["error"]  # manuals first
        m = tool_msg(ws, fake, "search_manual", "m1", **q)  # the pump manual doesn't apply to a compressor
        r = m["result"]
        assert r["results"] == [] and r["web_results"][0]["id"] == "WEB-1" and "web was searched as well" in r["note"]
        assert m["search"]["web"]["source"] == "web" and m["search"]["web"]["rendered"]
        # asking the web again for the same question gives the same answer, without a second search
        again = tool_msg(ws, fake, "search_web", "w2", **q)
        assert again["result"]["results"][0]["id"] == "WEB-1" and again["search"]["cached"] and len(web.queries) == 1
        fake.session.push(call("cite", call_id="c1", source_ids=["WEB-1"]))
        cit, _ = until(ws, "citation")
        assert cit["cards"][0]["kind"] == "web"


def test_a_manual_that_applies_drops_the_web_call(make_env):
    web = FakeWeb()
    client, fake, _ = make_env(web, FakeManuals([p("puiom00079593_en_a4", "21", "There must always be a small leakage.")]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool_msg(ws, fake, "research", "r1", asset_tag="P-101", query="gland leakage")
        r = tool_msg(ws, fake, "search_manual", "m1", asset_tag="P-101", query="gland leakage")["result"]
        assert r["results"][0]["id"] == "MAN-PHL-p21" and "web_results" not in r and "search_web" in r["note"]


def test_web_search_comes_last_and_withholds_hands_on_advice(make_env):
    web = FakeWeb()
    client, fake, store = make_env(web)  # no manuals connected: the web comes straight after research
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        q = {"asset_tag": "C-301", "query": "high discharge temperature trip"}
        assert "call research" in tool_msg(ws, fake, "search_web", "w0", **q)["result"]["error"]
        tool_msg(ws, fake, "research", "r1", **q)
        m = tool_msg(ws, fake, "search_web", "w2", **q)
        r = m["result"]
        hit = r["results"][0]
        assert hit["id"] == "WEB-1" and hit["sites"] == ["compressorworld.com", "atlascopco.com"]
        assert "clogged oil filter" in hit["text"] and "Replace" not in hit["text"] and "bypass" not in json.dumps(r)
        assert "unverified" in r["note"].lower() and "alerts Ramesh-ji" in r["note"]
        # nothing about the plant goes to Google: the equipment type and the problem only
        assert web.queries == ["Screw compressor, 75 kW: high discharge temperature trip"]
        # the screen gets the queries and Google's search suggestions; the model doesn't
        assert m["search"]["source"] == "web" and m["search"]["rendered"] and m["search"]["queries"]
        assert "_search" not in r and "rendered" not in json.dumps(r)
        fake.session.push(call("cite", call_id="c1", source_ids=["WEB-1"]))
        cit, _ = until(ws, "citation")
        assert cit["cards"][0]["kind"] == "web" and "Replace" not in cit["cards"][0]["text"]
    assert any(e["kind"] == "web_search" for e in store.events())


def test_tags_and_names_never_reach_google(make_env):
    web = FakeWeb()
    client, fake, _ = make_env(web)
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool_msg(ws, fake, "research", "r1", asset_tag="C-301", query="E47")
        tool_msg(ws, fake, "search_web", "w1", asset_tag="C-301", query="C 301 controller E47 error, Ramesh-ji asked")
    # even when the model puts a tag or a name in its own query; other codes (E47) stay
    assert web.queries == ["Screw compressor, 75 kW: controller E47 error, asked"]


def test_lockout_never_releases_web_advice(make_env):
    client, fake, _ = make_env(FakeWeb(answer(HANDS_ON)))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("Lock 47 laga diya, try start nahi chala."))
        assert tool_msg(ws, fake, "confirm_isolation", "i1", asset_tag="C-301", lock_number="47")["result"]["ok"]
        tool_msg(ws, fake, "research", "r1", asset_tag="C-301", query="oil filter")
        r = tool_msg(ws, fake, "search_web", "w1", asset_tag="C-301", query="oil filter change")["result"]
        assert r["results"][0]["text"] is None and "escalate_to_senior" in r["note"]


def test_no_grounded_answer_means_escalate(make_env):
    client, fake, _ = make_env(FakeWeb(answer(text="", sites=())))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool_msg(ws, fake, "research", "r1", asset_tag="C-301", query="E47 error")
        r = tool_msg(ws, fake, "search_web", "w1", asset_tag="C-301", query="controller E47 error")["result"]
        assert r["ok"] and r["results"] == [] and "escalate_to_senior" in r["note"]


def test_slow_web_search_tells_the_model_to_escalate(make_env):
    client, fake, store = make_env(FakeWeb(fail=TimeoutError()))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        tool_msg(ws, fake, "research", "r1", asset_tag="C-301", query="trip")
        m = tool_msg(ws, fake, "search_web", "w1", asset_tag="C-301", query="trip")
        assert m["result"]["ok"] is False and "escalate_to_senior" in m["result"]["error"]
    assert any(e["kind"] == "web_search_failed" for e in store.events())


def test_only_grounded_sentences_survive():
    """Gemini's text can hold sentences no web page backs; only grounding supports are kept."""
    gm = types.GroundingMetadata(
        web_search_queries=["belt conveyor mistracking tail pulley"],
        grounding_chunks=[types.GroundingChunk(web=types.GroundingChunkWeb(uri="https://r/1", title="feeco.com", domain="feeco.com"))],
        grounding_supports=[types.GroundingSupport(segment=types.Segment(text="Material build-up on the tail pulley steers the belt."),
                                                   grounding_chunk_indices=[0]),
                            types.GroundingSupport(segment=types.Segment(text="An unsupported claim."), grounding_chunk_indices=[])],
        search_entry_point=types.SearchEntryPoint(rendered_content="<div>chip</div>"))
    resp = types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[types.Part(text="Material build-up on the tail pulley steers the belt. "
                                                                  "An unsupported claim. Something from memory.")]),
        grounding_metadata=gm)])
    sent = {}

    async def generate_content(model, contents, config):
        sent.update(model=model, contents=contents, tools=config.tools)
        return resp

    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    out = asyncio.run(websearch.WebSearch(model="gemini-x", client=client).answer("Belt conveyor: runs off at tail"))
    assert out["text"] == "Material build-up on the tail pulley steers the belt."
    assert out["sites"][0]["domain"] == "feeco.com" and out["rendered"] == "<div>chip</div>"
    assert sent["model"] == "gemini-x" and sent["tools"][0].google_search is not None


def test_web_tool_only_when_on(make_env):
    client, fake, _ = make_env(FakeWeb())
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        r = tool_msg(ws, fake, "research", "r1", asset_tag="P-101", query="vibration")["result"]
        assert "search_web" in r["next"]  # no manuals connected here: the web is the next step
        assert client.get("/api/health").json()["web_search"] == {"enabled": True, "engine": "fake-web"}
    assert websearch.WEB_HANDS_ON.search("you can bypass the high temperature switch")


def _client(*behaviours):
    """A fake genai client whose calls behave in turn: ("slow", s) sleeps then answers, ("fail", None) raises."""
    calls = []
    gm = types.GroundingMetadata(
        grounding_chunks=[types.GroundingChunk(web=types.GroundingChunkWeb(uri="https://r/1", title="a.com", domain="a.com"))],
        grounding_supports=[types.GroundingSupport(segment=types.Segment(text="Answer."), grounding_chunk_indices=[0])])

    async def generate_content(model, contents, config):
        kind, s = behaviours[len(calls)]
        calls.append(kind)
        if kind == "fail":
            raise RuntimeError("504 DEADLINE_EXCEEDED")
        await asyncio.sleep(s)
        return types.GenerateContentResponse(candidates=[types.Candidate(grounding_metadata=gm)])

    return SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))), calls


def test_a_stalled_call_gets_a_hedged_twin():
    client, calls = _client(("slow", 5), ("slow", 0.01))
    w = websearch.WebSearch(model="m", timeout=2, hedge_after=0.05, client=client)
    assert asyncio.run(w.answer("q"))["text"] == "Answer." and calls == ["slow", "slow"]


def test_a_fast_answer_needs_no_twin():
    client, calls = _client(("slow", 0.01))
    assert asyncio.run(websearch.WebSearch(model="m", timeout=2, hedge_after=1, client=client).answer("q"))["text"] == "Answer."
    assert calls == ["slow"]


def test_both_calls_failing_raises():
    client, _ = _client(("fail", None), ("fail", None))
    with pytest.raises(RuntimeError):
        asyncio.run(websearch.WebSearch(model="m", timeout=2, hedge_after=0.05, client=client).answer("q"))
    client, _ = _client(("slow", 5), ("slow", 5))
    with pytest.raises(TimeoutError):
        asyncio.run(websearch.WebSearch(model="m", timeout=0.2, hedge_after=0.05, client=client).answer("q"))


def test_a_stall_after_the_manuals_is_nudged_to_the_next_step(tmp_path, monkeypatch):
    """Seen live: research, then search_manual, then "Sari, paakren." and nothing more. Code names the next step."""
    import functools

    import hunar.app
    from hunar.bridge import LiveBridge

    from .fakes import said

    monkeypatch.setattr(hunar.app, "LiveBridge", functools.partial(LiveBridge, nudge_after_s=0.3))
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake,
                 web_client=FakeWeb(), manual_client=FakeManuals([]))
    with TestClient(app) as client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("CV-204 drive motor ko kitna grease dena hai?"))
        tool_msg(ws, fake, "research", "r1", asset_tag="CV-204", query="drive motor grease quantity")
        tool_msg(ws, fake, "search_manual", "m1", asset_tag="CV-204", query="drive motor grease quantity")
        fake.session.push(*said("Sari, paakren."))
        until(ws, "nudge")
        # no conveyor manual, so search_manual brought the web answer too: the next step is cite or the senior
        assert fake.session.texts[-1].startswith("[CONTINUE]") and "escalate_to_senior" in fake.session.texts[-1]


def test_citing_the_web_alerts_the_senior_in_code(make_env):
    """Seen live: Hunar cited a web answer and never called escalate_to_senior. Now the citation itself alerts."""
    client, fake, store = make_env(FakeWeb(), FakeManuals([]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("C-301 se air line mein oil aa raha hai, kya wajah ho sakti hai?"))
        q = {"asset_tag": "C-301", "query": "oil carry-over into the air line"}
        tool_msg(ws, fake, "research", "r1", **q)
        tool_msg(ws, fake, "search_manual", "m1", **q)
        r = tool_msg(ws, fake, "cite", "c1", source_ids=["WEB-1"])["result"]
        assert "alerted" in r["senior"]
        until(ws, "escalated")
        # the model escalating as well doesn't page twice
        e = tool_msg(ws, fake, "escalate_to_senior", "e1", asset_tag="C-301", reason="oil in the air line")["result"]
        assert "already been alerted" in e["status"]
    alerts = [a for a in store.alerts.values() if a.kind == "help"]
    assert len(alerts) == 1 and alerts[0].asset_tag == "C-301" and "WEB-1" in alerts[0].text and "oil aa raha" in alerts[0].text
