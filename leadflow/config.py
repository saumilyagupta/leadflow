"""Runtime settings, read from environment variables or a local .env file (never from code)."""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

PROVIDER_DEFAULT_MODELS = {
    "openai": ("gpt-4o-mini", "gpt-4o"),
    "anthropic": ("claude-haiku-4-5-20251001", "claude-sonnet-5"),
    "typesafe": ("jev-latest", ""),
}


def _clean_env_value(raw: str) -> str:
    """Quoted values keep everything inside the quotes; unquoted values lose a ' #comment' tail."""
    value = raw.strip()
    if value[:1] in ('"', "'") and value.endswith(value[:1]) and len(value) >= 2:
        return value[1:-1]
    for marker in (" #", "	#"):
        if marker in value:
            value = value.split(marker, 1)[0]
    if value.startswith("#"):
        return ""
    return value.strip()


def load_env_file(path: Path = DEFAULT_ENV_FILE) -> None:
    """Minimal .env loader: KEY=VALUE lines; real environment variables always win."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), _clean_env_value(value)
        if key and key not in os.environ:
            os.environ[key] = value


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name) or default)


def _env_float(name: str, default: float) -> float:
    return float(os.environ.get(name) or default)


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
    openai_api_key: Optional[str] = field(default=None, repr=False)
    anthropic_api_key: Optional[str] = field(default=None, repr=False)
    typesafe_api_key: Optional[str] = field(default=None, repr=False)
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
    admin_api_key: Optional[str] = field(default=None, repr=False)
    meta_app_secret: Optional[str] = field(default=None, repr=False)
    meta_verify_token: Optional[str] = field(default=None, repr=False)
    website_webhook_secret: Optional[str] = field(default=None, repr=False)
    require_auth: bool = False
    rate_limit_per_minute: int = 0
    quiet_hours: Optional[str] = None  # "21:00-09:00": promotional follow-ups wait until it ends
    quiet_utc_offset_min: int = 330  # timezone the quiet window is expressed in (default IST)
    log_json: bool = False
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = field(default=None, repr=False)
    smtp_from: Optional[str] = None
    telegram_bot_token: Optional[str] = field(default=None, repr=False)
    telegram_chat_id: Optional[str] = None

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
            admin_api_key=os.environ.get("LEADFLOW_ADMIN_API_KEY") or None,
            meta_app_secret=os.environ.get("META_APP_SECRET") or None,
            meta_verify_token=os.environ.get("META_VERIFY_TOKEN") or None,
            website_webhook_secret=os.environ.get("WEBSITE_WEBHOOK_SECRET") or None,
            require_auth=os.environ.get("LEADFLOW_REQUIRE_AUTH", "").lower() in ("1", "true", "yes"),
            rate_limit_per_minute=_env_int("LEADFLOW_RATE_LIMIT_PER_MINUTE", cls.rate_limit_per_minute),
            quiet_hours=os.environ.get("LEADFLOW_QUIET_HOURS") or None,
            quiet_utc_offset_min=_env_int("LEADFLOW_QUIET_UTC_OFFSET_MIN", cls.quiet_utc_offset_min),
            log_json=os.environ.get("LEADFLOW_LOG_JSON", "").lower() in ("1", "true", "yes"),
            smtp_host=os.environ.get("SMTP_HOST") or None,
            smtp_port=_env_int("SMTP_PORT", cls.smtp_port),
            smtp_user=os.environ.get("SMTP_USER") or None,
            smtp_password=os.environ.get("SMTP_PASSWORD") or None,
            smtp_from=os.environ.get("SMTP_FROM") or None,
            telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN") or None,
            telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID") or None,
        )
