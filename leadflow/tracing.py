"""Structured logging: one JSON line per processed lead, PII-masked, ready for any log shipper."""
import json
import logging
from datetime import datetime, timezone

from leadflow.masking import mask_text

_MARKER = "_leadflow_json_handler"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": mask_text(record.getMessage()),
        }
        payload.update(getattr(record, "trace", None) or {})
        return json.dumps(payload, default=str, sort_keys=True)


def configure_logging(json_logs: bool = False, level: int = logging.INFO) -> None:
    """Attach one stream handler to the 'leadflow' logger; calling it again does nothing."""
    root = logging.getLogger("leadflow")
    root.setLevel(level)
    if any(getattr(h, _MARKER, False) for h in root.handlers):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter() if json_logs else logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    setattr(handler, _MARKER, True)
    root.addHandler(handler)
