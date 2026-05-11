"""Structured logging setup for local runtime commands and services."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

SECRET_PATTERN = re.compile(
    r"(?i)(api[_-]?key|token|secret|password|bearer)\s*([:=])\s*([^\s,;]+)"
)
JSON_SECRET_PATTERN = re.compile(
    r'(?i)("?(?:api[_-]?key|token|secret|password|bearer)"?\s*:\s*)("[^"]*"|[^,\s}]+)'
)
LONG_TOKEN_PATTERN = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")


class StructuredJsonFormatter(logging.Formatter):
    """Format log records as compact JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_secrets(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, sort_keys=True)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging with a JSON formatter."""
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())


def redact_secrets(value: str) -> str:
    """Redact common token and secret shapes from log text."""
    redacted = SECRET_PATTERN.sub(lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]", value)
    redacted = JSON_SECRET_PATTERN.sub(lambda match: f'{match.group(1)}"[REDACTED]"', redacted)
    return LONG_TOKEN_PATTERN.sub("[REDACTED]", redacted)
