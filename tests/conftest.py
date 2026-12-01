"""Shared test setup."""

import os

# The tests never talk to a real Jira. Blank the settings before hunar.config loads .env (load_dotenv never overrides a
# variable that is already set, even to an empty string), so a configured .env cannot create real issues.
# The same for Agent Search: tests pass a fake search client when they want one.
for _k in ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT_KEY", "AGENT_SEARCH_ENGINE"):
    os.environ[_k] = ""
