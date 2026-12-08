"""Real outbound channels. Email goes over SMTP; the rest stay simulated until wired."""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Callable, Dict, Optional

from leadflow.delivery import DeliveryError, Deliverer
from leadflow.models import Contact

logger = logging.getLogger("leadflow.channels")


class EmailDeliverer(Deliverer):
    def __init__(self, host: str, port: int, sender: str, username: Optional[str] = None,
                 password: Optional[str] = None, use_starttls: bool = True, business_name: str = "Our team",
                 timeout_s: float = 10.0, smtp_factory: Callable = smtplib.SMTP) -> None:
        self._host, self._port, self._sender = host, port, sender
        self._username, self._password = username, password
        self._use_starttls = use_starttls
        self._subject = "Thanks for getting in touch with {}".format(business_name)
        self._timeout_s = timeout_s
        self._smtp_factory = smtp_factory

    def send(self, channel: str, contact: Contact, body: str) -> None:
        if channel != "email" or not contact.email:
            raise DeliveryError("EmailDeliverer needs the email channel and an address")
        message = EmailMessage()
        try:
            message["From"] = self._sender
            message["To"] = contact.email
            message["Subject"] = self._subject
        except ValueError:
            raise DeliveryError("invalid email headers")
        message.set_content(body)
        try:
            with self._smtp_factory(self._host, self._port, timeout=self._timeout_s) as smtp:
                if self._use_starttls:
                    smtp.starttls(context=ssl.create_default_context())
                if self._username:
                    smtp.login(self._username, self._password or "")
                smtp.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            logger.warning("smtp delivery failed: %s", type(exc).__name__)
            raise DeliveryError("smtp delivery failed: " + type(exc).__name__)


class RoutingDeliverer(Deliverer):
    """Send each channel through its real sender, or the fallback (simulated) when none is wired."""

    def __init__(self, real: Dict[str, Deliverer], fallback: Deliverer) -> None:
        self._real = dict(real)
        self._fallback = fallback

    def send(self, channel: str, contact: Contact, body: str) -> None:
        self._real.get(channel, self._fallback).send(channel, contact, body)
