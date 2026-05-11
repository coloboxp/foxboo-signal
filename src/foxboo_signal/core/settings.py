"""Typed settings loader for environment and local TOML config."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from ipaddress import ip_address
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from dotenv import dotenv_values
from pydantic import BaseModel, Field, field_validator, model_validator

from .paths import FoxBooSignalPaths

LLMProviderName = Literal["fake", "omlx_openai", "omlx_anthropic"]

ENV_TO_FIELD = {
    "FOXBOO_SIGNAL_HOME": "home",
    "FOXBOO_SIGNAL_LLM_PROVIDER": "llm_provider",
    "FOXBOO_SIGNAL_HTTP_TIMEOUT_SECONDS": "http_timeout_seconds",
    "FOXBOO_SIGNAL_JSON_REPAIR_ATTEMPTS": "json_repair_attempts",
    "FOXBOO_SIGNAL_LOG_LEVEL": "log_level",
    "FOXBOO_SIGNAL_ALLOW_REMOTE_LLM": "allow_remote_llm",
    "OMLX_OPENAI_BASE_URL": "omlx_openai_base_url",
    "OMLX_ANTHROPIC_BASE_URL": "omlx_anthropic_base_url",
    "OMLX_MODEL": "omlx_model",
}


class FoxBooSettings(BaseModel):
    """Application settings with env-compatible field names."""

    home: Path = Field(default_factory=lambda: Path.home() / ".foxboo-signal")
    llm_provider: LLMProviderName = "omlx_openai"
    omlx_openai_base_url: str = "http://localhost:8000/v1"
    omlx_anthropic_base_url: str = "http://localhost:8000"
    omlx_model: str = "local-model"
    http_timeout_seconds: float = Field(default=30.0, gt=0)
    json_repair_attempts: int = Field(default=1, ge=0, le=3)
    log_level: str = "INFO"
    allow_remote_llm: bool = False

    @field_validator("home", mode="before")
    @classmethod
    def _expand_home(cls, value: str | Path) -> Path:
        return Path(value).expanduser()

    @field_validator("log_level")
    @classmethod
    def _normalize_log_level(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def _validate_llm_urls(self) -> "FoxBooSettings":
        if not self.allow_remote_llm:
            _validate_loopback_url(self.omlx_openai_base_url, "omlx_openai_base_url")
            _validate_loopback_url(self.omlx_anthropic_base_url, "omlx_anthropic_base_url")
        return self

    @property
    def paths(self) -> FoxBooSignalPaths:
        return FoxBooSignalPaths.from_home(self.home)


def load_settings(
    *,
    env_file: str | Path | None = ".env",
    config_file: str | Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> FoxBooSettings:
    """Load settings from TOML, `.env`, environment, and explicit overrides.

    Priority is explicit overrides, process environment, repo `.env`, local
    TOML, then model defaults. The TOML file defaults to
    `{FOXBOO_SIGNAL_HOME or ~/.foxboo-signal}/config.toml`. The default `.env`
    is anchored to the repo root so callers do not accidentally load a random
    file from their current working directory.
    """
    env_file_values = _env_file_values(env_file)
    env_values = _mapped_env(os.environ)
    env_file_mapped = _mapped_env(env_file_values)

    home = (
        env_values.get("home")
        or env_file_mapped.get("home")
        or str(FoxBooSettings().home)
    )
    toml_path = (
        Path(config_file).expanduser()
        if config_file
        else FoxBooSignalPaths.from_home(home).config_file
    )

    merged: dict[str, Any] = {}
    merged.update(_toml_values(toml_path))
    merged.update(env_file_mapped)
    merged.update(env_values)
    if overrides:
        merged.update(overrides)

    return FoxBooSettings(**merged)


def _env_file_values(env_file: str | Path | None) -> dict[str, str]:
    if env_file is None:
        return {}
    path = _default_env_file() if env_file == ".env" else Path(env_file).expanduser()
    if not path.exists():
        return {}
    return {key: value for key, value in dotenv_values(path).items() if value is not None}


def _mapped_env(values: Mapping[str, str]) -> dict[str, str]:
    mapped: dict[str, str] = {}
    for env_name, field_name in ENV_TO_FIELD.items():
        if env_name in values and values[env_name] != "":
            mapped[field_name] = values[env_name]
    return mapped


def _toml_values(config_file: Path) -> dict[str, Any]:
    if not config_file.exists():
        return {}
    with config_file.open("rb") as handle:
        loaded = tomllib.load(handle)
    settings = loaded.get("settings", loaded)
    if not isinstance(settings, dict):
        return {}
    return {key: value for key, value in settings.items() if key in FoxBooSettings.model_fields}


def _default_env_file() -> Path:
    return Path(__file__).resolve().parents[3] / ".env"


def _validate_loopback_url(value: str, field_name: str) -> None:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"{field_name} must use http or https")
    host = parsed.hostname
    if not host:
        raise ValueError(f"{field_name} must include a host")
    if host in {"localhost", "127.0.0.1", "::1"}:
        return
    try:
        if ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    raise ValueError(f"{field_name} must point to loopback unless allow_remote_llm is true")
