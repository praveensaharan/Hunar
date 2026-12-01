"""The live proof: Jira read back without a login, a live Agent Search that still withholds lock-out text, and the
Gemini Enterprise cards readable without the PIN (but not clickable without it)."""

import json

import httpx
from fastapi.testclient import TestClient

from hunar import a2a
from hunar.app import create
from hunar.config import ROOT, load_settings

from .fakes import FakeClient
from .test_a2a import click
from .test_agent_search import SOPS, FakeSearch, chunk, tool_msg
from .test_flow import until
from .test_jira import FakeJira, order

LOTO_TEXT = [st["text"] for st in SOPS["SOP-P101-02"]["steps"] if st["loto"]]


class SearchableJira(FakeJira):
    """FakeJira that also answers the issue search, with the issues created so far, newest first."""

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/rest/api/3/search/jql":
            self.calls.append(("GET", request.url.path, dict(request.url.params)))
            if self.down:
                raise httpx.ConnectError("jira is down", request=request)
            issues = [{"key": f"MNT-{n}", "fields": {**body["fields"], "status": {"name": "To Do", "statusCategory": {"key": "new"}},
                                                      "created": "2026-12-01T10:00:00.000+0530"}}
                      for n, (_, _, body) in enumerate(self.created(), start=1)]
            return httpx.Response(200, json={"issues": issues[::-1], "isLast": True})
        return super().handler(request)


def app_with(tmp_path, **kw):
    settings = {k: kw.pop(k) for k in ("approver_pin", "a2a_url", "a2a_auth") if k in kw}
    settings.setdefault("approver_pin", None)
    return create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", **settings), live_client=FakeClient(), **kw)


# ---- Jira, read back
def test_jira_issues_shows_what_hunar_raised(tmp_path):
    jira = SearchableJira()
    app = app_with(tmp_path, jira_client=jira.client())
    with TestClient(app) as client:
        store = app.state.store
        w = order(store)
        store.raise_order(w.id)
        app.state.jira.sync(w.id)
        d = client.get("/api/jira/issues").json()
        assert d["enabled"] and d["ok"] and d["project"] == "MNT"
        (issue,) = d["issues"]
        assert issue["key"] == "MNT-1" and issue["url"] == "https://example.atlassian.net/browse/MNT-1"
        assert issue["summary"] == "P-101: Vibration after restart" and issue["status"] == "To Do" and not issue["done"]
        rows = dict(tuple(r) for r in issue["details"])
        assert rows["Isolation"] == "lock 47, confirmed by the technician" and "CPL-SPC-45" in rows["Parts"]
        searches = [c for c in jira.calls if c[0] == "GET"]
        assert 'labels = hunar' in searches[0][2]["jql"]
        client.get("/api/jira/issues")  # read again within 20 s: from the server's copy, not Jira
        assert len([c for c in jira.calls if c[0] == "GET"]) == 1
        assert "token" not in json.dumps(d)


def test_jira_issues_when_jira_is_off_or_down(tmp_path):
    with TestClient(app_with(tmp_path / "off")) as client:
        assert client.get("/api/jira/issues").json() == {"enabled": False, "issues": []}
    jira = SearchableJira()
    jira.down = True
    with TestClient(app_with(tmp_path / "down", jira_client=jira.client())) as client:
        r = client.get("/api/jira/issues")
        assert r.status_code == 200 and r.json()["ok"] is False and r.json()["issues"] == []


# ---- Agent Search, live
def test_search_try_shows_the_chunks_and_withholds_lockout_text(tmp_path):
    foreign = {"sop_id": "SOP-NOT-OURS", "content": "something else", "uri": "gs://b/sops/SOP-NOT-OURS.pdf"}
    search = FakeSearch([chunk("SOP-P101-02", 4, 5), chunk("SOP-P101-02", 1, 2), foreign])
    app = app_with(tmp_path, search_client=search)
    with TestClient(app) as client:
        d = client.get("/api/search/try", params={"q": "vibration after restart", "asset": "p101"}).json()
        assert d["ok"] and d["engine"] == "fake-engine" and d["asset"] == "P-101"
        assert "Cooling water pump P-101" in d["query"]  # the same query a voice turn sends
        first, second, foreign = d["chunks"]
        assert first["file"] == "SOP-P101-02.pdf" and first["steps"] == [4, 5] and first["withheld"] and first["snippet"] is None
        assert second["steps"] == [1, 2] and not second["withheld"] and "vibration reading" in second["snippet"]
        assert foreign["sop"] is None  # not one of Hunar's SOPs: shown as dropped
        s5 = next(s for s in d["steps"] if s["id"] == "SOP-P101-02#5")
        assert s5["requires_isolation"] and s5["text"] is None
        assert not any(t in json.dumps(d) for t in LOTO_TEXT)
        again = client.get("/api/search/try", params={"q": "vibration after restart", "asset": "P-101"}).json()
        assert again["cached"] and len(search.queries) == 1
    # a proof-page search is not a voice question: it doesn't count in the Ops numbers
    assert not any(e["kind"] == "agent_search" for e in app.state.store.events())


