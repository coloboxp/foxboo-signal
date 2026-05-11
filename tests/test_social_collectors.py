from __future__ import annotations

from pathlib import Path

import pytest

from foxboo_signal.collectors.social import SocialFetchResult, SocialItem, SocialPullRequest, pull_social_source
from foxboo_signal.collectors.social import clients
from foxboo_signal.pipeline import open_repository, project_status


def test_social_pull_requires_connection_before_network(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Social")
    called = False

    def fetcher(_request, _env):
        nonlocal called
        called = True
        return SocialFetchResult()

    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="x", query="coffee"),
        env={},
        fetcher=fetcher,
    )

    assert result["ok"] is False
    assert called is False
    assert result["project_id"] == project.id
    job = repo.list_jobs(project.id)[0]
    assert job.status == "failed"
    assert job.resumable is True
    assert job.output["last_cursor"]["has_cursor"] is False


def test_social_pull_uses_explicit_empty_env_instead_of_local_dotenv(tmp_path: Path, monkeypatch) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Social")
    called = False

    def fake_load_local_env():
        raise AssertionError("Explicit env={} must not fall back to local .env")

    def fetcher(_request, _env):
        nonlocal called
        called = True
        return SocialFetchResult()

    monkeypatch.setattr("foxboo_signal.collectors.social.service.load_local_env", fake_load_local_env)
    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="x", query="coffee"),
        env={},
        fetcher=fetcher,
    )

    assert result["ok"] is False
    assert called is False


def test_meta_content_library_is_guarded_not_facebook_page_pull(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Meta")
    called = False

    def fetcher(_request, _env):
        nonlocal called
        called = True
        return SocialFetchResult()

    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="meta_content_library", query="coffee"),
        env={
            "META_APP_ID": "app",
            "META_APP_SECRET": "secret",
            "META_GRAPH_ACCESS_TOKEN": "token",
            "FACEBOOK_PAGE_IDS": "page",
            "FOXBOO_SIGNAL_ENABLE_META_CONTENT_LIBRARY": "true",
        },
        fetcher=fetcher,
    )

    assert result["ok"] is False
    assert called is False
    assert "not implemented" in " ".join(result["warnings"]).lower()


def test_facebook_graph_requires_graph_feature_flag_not_content_library_flag(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Facebook")
    called = False

    def fetcher(_request, _env):
        nonlocal called
        called = True
        return SocialFetchResult()

    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="facebook", query="coffee"),
        env={
            "META_APP_ID": "app",
            "META_APP_SECRET": "secret",
            "META_GRAPH_ACCESS_TOKEN": "graph-token",
            "FACEBOOK_PAGE_IDS": "page",
            "FOXBOO_SIGNAL_ENABLE_META_CONTENT_LIBRARY": "true",
        },
        fetcher=fetcher,
    )

    assert result["ok"] is False
    assert called is False
    assert "FOXBOO_SIGNAL_ENABLE_FACEBOOK_GRAPH" in " ".join(result["warnings"])


def test_tiktok_research_requires_research_feature_flag_not_snapshot_flag(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("TikTok")
    called = False

    def fetcher(_request, _env):
        nonlocal called
        called = True
        return SocialFetchResult()

    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="tiktok", query="coffee"),
        env={
            "TIKTOK_RESEARCH_CLIENT_KEY": "key",
            "TIKTOK_RESEARCH_CLIENT_SECRET": "secret",
            "FOXBOO_SIGNAL_ENABLE_TIKTOK_SNAPSHOT_IMPORT": "true",
        },
        fetcher=fetcher,
    )

    assert result["ok"] is False
    assert called is False
    assert "FOXBOO_SIGNAL_ENABLE_TIKTOK_RESEARCH" in " ".join(result["warnings"])


def test_source_pull_rejects_and_redacts_secret_shaped_query(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Social")

    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="x", query="api_key=abcd1234"),
        env={"X_BEARER_TOKEN": "token", "FOXBOO_SIGNAL_ENABLE_X_API": "true"},
    )
    status = project_status(repo, project.id)

    assert result["ok"] is False
    assert "blocked sensitive value" in " ".join(result["errors"]).lower()
    rendered = str(status["recent_jobs"])
    assert "abcd1234" not in rendered
    assert "[REDACTED]" in rendered


def test_source_pull_rejects_and_redacts_private_profile_query(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Social")

    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="x", query="https://www.tiktok.com/@private"),
        env={"X_BEARER_TOKEN": "token", "FOXBOO_SIGNAL_ENABLE_X_API": "true"},
    )
    status = project_status(repo, project.id)

    assert result["ok"] is False
    assert "blocked private url" in " ".join(result["errors"]).lower()
    rendered = str(status["recent_jobs"])
    assert "tiktok.com/@private" not in rendered
    assert "[REDACTED]" in rendered


