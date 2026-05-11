from __future__ import annotations

import socket
from pathlib import Path
from typing import Any

import pytest

from foxboo_signal.collectors.providers import (
    PROVIDER_SPECS,
    ProviderPullRequest,
    collect_provider_signals,
    fetch_provider_items,
    provider_connection_rows,
    provider_writable_keys,
    save_provider_settings,
)
from foxboo_signal.collectors.providers.adapters import decode_provider_cursor, encode_provider_cursor
from foxboo_signal.collectors.social import SocialFetchResult, SocialItem
from foxboo_signal.pipeline import open_repository


def test_provider_registry_has_top_five_adapters() -> None:
    assert list(PROVIDER_SPECS) == ["brandwatch", "talkwalker", "meltwater", "sprinklr", "brand24"]


@pytest.mark.parametrize(
    ("provider", "state"),
    [
        ("brandwatch", {"page": 3, "cursor": "brandwatch-raw-cursor", "query_id": "query-1"}),
        ("talkwalker", {"offset": 50, "next": "/api/v1/search/results?offset=50"}),
        ("meltwater", {"page": 4, "cursor": "meltwater-raw-cursor"}),
    ],
)
def test_provider_cursor_codecs_round_trip(provider: str, state: dict[str, Any]) -> None:
    encoded = encode_provider_cursor(provider, state)

    assert encoded.startswith("foxboo-provider-cursor:v1:")
    assert decode_provider_cursor(provider, encoded) == state


def test_provider_readiness_rows_are_redacted() -> None:
    rows = provider_connection_rows(
        {
            "BRANDWATCH_API_BASE_URL": "https://api.brandwatch.example",
            "BRANDWATCH_ACCESS_TOKEN": "secret-token",
            "BRANDWATCH_PROJECT_ID": "project-1",
            "BRANDWATCH_QUERY_ID": "query-1",
            "FOXBOO_SIGNAL_ENABLE_PROVIDER_BRANDWATCH": "true",
        }
    )

    brandwatch = next(row for row in rows if row["provider_id"] == "brandwatch")
    assert brandwatch["status"] == "configured"
    assert "secret-token" not in str(rows)


def test_provider_readiness_status_matrix() -> None:
    rows = provider_connection_rows(
        {
            "BRANDWATCH_ACCESS_TOKEN": "token",
            "TALKWALKER_ACCESS_TOKEN": "token",
            "MELTWATER_ACCESS_TOKEN": "token",
            "MELTWATER_SAVED_SEARCH_ID": "saved-1",
            "BRAND24_API_BASE_URL": "https://api.brand24.example",
            "BRAND24_ACCESS_TOKEN": "token",
        }
    )

    statuses = {row["provider_id"]: row["status"] for row in rows}
    assert statuses["brandwatch"] == "partial"
    assert statuses["talkwalker"] == "configured_pending_enable"
    assert statuses["meltwater"] == "configured_pending_enable"
    assert statuses["sprinklr"] == "blocked_missing_endpoint_contract"
    assert statuses["brand24"] == "blocked_missing_endpoint_contract"


