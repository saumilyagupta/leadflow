"""Human-handover notifications: tell the sales team the moment a lead needs a person."""
import json
import logging
import urllib.request
from typing import Any, Callable, Dict

from leadflow.masking import mask_text

logger = logging.getLogger("leadflow.notify")
MAX_REASON_CHARS = 500


class NotifyError(Exception):
    pass


class Notifier:
    def notify_handover(self, summary: Dict[str, Any]) -> None:
        raise NotImplementedError


class NullNotifier(Notifier):
    def notify_handover(self, summary: Dict[str, Any]) -> None:
        return None


def _post_json(url: str, payload: Dict[str, Any], timeout_s: float) -> None:
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=timeout_s):  # nosec B310 - fixed https URL
        return None


class TelegramNotifier(Notifier):
    def __init__(self, bot_token: str, chat_id: str,
                 post: Callable[[str, Dict[str, Any], float], None] = _post_json,
                 timeout_s: float = 5.0) -> None:
        self._url = "https://api.telegram.org/bot{}/sendMessage".format(bot_token)
        self._chat_id = chat_id
        self._post = post
        self._timeout_s = timeout_s

    def notify_handover(self, summary: Dict[str, Any]) -> None:
        text = "Lead {lead_id} needs a human ({route})\nOwner: {owner}\nBand: {band}\nWhy: {reason}".format(
            lead_id=summary.get("lead_id"), route=summary.get("route"), owner=summary.get("owner"),
            band=summary.get("band") or "n/a",
            reason=mask_text(str(summary.get("reason", "")))[:MAX_REASON_CHARS])
        try:
            self._post(self._url, {"chat_id": self._chat_id, "text": text}, self._timeout_s)
        except Exception as exc:  # the URL carries the bot token: never surface the original message
            raise NotifyError("telegram notification failed: " + type(exc).__name__)
