"""Outbound delivery. The MVP delivers to a simulated channel (logged, stored in outbox).

Outbox pattern: a message row is written as 'pending' before any send attempt, and only
pending/failed rows are ever (re)sent, so a crash or retry cannot double-send.
"""
from datetime import datetime, timezone
from typing import Callable, List, Optional

from leadflow.config import Settings
from leadflow.masking import mask_text
from leadflow.models import Contact, LeadStatus
from leadflow.policy import defer_reason, send_blocker
from leadflow.repository import Repository
from leadflow.retry import retry
from leadflow.state_machine import transition


class DeliveryError(Exception):
    pass


class Deliverer:
    def send(self, channel: str, contact: Contact, body: str) -> None:
        raise NotImplementedError


class SimulatedDeliverer(Deliverer):
    """Records messages instead of sending them (see README: why simulated)."""

    def __init__(self, echo: bool = False):
        self.sent: List[dict] = []
        self._echo = echo

    def send(self, channel: str, contact: Contact, body: str) -> None:
        self.sent.append({"channel": channel, "body": body})
        if self._echo:
            print("[simulated {}] -> {}".format(channel, mask_text(body)))


def channel_for(contact: Contact) -> Optional[str]:
    if contact.ig_user_id:
        return "instagram_dm"
    if contact.email:
        return "email"
    if contact.phone:
        return "whatsapp"
    return None


def deliver(
    repo: Repository,
    deliverer: Deliverer,
    message_id: int,
    lead_id: str,
    channel: str,
    contact: Contact,
    body: str,
    attempts: int = 3,
    sleeper: Optional[Callable[[float], None]] = None,
) -> bool:
    kwargs = {"sleeper": sleeper} if sleeper else {}
    try:
        retry(lambda: deliverer.send(channel, contact, body), attempts=attempts,
              retry_on=(DeliveryError,), base_delay_s=0.2, **kwargs)
    except DeliveryError as exc:
        repo.mark_message(message_id, "failed", str(exc))
        repo.enqueue_error(lead_id, "delivery", str(exc), {"message_id": message_id})
        return False
    repo.mark_message(message_id, "sent")
    return True


def retry_failed(repo: Repository, deliverer: Deliverer, sleeper=None, settings: Optional[Settings] = None,
                 now: Optional[datetime] = None) -> int:
    """Send failed and deferred (pending) outbox messages. Returns number now sent.

    Pending rows are messages held back by quiet hours; they stay put until the window ends.
    """
    sent = 0
    now = now or datetime.now(timezone.utc)
    for row in repo.outbox(status="failed") + repo.outbox(status="pending"):
        if settings is not None and defer_reason(row["template"], settings, now):
            continue
        lead = repo.get_lead(row["lead_id"])
        if lead is None or lead.status in (LeadStatus.OPTED_OUT, LeadStatus.HANDED_OVER, LeadStatus.CLOSED):
            repo.mark_message(row["id"], "blocked", "lead no longer eligible")
            continue
        if settings is not None:
            others = repo.sent_templates(lead.id)
            others.remove(row["template"])  # this row is counted in sent_templates; the rest is what already went out
            blocker = send_blocker(lead.status, row["template"], others, settings)
            if blocker:
                repo.mark_message(row["id"], "blocked", blocker)
                continue
        if deliver(repo, deliverer, row["id"], row["lead_id"], row["channel"], lead.contact,
                   row["body"], sleeper=sleeper):
            sent += 1
            if lead.status == LeadStatus.SCORED:
                repo.set_status(lead.id, transition(lead.status, LeadStatus.FOLLOW_UP_SENT))
                repo.add_activity(lead.id, "status_changed", {"to": "follow_up_sent"})
    return sent
