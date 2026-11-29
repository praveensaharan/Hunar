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
    )
    values.update(override)
    return Settings(**values)


def make_client(s: Settings, location: str):
    from google import genai

    if s.api_key:
        return genai.Client(api_key=s.api_key)
    return genai.Client(vertexai=True, project=s.project, location=location)