def test_provider_settings_are_allowlisted_and_redacted(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    result = save_provider_settings(
        "brandwatch",
        {
            "BRANDWATCH_ACCESS_TOKEN": "secret-token",
            "BRANDWATCH_PROJECT_ID": "project-1",
            "UNRELATED_SECRET": "must-not-write",
        },
        env_path=env_path,
    )

    assert "BRANDWATCH_ACCESS_TOKEN" in provider_writable_keys("brandwatch")
    assert result.written_keys == ["BRANDWATCH_ACCESS_TOKEN", "BRANDWATCH_PROJECT_ID"]
    assert result.ignored_keys == ["UNRELATED_SECRET"]
    assert "secret-token" not in str(result)
    assert "UNRELATED_SECRET" not in env_path.read_text(encoding="utf-8")


def test_provider_settings_reject_browser_session_values(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="browser/session artifact"):
        save_provider_settings(
            "brand24",
            {"BRAND24_ACCESS_TOKEN": "sessionid=abc123"},
            env_path=tmp_path / ".env",
        )


def test_brandwatch_fetch_uses_public_mentions_contract() -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "results": [
                    {
                        "id": "m1",
                        "snippet": "The pocket espresso trend is moving fast #PocketEspresso",
                        "url": "https://news.example/pocket",
                        "pageTypeName": "instagram",
                        "author": "creator",
                        "date": "2026-05-09T10:00:00Z",
                        "likes": 42,
                        "hashtags": ["PocketEspresso"],
                        "sentiment": "positive",
                    }
                ],
                "nextCursor": "cursor-2",
            }

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            assert kwargs["timeout"] == 30

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url, *, params, headers):
            assert url == "https://provider.example/projects/project-1/data/mentions"
            assert params["queryId"] == "123"
            assert params["pageSize"] == 25
            assert params["orderBy"] == "date"
            assert headers["Authorization"] == "Bearer token"
            return FakeResponse()

    result = fetch_provider_items(
        ProviderPullRequest(project_id="proj", provider="brandwatch", query="pocket espresso"),
        {
            "BRANDWATCH_API_BASE_URL": "https://provider.example",
            "BRANDWATCH_ACCESS_TOKEN": "token",
            "BRANDWATCH_PROJECT_ID": "project-1",
            "BRANDWATCH_QUERY_ID": "123",
        },
        client_factory=FakeClient,
    )

    assert decode_provider_cursor("brandwatch", result.next_cursor) == {"cursor": "cursor-2", "page": 1}
    assert result.items[0].external_id == "m1"
    assert result.items[0].text.startswith("The pocket espresso trend")
    assert result.items[0].engagement["likes"] == 42
    assert result.items[0].metadata["hashtags"] == ["PocketEspresso"]


def test_talkwalker_fetch_uses_search_api_contract() -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "pagination": {"next": "/api/v1/search/results?offset=25"},
                "result_content": {
                    "data": [
                        {
                            "data": {
                                "url": "https://example.com/a",
                                "content": "Trending creator story",
                                "source_type": "news",
                                "published": "2026-05-09T10:00:00Z",
                                "trending_score": 8,
                            }
                        }
                    ]
                },
            }

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            return None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url, *, params, headers):
            assert url == "https://api.talkwalker.example/api/v1/search/results"
            assert params["access_token"] == "token"
            assert params["q"] == "pocket espresso"
            assert params["hpp"] == 25
            assert params["sort_by"] == "trending_score"
            assert "Authorization" not in headers
            return FakeResponse()

    result = fetch_provider_items(
        ProviderPullRequest(project_id="proj", provider="talkwalker", query="pocket espresso"),
        {
            "TALKWALKER_API_BASE_URL": "https://api.talkwalker.example",
            "TALKWALKER_ACCESS_TOKEN": "token",
        },
        client_factory=FakeClient,
    )

    assert result.items[0].text == "Trending creator story"
    assert result.items[0].metadata["trending_score"] == 8
    assert decode_provider_cursor("talkwalker", result.next_cursor)["offset"] == 25


def test_talkwalker_project_endpoint_uses_project_path() -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {"results": [{"id": "tw-1", "content": "Project-scoped trend"}]}

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            return None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url, *, params, headers):
            assert url == "https://api.talkwalker.example/api/v1/search/p/project-9/results"
            assert params["access_token"] == "token"
            assert params["q"] == "pocket espresso"
            assert "Authorization" not in headers
            return FakeResponse()

    result = fetch_provider_items(
        ProviderPullRequest(project_id="proj", provider="talkwalker", query="pocket espresso"),
        {
            "TALKWALKER_API_BASE_URL": "https://api.talkwalker.example",
            "TALKWALKER_ACCESS_TOKEN": "token",
            "TALKWALKER_PROJECT_ID": "project-9",
        },
        client_factory=FakeClient,
    )

    assert result.items[0].text == "Project-scoped trend"


