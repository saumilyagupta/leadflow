"""Builders for synthetic webhook payloads (used by tests, the eval harness and the demo).

All data produced here is synthetic. Builders take a compact spec so datasets stay readable.
"""
from typing import Any, Dict, Optional


def ig_dm(
    mid: str,
    text: str,
    user_id: str = "igsid_0001",
    username: Optional[str] = None,
    timestamp: int = 1765000000000,
) -> Dict[str, Any]:
    sender = {"id": user_id}
    if username:
        sender["username"] = username
    return {
        "object": "instagram",
        "entry": [
            {
                "id": "page_1",
                "time": timestamp,
                "messaging": [
                    {
                        "sender": sender,
                        "recipient": {"id": "page_1"},
                        "timestamp": timestamp,
                        "message": {"mid": mid, "text": text},
                    }
                ],
            }
        ],
    }


def ig_comment(
    comment_id: str,
    text: str,
    user_id: str = "igsid_0002",
    username: Optional[str] = None,
    timestamp: int = 1765000000,
) -> Dict[str, Any]:
    author = {"id": user_id}
    if username:
        author["username"] = username
    return {
        "object": "instagram",
        "entry": [
            {
                "id": "page_1",
                "time": timestamp,
                "changes": [
                    {
                        "field": "comments",
                        "value": {"id": comment_id, "from": author, "text": text},
                    }
                ],
            }
        ],
    }


def ig_lead_form(
    leadgen_id: str,
    full_name: str,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    message: str = "",
    username: Optional[str] = None,
    extra: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    fields = {"full_name": full_name, "message": message}
    if email:
        fields["email"] = email
    if phone:
        fields["phone_number"] = phone
    fields.update(extra or {})
    return {
        "object": "instagram",
        "entry": [
            {
                "id": "page_1",
                "time": 1765000000,
                "changes": [
                    {
                        "field": "leadgen",
                        "value": {
                            "leadgen_id": leadgen_id,
                            "username": username,
                            "created_time": 1765000000,
                            "field_data": [
                                {"name": k, "values": [v]} for k, v in fields.items() if v
                            ],
                        },
                    }
                ],
            }
        ],
    }


def web_form(
    submission_id: Optional[str],
    message: str,
    name: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    company: Optional[str] = None,
    extra: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    payload = {
        "name": name,
        "email": email,
        "phone": phone,
        "company": company,
        "message": message,
        "submitted_at": "2026-12-07T10:00:00+00:00",
    }
    if submission_id:
        payload["submission_id"] = submission_id
    payload.update(extra or {})
    return payload


def build(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Build a payload from a compact dataset spec: {"channel": ..., ...fields}."""
    channel = spec["channel"]
    args = {k: v for k, v in spec.items() if k != "channel"}
    builders = {
        "ig_dm": ig_dm,
        "ig_comment": ig_comment,
        "ig_lead_form": ig_lead_form,
        "web_form": web_form,
    }
    if channel not in builders:
        raise ValueError("unknown channel " + channel)
    return builders[channel](**args)


def source_of(spec: Dict[str, Any]) -> str:
    return "website" if spec["channel"] == "web_form" else "instagram"