def test_project_status_redacts_historical_secret_job_inputs(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Social")
    repo.create_job(
        project_id=project.id,
        job_type="collect:x",
        input_data={"query": "api_key=abcd1234", "source_params": {"access_token": "secret-value"}},
    )

    status = project_status(repo, project.id)
    rendered = str(status["recent_jobs"])

    assert "abcd1234" not in rendered
    assert "secret-value" not in rendered
    assert "[REDACTED]" in rendered


def test_facebook_graph_does_not_use_content_library_token(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_params = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"data": []}

    def fake_get(_url, *, params, timeout):
        captured_params.update(params)
        assert timeout == 30
        return FakeResponse()

    monkeypatch.setattr(clients, "_init_meta_sdk", lambda _env: None)
    clients.fetch_facebook_graph(
        SocialPullRequest(project_id="proj", source="facebook", source_params={"page_ids": ["page"]}),
        {
            "META_GRAPH_ACCESS_TOKEN": "graph-token",
            "META_CONTENT_LIBRARY_ACCESS_TOKEN": "content-token",
        },
        get=fake_get,
    )

    assert captured_params["access_token"] == "graph-token"


def test_social_httpx_get_disables_environment_proxy_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"data": []}

    def fake_get(_url, *, params, timeout, trust_env):
        captured["trust_env"] = trust_env
        captured["params"] = params
        assert timeout == 30
        return FakeResponse()

    monkeypatch.setattr(clients, "_init_meta_sdk", lambda _env: None)
    monkeypatch.setattr(clients.httpx, "get", fake_get)

    clients.fetch_facebook_graph(
        SocialPullRequest(project_id="proj", source="facebook", source_params={"page_ids": ["page"]}),
        {"META_GRAPH_ACCESS_TOKEN": "graph-token"},
    )

    assert captured["trust_env"] is False
    assert captured["params"]["access_token"] == "graph-token"


def test_tiktok_research_does_not_use_manual_snapshot_readiness(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("TikTok")
    called = False

    def fetcher(_request, _env):
        nonlocal called
        called = True
        return SocialFetchResult()

    result = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="tiktok", query="coffee"),
        env={},
        fetcher=fetcher,
    )

    assert result["ok"] is False
    assert called is False
    assert "not configured" in " ".join(result["warnings"]).lower() or result["warnings"]


def test_tiktok_research_resume_cursor_search_id_and_has_more(monkeypatch: pytest.MonkeyPatch) -> None:
    created_clients: list[dict[str, object]] = []

    class FakeResponse:
        def __init__(self, payload: dict) -> None:
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._payload

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            created_clients.append(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, **kwargs):
            if url == clients.TIKTOK_TOKEN_URL:
                return FakeResponse({"access_token": "token"})
            assert kwargs["json"]["cursor"] == "cursor-1"
            assert kwargs["json"]["search_id"] == "search-1"
            return FakeResponse(
                {
                    "data": {
                        "videos": [{"id": "v1", "video_description": "Pocket espresso clip"}],
                        "cursor": "cursor-2",
                        "search_id": "search-2",
                        "has_more": True,
                    }
                }
            )

    monkeypatch.setattr(clients.httpx, "Client", FakeClient)
    cursor = clients.encode_social_cursor(
        "tiktok",
        {"cursor": "cursor-1", "search_id": "search-1", "has_more": True},
    )

    result = clients.fetch_tiktok_research(
        SocialPullRequest(project_id="proj", source="tiktok", query="coffee", cursor=cursor),
        {"TIKTOK_RESEARCH_CLIENT_KEY": "key", "TIKTOK_RESEARCH_CLIENT_SECRET": "secret"},
    )

    decoded = clients.decode_social_cursor("tiktok", result.next_cursor)
    assert all(client["trust_env"] is False for client in created_clients)
    assert decoded == {"cursor": "cursor-2", "has_more": True, "search_id": "search-2"}
    assert result.items[0].text == "Pocket espresso clip"


def test_youtube_page_tokens_are_encoded_and_resumed() -> None:
    captured: dict[str, object] = {}

    class FakeListRequest:
        def execute(self) -> dict:
            return {"items": [], "nextPageToken": "page-2"}

    class FakeSearch:
        def list(self, **kwargs):
            captured.update(kwargs)
            return FakeListRequest()

    class FakeService:
        def search(self) -> FakeSearch:
            return FakeSearch()

    def fake_build(service_name, version, *, developerKey):
        assert (service_name, version, developerKey) == ("youtube", "v3", "api-key")
        return FakeService()

    cursor = clients.encode_social_cursor("youtube", {"page_token": "page-1"})
    result = clients.fetch_youtube_videos(
        SocialPullRequest(project_id="proj", source="youtube", query="coffee", cursor=cursor),
        {"YOUTUBE_API_KEY": "api-key"},
        build_service=fake_build,
    )

    assert captured["pageToken"] == "page-1"
    assert clients.decode_social_cursor("youtube", result.next_cursor) == {"page_token": "page-2"}