def test_meltwater_fetch_uses_search_mentions_contract() -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "result": {
                    "document_count": 1,
                    "documents": [
                        {
                            "author": {"external_id": "creator-1"},
                            "content": {
                                "body": "Meltwater mention body",
                                "url": "https://example.com/m",
                                "published_date": "2026-05-09T10:00:00Z",
                            },
                            "source": {"type": "news", "name": "Example News"},
                            "enrichments": {"sentiment": "positive", "language_code": "en"},
                        }
                    ],
                }
            }

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            return None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, *, json, headers):
            assert url == "https://api.meltwater.example/v3/search/987"
            assert headers["apikey"] == "token"
            assert json["page"] == 2
            assert json["page_size"] == 25
            assert json["template"]["name"] == "api.json"
            return FakeResponse()

    result = fetch_provider_items(
        ProviderPullRequest(
            project_id="proj",
            provider="meltwater",
            query="pocket espresso",
            since="2026-05-01T00:00:00",
            until="2026-05-08T00:00:00",
            cursor=encode_provider_cursor("meltwater", {"page": 2}),
        ),
        {
            "MELTWATER_API_BASE_URL": "https://api.meltwater.example",
            "MELTWATER_ACCESS_TOKEN": "token",
            "MELTWATER_SAVED_SEARCH_ID": "987",
        },
        client_factory=FakeClient,
    )

    assert result.items[0].text == "Meltwater mention body"
    assert result.items[0].platform == "news"
    assert result.items[0].metadata["language"] == "en"


def test_meltwater_missing_saved_search_id_fails_before_network() -> None:
    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            msg = "HTTP client should not be created when endpoint placeholders are unresolved"
            raise AssertionError(msg)

    with pytest.raises(ValueError, match="MELTWATER_SAVED_SEARCH_ID"):
        fetch_provider_items(
            ProviderPullRequest(project_id="proj", provider="meltwater", query="pocket espresso"),
            {
                "MELTWATER_API_BASE_URL": "https://api.meltwater.example",
                "MELTWATER_ACCESS_TOKEN": "token",
            },
            client_factory=FakeClient,
        )


def test_provider_base_url_rejects_local_or_non_https_hosts_before_network() -> None:
    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            msg = "HTTP client should not be created for unsafe provider base URLs"
            raise AssertionError(msg)

    for base_url in ["http://api.brandwatch.example", "https://127.0.0.1", "https://metadata.google.internal"]:
        with pytest.raises(ValueError):
            fetch_provider_items(
                ProviderPullRequest(project_id="proj", provider="brandwatch", query="pocket espresso"),
                {
                    "BRANDWATCH_API_BASE_URL": base_url,
                    "BRANDWATCH_ACCESS_TOKEN": "token",
                    "BRANDWATCH_PROJECT_ID": "project-1",
                    "BRANDWATCH_QUERY_ID": "123",
                },
                client_factory=FakeClient,
            )


def test_provider_base_url_rejects_dns_private_hosts_before_network(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            msg = "HTTP client should not be created for DNS-private provider hosts"
            raise AssertionError(msg)

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("169.254.169.254", 443))],
    )

    with pytest.raises(ValueError, match="resolved to a private"):
        fetch_provider_items(
            ProviderPullRequest(project_id="proj", provider="brandwatch", query="pocket espresso"),
            {
                "BRANDWATCH_API_BASE_URL": "https://provider.example",
                "BRANDWATCH_ACCESS_TOKEN": "token",
                "BRANDWATCH_PROJECT_ID": "project-1",
                "BRANDWATCH_QUERY_ID": "123",
            },
            client_factory=FakeClient,
        )


