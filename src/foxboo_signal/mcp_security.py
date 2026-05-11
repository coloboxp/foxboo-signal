"""Validation helpers for MCP paths, payloads, and bounded output."""

from __future__ import annotations

import json
import os
import re
from ipaddress import ip_address
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from foxboo_signal.core.logging import redact_secrets

DEFAULT_IMPORT_ROOT = Path("data/imports")
DEFAULT_EXPORT_ROOT = Path("exports")
MAX_FILE_SIZE_MB = 50
MAX_JSON_PAYLOAD_MB = 10
MAX_ARRAY_ITEMS = 1000
IMPORT_EXTENSIONS = {".csv", ".json", ".md", ".markdown", ".txt"}
EXPORT_EXTENSIONS = {".md", ".json", ".csv", ".gexf", ".graphml"}
SECRET_FILENAMES = {
    ".env",
    ".env.local",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "credentials.json",
    "secrets.json",
}
SENSITIVE_PAYLOAD_KEY_PARTS = {
    "api_key",
    "apikey",
    "authorization",
    "bearer",
    "browser_profile",
    "captcha",
    "cookie",
    "device_id",
    "login",
    "password",
    "passwd",
    "private_key",
    "private_profile",
    "profile_url",
    "secret",
    "session",
    "token",
}
SENSITIVE_TOOL_VALUE_KEYS = SENSITIVE_PAYLOAD_KEY_PARTS - {"token"}
SENSITIVE_VALUE_PATTERNS = [
    re.compile(r"\bbearer\s+[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE),
    re.compile(r"\b(api[_-]?key|cookie|password|secret|session|token)\s*[:=]\s*[^,\s;]{4,}", re.IGNORECASE),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
]


class McpValidationError(ValueError):
    """Raised when MCP tool input violates the local safety contract."""


def import_root() -> Path:
    return Path(os.environ.get("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", DEFAULT_IMPORT_ROOT)).resolve()


def export_root() -> Path:
    return Path(os.environ.get("FOXBOO_SIGNAL_MCP_EXPORTS_DIR", DEFAULT_EXPORT_ROOT)).resolve()


def resolve_import_path(path_value: str, *, extensions: set[str] | None = None) -> Path:
    root = _ensure_root(import_root())
    path = _resolve_under_root(root, path_value, must_exist=True)
    _validate_safe_file(path, root=root, extensions=extensions or IMPORT_EXTENSIONS, must_exist=True)
    return path


def resolve_export_path(path_value: str, *, extensions: set[str] | None = None) -> Path:
    root = _ensure_root(export_root())
    path = _resolve_under_root(root, path_value, must_exist=False)
    _validate_safe_file(path, root=root, extensions=extensions or EXPORT_EXTENSIONS, must_exist=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def default_export_path(filename: str) -> Path:
    return resolve_export_path(filename)


def validate_payload_bounds(value: Any) -> None:
    encoded = json.dumps(value, default=str)
    if len(encoded.encode("utf-8")) > MAX_JSON_PAYLOAD_MB * 1024 * 1024:
        raise McpValidationError(f"JSON payload exceeds {MAX_JSON_PAYLOAD_MB} MB")
    _validate_arrays(value)


def validate_no_secret_like_tool_values(value: Any) -> None:
    """Reject MCP arguments that carry credentials, cookies, or sessions."""
    _validate_no_sensitive_payload(value, path="arguments", reject_sensitive_keys=False)


def validate_tiktok_snapshot_payload(value: Any) -> None:
    """Reject TikTok snapshot payloads that carry credentials or private hooks."""
    _validate_no_sensitive_payload(value, path="payload", reject_sensitive_keys=True)


def error_text(exc: Exception) -> str:
    return redact_secrets(str(exc))


def preview(text: str, *, limit: int = 1200) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else f"{clean[:limit].rstrip()}..."


def _ensure_root(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def _resolve_under_root(root: Path, path_value: str, *, must_exist: bool) -> Path:
    if not path_value or not path_value.strip():
        raise McpValidationError("Path is required")
    relative = Path(path_value)
    if relative.is_absolute():
        raise McpValidationError("MCP file paths must be relative to the configured root")
    if any(part in {"..", ""} for part in relative.parts):
        raise McpValidationError("MCP file paths must not contain path traversal")
    candidate = root / relative
    try:
        resolved = candidate.resolve(strict=must_exist)
    except FileNotFoundError as exc:
        raise McpValidationError(f"File does not exist under import root: {relative}") from exc
    if not must_exist:
        candidate.parent.mkdir(parents=True, exist_ok=True)
        resolved = candidate.resolve(strict=False)
    if not resolved.is_relative_to(root):
        raise McpValidationError("MCP file path escapes the configured root")
    return resolved


def _validate_safe_file(
    path: Path,
    *,
    root: Path,
    extensions: set[str],
    must_exist: bool,
) -> None:
    relative_parts = path.relative_to(root).parts
    if any(part.startswith(".") for part in relative_parts):
        raise McpValidationError("Hidden files and directories are blocked for MCP file tools")
    if any(part.lower() in SECRET_FILENAMES for part in relative_parts):
        raise McpValidationError("Secret-like file names are blocked for MCP file tools")
    if path.suffix.lower() not in extensions:
        raise McpValidationError(f"File extension must be one of {sorted(extensions)}")
    if must_exist:
        if not path.is_file():
            raise McpValidationError("MCP import path must be a regular file")
        if path.is_symlink():
            raise McpValidationError("Symlink files are blocked for MCP imports")
        size_mb = path.stat().st_size / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            raise McpValidationError(f"MCP import file exceeds {MAX_FILE_SIZE_MB} MB")
    elif path.exists() and path.is_symlink():
        raise McpValidationError("Symlink export targets are blocked")


def _validate_arrays(value: Any) -> None:
    if isinstance(value, list):
        if len(value) > MAX_ARRAY_ITEMS:
            raise McpValidationError(f"Arrays must contain at most {MAX_ARRAY_ITEMS} items")
        for item in value:
            _validate_arrays(item)
    elif isinstance(value, dict):
        for item in value.values():
            _validate_arrays(item)


def _validate_no_sensitive_payload(
    value: Any,
    *,
    path: str,
    reject_sensitive_keys: bool,
) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            key_text = str(key)
            normalized = key_text.lower().replace("-", "_")
            blocked_key_parts = SENSITIVE_PAYLOAD_KEY_PARTS if reject_sensitive_keys else SENSITIVE_TOOL_VALUE_KEYS
            if any(part in normalized for part in blocked_key_parts):
                raise McpValidationError(f"MCP payload contains blocked sensitive field: {path}.{key_text}")
            _validate_no_sensitive_payload(
                item,
                path=f"{path}.{key_text}",
                reject_sensitive_keys=reject_sensitive_keys,
            )
        return
    if isinstance(value, list):
        if len(value) > MAX_ARRAY_ITEMS:
            raise McpValidationError(f"Arrays must contain at most {MAX_ARRAY_ITEMS} items")
        for index, item in enumerate(value):
            _validate_no_sensitive_payload(
                item,
                path=f"{path}[{index}]",
                reject_sensitive_keys=reject_sensitive_keys,
            )
        return
    if isinstance(value, str):
        lowered = value.lower()
        if any(pattern.search(value) for pattern in SENSITIVE_VALUE_PATTERNS):
            raise McpValidationError(f"MCP payload contains blocked sensitive value at {path}")
        if _looks_like_private_or_profile_url(lowered):
            raise McpValidationError(f"MCP payload contains blocked private URL at {path}")


def _looks_like_private_or_profile_url(value: str) -> bool:
    if not value.startswith(("http://", "https://")):
        return False
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain", "169.254.169.254", "metadata.google.internal"}:
        return True
    try:
        ip = ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    ):
        return True
    if "private" in parsed.path.lower():
        return True
    return False
