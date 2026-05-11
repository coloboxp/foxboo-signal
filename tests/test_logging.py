from __future__ import annotations

import json
import logging

from foxboo_signal.core.logging import StructuredJsonFormatter, redact_secrets


def test_structured_json_formatter_outputs_expected_fields() -> None:
    record = logging.LogRecord(
        name="foxboo_signal.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="hello",
        args=(),
        exc_info=None,
    )

    payload = json.loads(StructuredJsonFormatter().format(record))

    assert payload["level"] == "INFO"
    assert payload["logger"] == "foxboo_signal.test"
    assert payload["message"] == "hello"
    assert "ts" in payload


def test_structured_json_formatter_redacts_secret_shapes() -> None:
    record = logging.LogRecord(
        name="foxboo_signal.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="api_key=abc123 token=abcdefghijklmnopqrstuvwxyz123456",
        args=(),
        exc_info=None,
    )

    payload = json.loads(StructuredJsonFormatter().format(record))

    assert "abc123" not in payload["message"]
    assert "abcdefghijklmnopqrstuvwxyz123456" not in payload["message"]
    assert "[REDACTED]" in payload["message"]


def test_redact_secrets_handles_bearer_text() -> None:
    result = redact_secrets("Bearer abcdefghijklmnopqrstuvwxyz1234567890")

    assert "abcdefghijklmnopqrstuvwxyz1234567890" not in result


def test_redact_secrets_handles_json_payload_text() -> None:
    result = redact_secrets('{"api_key":"abc123","token":"shorttoken","safe":"value"}')

    assert "abc123" not in result
    assert "shorttoken" not in result
    assert '"safe":"value"' in result
    assert result.count("[REDACTED]") == 2
