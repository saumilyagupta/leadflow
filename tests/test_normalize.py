import pytest

from leadflow import samples
from leadflow.models import Channel, Source
from leadflow.normalize import PayloadError, lead_text, normalize


def test_ig_dm_maps_to_single_schema_and_extracts_contacts_from_text():
    payload = samples.ig_dm("m_1", "Need a website. Call me on 98765 43210", username="@Riya.Shop")

    [lead] = normalize("instagram", payload)

    assert lead.source == Source.INSTAGRAM
    assert lead.channel == Channel.IG_DM
    assert lead.idempotency_key == "ig_dm:m_1"
    assert lead.contact.ig_handle == "riya.shop"
    assert lead.contact.phone == "+919876543210"


def test_ig_comment_and_lead_form_are_supported():
    [comment] = normalize("instagram", samples.ig_comment("c_9", "price?"))
    [form] = normalize(
        "instagram",
        samples.ig_lead_form(
            "lg_1", "Amit", email="Amit@X.com", phone="09876500000", message="app",
            extra={"company_name": "Kirana Co", "budget": "2 lakh"},
        ),
    )

    assert comment.channel == Channel.IG_COMMENT and comment.idempotency_key == "ig_comment:c_9"
    assert form.channel == Channel.IG_LEAD_FORM
    assert form.contact.email == "amit@x.com"
    assert form.contact.phone == "+919876500000"
    assert form.company == "Kirana Co"
    assert "budget: 2 lakh" in lead_text(form)


def test_website_form_maps_to_same_schema():
    [lead] = normalize(
        "website",
        samples.web_form("s_1", "Need CRM automation", name="Neha", email=" NEHA@corp.in "),
    )

    assert lead.source == Source.WEBSITE
    assert lead.contact.email == "neha@corp.in"
    assert lead.idempotency_key == "web:s_1"


def test_website_without_submission_id_gets_stable_content_hash_key():
    payload = samples.web_form(None, "hello", email="a@b.co")

    [first] = normalize("website", payload)
    [second] = normalize("website", dict(payload))

    assert first.idempotency_key == second.idempotency_key


def test_echo_messages_are_ignored_and_empty_payloads_rejected():
    payload = samples.ig_dm("m_2", "hi")
    payload["entry"][0]["messaging"][0]["message"]["is_echo"] = True

    with pytest.raises(PayloadError):
        normalize("instagram", payload)
    with pytest.raises(PayloadError):
        normalize("website", {"message": "", "email": None})
    with pytest.raises(PayloadError):
        normalize("tiktok", {})
