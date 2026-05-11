"""JSON parsing and JSON Schema validation helpers."""

from __future__ import annotations

import json
from typing import Any

from jsonschema import Draft202012Validator


class JsonSchemaValidationError(ValueError):
    """Raised when generated JSON does not match the requested schema."""


def parse_json_from_text(text: str) -> Any:
    """Parse a JSON value from raw model text or a fenced JSON block."""
    stripped = _strip_fence(text.strip())
    return json.loads(stripped)


def validate_json_schema(instance: Any, schema: dict[str, Any]) -> Any:
    """Validate a JSON-compatible instance against a Draft 2020-12 schema."""
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(instance), key=lambda error: list(error.path))
    if errors:
        details = "; ".join(_format_error(error) for error in errors)
        raise JsonSchemaValidationError(details)
    return instance


def _strip_fence(text: str) -> str:
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if len(lines) >= 2 and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip()
    return text


def _format_error(error: Any) -> str:
    path = ".".join(str(part) for part in error.path) or "root"
    return f"{path}: {error.message}"
