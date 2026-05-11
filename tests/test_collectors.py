from __future__ import annotations

import socket
from pathlib import Path

import httpx
import pytest

import foxboo_signal.collectors.service as collector_service
from foxboo_signal.collectors.service import collect_webpage
from foxboo_signal.collectors.safety import UrlSafetyError, validate_public_url
from foxboo_signal.storage.db import connect, init_db
from foxboo_signal.storage.repositories import FoxBooRepository


def test_public_url_validator_allows_https_public_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", 443))],
    )

    result = validate_public_url("https://example.com/page")

    assert result.host == "example.com"


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://localhost/test",
        "https://127.0.0.1/test",
        "https://127.1/test",
        "https://2130706433/test",
        "https://user:pass@example.com/test",
        "https://10.0.0.2/test",
        "https://169.254.169.254/latest/meta-data",
    ],
)
def test_public_url_validator_blocks_unsafe_urls(url: str) -> None:
    with pytest.raises(UrlSafetyError):
        validate_public_url(url)


def test_public_url_validator_blocks_dns_to_private_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("127.0.0.1", 443))],
    )

    with pytest.raises(UrlSafetyError):
        validate_public_url("https://private.example")


def test_web_collector_rejects_private_urls_even_if_env_requests_bypass(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("FOXBOO_SIGNAL_ALLOW_PRIVATE_URLS", "true")
    connection = connect(tmp_path / "collect.sqlite3")
    init_db(connection)
    repo = FoxBooRepository(connection)
    project = repo.create_project("Collector")

    result = collect_webpage(repo, project.id, "https://127.0.0.1/admin", enabled=True)

    assert result.errors
    assert "private" in result.errors[0].message.lower()


def test_web_collector_disabled_by_default(tmp_path: Path) -> None:
    connection = connect(tmp_path / "collect.sqlite3")
    init_db(connection)
    repo = FoxBooRepository(connection)
    project = repo.create_project("Collector")

    result = collect_webpage(repo, project.id, "https://example.com/page")

    assert result.warnings == ["Collector is disabled by configuration."]


def test_web_collector_stores_source_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", 443))],
    )

    def fail_get(*args, **kwargs):
        raise httpx.ConnectError("api_key=secret failed")

    monkeypatch.setattr(collector_service, "_safe_public_get", fail_get)
    connection = connect(tmp_path / "collect.sqlite3")
    init_db(connection)
    repo = FoxBooRepository(connection)
    project = repo.create_project("Collector")

    result = collect_webpage(repo, project.id, "https://example.com/page", enabled=True)

    assert result.raw_item_id
    raw_error = connection.execute("SELECT error_message FROM raw_items WHERE id = ?", (result.raw_item_id,)).fetchone()
    assert raw_error is not None
    assert "[REDACTED]" in raw_error["error_message"]


def test_web_collector_revalidates_response_url(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", 443))],
    )

    class UnsafeResponse:
        url = "https://127.0.0.1/admin"
        status_code = 200
        headers = {}
        text = "<title>Unsafe</title>"

        def raise_for_status(self) -> None:
            return None

    def unsafe_response(*args, **kwargs):
        return UnsafeResponse()

    monkeypatch.setattr(collector_service, "_safe_public_get", unsafe_response)
    connection = connect(tmp_path / "collect.sqlite3")
    init_db(connection)
    repo = FoxBooRepository(connection)
    project = repo.create_project("Collector")

    result = collect_webpage(repo, project.id, "https://example.com/page", enabled=True)

    assert result.raw_item_id
    assert result.errors
    assert "response URL failed safety" in result.errors[0].message
