"""Register Hunar Approvals (hunar/a2a.py) as an A2A agent in a Gemini Enterprise app.

    .venv/bin/python scripts/register_gemini_enterprise.py --list-apps
    .venv/bin/python scripts/register_gemini_enterprise.py --app APP_ID --url https://hunar-....run.app/a2a
    .venv/bin/python scripts/register_gemini_enterprise.py --app APP_ID --url https://hunar-a2a-....run.app/a2a \
        --card-url https://hunar-....run.app/.well-known/agent-card.json          (through the private relay)
    .venv/bin/python scripts/register_gemini_enterprise.py --app APP_ID --delete AGENT_ID

Before: a Gemini Enterprise app (console → Gemini Enterprise → Apps, a Standard or Plus trial or licence: bringing
your own A2A agent is a Standard/Plus feature), the service deployed with HUNAR_A2A_URL set to that same URL, and
the Discovery Engine API enabled. You need the Gemini Enterprise Admin role.

What it does: reads the agent card from the deployed service (so the registered card always matches what the
service serves), then calls agents.create (v1alpha) on the app's default assistant. Each create uses one unit of
the project's daily agent-creation quota.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hunar import agent_search  # noqa: E402  (its ADC token helper)
from hunar.config import load_settings  # noqa: E402


def host(location: str) -> str:
    return "discoveryengine.googleapis.com" if location == "global" else f"{location}-discoveryengine.googleapis.com"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", help="Gemini Enterprise app (engine) id")
    ap.add_argument("--url", help="the deployed /a2a URL (HUNAR_A2A_URL)")
    ap.add_argument("--card-url", help="where to read the agent card (default: next to --url). With the private relay, "
                    "Hunar's own public /.well-known/agent-card.json")
    ap.add_argument("--location", default="global", help="the app's multi-region: global, us or eu")
    ap.add_argument("--list-apps", action="store_true")
    ap.add_argument("--delete", metavar="AGENT_ID")
    a = ap.parse_args()
    s = load_settings()
    tok = agent_search.Token()
    h = {"Authorization": f"Bearer {tok.get()}", "X-Goog-User-Project": s.project, "Content-Type": "application/json"}
    base = f"https://{host(a.location)}/v1alpha/projects/{s.project}/locations/{a.location}/collections/default_collection"
    if a.list_apps:
        r = httpx.get(f"{base}/engines", headers=h, timeout=30)
        for e in r.json().get("engines", []):
            print(e["name"].split("/")[-1], "·", e.get("displayName"), "·", e.get("solutionType"), "·", e.get("appType", ""))
        return 0 if r.status_code == 200 else 1
    if not a.app:
        raise SystemExit("--app is required")
    agents = f"{base}/engines/{a.app}/assistants/default_assistant/agents"
    if a.delete:
        r = httpx.delete(f"{agents}/{a.delete}", headers=h, timeout=30)
        print(r.status_code, r.text[:400])
        return 0 if r.status_code < 300 else 1
    url = a.url or s.a2a_url
    if not url:
        raise SystemExit("--url (or HUNAR_A2A_URL) is required")
    card = httpx.get(a.card_url or url.removesuffix("/a2a") + "/.well-known/agent-card.json", timeout=30)
    card.raise_for_status()
    card = card.json()
    if card["url"] != url:
        raise SystemExit(f"the service says its URL is {card['url']}, not {url}: set HUNAR_A2A_URL on the service first")
    body = {"displayName": "Hunar Approvals",
            "description": "Approve what technicians found on the floor, routed work orders and safety alerts, as cards.",
            "a2aAgentDefinition": {"jsonAgentCard": json.dumps(card)}}
    r = httpx.post(agents, headers=h, json=body, timeout=60)
    print(r.status_code, json.dumps(r.json(), indent=1)[:1500])
    return 0 if r.status_code < 300 else 1


if __name__ == "__main__":
    sys.exit(main())
