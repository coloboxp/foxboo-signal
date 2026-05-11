"""Social source connection status for UI and diagnostics."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .secrets import DEFAULT_ENV_PATH, DEFAULT_REGISTRY_PATH, load_local_env

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class SourceConnection:
    """Dashboard-safe status for a source connection without secret values."""

    source_id: str
    name: str
    priority: int
    access: str
    package: str
    setup_doc: str
    status: str
    enabled: bool
    feature_keys: list[str]
    live_feature_keys: list[str]
    required_keys: list[str]
    optional_keys: list[str]
    configured_keys: list[str]
    missing_keys: list[str]
    live_mcp_tools: list[str]
    planned_mcp_tools: list[str]
    guarded_mcp_tools: list[str]
    default_parameters: dict[str, Any]
    policy: str


def source_connections(
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
    env_path: str | Path = DEFAULT_ENV_PATH,
    environ: dict[str, str] | None = None,
) -> list[SourceConnection]:
    """Return source connection status without exposing credential values."""
    registry = tomllib.loads(Path(registry_path).read_text(encoding="utf-8"))
    env_values = load_local_env(env_path=env_path, environ=environ)
    order = registry["priority"]["source_order"]
    sources = registry["sources"]
    connections: list[SourceConnection] = []
    for priority, source_name in enumerate(order, start=1):
        source = sources[source_name]
        feature_keys = [key for key in source["env_keys"] if key.startswith("FOXBOO_SIGNAL_ENABLE_")]
        live_feature_keys = list(source.get("live_feature_keys") or feature_keys)
        required_keys = (
            list(source["required_env_keys"])
            if "required_env_keys" in source
            else _default_required_keys(source)
        )
        optional_keys = [
            key
            for key in (
                list(source["optional_env_keys"])
                if "optional_env_keys" in source
                else _default_optional_keys(source, required_keys)
            )
            if not key.startswith("FOXBOO_SIGNAL_ENABLE_")
        ]
        relevant_keys = required_keys + [key for key in optional_keys if key not in required_keys]
        configured = [key for key in relevant_keys if _has_value(env_values.get(key))]
        missing = [key for key in required_keys if key not in configured]
        enabled = any(_truthy(env_values.get(key)) for key in live_feature_keys)
        connections.append(
            SourceConnection(
                source_id=source_name,
                name=_display_name(source_name),
                priority=priority,
                access=source["access"],
                package=source["python_library"],
                setup_doc=source["self_setup_doc"],
                status=_connection_status(
                    source_name,
                    configured=configured,
                    missing=missing,
                    enabled=enabled,
                ),
                enabled=enabled,
                feature_keys=feature_keys,
                live_feature_keys=live_feature_keys,
                required_keys=required_keys,
                optional_keys=optional_keys,
                configured_keys=configured,
                missing_keys=missing,
                live_mcp_tools=list(source.get("mcp_tools", [])),
                planned_mcp_tools=list(source.get("planned_mcp_tools", [])),
                guarded_mcp_tools=list(source.get("guarded_mcp_tools", [])),
                default_parameters=dict(source.get("default_parameters") or {}),
                policy=source["policy"],
            )
        )
    return connections


def connection_rows(connections: list[SourceConnection] | None = None) -> list[dict[str, Any]]:
    """Return dashboard table rows for source connections."""
    source_rows = connections if connections is not None else source_connections()
    return [
        {
            "priority": connection.priority,
            "source_id": connection.source_id,
            "source": connection.name,
            "status": connection.status,
            "enabled": connection.enabled,
            "access": connection.access,
            "package": connection.package,
            "feature_keys": ", ".join(connection.feature_keys),
            "live_feature_keys": ", ".join(connection.live_feature_keys),
            "required_keys": ", ".join(connection.required_keys),
            "optional_keys": ", ".join(connection.optional_keys),
            "configured_keys": ", ".join(connection.configured_keys),
            "missing_keys": ", ".join(connection.missing_keys),
            "live_mcp_tools": ", ".join(connection.live_mcp_tools),
            "planned_mcp_tools": ", ".join(connection.planned_mcp_tools),
            "guarded_mcp_tools": ", ".join(connection.guarded_mcp_tools),
            "default_parameters": connection.default_parameters,
            "setup_doc": connection.setup_doc,
            "policy": connection.policy,
        }
        for connection in source_rows
    ]


def test_source_connection(
    source_name: str,
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
    env_path: str | Path = DEFAULT_ENV_PATH,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run a local, redacted readiness check for one source."""
    normalized = _normalize_source_name(source_name)
    matches = [
        connection
        for connection in source_connections(registry_path=registry_path, env_path=env_path, environ=environ)
        if connection.source_id == normalized
    ]
    if not matches:
        raise ValueError(f"Unknown source: {source_name}")
    connection = matches[0]
    warnings: list[str] = []
    if connection.missing_keys:
        warnings.append(f"Missing required keys: {', '.join(connection.missing_keys)}")
    if connection.live_feature_keys and not connection.enabled:
        warnings.append(f"Enable one live feature key before live pulls: {', '.join(connection.live_feature_keys)}")
    if connection.source_id == "tiktok" and connection.status == "manual_snapshot_ready":
        warnings.append("TikTok manual snapshot import is ready without Research API credentials.")
    return {
        "source_id": connection.source_id,
        "source": connection.name,
        "status": connection.status,
        "enabled": connection.enabled,
        "configured_keys": connection.configured_keys,
        "missing_keys": connection.missing_keys,
        "warnings": warnings,
        "ok": connection.status == "configured",
    }


def _is_connection_key(key: str) -> bool:
    if key.startswith("FOXBOO_SIGNAL_ENABLE_"):
        return False
    if "_DEFAULT_" in key:
        return False
    if key.endswith("_DIR"):
        return False
    return True


def _has_value(value: str | None) -> bool:
    return bool(value and value.strip())


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _connection_status(
    source_name: str,
    *,
    configured: list[str],
    missing: list[str],
    enabled: bool,
) -> str:
    if source_name == "tiktok" and not configured:
        return "manual_snapshot_ready"
    if not missing:
        return "configured" if enabled else "configured_pending_enable"
    if configured:
        return "partial"
    return "not_configured"


def _default_required_keys(source: dict[str, Any]) -> list[str]:
    return [key for key in source["env_keys"] if _is_connection_key(key)]


def _default_optional_keys(source: dict[str, Any], required_keys: list[str]) -> list[str]:
    return [key for key in source["env_keys"] if _is_connection_key(key) and key not in required_keys]


def _display_name(source_name: str) -> str:
    return {
        "x": "Twitter/X",
        "tiktok": "TikTok",
        "youtube": "YouTube",
    }.get(source_name, source_name.replace("_", " ").title())


def _normalize_source_name(source_name: str) -> str:
    normalized = source_name.strip().lower().replace("twitter/x", "x").replace("twitter", "x")
    return normalized.replace(" ", "_").replace("-", "_")
