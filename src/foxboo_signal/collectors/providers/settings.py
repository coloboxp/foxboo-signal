"""Local paid provider setting storage with explicit allowlists."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from foxboo_signal.sources.secrets import (
    DEFAULT_ENV_PATH,
    SourceCredentialWrite,
    save_allowlisted_settings,
)

from .adapters import PROVIDER_SPECS, normalize_provider_name, provider_writable_keys


def save_provider_settings(
    provider: str,
    values: dict[str, Any],
    *,
    env_path: str | Path = DEFAULT_ENV_PATH,
) -> SourceCredentialWrite:
    """Persist allowlisted paid provider settings to local `.env`.

    Provider credentials never travel through MCP tool input. This helper is only
    for the local dashboard/settings path and never returns stored values.
    """
    provider_id = normalize_provider_name(provider)
    if provider_id not in PROVIDER_SPECS:
        raise ValueError(f"Unknown provider adapter: {provider}")
    return save_allowlisted_settings(
        provider_id,
        values,
        allowed_keys=set(provider_writable_keys(provider_id)),
        env_path=env_path,
    )
