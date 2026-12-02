"""Settings from the environment (and this repo's .env).

Auth: Vertex AI with Application Default Credentials by default (no key in the
repo). Set GEMINI_API_KEY to use the Gemini API (AI Studio) instead.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    project: str | None
    live_location: str
    live_model: str
    flash_location: str
    flash_model: str
    api_key: str | None
    data_dir: Path
    seed_dir: Path
    voice: str | None
    vad_threshold: float
    allow_reset: bool
    approver_pin: str | None
    jira_base_url: str | None = None
    jira_email: str | None = None
    jira_api_token: str | None = None
    jira_project_key: str | None = None
    # Agent Search over the SOP documents in Cloud Storage (hunar/agent_search.py, scripts/sync_sops.py)
    agent_search_engine: str | None = None
    agent_search_location: str = "global"
    agent_search_timeout: float = 2.5
    docs_bucket: str | None = None
    # The equipment makers' manuals (hunar/manuals.py, scripts/sync_reference.py): search_manual is on when this is set
    manual_search_engine: str | None = None
    manual_search_timeout: float = 4.0
    # The last-resort web search (hunar/websearch.py): Gemini Flash with Grounding with Google Search, on when WEB_SEARCH=1
    web_search: bool = False
    web_search_model: str | None = None
    web_search_timeout: float = 10.0
    web_search_hedge: float = 4.5  # a second, hedged call if the first hasn't answered by then
    live_silence_ms: int = 800  # Gemini's end-of-turn silence window (automatic activity detection)
    # Hunar Approvals for the Gemini Enterprise app (hunar/a2a.py): on when HUNAR_A2A_URL is this service's /a2a URL
    a2a_url: str | None = None
    a2a_as: str = "ramesh"
    a2a_auth: str = "google"  # google (verify Gemini Enterprise's ID token) | none (local only)
    a2a_callers: tuple = ()
    a2a_people: tuple = ()  # (email, person id) pairs, used when Gemini Enterprise passes the user's own OAuth token
    gemini_enterprise_app: str | None = None  # the Gemini Enterprise app Hunar Approvals is registered in, once it is
    a2a_relay_key: str | None = None  # the key the private relay (hunar/relay.py) sends; a call with it needs no ID token
    public_url: str | None = None  # this service's own public URL, for links on the cards (clips) when a2a_url is the relay's
    # Onboarding a new plant (hunar/onboarding.py, /onboard). Its writes need ADMIN_PIN, or APPROVER_PIN when unset.
    onboarding: bool = True
    admin_pin: str | None = None
    # Keep data/ across restarts (hunar/persist.py): a folder to restore it from and copy it back to, every state_sync s
    state_mirror: Path | None = None
    state_sync: float = 5.0


def _project() -> str | None:
    p = os.getenv("GOOGLE_CLOUD_PROJECT")
    if p:
        return p
    try:
        import google.auth

        return google.auth.default()[1]
    except Exception:
        return None


def load_settings(**override) -> Settings:
    values = dict(
        project=_project(),
        # Gemini 3.8 Live in asia-south1 (Mumbai), close to Indian plants.
        live_location=os.getenv("LIVE_LOCATION", "asia-south1"),
        live_model=os.getenv("LIVE_MODEL", "gemini-3.8-live"),
        flash_location=os.getenv("FLASH_LOCATION", "global"),
        flash_model=os.getenv("FLASH_MODEL", "gemini-3.8-flash"),
        api_key=os.getenv("GEMINI_API_KEY") or None,
        data_dir=Path(os.getenv("HUNAR_DATA", ROOT / "data")),
        seed_dir=Path(os.getenv("HUNAR_SEED", ROOT / "seed")),
        voice=os.getenv("LIVE_VOICE") or None,
        vad_threshold=float(os.getenv("VAD_THRESHOLD", "0.015")),
        allow_reset=os.getenv("HUNAR_ALLOW_RESET", "1") == "1",
        approver_pin=os.getenv("APPROVER_PIN") or None,
        # Jira Cloud work orders (hunar/jira.py). All four set turns it on; any missing keeps orders local.
        jira_base_url=os.getenv("JIRA_BASE_URL") or None,
        jira_email=os.getenv("JIRA_EMAIL") or None,
        jira_api_token=os.getenv("JIRA_API_TOKEN") or None,
        jira_project_key=os.getenv("JIRA_PROJECT_KEY") or None,
        # Agent Search: set AGENT_SEARCH_ENGINE (scripts/sync_sops.py prints it) to search the SOP documents there.
        agent_search_engine=os.getenv("AGENT_SEARCH_ENGINE") or None,
        agent_search_location=os.getenv("AGENT_SEARCH_LOCATION", "global"),
        agent_search_timeout=float(os.getenv("AGENT_SEARCH_TIMEOUT", "2.5")),
        docs_bucket=os.getenv("HUNAR_DOCS_BUCKET") or None,
        manual_search_engine=os.getenv("MANUAL_SEARCH_ENGINE") or None,
        manual_search_timeout=float(os.getenv("MANUAL_SEARCH_TIMEOUT", "4.0")),
        web_search=os.getenv("WEB_SEARCH", "0") == "1",
        web_search_model=os.getenv("WEB_SEARCH_MODEL") or None,
        web_search_timeout=float(os.getenv("WEB_SEARCH_TIMEOUT", "10.0")),
        web_search_hedge=float(os.getenv("WEB_SEARCH_HEDGE", "4.5")),
        live_silence_ms=int(os.getenv("LIVE_SILENCE_MS", "800")),
        a2a_url=os.getenv("HUNAR_A2A_URL") or None,
        a2a_as=os.getenv("HUNAR_A2A_AS", "ramesh"),
        a2a_auth=os.getenv("HUNAR_A2A_AUTH", "google"),
        a2a_callers=tuple(x.strip() for x in os.getenv("HUNAR_A2A_CALLERS", "").split(",") if x.strip()),
        a2a_people=tuple(tuple(x.split("=", 1)) for x in os.getenv("HUNAR_A2A_PEOPLE", "").split(",") if "=" in x),
        gemini_enterprise_app=os.getenv("GEMINI_ENTERPRISE_APP") or None,
        a2a_relay_key=os.getenv("HUNAR_A2A_RELAY_KEY") or None,
        public_url=os.getenv("HUNAR_PUBLIC_URL") or None,
        onboarding=os.getenv("HUNAR_ONBOARDING", "1") == "1",
        admin_pin=os.getenv("ADMIN_PIN") or None,
        state_mirror=Path(os.environ["HUNAR_STATE_MIRROR"]) if os.getenv("HUNAR_STATE_MIRROR") else None,
        state_sync=float(os.getenv("HUNAR_STATE_SYNC", "5")),
    )
    values.update(override)
    return Settings(**values)


def make_client(s: Settings, location: str):
    from google import genai

    if s.api_key:
        return genai.Client(api_key=s.api_key)
    return genai.Client(vertexai=True, project=s.project, location=location)
