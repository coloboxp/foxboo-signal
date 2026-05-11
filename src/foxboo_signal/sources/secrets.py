"""Local source credential storage with explicit allowlists and redaction."""

from __future__ import annotations

import os
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from dotenv import dotenv_values
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REGISTRY_PATH = ROOT / "config" / "social_sources.example.toml"
DEFAULT_ENV_PATH = ROOT / ".env"

UNSAFE_VALUE_MARKERS = (
    "sessionid=",
    "csrftoken=",
    "cookie:",
    "browser_profile",
    "captcha",
    "device_id",
    "private_profile",
)


class SourceCredentialWrite(BaseModel):
    """Result of a local credential write without secret values."""

    source: str
    env_path: str
    written_keys: list[str] = Field(default_factory=list)
    ignored_keys: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def source_secret_keys(
    source_name: str,
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
) -> set[str]:
    """Return credential keys this project is allowed to store for one source."""
    source = _source_config(source_name, registry_path=registry_path)
    return set(source.get("credential_env_keys") or source.get("required_env_keys") or []) | set(
        source.get("optional_env_keys") or []
    )


def source_feature_keys(
    source_name: str,
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
) -> set[str]:
    """Return source enable flags declared in the registry."""
    source = _source_config(source_name, registry_path=registry_path)
    return {key for key in source.get("env_keys") or [] if key.startswith("FOXBOO_SIGNAL_ENABLE_")}


def source_writable_keys(
    source_name: str,
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
) -> set[str]:
    """Return all local .env keys the dashboard may write for one source."""
    source = _source_config(source_name, registry_path=registry_path)
    return set(source.get("env_keys") or []) | set(source.get("required_env_keys") or []) | set(
        source.get("optional_env_keys") or []
    )


def save_source_settings(
    source_name: str,
    values: dict[str, Any],
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
    env_path: str | Path = DEFAULT_ENV_PATH,
) -> SourceCredentialWrite:
    """Persist allowlisted local source settings to `.env`.

    This is intentionally narrow. It only writes keys declared in the source
    registry, never accepts arbitrary environment variables, and never returns
    the stored values.
    """
    allowed = source_writable_keys(source_name, registry_path=registry_path)
    return save_allowlisted_settings(source_name, values, allowed_keys=allowed, env_path=env_path)


def save_allowlisted_settings(
    owner: str,
    values: dict[str, Any],
    *,
    allowed_keys: set[str],
    env_path: str | Path = DEFAULT_ENV_PATH,
) -> SourceCredentialWrite:
    """Persist allowlisted local settings to `.env` without returning values."""
    normalized: dict[str, str] = {}
    ignored: list[str] = []
    warnings: list[str] = []
    for key, raw_value in values.items():
        if key not in allowed_keys:
            ignored.append(key)
            continue
        raw_text = "" if raw_value is None else str(raw_value)
        _reject_control_characters(key, raw_text)
        value = raw_text.strip()
        if not value:
            continue
        _reject_unsafe_value(key, value)
        normalized[key] = value

    if not normalized:
        return SourceCredentialWrite(
            source=owner,
            env_path=str(env_path),
            ignored_keys=sorted(ignored),
            warnings=["No local settings were saved."],
        )

    path = Path(env_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_dotenv_values(path, normalized)
    return SourceCredentialWrite(
        source=owner,
        env_path=str(path),
        written_keys=sorted(normalized),
        ignored_keys=sorted(ignored),
        warnings=warnings,
    )


def load_local_env(
    *,
    env_path: str | Path = DEFAULT_ENV_PATH,
    environ: dict[str, str] | None = None,
) -> dict[str, str]:
    """Load `.env` and process environment, with process values taking priority."""
    values: dict[str, str] = {}
    path = Path(env_path)
    if path.exists():
        values.update({key: value or "" for key, value in dotenv_values(path).items()})
    values.update(environ if environ is not None else os.environ)
    return values


def _source_config(source_name: str, *, registry_path: str | Path) -> dict[str, Any]:
    registry = tomllib.loads(Path(registry_path).read_text(encoding="utf-8"))
    sources = registry["sources"]
    if source_name not in sources:
        raise ValueError(f"Unknown source: {source_name}")
    return sources[source_name]


def _write_dotenv_values(path: Path, values: dict[str, str]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    seen: set[str] = set()
    updated: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            updated.append(line)
            continue
        key, _old_value = line.split("=", maxsplit=1)
        if key in values:
            updated.append(f"{key}={_quote_env_value(values[key])}")
            seen.add(key)
        else:
            updated.append(line)
    for key in sorted(set(values) - seen):
        updated.append(f"{key}={_quote_env_value(values[key])}")

    rendered = "\n".join(updated).rstrip() + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(rendered)
        temp_name = handle.name
    Path(temp_name).replace(path)


def _quote_env_value(value: str) -> str:
    if not value:
        return ""
    if any(character.isspace() for character in value) or "#" in value:
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def _reject_unsafe_value(key: str, value: str) -> None:
    lower_key = key.lower()
    lower_value = value.lower()
    if "password" in lower_key or "cookie" in lower_key or "session" in lower_key:
        raise ValueError(f"{key} is not an approved dashboard credential key")
    if lower_value.startswith(("http://", "https://")) and ("private" in lower_value or "/@" in lower_value):
        raise ValueError(f"{key} looks like a profile URL, not an approved API credential")
    for marker in UNSAFE_VALUE_MARKERS:
        if marker in lower_value:
            raise ValueError(f"{key} looks like a browser/session artifact, not an approved API credential")


def _reject_control_characters(key: str, value: str) -> None:
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError(f"{key} contains control characters and cannot be written to .env")
