"""Shared test setup."""

import os

# The tests never talk to a real Jira. Blank the settings before hunar.config loads .env (load_dotenv never overrides a
# variable that is already set, even to an empty string), so a configured .env cannot create real issues.
# The same for Agent Search, the makers' manuals and the web search: tests pass fake clients when they want them.
# And the state mirror: a test passes its own folder when it wants one.
for _k in ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT_KEY", "AGENT_SEARCH_ENGINE", "MANUAL_SEARCH_ENGINE", "WEB_SEARCH",
           "HUNAR_STATE_MIRROR"):
    os.environ[_k] = ""
