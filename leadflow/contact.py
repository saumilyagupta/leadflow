"""Canonicalise contact identifiers so the same person always maps to one key."""
import re
from typing import List, Optional

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{8,}\d")


def normalize_email(email: Optional[str]) -> Optional[str]:
    if not email:
        return None
    cleaned = email.strip().lower()
    return cleaned if EMAIL_RE.fullmatch(cleaned) else None


def normalize_phone(phone: Optional[str], default_cc: str = "91") -> Optional[str]:
    """Return E.164-style '+<cc><number>' or None if it cannot be a phone number."""
    if not phone:
        return None
    has_plus = phone.strip().startswith("+")
    digits = re.sub(r"\D", "", phone)
    if has_plus or digits.startswith("00"):
        digits = digits[2:] if digits.startswith("00") else digits
        return "+" + digits if 10 <= len(digits) <= 15 else None
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        return "+" + default_cc + digits
    if len(digits) == 12 and digits.startswith(default_cc):
        return "+" + digits
    return None


def normalize_handle(handle: Optional[str]) -> Optional[str]:
    if not handle:
        return None
    cleaned = handle.strip().lstrip("@").lower()
    return cleaned or None


def find_emails(text: str) -> List[str]:
    found = []
    for match in EMAIL_RE.findall(text or ""):
        email = normalize_email(match)
        if email and email not in found:
            found.append(email)
    return found


def find_phones(text: str, default_cc: str = "91") -> List[str]:
    found = []
    for match in PHONE_RE.findall(text or ""):
        phone = normalize_phone(match, default_cc)
        if phone and phone not in found:
            found.append(phone)
    return found
