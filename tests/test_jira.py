"""Jira Cloud work orders against a fake Jira: an issue only for a raised order, once, and never a broken voice turn."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from hunar.app import create
from hunar.config import ROOT, load_settings
from hunar.jira import JiraClient, JiraSync
from hunar.store import Store

from .fakes import FakeClient


class FakeJira:
    """Records every request; answers like Jira Cloud's REST API v3."""

    def __init__(self):
        self.calls, self.down, self.n = [], False, 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("jira is down", request=request)
        body = json.loads(request.content) if request.content else None
        self.calls.append((request.method, request.url.path, body))
        if request.method == "POST" and request.url.path == "/rest/api/3/issue":
            self.n += 1
            return httpx.Response(201, json={"id": str(10000 + self.n), "key": f"MNT-{self.n}"})
        if request.url.path.endswith("/transitions") and request.method == "GET":
            return httpx.Response(200, json={"transitions": [{"id": "11", "to": {"statusCategory": {"key": "new"}}},
                                                              {"id": "31", "to": {"statusCategory": {"key": "done"}}}]})
        if request.url.path.endswith("/transitions"):
            return httpx.Response(204)
        if request.url.path.endswith("/comment"):
            return httpx.Response(201, json={"id": "1"})
        return httpx.Response(404, text="unexpected call")

    def client(self) -> JiraClient:
        return JiraClient("https://example.atlassian.net", "bot@example.com", "token", "MNT", transport=httpx.MockTransport(self.handler))

    def created(self):
        return [c for c in self.calls if c[0] == "POST" and c[1] == "/rest/api/3/issue"]


def order(store, **kw):
    fields = dict(asset_tag="P-101", problem="Vibration after restart", action="Replace spacer element, realign coupling",
                  parts=[{"code": "CPL-SPC-45", "part": "Spacer coupling element set, 45 kW", "in_stock": 1}], priority="high",
                  readback="Work order for P-101 ...", isolation_lock="47", requested_by="Arjun", requested_role="technician")
    fields.update(kw)
    return store.draft_order(**fields)


@pytest.fixture
def setup(tmp_path):
    store = Store(tmp_path, ROOT / "seed")
    jira = FakeJira()
    return store, jira, JiraSync(store, jira.client())


def test_nothing_reaches_jira_before_the_order_is_raised(setup):
    store, jira, sync = setup
    w = order(store)
    sync.sync(w.id)
    store.set_order_status(w.id, "pending_approval", allowed_from=("draft",))
    sync.sync(w.id)
    store.set_order_status(w.id, "rejected", allowed_from=("pending_approval",))
    sync.sync(w.id)
    assert jira.calls == []
    assert store.work_orders[w.id].jira_key is None


def test_a_raised_order_becomes_one_issue(setup):
    store, jira, sync = setup
    w = order(store)
    local = w.key
    store.raise_order(w.id)
    sync.sync(w.id)
    sync.sync(w.id)  # repeating is safe
    assert len(jira.created()) == 1
    fields = jira.created()[0][2]["fields"]
    assert fields["project"] == {"key": "MNT"} and fields["issuetype"] == {"name": "Task"}
    assert fields["summary"] == "P-101: Vibration after restart"
    assert fields["priority"] == {"name": "High"} and "P-101" in fields["labels"]
    text = json.dumps(fields["description"])
    assert "lock 47" in text and "CPL-SPC-45" in text and local in text
    w = store.work_orders[w.id]
    assert (w.key, w.jira_key, w.local_key, w.jira_status) == ("MNT-1", "MNT-1", local, "synced")
    assert w.jira_url == "https://example.atlassian.net/browse/MNT-1"


def test_jira_down_keeps_the_order_raised_and_retries(setup):
    store, jira, sync = setup
    w = order(store)
    store.raise_order(w.id)
    jira.down = True
    sync.sync(w.id)
    w = store.work_orders[w.id]
    assert w.status == "raised" and w.jira_status == "failed" and w.jira_key is None
    jira.down = False
    assert sync.retry_all() == 1
    assert store.work_orders[w.id].jira_key == "MNT-1"


def test_cancelling_comments_and_closes_the_issue(setup):
    store, jira, sync = setup
    w = order(store)
    store.raise_order(w.id)
    sync.sync(w.id)
    store.set_order_status(w.id, "cancelled")
    sync.sync(w.id)
    paths = [(m, p) for m, p, _ in jira.calls]
    assert ("POST", "/rest/api/3/issue/MNT-1/comment") in paths
    assert ("POST", "/rest/api/3/issue/MNT-1/transitions") in paths
    assert jira.calls[-1][2] == {"transition": {"id": "31"}}
    assert store.work_orders[w.id].jira_status == "closed"


def test_the_supervisors_approval_sends_a_routed_order(tmp_path):
    jira = FakeJira()
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=FakeClient(), jira_client=jira.client())
    with TestClient(app) as client:
        store = app.state.store
        w = order(store)
        store.set_order_status(w.id, "pending_approval", allowed_from=("draft",))
        assert jira.created() == []
        r = client.post(f"/api/work-orders/{w.id}/approve", headers={"X-Approver": "meena"})
        assert r.status_code == 200 and r.json()["key"] == "MNT-1" and r.json()["jira_url"].endswith("/browse/MNT-1")
        assert client.get("/api/state").json()["jira"]["project"] == "MNT"
        assert "token" not in json.dumps(client.get("/api/health").json())


def test_without_settings_jira_stays_off(tmp_path):
    app = create(load_settings(data_dir=tmp_path, seed_dir=ROOT / "seed", approver_pin=None), live_client=FakeClient())
    with TestClient(app) as client:
        assert app.state.jira is None
        assert client.post("/api/jira/retry").status_code == 404
