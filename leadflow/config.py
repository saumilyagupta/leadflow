"""Runtime settings, read from environment variables or a local .env file (never from code)."""
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

PROVIDER_DEFAULT_MODELS = {
    "openai": ("gpt-4o-mini", "gpt-4o"),
    "anthropic": ("claude-haiku-4-5-20251001", "claude-sonnet-5"),
    "typesafe": ("jev-latest", ""),
}


def load_env_file(path: Path = DEFAULT_ENV_FILE) -> None:
    """Minimal .env loader: KEY=VALUE lines; real environment variables always win."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _env_float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


def resolve_provider(requested: str, openai_key: Optional[str], anthropic_key: Optional[str],
                     typesafe_key: Optional[str] = None) -> Optional[str]:
    """'auto' prefers Jev (TypeSafe), then OpenAI, then Anthropic; None means the offline
    heuristic. Jev became the default after winning the held-out eval (eval/FAILURE_ANALYSIS.md)."""
    if requested in ("openai", "anthropic", "typesafe"):
        return requested
    if typesafe_key:
        return "typesafe"
    if openai_key:
        return "openai"
    if anthropic_key:
        return "anthropic"
    return None


@dataclass(frozen=True)
class Settings:
    llm_provider: Optional[str] = None  # "openai" | "anthropic" | "typesafe" | None (heuristic)
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    typesafe_api_key: Optional[str] = None
    primary_model: str = "gpt-4o-mini"
    fallback_model: str = "gpt-4o"
    prompt_version: str = "v3c"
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

    @property
    def api_key(self) -> Optional[str]:
        keys = {"openai": self.openai_api_key, "anthropic": self.anthropic_api_key,
                "typesafe": self.typesafe_api_key}
        return keys.get(self.llm_provider or "")

    @classmethod
    def from_env(cls, env_file: Path = DEFAULT_ENV_FILE) -> "Settings":
        load_env_file(env_file)
        openai_key = os.environ.get("OPENAI_API_KEY") or None
        anthropic_key = os.environ.get("ANTHROPIC_API_KEY") or None
        typesafe_key = os.environ.get("TYPESAFE_API_KEY") or os.environ.get("JEV_API_KEY") or None
        provider = resolve_provider(os.environ.get("LEADFLOW_LLM_PROVIDER", "auto"), openai_key, anthropic_key,
                                    typesafe_key)
        primary, fallback = PROVIDER_DEFAULT_MODELS.get(provider or "openai")
        return cls(
            llm_provider=provider,
            openai_api_key=openai_key,
            anthropic_api_key=anthropic_key,
            typesafe_api_key=typesafe_key,
            primary_model=os.environ.get("LEADFLOW_PRIMARY_MODEL") or primary,
            fallback_model=os.environ.get("LEADFLOW_FALLBACK_MODEL") or fallback,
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