def test_provider_readiness_rejects_static_unsafe_base_url() -> None:
    rows = provider_connection_rows(
        {
            "BRANDWATCH_API_BASE_URL": "https://127.0.0.1",
            "BRANDWATCH_ACCESS_TOKEN": "token",
            "BRANDWATCH_PROJECT_ID": "project-1",
            "BRANDWATCH_QUERY_ID": "123",
            "FOXBOO_SIGNAL_ENABLE_PROVIDER_BRANDWATCH": "true",
        }
    )

    brandwatch = next(row for row in rows if row["provider_id"] == "brandwatch")
    assert brandwatch["status"] != "configured"
    assert "private or local" in brandwatch["base_url_error"]


def test_unresolved_endpoint_placeholder_fails_before_network() -> None:
    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            msg = "HTTP client should not be created when endpoint placeholders are unresolved"
            raise AssertionError(msg)

    with pytest.raises(ValueError, match="BRAND24_PROJECT_ID"):
        fetch_provider_items(
            ProviderPullRequest(project_id="proj", provider="brand24", query="pocket espresso"),
            {
                "BRAND24_API_BASE_URL": "https://api.brand24.example",
                "BRAND24_ACCESS_TOKEN": "token",
                "BRAND24_SEARCH_ENDPOINT": "/api/projects/{project_id}/mentions",
            },
            client_factory=FakeClient,
        )


def test_generic_tenant_contract_endpoint_fails_before_network() -> None:
    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            msg = "HTTP client should not be created for generic tenant placeholders"
            raise AssertionError(msg)

    with pytest.raises(ValueError, match="BRAND24_SEARCH_ENDPOINT"):
        fetch_provider_items(
            ProviderPullRequest(project_id="proj", provider="brand24", query="pocket espresso"),
            {
                "BRAND24_API_BASE_URL": "https://api.brand24.example",
                "BRAND24_ACCESS_TOKEN": "token",
                "BRAND24_SEARCH_ENDPOINT": "/search",
            },
            client_factory=FakeClient,
        )


def test_unknown_endpoint_placeholder_fails_before_network() -> None:
    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            msg = "HTTP client should not be created when endpoint placeholders are unresolved"
            raise AssertionError(msg)

    with pytest.raises(ValueError, match="unknown_id"):
        fetch_provider_items(
            ProviderPullRequest(project_id="proj", provider="brand24", query="pocket espresso"),
            {
                "BRAND24_API_BASE_URL": "https://api.brand24.example",
                "BRAND24_ACCESS_TOKEN": "token",
                "BRAND24_SEARCH_ENDPOINT": "/api/projects/{unknown_id}/mentions",
            },
            client_factory=FakeClient,
        )


def test_sprinklr_and_brand24_are_blocked_until_endpoint_contract_configured() -> None:
    rows = provider_connection_rows(
        {
            "SPRINKLR_API_BASE_URL": "https://api.sprinklr.example",
            "SPRINKLR_ACCESS_TOKEN": "sprinklr-token",
            "FOXBOO_SIGNAL_ENABLE_PROVIDER_SPRINKLR": "true",
            "BRAND24_API_BASE_URL": "https://api.brand24.example",
            "BRAND24_ACCESS_TOKEN": "brand24-token",
            "FOXBOO_SIGNAL_ENABLE_PROVIDER_BRAND24": "true",
        }
    )

    sprinklr = next(row for row in rows if row["provider_id"] == "sprinklr")
    brand24 = next(row for row in rows if row["provider_id"] == "brand24")
    assert sprinklr["status"] == "blocked_missing_endpoint_contract"
    assert brand24["status"] == "blocked_missing_endpoint_contract"
    assert "SPRINKLR_SEARCH_ENDPOINT" in sprinklr["missing_keys"]
    assert "BRAND24_SEARCH_ENDPOINT" in brand24["missing_keys"]
    assert "sprinklr-token" not in str(rows)
    assert "brand24-token" not in str(rows)


