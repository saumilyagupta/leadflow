"""Approved outbound message templates.

Follow-ups are never free-form LLM text. A template may only reference slots listed in
ALLOWED_SLOTS, and slot values come from code (config, the service catalogue, the CRM),
so a message can never invent prices, commitments or availability.
"""
import string
from typing import Dict

from leadflow.config import Settings
from leadflow.models import ServiceCategory

TEMPLATE_VERSION = "t1"

SERVICE_LABELS = {
    ServiceCategory.WEBSITE: "a new website",
    ServiceCategory.MOBILE_APP: "a mobile app",
    ServiceCategory.DIGITAL_MARKETING: "digital marketing",
    ServiceCategory.AI_AUTOMATION: "AI and workflow automation",
    ServiceCategory.CLOUD_DEVOPS: "cloud and DevOps support",
    ServiceCategory.CUSTOM_SOFTWARE: "custom software",
    ServiceCategory.OTHER: "your project",
    ServiceCategory.NONE: "your project",
}

TEMPLATES: Dict[str, str] = {
    "book_meeting": (
        "Hi $first_name, thanks for reaching out to $business about $service. "
        "We'd love to understand your requirements in a short consultation on Google Meet. "
        "Please pick a time that suits you here: $booking_url. "
        "Reply STOP to opt out."
    ),
    "warm_follow_up": (
        "Hi $first_name, thanks for your interest in $service with $business. "
        "To suggest the right next step, could you share your rough budget and when you "
        "would like to get started? Reply STOP to opt out."
    ),
    "clarify_need": (
        "Hi $first_name, thanks for messaging $business! Could you tell us a little about "
        "what you are looking for (for example a website, app, marketing or automation)? "
        "Reply STOP to opt out."
    ),
    "clarify_budget_timeline": (
        "Hi $first_name, thanks for your interest in $service. To help us respond properly, "
        "could you share an approximate budget and your preferred timeline? "
        "Reply STOP to opt out."
    ),
}

ALLOWED_SLOTS = frozenset({"first_name", "business", "service", "booking_url"})


class TemplateError(ValueError):
    pass


def _first_name(name):
    if not name:
        return "there"
    cleaned = ""
    for ch in name.strip():
        if not (ch.isalpha() or ch in "-'"):
            break  # stop at the first character that cannot be part of a first name
        cleaned += ch
    return cleaned[:30] or "there"


def build_slots(settings: Settings, name, service: ServiceCategory) -> Dict[str, str]:
    return {
        "first_name": _first_name(name),
        "business": settings.business_name,
        "service": SERVICE_LABELS.get(service, "your project"),
        "booking_url": settings.booking_url,
    }


def render(template_key: str, slots: Dict[str, str]) -> str:
    if template_key not in TEMPLATES:
        raise TemplateError("unknown template " + template_key)
    unknown = set(slots) - ALLOWED_SLOTS
    if unknown:
        raise TemplateError("slots not allowed: " + ", ".join(sorted(unknown)))
    try:
        return string.Template(TEMPLATES[template_key]).substitute(slots)
    except KeyError as exc:
        raise TemplateError("missing slot " + str(exc))
