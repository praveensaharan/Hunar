"""Jira Cloud: a work order Hunar raises becomes a Jira issue.

Only an order the gates let through ever reaches Jira. The issue is created when the order is *raised*: after the
spoken read-back and the technician's yes, and after the supervisor's approval when the order needed one. Drafts,
orders waiting for approval and rejected orders never reach Jira. Cancelling a raised order comments on its issue and
moves it to Done.

Jira being slow or down never breaks the voice conversation: the order stays raised in Hunar, is marked "pending" or
"failed", and is sent again on the next sync (at startup, or from Ops).

Settings, in .env and never in the repo: JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT_KEY.
"""

from __future__ import annotations

import copy
import logging
import threading
from typing import Any

import httpx

log = logging.getLogger("hunar.jira")

PRIORITY = {"high": "High", "medium": "Medium", "low": "Low"}


class JiraError(RuntimeError):
    pass


def adf(rows: list[tuple[str, str]] | list[str]) -> dict:
    """Atlassian Document Format: one paragraph per row; a (label, value) row puts the label in bold."""
    content = []
    for row in rows:
        if isinstance(row, tuple):
            label, value = row
            if not value:
                continue
            parts = [{"type": "text", "text": f"{label}: ", "marks": [{"type": "strong"}]}, {"type": "text", "text": value}]
        else:
            if not row:
                continue
            parts = [{"type": "text", "text": row}]
        content.append({"type": "paragraph", "content": parts})
    return {"type": "doc", "version": 1, "content": content}


def adf_rows(doc: dict | None) -> list[tuple[str, str]]:
    """The (label, value) rows of a description written by adf(): bold text is the label, the rest is the value."""
    rows = []
    for block in (doc or {}).get("content") or []:
        label, value = "", ""
        for t in block.get("content") or []:
            if any(m.get("type") == "strong" for m in t.get("marks") or []):
                label += t.get("text", "")
            else:
                value += t.get("text", "")
        if label or value:
            rows.append((label.strip().rstrip(":").strip(), value.strip()))
    return rows