def test_generic_search_endpoint_does_not_satisfy_tenant_contract() -> None:
    rows = provider_connection_rows(
        {
            "SPRINKLR_API_BASE_URL": "https://api.sprinklr.example",
            "SPRINKLR_ACCESS_TOKEN": "token",
            "SPRINKLR_SEARCH_ENDPOINT": "/search",
            "FOXBOO_SIGNAL_ENABLE_PROVIDER_SPRINKLR": "true",
        }
    )

    sprinklr = next(row for row in rows if row["provider_id"] == "sprinklr")
    assert sprinklr["status"] == "blocked_missing_endpoint_contract"
    assert "SPRINKLR_SEARCH_ENDPOINT" in sprinklr["missing_keys"]


def test_readiness_reports_unresolved_endpoint_placeholders() -> None:
    rows = provider_connection_rows(
        {
            "BRAND24_API_BASE_URL": "https://api.brand24.example",
            "BRAND24_ACCESS_TOKEN": "token",
            "BRAND24_SEARCH_ENDPOINT": "/api/projects/{project_id}/queries/{query_id}/mentions",
            "FOXBOO_SIGNAL_ENABLE_PROVIDER_BRAND24": "true",
        }
    )

    brand24 = next(row for row in rows if row["provider_id"] == "brand24")
    assert brand24["status"] == "partial"
    assert brand24["endpoint_template"] == "/api/projects/{project_id}/queries/{query_id}/mentions"
    assert brand24["unresolved_placeholders"] == {
        "project_id": "BRAND24_PROJECT_ID",
        "query_id": "BRAND24_QUERY_ID",
    }


def test_provider_pull_requires_configuration_before_fetcher(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "providers.sqlite3")
    project = repo.create_project("Providers")
    called = False

    def fetcher(_request, _env):
        nonlocal called
        called = True
        return SocialFetchResult()

    result = collect_provider_signals(
        repo,
        ProviderPullRequest(project_id=project.id, provider="brandwatch", query="coffee"),
        env={},
        fetcher=fetcher,
    )

    assert result["ok"] is False
    assert called is False
    assert repo.list_jobs(project.id)[0].status == "failed"


def test_provider_pull_unknown_provider_leaves_no_queued_job(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "providers.sqlite3")
    project = repo.create_project("Providers")

    with pytest.raises(ValueError, match="Unsupported provider adapter"):
        collect_provider_signals(
            repo,
            ProviderPullRequest(project_id=project.id, provider="unknown", query="coffee"),
            env={},
        )

    assert repo.list_jobs(project.id) == []


def test_provider_pull_stores_content_and_source_snapshot(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "providers.sqlite3")
    project = repo.create_project("Providers")

    def fetcher(_request, _env):
        return SocialFetchResult(
            items=[
                SocialItem(
                    platform="talkwalker",
                    external_id="tw-1",
                    url="https://example.com/post/1",
                    text="Creator origin thread for #PocketEspresso",
                    author="origin_creator",
                    engagement={"reach": 1000},
                    metadata={"sentiment": "positive", "hashtags": ["PocketEspresso"]},
                )
            ],
            next_cursor="tw-next",
        )

    result = collect_provider_signals(
        repo,
        ProviderPullRequest(project_id=project.id, provider="talkwalker", query="PocketEspresso"),
        env={
            "TALKWALKER_API_BASE_URL": "https://api.talkwalker.example",
            "TALKWALKER_ACCESS_TOKEN": "token",
            "FOXBOO_SIGNAL_ENABLE_PROVIDER_TALKWALKER": "true",
        },
        fetcher=fetcher,
    )

    snapshots = repo.list_source_snapshots(project.id)
    items = repo.list_content_items(project.id)
    assert result["ok"] is True
    assert result["snapshot_id"] == snapshots[0].id
    assert result["result"]["has_next_cursor"] is True
    assert result["result"]["cursor_fingerprint"]
    assert "tw-next" not in str(result["result"])
    assert snapshots[0].snapshot_type == "provider_search"
    assert snapshots[0].cursor == "tw-next"
    assert items[0].metadata["provider"] == "talkwalker"