def test_search_try_when_off_failing_or_busy(tmp_path):
    with TestClient(app_with(tmp_path / "off")) as client:
        assert client.get("/api/search/try", params={"q": "seal leak"}).json() == {"enabled": False}
        assert client.get("/api/search/try", params={"q": " "}).status_code == 400
    with TestClient(app_with(tmp_path / "fail", search_client=FakeSearch(fail=TimeoutError("slow")))) as client:
        d = client.get("/api/search/try", params={"q": "seal leak"}).json()
        assert d["enabled"] and d["ok"] is False and d["error"] == "TimeoutError"
    with TestClient(app_with(tmp_path / "busy", search_client=FakeSearch([chunk("SOP-P101-03", 1)]))) as client:
        codes = [client.get("/api/search/try", params={"q": f"question {i}"}).status_code for i in range(21)]
        assert codes[:20] == [200] * 20 and codes[20] == 429


def test_the_floor_hears_which_documents_agent_search_returned(tmp_path):
    fake = FakeClient()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=fake,
                 search_client=FakeSearch([chunk("SOP-P101-02", 4, 5), chunk("SOP-P101-05", 1)]))
    with TestClient(app) as client, client.websocket_connect("/ws/technician") as ws:
        until(ws, "status")
        m = tool_msg(ws, fake, "research", "r1", asset_tag="P-101", query="vibration after restart")
        assert m["search"]["source"] == "agent_search" and m["search"]["chunks"] == 2
        assert m["search"]["docs"] == ["SOP-P101-02", "SOP-P101-05"]


# ---- Gemini Enterprise cards
def test_the_cards_show_without_the_pin_but_a_click_needs_it(tmp_path):
    app = app_with(tmp_path, approver_pin="2468", a2a_url="https://h.example/a2a", a2a_auth="none")
    with TestClient(app) as client:
        store = app.state.store
        k = store.add_learning(asset_tag="P-101", text="Check the coupling bolts too.", quote="bolt loose the",
                               said_by="Arjun", quote_score=0.9, pcm=None)
        ask = {"message": {"parts": [{"kind": "text", "text": "What's waiting for me?"}]}}
        r = client.post("/api/a2a/preview", json=ask, headers={"X-Approver": "ramesh"})
        assert r.status_code == 200 and any(p["kind"] == "data" for p in r.json()["parts"])
        act = {"message": {"parts": click("approve_know_how", k.id)}}
        assert client.post("/api/a2a/preview", json=act, headers={"X-Approver": "ramesh"}).status_code == 403
        assert store.know_how[k.id].status == "pending"
        r = client.post("/api/a2a/preview", json=act, headers={"X-Approver": "ramesh", "X-Approver-Pin": "2468"})
        assert r.status_code == 200 and store.know_how[k.id].status == "approved"


def test_the_sample_card_is_rendered_but_saved_nowhere(tmp_path):
    app = app_with(tmp_path, a2a_url="https://h.example/a2a")
    with TestClient(app) as client:
        before = set(app.state.store.know_how)
        parts = client.get("/api/a2a/sample", params={"as": "ramesh"}).json()["parts"]
        assert parts[0]["kind"] == "text" and "Sample" in parts[0]["text"]
        data = [p for p in parts if p["kind"] == "data"]
        assert data and all(p["metadata"]["mimeType"] == a2a.MIME_V08 for p in data)
        assert "surfaceUpdate" in data[0]["data"] and "Approve" in json.dumps(data)
        assert set(app.state.store.know_how) == before


def test_the_proof_page_and_health(tmp_path):
    with TestClient(app_with(tmp_path, a2a_url="https://h.example/a2a")) as client:
        assert "Running now, on Google" in client.get("/proof").text
        assert client.get("/api/health").json()["a2a"] == {"enabled": True, "gemini_enterprise_app": None}
