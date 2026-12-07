"""PII masking for logs and audit records. The CRM row keeps real contact data."""
import re
from typing import Any

from leadflow.contact import EMAIL_RE, PHONE_RE


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    if not domain:
        return "***"
    return (local[:1] or "*") + "***@" + domain


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return "***" + digits[-2:] if len(digits) >= 2 else "***"


def mask_text(text: str) -> str:
    if not text:
        return text
    masked = EMAIL_RE.sub(lambda m: mask_email(m.group(0)), text)
    return PHONE_RE.sub(lambda m: mask_phone(m.group(0)), masked)


def mask_obj(value: Any) -> Any:
    """Recursively mask every string inside dicts/lists (returns a new object)."""
    if isinstance(value, str):
        return mask_text(value)
    if isinstance(value, dict):
        return {k: mask_obj(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask_obj(v) for v in value]
    return value
