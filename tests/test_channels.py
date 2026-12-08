import smtplib

import pytest

from leadflow import samples
from leadflow.channels import EmailDeliverer, RoutingDeliverer
from leadflow.config import Settings
from leadflow.delivery import DeliveryError, SimulatedDeliverer
from leadflow.extractor import HeuristicExtractor
from leadflow.factory import build_deliverer, build_notifier
from leadflow.models import Contact
from leadflow.notify import NotifyError, NullNotifier, TelegramNotifier
from leadflow.pipeline import Pipeline
from leadflow.repository import Repository
from tests.fakes import NoSleep

HOT_TEXT = "I'm the founder of Bloom Cafe. Need an ecommerce website, budget 3 lakh, launch ASAP"


class FakeSMTP:
    instances = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port, self.messages, self.login_args, self.tls = host, port, [], None, False
        self.fail_with = None
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        self.tls = True

    def login(self, user, password):
        self.login_args = (user, password)

    def send_message(self, message):
        if FakeSMTP.fail_with:
            raise FakeSMTP.fail_with
        self.messages.append(message)


@pytest.fixture(autouse=True)
def _reset_smtp():
    FakeSMTP.instances, FakeSMTP.fail_with = [], None


def emailer(**kw):
    return EmailDeliverer("smtp.example.com", 587, "sales@acme.test", username="u", password="p",
                          business_name="Acme", smtp_factory=FakeSMTP, **kw)


def test_email_deliverer_sends_a_plain_text_message_over_starttls_with_login():
    emailer().send("email", Contact(name="Neha", email="neha@bloom.in"), "Hello Neha")

    smtp = FakeSMTP.instances[0]
    msg = smtp.messages[0]
    assert smtp.tls and smtp.login_args == ("u", "p")
    assert msg["To"] == "neha@bloom.in" and msg["From"] == "sales@acme.test"
    assert "Acme" in msg["Subject"] and msg.get_content().strip() == "Hello Neha"


def test_email_deliverer_refuses_other_channels_and_missing_addresses():
    with pytest.raises(DeliveryError):
        emailer().send("instagram_dm", Contact(email="a@b.io"), "x")
    with pytest.raises(DeliveryError):
        emailer().send("email", Contact(name="No Email"), "x")


def test_smtp_failures_become_retryable_delivery_errors_without_leaking_the_password():
    FakeSMTP.fail_with = smtplib.SMTPServerDisconnected("boom p")
    with pytest.raises(DeliveryError) as err:
        emailer().send("email", Contact(email="a@b.io"), "x")
    assert "SMTPServerDisconnected" in str(err.value) and "boom" not in str(err.value)


def test_header_injection_in_the_recipient_is_rejected():
    with pytest.raises(DeliveryError):
        emailer().send("email", Contact(email="a@b.io\nBcc: evil@x.io"), "x")


def test_routing_deliverer_uses_the_real_sender_for_its_channel_and_simulates_the_rest():
    simulated = SimulatedDeliverer()
    router = RoutingDeliverer({"email": emailer()}, simulated)

    router.send("email", Contact(email="a@b.io"), "mail")
    router.send("instagram_dm", Contact(ig_user_id="ig1"), "dm")

    assert len(FakeSMTP.instances[0].messages) == 1
    assert [m["channel"] for m in simulated.sent] == ["instagram_dm"]


def test_factory_builds_real_email_only_when_smtp_is_fully_configured():
    assert isinstance(build_deliverer(Settings()), SimulatedDeliverer)
    configured = Settings(smtp_host="smtp.example.com", smtp_from="sales@acme.test")
    assert isinstance(build_deliverer(configured), RoutingDeliverer)
    assert isinstance(build_notifier(Settings()), NullNotifier)
    assert isinstance(build_notifier(Settings(telegram_bot_token="t", telegram_chat_id="1")), TelegramNotifier)


def test_secrets_are_not_shown_in_settings_repr():
    text = repr(Settings(smtp_password="s3cret", telegram_bot_token="tok", openai_api_key="sk-x"))
    assert "s3cret" not in text and "tok" not in text and "sk-x" not in text


# -- Telegram ---------------------------------------------------------------------
class Poster:
    def __init__(self, error=None):
        self.calls, self.error = [], error

    def __call__(self, url, payload, timeout_s):
        self.calls.append((url, payload))
        if self.error:
            raise self.error


SUMMARY = {"lead_id": "L1", "owner": "sales-team", "route": "human_review", "band": "hot",
           "reason": "near-hot; reach me at +91 98765 43210"}


def test_telegram_posts_plain_text_to_the_configured_chat_and_masks_pii():
    post = Poster()
    TelegramNotifier("123:abc", "-100", post=post).notify_handover(SUMMARY)

    url, payload = post.calls[0]
    assert url == "https://api.telegram.org/bot123:abc/sendMessage"
    assert payload["chat_id"] == "-100" and "parse_mode" not in payload
    assert "L1" in payload["text"] and "98765 43210" not in payload["text"]


def test_telegram_errors_surface_as_notify_error_without_the_token():
    post = Poster(error=OSError("connect failed https://api.telegram.org/bot123:abc/sendMessage"))
    with pytest.raises(NotifyError) as err:
        TelegramNotifier("123:abc", "-100", post=post).notify_handover(SUMMARY)
    assert "123:abc" not in str(err.value)


class Recorder:
    def __init__(self, error=None):
        self.calls, self.error = [], error

    def notify_handover(self, summary):
        self.calls.append(summary)
        if self.error:
            raise self.error


def pipe(notifier):
    repo = Repository(":memory:")
    return Pipeline(repo, Settings(), extractor=HeuristicExtractor(), deliverer=SimulatedDeliverer(),
                    sleeper=NoSleep(), notifier=notifier), repo


def test_sensitive_lead_triggers_a_handover_notification():
    notifier = Recorder()
    p, _ = pipe(notifier)

    p.process("website", samples.web_form("n1", "This is unacceptable, I will sue you, call me now",
                                          name="Angry A", email="a@x.io"))

    assert len(notifier.calls) == 1 and notifier.calls[0]["route"] == "human_sensitive"


def test_notification_failure_never_breaks_the_pipeline_and_is_logged_in_the_activity_trail():
    notifier = Recorder(error=NotifyError("telegram down"))
    p, repo = pipe(notifier)

    [result] = p.process("website", samples.web_form("n2", "I will sue you, call me", name="A", email="a@x.io"))

    assert result.status == "handed_over"
    assert "notify_failed" in [a["kind"] for a in repo.activities(result.lead_id)]


def test_no_notification_for_a_lead_that_is_not_handed_over():
    notifier = Recorder()
    p, _ = pipe(notifier)

    p.process("website", samples.web_form("n3", "hello", name="A", email="a@x.io"))

    assert notifier.calls == []


def test_starttls_is_called_with_a_certificate_verifying_context():
    seen = {}

    class CtxSMTP(FakeSMTP):
        def starttls(self, context=None):
            seen["context"] = context

    EmailDeliverer("smtp.example.com", 587, "s@a.test", smtp_factory=CtxSMTP).send(
        "email", Contact(email="a@b.io"), "x")

    import ssl
    assert seen["context"].verify_mode == ssl.CERT_REQUIRED and seen["context"].check_hostname
