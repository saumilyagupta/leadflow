import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture(autouse=True)
def _no_real_llm_keys(monkeypatch):
    """Tests must never reach a paid API: blank keys so a local .env cannot be picked up.

    load_env_file only fills variables that are absent, so empty values here win.
    """
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "TYPESAFE_API_KEY", "JEV_API_KEY"):
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("LEADFLOW_LLM_PROVIDER", "auto")
    for key in ("LEADFLOW_ADMIN_API_KEY", "META_APP_SECRET", "META_VERIFY_TOKEN", "WEBSITE_WEBHOOK_SECRET",
                "LEADFLOW_REQUIRE_AUTH", "LEADFLOW_RATE_LIMIT_PER_MINUTE", "LEADFLOW_QUIET_HOURS",
                "LEADFLOW_QUIET_UTC_OFFSET_MIN", "SMTP_HOST", "SMTP_PORT", "SMTP_USER",
                "SMTP_PASSWORD", "SMTP_FROM", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        monkeypatch.setenv(key, "")
