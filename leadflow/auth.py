"""Request authentication: HMAC webhook signatures (Meta-style) and a shared admin API key."""
import hashlib
import hmac
from typing import Optional

SIGNATURE_PREFIX = "sha256="


def sign(secret: str, body: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return SIGNATURE_PREFIX + digest


def verify_signature(secret: Optional[str], body: bytes, header: Optional[str]) -> bool:
    """True only if a secret is configured and the header is its HMAC-SHA256 of the raw body."""
    if not secret or not header or not header.startswith(SIGNATURE_PREFIX):
        return False
    return hmac.compare_digest(sign(secret, body).encode("utf-8"), header.encode("utf-8"))


def api_key_ok(configured: Optional[str], supplied: Optional[str]) -> bool:
    """Open when no key is configured (local development); otherwise constant-time compare."""
    if not configured:
        return True
    if not supplied:
        return False
    return hmac.compare_digest(configured.encode("utf-8"), supplied.encode("utf-8"))