def test_tiktok_pull_resume_fields_are_redacted_except_source_snapshot(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("TikTok")
    next_cursor = clients.encode_social_cursor(
        "tiktok",
        {"cursor": "cursor-2", "search_id": "search-2", "has_more": True},
    )

    def fetcher(_request, _env):
        return SocialFetchResult(
            items=[
                SocialItem(
                    platform="tiktok",
                    external_id="video-1",
                    url="https://example.com/video-1",
                    text="Pocket espresso clip",
                )
            ],
            next_cursor=next_cursor,
        )

    result = pull_social_source(
        repo,
        SocialPullRequest(
            project_id=project.id,
            source="tiktok",
            query="coffee",
            cursor=clients.encode_social_cursor(
                "tiktok",
                {"cursor": "cursor-1", "search_id": "search-1", "has_more": True},
            ),
            source_params={"search_id": "search-1"},
        ),
        env={
            "TIKTOK_RESEARCH_CLIENT_KEY": "key",
            "TIKTOK_RESEARCH_CLIENT_SECRET": "secret",
            "FOXBOO_SIGNAL_ENABLE_TIKTOK_RESEARCH": "true",
        },
        fetcher=fetcher,
    )

    snapshots = repo.list_source_snapshots(project.id)
    job = repo.list_jobs(project.id)[0]
    rendered_safe_surfaces = f"{result['result']} {job.input} {job.output}"
    assert result["ok"] is True
    assert result["result"]["has_next_cursor"] is True
    assert result["result"]["has_tiktok_cursor"] is True
    assert result["result"]["has_tiktok_search_id"] is True
    assert result["result"]["tiktok_has_more"] is True
    assert "cursor-2" not in rendered_safe_surfaces
    assert "search-2" not in rendered_safe_surfaces
    assert clients.decode_social_cursor("tiktok", snapshots[0].cursor)["cursor"] == "cursor-2"
    assert clients.decode_social_cursor("tiktok", snapshots[0].cursor)["search_id"] == "search-2"


def test_social_pull_creates_source_snapshot_with_cursor(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Social")

    def fetcher(_request, _env):
        return SocialFetchResult(
            items=[
                SocialItem(
                    platform="x",
                    external_id="post-1",
                    url="https://x.com/example/status/1",
                    text="Pocket espresso is everywhere #PocketEspresso",
                    author="creator",
                    engagement={"likes": 12},
                )
            ],
            next_cursor="next-1",
        )

    result = pull_social_source(
        repo,
        SocialPullRequest(
            project_id=project.id,
            source="x",
            query="pocket espresso",
            since="2026-05-01T00:00:00Z",
            until="2026-05-02T00:00:00Z",
        ),
        env={"X_BEARER_TOKEN": "token", "FOXBOO_SIGNAL_ENABLE_X_API": "true"},
        fetcher=fetcher,
    )

    snapshots = repo.list_source_snapshots(project.id)
    assert result["ok"] is True
    assert result["snapshot_id"] == snapshots[0].id
    assert snapshots[0].snapshot_type == "social_api_pull"
    assert snapshots[0].item_count == 1
    assert snapshots[0].cursor == "next-1"


def test_social_pull_bounds_max_results() -> None:
    request = SocialPullRequest(project_id="proj_1", source="x", query="coffee", max_results=100)

    assert request.max_results == 100

    try:
        SocialPullRequest(project_id="proj_1", source="x", query="coffee", max_results=101)
    except ValueError as exc:
        assert "less than or equal to 100" in str(exc)
    else:  # pragma: no cover - defensive assertion.
        raise AssertionError("Expected max_results validation to fail")


def test_social_pull_stores_items_and_dedupes(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "social.sqlite3")
    project = repo.create_project("Social")

    def fetcher(_request, _env):
        return SocialFetchResult(
            items=[
                SocialItem(
                    platform="x",
                    external_id="tweet-1",
                    url="https://x.com/i/web/status/tweet-1",
                    text="Portable coffee setup pain and desire",
                    content_type="x_post",
                    author="public-author",
                    engagement={"likes": 4},
                )
            ],
            next_cursor="next-page",
        )

    env = {"X_BEARER_TOKEN": "token", "FOXBOO_SIGNAL_ENABLE_X_API": "true"}
    first = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="x", query="coffee", max_results=1),
        env=env,
        fetcher=fetcher,
    )
    second = pull_social_source(
        repo,
        SocialPullRequest(project_id=project.id, source="x", query="coffee", max_results=1),
        env=env,
        fetcher=fetcher,
    )

    items = repo.list_content_items(project.id)
    assert first["ok"] is True
    assert first["result"]["content_items_created"] == 1
    assert first["result"]["has_next_cursor"] is True
    assert first["result"]["cursor_fingerprint"]
    assert "next-page" not in str(first["result"])
    assert second["result"]["skipped_existing"] == 1
    assert len(items) == 1
    assert items[0].platform == "x"
    assert items[0].metadata["external_id"] == "tweet-1"
    job = repo.list_jobs(project.id)[0]
    assert job.status == "succeeded"
    assert job.eta_seconds == 0
    assert job.output["last_cursor"]["has_cursor"] is True
    assert job.output["last_cursor"]["cursor_fingerprint"]
    assert "next-page" not in str(job.output)