class JiraClient:
    """A thin client for the three calls Hunar needs: create an issue, comment on it, move it to Done."""

    def __init__(self, base_url: str, email: str, token: str, project_key: str, *, timeout: float = 8.0,
                 transport: httpx.BaseTransport | None = None):
        self.base = base_url.rstrip("/")
        self.project = project_key
        self.http = httpx.Client(base_url=self.base, auth=(email, token), timeout=timeout, transport=transport,
                                 headers={"Accept": "application/json"})

    def browse_url(self, key: str) -> str:
        return f"{self.base}/browse/{key}"

    def _call(self, method: str, path: str, **kw) -> Any:
        r = self.http.request(method, path, **kw)
        if r.status_code >= 400:
            raise JiraError(f"{method} {path} returned {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else None

    def create_issue(self, summary: str, description: dict, priority: str | None = None, labels: list[str] | None = None) -> dict:
        fields: dict[str, Any] = {"project": {"key": self.project}, "issuetype": {"name": "Task"},
                                  "summary": summary[:250], "description": description}
        if priority:
            fields["priority"] = {"name": priority}
        if labels:
            fields["labels"] = labels
        try:
            return self._call("POST", "/rest/api/3/issue", json={"fields": fields})
        except JiraError as e:
            # A project whose create screen has no priority or labels field still gets the issue, without them.
            if "priority" in str(e) or "labels" in str(e):
                fields.pop("priority", None)
                fields.pop("labels", None)
                return self._call("POST", "/rest/api/3/issue", json={"fields": fields})
            raise

    def search(self, jql: str, fields: list[str], limit: int = 20) -> list[dict]:
        r = self._call("GET", "/rest/api/3/search/jql", params={"jql": jql, "fields": ",".join(fields), "maxResults": limit})
        return (r or {}).get("issues") or []

    def comment(self, key: str, text: str) -> None:
        self._call("POST", f"/rest/api/3/issue/{key}/comment", json={"body": adf([text])})

    def close(self, key: str) -> bool:
        """Move the issue to the project's Done status (any status in the done category). False if there is none."""
        transitions = (self._call("GET", f"/rest/api/3/issue/{key}/transitions") or {}).get("transitions", [])
        done = next((t for t in transitions if t.get("to", {}).get("statusCategory", {}).get("key") == "done"), None)
        if not done:
            return False
        self._call("POST", f"/rest/api/3/issue/{key}/transitions", json={"transition": {"id": done["id"]}})
        return True

    # ---- a plant's own project, for onboarding (hunar/onboarding.py) ----
    def for_project(self, key: str) -> "JiraClient":
        """The same site and account, raising issues in another project (each onboarded plant has its own)."""
        other = copy.copy(self)
        other.project = key
        return other

    def browse_url_project(self, key: str) -> str:
        return f"{self.base}/browse/{key}"

    def myself(self) -> dict:
        return self._call("GET", "/rest/api/3/myself") or {}

    def project_info(self, key: str) -> dict | None:
        """The project, or None when there is none with this key (or this account can't see it)."""
        r = self.http.get(f"/rest/api/3/project/{key}")
        if r.status_code == 404:
            return None
        if r.status_code >= 400:
            raise JiraError(f"GET /rest/api/3/project/{key} returned {r.status_code}: {r.text[:300]}")
        return r.json()

    def validate_key(self, key: str) -> str:
        """Jira's own check of a new project key: '' when it is free, else Jira's reason."""
        r = self._call("GET", "/rest/api/3/projectvalidate/key", params={"key": key}) or {}
        errors = r.get("errors") or {}
        return " ".join(str(v) for v in errors.values()) or " ".join(r.get("errorMessages") or [])

    def create_project(self, key: str, name: str, lead_account_id: str, description: str = "",
                       template: str = "com.pyxis.greenhopper.jira:gh-simplified-kanban-classic") -> dict:
        """A company-managed software project (needs the Administer Jira permission). Returns {id, key, self}."""
        body = {"key": key, "name": name[:80], "projectTypeKey": "software", "projectTemplateKey": template,
                "leadAccountId": lead_account_id, "assigneeType": "PROJECT_LEAD", "description": description[:1000]}
        return self._call("POST", "/rest/api/3/project", json=body) or {}

    def issue_types(self, key: str) -> list[str]:
        """The issue types a new issue in this project can have."""
        r = self._call("GET", f"/rest/api/3/issue/createmeta/{key}/issuetypes") or {}
        return [t.get("name", "") for t in r.get("issueTypes") or r.get("values") or []]


class JiraSync:
    """Keeps Jira in step with the work orders in the store. Every call is safe to repeat and never raises."""

    def __init__(self, store, client: JiraClient):
        self.store = store
        self.client = client
        self._busy: set[str] = set()
        self._guard = threading.Lock()

    @property
    def project(self) -> str:
        return self.client.project

    def needs_sync(self, w) -> bool:
        return (w.status == "raised" and not w.jira_key) or (w.status == "cancelled" and bool(w.jira_key) and w.jira_status != "closed")

    def sync(self, wid: str):
        """Create the issue for a raised order, or close it for a cancelled one. Returns the order as it now stands."""
        with self._guard:
            if wid in self._busy:
                return self.store.work_orders[wid]
            self._busy.add(wid)
        try:
            w = self.store.work_orders[wid]
            if w.status == "raised" and not w.jira_key:
                self._create(w)
            elif w.status == "cancelled" and w.jira_key and w.jira_status != "closed":
                self._close(w)
            return self.store.work_orders[wid]
        finally:
            with self._guard:
                self._busy.discard(wid)

    def sync_soon(self, wid: str) -> None:
        threading.Thread(target=self.sync, args=(wid,), daemon=True, name=f"jira-{wid}").start()

    def retry_all(self) -> int:
        todo = [w.id for w in list(self.store.work_orders.values()) if self.needs_sync(w)]
        for wid in todo:
            self.sync(wid)
        return len(todo)

    def recent(self, limit: int = 12) -> list[dict]:
        """The latest issues Hunar raised in this project, as Jira has them now (status, priority, description)."""
        fields = ["summary", "status", "priority", "created", "labels", "description"]
        out = []
        for i in self.client.search(f'project = "{self.project}" AND labels = hunar ORDER BY created DESC', fields, limit):
            f = i.get("fields") or {}
            status = f.get("status") or {}
            out.append({"key": i.get("key", ""), "url": self.client.browse_url(i.get("key", "")), "summary": f.get("summary") or "",
                        "status": status.get("name", ""), "done": (status.get("statusCategory") or {}).get("key") == "done",
                        "priority": (f.get("priority") or {}).get("name", ""), "created": f.get("created") or "",
                        "labels": f.get("labels") or [], "details": adf_rows(f.get("description"))})
        return out

    # ---- the two jobs ----
    def _issue(self, w) -> tuple[str, dict, list[str]]:
        asset = self.store.assets.get(w.asset_tag, {})
        parts = ", ".join(f"{p['code']} ({p['part']})" if p.get("part") else p["code"] for p in w.parts) or "none"
        who = f"{w.requested_by} ({w.requested_role})" if w.requested_by else ""
        rows: list = [
            ("Asset", f"{w.asset_tag}, {asset['name']}" if asset.get("name") else w.asset_tag),
            ("Problem", w.problem),
            ("Action", w.action),
            ("Parts", parts),
            ("Priority", w.priority),
            ("Isolation", f"lock {w.isolation_lock}, confirmed by the technician" if w.isolation_lock else "not recorded in this conversation"),
            ("Requested by", who),
            ("Approved by", f"{w.approved_by} ({w.approval_reason})" if w.approved_by and w.approval_reason else w.approved_by),
            ("Read back aloud", w.readback),
            ("Hunar reference", w.local_key or w.key),
            "Raised by voice through Hunar, after the spoken read-back and the technician's yes.",
        ]
        labels = ["hunar", w.asset_tag.replace(" ", "-")]
        return f"{w.asset_tag}: {w.problem}", adf(rows), labels

    def _create(self, w) -> None:
        self.store.update_order(w.id, jira_status="pending", jira_error="")
        summary, description, labels = self._issue(w)
        try:
            res = self.client.create_issue(summary, description, PRIORITY.get(str(w.priority).lower()), labels)
            key = res["key"]
        except Exception as e:  # network, auth or a Jira validation error: keep the order, try again later
            msg = str(e)[:300]
            self.store.update_order(w.id, jira_status="failed", jira_error=msg)
            self.store.log("jira_failed", id=w.id, key=w.key, error=msg[:200])
            log.warning("jira: could not create the issue for %s: %s", w.key, msg)
            return
        self.store.update_order(w.id, local_key=w.local_key or w.key, key=key, jira_key=key,
                                jira_url=self.client.browse_url(key), jira_status="synced", jira_error="")
        self.store.log("jira_created", id=w.id, key=key)

    def _close(self, w) -> None:
        try:
            if w.jira_status != "commented":
                self.client.comment(w.jira_key, "Cancelled by voice on the Floor in Hunar, in the technician's own words.")
                self.store.update_order(w.id, jira_status="commented")
            closed = self.client.close(w.jira_key)
        except Exception as e:
            msg = str(e)[:300]
            self.store.update_order(w.id, jira_error=msg)
            self.store.log("jira_failed", id=w.id, key=w.jira_key, error=msg[:200])
            log.warning("jira: could not close %s: %s", w.jira_key, msg)
            return
        self.store.update_order(w.id, jira_status="closed" if closed else "commented", jira_error="")
        self.store.log("jira_closed", id=w.id, key=w.jira_key, moved_to_done=closed)


def from_settings(store, s) -> JiraSync | None:
    """A JiraSync when all four settings are present, otherwise None (Hunar then keeps orders locally only)."""
    if not (s.jira_base_url and s.jira_email and s.jira_api_token and s.jira_project_key):
        return None
    return JiraSync(store, JiraClient(s.jira_base_url, s.jira_email, s.jira_api_token, s.jira_project_key))
