"""Map raw Instagram-style and website-style payloads onto one NormalizedLead schema.

Instagram payloads mirror the Meta Graph webhook shape (entry[].messaging[] for DMs,
entry[].changes[] for comments and lead forms) so a real integration can drop in later.
"""
import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from leadflow.contact import (
    find_emails,
    find_phones,
    normalize_email,
    normalize_handle,
    normalize_phone,
)
from leadflow.models import Channel, Contact, NormalizedLead, Source


class PayloadError(ValueError):
    """Raised when a payload cannot be mapped to a lead."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ts_to_iso(ts: Any) -> str:
    if isinstance(ts, (int, float)):
        seconds = ts / 1000 if ts > 1e12 else ts
        return datetime.fromtimestamp(seconds, timezone.utc).isoformat()
    if isinstance(ts, str) and ts:
        return ts
    return _now_iso()


def _content_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


def _clean_text(text: Optional[str], limit: int = 4000) -> str:
    return (text or "").strip()[:limit]


def _contact_with_text_ids(contact: Contact, text: str, cc: str) -> Contact:
    """Emails/phones typed inside a DM are how IG and web leads get linked."""
    emails = find_emails(text)
    phones = find_phones(text, cc)
    return contact.model_copy(
        update={
            "email": contact.email or (emails[0] if emails else None),
            "phone": contact.phone or (phones[0] if phones else None),
        }
    )


def _normalize_ig_dm(entry: Dict[str, Any], event: Dict[str, Any], cc: str) -> NormalizedLead:
    message = event.get("message") or {}
    mid = message.get("mid")
    if not mid:
        raise PayloadError("instagram DM without message.mid")
    sender = event.get("sender") or {}
    text = _clean_text(message.get("text"))
    contact = Contact(
        name=sender.get("name"),
        ig_user_id=sender.get("id"),
        ig_handle=normalize_handle(sender.get("username")),
    )
    return NormalizedLead(
        source=Source.INSTAGRAM,
        channel=Channel.IG_DM,
        idempotency_key="ig_dm:" + mid,
        external_id=mid,
        contact=_contact_with_text_ids(contact, text, cc),
        message=text,
        received_at=_ts_to_iso(event.get("timestamp") or entry.get("time")),
    )


def _normalize_ig_comment(entry: Dict[str, Any], value: Dict[str, Any], cc: str) -> NormalizedLead:
    comment_id = value.get("id")
    if not comment_id:
        raise PayloadError("instagram comment without id")
    author = value.get("from") or {}
    text = _clean_text(value.get("text"))
    contact = Contact(
        ig_user_id=author.get("id"),
        ig_handle=normalize_handle(author.get("username")),
    )
    return NormalizedLead(
        source=Source.INSTAGRAM,
        channel=Channel.IG_COMMENT,
        idempotency_key="ig_comment:" + comment_id,
        external_id=comment_id,
        contact=_contact_with_text_ids(contact, text, cc),
        message=text,
        received_at=_ts_to_iso(entry.get("time")),
    )


def _normalize_ig_leadgen(entry: Dict[str, Any], value: Dict[str, Any], cc: str) -> NormalizedLead:
    leadgen_id = value.get("leadgen_id")
    if not leadgen_id:
        raise PayloadError("instagram lead form without leadgen_id")
    fields = {
        f.get("name", ""): ", ".join(f.get("values") or [])
        for f in value.get("field_data") or []
    }
    message = _clean_text(fields.pop("message", "") or fields.pop("requirement", ""))
    contact = Contact(
        name=fields.get("full_name"),
        email=normalize_email(fields.get("email")),
        phone=normalize_phone(fields.get("phone_number"), cc),
        ig_handle=normalize_handle(value.get("username")),
        ig_user_id=value.get("user_id"),
    )
    return NormalizedLead(
        source=Source.INSTAGRAM,
        channel=Channel.IG_LEAD_FORM,
        idempotency_key="ig_lead:" + leadgen_id,
        external_id=leadgen_id,
        contact=_contact_with_text_ids(contact, message, cc),
        message=message,
        company=fields.get("company_name"),
        form_fields={k: v for k, v in fields.items() if k not in ("email", "phone_number")},
        received_at=_ts_to_iso(value.get("created_time") or entry.get("time")),
    )


def normalize_instagram(payload: Dict[str, Any], cc: str = "91") -> List[NormalizedLead]:
    if payload.get("object") != "instagram":
        raise PayloadError("not an instagram webhook payload")
    leads = []
    for entry in payload.get("entry") or []:
        for event in entry.get("messaging") or []:
            if (event.get("message") or {}).get("is_echo"):
                continue  # our own outbound message echoed back
            leads.append(_normalize_ig_dm(entry, event, cc))
        for change in entry.get("changes") or []:
            field, value = change.get("field"), change.get("value") or {}
            if field == "comments":
                leads.append(_normalize_ig_comment(entry, value, cc))
            elif field == "leadgen":
                leads.append(_normalize_ig_leadgen(entry, value, cc))
    if not leads:
        raise PayloadError("instagram payload contained no supported events")
    return leads


def normalize_website(payload: Dict[str, Any], cc: str = "91") -> List[NormalizedLead]:
    message = _clean_text(payload.get("message"))
    email = normalize_email(payload.get("email"))
    phone = normalize_phone(payload.get("phone"), cc)
    if not (message or email or phone):
        raise PayloadError("website form has no message and no contact details")
    submission_id = payload.get("submission_id") or _content_hash(payload)
    extra = {
        k: str(v)
        for k, v in payload.items()
        if k in ("budget", "timeline", "service", "role", "city") and v
    }
    contact = Contact(name=payload.get("name"), email=email, phone=phone)
    lead = NormalizedLead(
        source=Source.WEBSITE,
        channel=Channel.WEB_FORM,
        idempotency_key="web:" + str(submission_id),
        external_id=str(submission_id),
        contact=_contact_with_text_ids(contact, message, cc),
        message=message,
        company=payload.get("company") or None,
        form_fields=extra,
        received_at=_ts_to_iso(payload.get("submitted_at")),
    )
    return [lead]


def normalize(source: str, payload: Dict[str, Any], cc: str = "91") -> List[NormalizedLead]:
    if source == Source.INSTAGRAM.value:
        return normalize_instagram(payload, cc)
    if source == Source.WEBSITE.value:
        return normalize_website(payload, cc)
    raise PayloadError("unknown source: " + str(source))


def lead_text(lead: NormalizedLead) -> str:
    """Text the extractor sees: the message plus structured form answers."""
    parts = [lead.message] if lead.message else []
    for key, value in sorted(lead.form_fields.items()):
        if key not in ("full_name",):
            parts.append("{}: {}".format(key, value))
    if lead.company:
        parts.append("company: " + lead.company)
    return "\n".join(parts)
