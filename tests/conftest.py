"""Shared test setup."""

import os

# The tests never talk to a real Jira. Blank the settings before hunar.config loads .env (load_dotenv never overrides a
# variable that is already set, even to an empty string), so a configured .env cannot create real issues.
for _k in ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT_KEY"):
    os.environ[_k] = ""
