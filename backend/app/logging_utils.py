"""Structured JSON logging with automatic PII redaction (phones, emails, IDs, addresses)."""

import json
import logging
from datetime import datetime, timezone

from app.pii import redact_for_llm


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_for_llm(record.msg)
        if record.args:
            record.args = tuple(redact_for_llm(arg) if isinstance(arg, str) else arg for arg in record.args)
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_for_llm(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)[:400]
        return json.dumps(payload, ensure_ascii=False)


def setup_logging(level: str) -> None:
    root = logging.getLogger()
    root.setLevel(level.upper())
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RedactFilter())
    root.handlers.clear()
    root.addHandler(handler)
    # Never log Authorization headers or raw TMS request bodies.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
