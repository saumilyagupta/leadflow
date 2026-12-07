"""Runtime settings, read once from environment variables (no secrets in code)."""
import os
from dataclasses import dataclass
from typing import Optional


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _env_float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: Optional[str] = None
    primary_model: str = "claude-haiku-4-5-20251001"
    fallback_model: str = "claude-sonnet-5"
    prompt_version: str = "v1"
    llm_timeout_s: float = 20.0
    db_path: str = "data/leadflow.db"
    max_automated_messages: int = 3
    max_clarification_rounds: int = 1
    min_confidence: float = 0.5
    business_name: str = "Acme Tech Services"
    booking_url: str = "https://calendar.app.google/example-booking-page"
    default_country_code: str = "91"
    owner_sales: str = "sales-team"
    owner_review: str = "review-queue"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
            primary_model=os.environ.get("LEADFLOW_PRIMARY_MODEL", cls.primary_model),
            fallback_model=os.environ.get("LEADFLOW_FALLBACK_MODEL", cls.fallback_model),
            prompt_version=os.environ.get("LEADFLOW_PROMPT_VERSION", cls.prompt_version),
            llm_timeout_s=_env_float("LEADFLOW_LLM_TIMEOUT_S", cls.llm_timeout_s),
            db_path=os.environ.get("LEADFLOW_DB_PATH", cls.db_path),
            max_automated_messages=_env_int(
                "LEADFLOW_MAX_AUTOMATED_MESSAGES", cls.max_automated_messages
            ),
            max_clarification_rounds=_env_int(
                "LEADFLOW_MAX_CLARIFICATION_ROUNDS", cls.max_clarification_rounds
            ),
            min_confidence=_env_float("LEADFLOW_MIN_CONFIDENCE", cls.min_confidence),
            business_name=os.environ.get("LEADFLOW_BUSINESS_NAME", cls.business_name),
            booking_url=os.environ.get("LEADFLOW_BOOKING_URL", cls.booking_url),
        )
