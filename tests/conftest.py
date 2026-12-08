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
