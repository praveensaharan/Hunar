"""Agent Search over the SOP documents: chunks map to step ids, the gates still hold, and a slow index falls back."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from hunar import agent_search
from hunar.app import create
from hunar.config import ROOT, load_settings
from hunar.store import load_sops

from .fakes import FakeClient, call, heard
from .test_flow import until

SOPS = load_sops(ROOT / "seed" / "sops")


def chunk(sop_id: str, *step_numbers: int, extra: str = "") -> dict:
    """A chunk the way the layout parser returns one: the heading plus some steps, lines broken anywhere."""
    sop = SOPS[sop_id]
    lines = [f"{sop_id} {sop['title']}"] + [f"{n}. {sop['steps'][n - 1]['text']}" for n in step_numbers]
    text = "\n".join(lines).replace(", ", ",\n") + extra
    return {"sop_id": sop_id, "content": text, "uri": f"gs://bucket/sops/{sop_id}.pdf"}


class FakeSearch:
    engine = "fake-engine"

    def __init__(self, chunks=None, fail: Exception | None = None, delay: float = 0.0):
        self.result, self.fail, self.delay = chunks or [], fail, delay
        self.queries: list[str] = []

    async def chunks(self, query: str, page_size: int = 8):
        self.queries.append(query)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise self.fail
        return self.result


@pytest.fixture
def make_env(tmp_path):
    def _make(search):
        fake = FakeClient()
        app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake,
                     search_client=search)
        return TestClient(app), fake, app.state.store
    return _make


def tool_msg(ws, fake, name, cid, **args):
    fake.session.push(call(name, call_id=cid, **args))
    while True:
        m = ws.receive_json()
        if m["t"] == "tool" and m["name"] == name:
            return m


# ---------- pure mapping ----------
def test_uri_to_sop_id():
    assert agent_search.sop_id_from_uri("gs://hunar-docs/sops/SOP-P101-04.pdf") == "SOP-P101-04"


def test_chunks_map_to_steps_in_rank_order():
    hits = agent_search.rank_steps([chunk("SOP-P101-04", 2, 3), chunk("SOP-P101-02", 5)], SOPS, "P-101")
    assert [f"{s['id']}#{st['n']}" for s, st in hits] == ["SOP-P101-04#2", "SOP-P101-04#3", "SOP-P101-02#5"]


def test_within_the_chosen_sops_the_best_matching_step_comes_first():
    hits = agent_search.rank_steps([chunk("SOP-P101-02", 1, 2, 3, 4, 5, 6)], SOPS, "P-101", "coupling alignment dial gauge")
    assert f"{hits[0][0]['id']}#{hits[0][1]['n']}" == "SOP-P101-02#5"
    # with no word match either way, Agent Search's order of SOPs decides
    hits = agent_search.rank_steps([chunk("SOP-P101-04", 1), chunk("SOP-P101-02", 5)], SOPS, "P-101", "kuch alag sa")
    assert [h[0]["id"] for h in hits] == ["SOP-P101-04", "SOP-P101-02"]


def test_sops_for_other_assets_and_unknown_documents_are_dropped():
    unknown = {"sop_id": "SOP-NOT-OURS", "content": "1. Do something dangerous.", "uri": "gs://x/SOP-NOT-OURS.pdf"}
    hits = agent_search.rank_steps([unknown, chunk("SOP-C301-01", 3), chunk("SOP-GEN-LOTO-01", 4)], SOPS, "P-101")
    assert [f"{s['id']}#{st['n']}" for s, st in hits] == ["SOP-GEN-LOTO-01#4"]


def test_a_heading_only_chunk_gives_no_steps():
    assert agent_search.rank_steps([chunk("SOP-P101-02")], SOPS, "P-101") == []


# ---------- in the tools ----------
def test_research_uses_agent_search_and_still_withholds_isolation_steps(make_env):
    search = FakeSearch([chunk("SOP-P101-02", 4, 5), chunk("SOP-P101-02", 1, 2)])
    client, fake, store = make_env(search)
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        m = tool_msg(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart")
        r = m["result"]
        assert m["search"]["source"] == "agent_search" and "ms" in m["search"]
        assert "_search" not in r  # bookkeeping stays out of the model's context
        ids = [x["id"] for x in r["sop_steps"]]
        assert "SOP-P101-02#4" in ids and "SOP-P101-02#5" in ids and all(i.startswith("SOP-P101-02#") for i in ids)
        s5 = next(x for x in r["sop_steps"] if x["id"] == "SOP-P101-02#5")
        assert s5["requires_isolation"] is True and s5["text"] is None
        loto = [st["text"] for st in store.sops["SOP-P101-02"]["steps"] if st["loto"]]
        assert not any(t in json.dumps(r) for t in loto)
        assert "Cooling water pump P-101" in search.queries[0]  # the asset's name helps retrieval
        # what Agent Search returned can be cited
        fake.session.push(call("cite", call_id="c1", source_ids=["SOP-P101-02#5", "K-seed01"]))
        until(ws, "citation")
    assert any(e["kind"] == "agent_search" for e in store.events())


def test_agent_search_failure_falls_back_to_local_search(make_env):
    client, fake, store = make_env(FakeSearch(fail=TimeoutError("slow")))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        m = tool_msg(ws, fake, "search_sop", "s1", query="coupling alignment dial gauge", asset_tag="P-101")
        assert m["search"]["source"] == "local" and m["search"]["fallback"] == "TimeoutError"
        assert any(x["id"] == "SOP-P101-02#5" for x in m["result"]["results"])
    assert any(e["kind"] == "search_fallback" for e in store.events())


def test_no_matching_steps_falls_back_to_local_search(make_env):
    client, fake, store = make_env(FakeSearch([chunk("SOP-C301-01", 1)]))  # only another asset's SOP came back
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        m = tool_msg(ws, fake, "search_sop", "s1", query="coupling alignment dial gauge", asset_tag="P-101")
        assert m["search"]["source"] == "local" and m["search"]["fallback"] == "no matching steps"
        assert m["result"]["results"]


def test_lockout_unlocks_agent_search_steps(make_env):
    client, fake, store = make_env(FakeSearch([chunk("SOP-P101-02", 5)]))
    with client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        fake.session.push(heard("Lock 47 laga diya, try start nahi chala."))
        assert tool_msg(ws, fake, "confirm_isolation", "i1", asset_tag="P-101", lock_number="47")["result"]["ok"]
        r = tool_msg(ws, fake, "search_sop", "s1", query="coupling alignment", asset_tag="P-101")["result"]
        s5 = next(x for x in r["results"] if x["id"] == "SOP-P101-02#5")
        assert s5["text"] and s5["requires_isolation"] is False


def test_health_reports_agent_search(make_env):
    client, _, _ = make_env(FakeSearch())
    with client:
        assert client.get("/api/health").json()["agent_search"] == {"enabled": True, "engine": "fake-engine"}
