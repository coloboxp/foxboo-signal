from __future__ import annotations

import pytest

from foxboo_signal.sources import (
    connection_rows,
    save_source_settings,
    source_connections,
    test_source_connection as check_source_connection,
)


def test_source_connections_are_ordered_and_redacted(tmp_path) -> None:
    connections = source_connections(environ={}, env_path=tmp_path / ".env")

    assert [connection.name for connection in connections[:4]] == [
        "Instagram",
        "TikTok",
        "Facebook",
        "Twitter/X",
    ]
    assert connections[0].status == "not_configured"
    assert connections[1].status == "manual_snapshot_ready"
    google_trends = next(connection for connection in connections if connection.source_id == "google_trends")
    assert google_trends.required_keys == []
    assert google_trends.missing_keys == []
    assert "META_GRAPH_ACCESS_TOKEN" in connections[0].missing_keys
    assert all("secret-value" not in row.values() for row in connection_rows(connections))


def test_source_connections_only_report_key_names() -> None:
    connections = source_connections(
        env_path="/tmp/foxboo-missing-test-env",
        environ={
            "META_GRAPH_ACCESS_TOKEN": "secret-value",
            "META_APP_ID": "app-id",
            "META_APP_SECRET": "app-secret",
            "INSTAGRAM_BUSINESS_ACCOUNT_ID": "business-account",
        }
    )
    instagram = connections[0]
    rows = connection_rows(connections)

    assert instagram.status == "configured_pending_enable"
    assert "META_GRAPH_ACCESS_TOKEN" in instagram.configured_keys
    assert "secret-value" not in str(rows)
    assert "app-secret" not in str(rows)


def test_source_readiness_status_matrix(tmp_path) -> None:
    connections = source_connections(
        env_path=tmp_path / ".env",
        environ={
            "META_APP_ID": "app-id",
            "META_APP_SECRET": "app-secret",
            "META_GRAPH_ACCESS_TOKEN": "graph-token",
            "TIKTOK_RESEARCH_CLIENT_KEY": "client-key",
            "TIKTOK_RESEARCH_CLIENT_SECRET": "client-secret",
            "REDDIT_CLIENT_ID": "reddit-client",
            "FOXBOO_SIGNAL_ENABLE_X_API": "true",
            "X_BEARER_TOKEN": "bearer-token",
            "FOXBOO_SIGNAL_ENABLE_GOOGLE_TRENDS": "true",
        },
    )

    statuses = {connection.source_id: connection.status for connection in connections}
    assert statuses["instagram"] == "partial"
    assert statuses["tiktok"] == "configured_pending_enable"
    assert statuses["facebook"] == "partial"
    assert statuses["x"] == "configured"
    assert statuses["youtube"] == "not_configured"
    assert statuses["reddit"] == "partial"
    assert statuses["google_trends"] == "configured"


def test_source_connection_separates_enabled_from_credentials() -> None:
    checked = check_source_connection(
        "instagram",
        env_path="/tmp/foxboo-missing-test-env",
        environ={
            "META_GRAPH_ACCESS_TOKEN": "secret-value",
            "META_APP_ID": "app-id",
            "META_APP_SECRET": "app-secret",
            "INSTAGRAM_BUSINESS_ACCOUNT_ID": "business-account",
        },
    )

    assert checked["ok"] is False
    assert checked["status"] == "configured_pending_enable"
    assert "Enable one live feature key" in " ".join(checked["warnings"])
    assert "secret-value" not in str(checked)


def test_source_connection_uses_live_feature_keys_for_multi_mode_sources() -> None:
    checked = check_source_connection(
        "facebook",
        env_path="/tmp/foxboo-missing-test-env",
        environ={
            "META_APP_ID": "app-id",
            "META_APP_SECRET": "app-secret",
            "META_GRAPH_ACCESS_TOKEN": "graph-token",
            "FACEBOOK_PAGE_IDS": "page",
            "FOXBOO_SIGNAL_ENABLE_META_CONTENT_LIBRARY": "true",
        },
    )

    assert checked["ok"] is False
    assert checked["status"] == "configured_pending_enable"
    assert "FOXBOO_SIGNAL_ENABLE_FACEBOOK_GRAPH" in " ".join(checked["warnings"])


def test_save_source_settings_writes_only_allowlisted_keys(tmp_path) -> None:
    env_path = tmp_path / ".env"

    result = save_source_settings(
        "x",
        {
            "FOXBOO_SIGNAL_ENABLE_X_API": "true",
            "X_BEARER_TOKEN": "secret-value",
            "PASSWORD": "bad",
        },
        env_path=env_path,
    )

    text = env_path.read_text(encoding="utf-8")
    assert result.written_keys == ["FOXBOO_SIGNAL_ENABLE_X_API", "X_BEARER_TOKEN"]
    assert result.ignored_keys == ["PASSWORD"]
    assert "X_BEARER_TOKEN=secret-value" in text
    assert "PASSWORD" not in text


def test_save_source_settings_rejects_browser_session_values(tmp_path) -> None:
    with pytest.raises(ValueError, match="browser/session artifact"):
        save_source_settings(
            "x",
            {"X_BEARER_TOKEN": "sessionid=abc123"},
            env_path=tmp_path / ".env",
        )


@pytest.mark.parametrize("bad_value", ["secret\nEVIL=1", "secret\rEVIL=1", "secret\tvalue", "secret\x00value"])
def test_save_source_settings_rejects_control_characters(tmp_path, bad_value) -> None:
    env_path = tmp_path / ".env"

    with pytest.raises(ValueError, match="control characters"):
        save_source_settings(
            "x",
            {"X_BEARER_TOKEN": bad_value},
            env_path=env_path,
        )

    assert not env_path.exists()
