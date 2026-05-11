from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from foxboo_signal import mcp_server
from foxboo_signal.pipeline import open_repository


def test_mcp_contract_has_unique_tool_names() -> None:
    names = mcp_server.contract_tool_names()

    assert "create_project" in names
    assert "delete_project" not in names
    assert len(names) == len(set(names))


def test_mcp_live_tool_inputs_match_contract() -> None:
    server = mcp_server.build_server()
    live_tools = server._tool_manager._tools  # noqa: SLF001 - MCP schema smoke test.

    for tool in mcp_server.contract()["tools"]:
        live_input_names = set(live_tools[tool["name"]].parameters["properties"])
        assert live_input_names == set(tool["input"]), tool["name"]


def test_mcp_core_tools_run_against_temp_db(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    fixture = imports_root / "sample_reviews.csv"
    fixture.write_text(Path("tests/fixtures/sample_reviews.csv").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))

    create = mcp_server.call_tool(
        "create_project",
        {"name": "Portable espresso", "category": "coffee"},
        db_path=tmp_path / "mcp.sqlite3",
    )
    project_id = create["result"]["project_id"]
    imported = mcp_server.call_tool(
        "import_csv",
        {"project_id": project_id, "path": fixture.name, "source_name": "reviews"},
        db_path=tmp_path / "mcp.sqlite3",
    )
    analyzed = mcp_server.call_tool(
        "normalize_project",
        {"project_id": project_id},
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert create["ok"] is True
    assert imported["result"]["content_items_created"] == 3
    assert analyzed["result"]["normalized"] == 3


def test_mcp_scan_niche_imports_analyzes_and_reports(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    fixture = imports_root / "sample_reviews.csv"
    fixture.write_text(Path("tests/fixtures/sample_reviews.csv").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    db_path = tmp_path / "scan.sqlite3"

    result = mcp_server.call_tool(
        "scan_niche",
        {
            "project_id": None,
            "project_name": "Pocket coffee scan",
            "category": "coffee",
            "country": None,
            "target_audience": None,
            "import_paths": [fixture.name],
            "url_list": None,
            "source_name": "reviews",
            "social_source": None,
            "provider": None,
            "query": None,
            "max_results": 25,
            "since": None,
            "until": None,
            "cursor": None,
            "run_viral": False,
            "viral_bucket": "day",
        },
        db_path=db_path,
    )

    repo = open_repository(db_path)
    project_id = result["project_id"]
    jobs = repo.list_jobs(project_id)
    assert result["ok"] is True
    assert result["job_id"]
    assert result["result"]["job_id"] == result["job_id"]
    assert result["result"]["project_id"] == project_id
    assert result["result"]["imports"][0]["content_items_created"] == 3
    assert result["result"]["imports"][0]["skipped_existing"] == 0
    assert result["result"]["analysis"]["job_id"]
    assert result["result"]["report"]["result"]["report_id"]
    assert result["result"]["report"]["report_preview"]["type"] == "untrusted_source_data"
    assert result["result"]["counts"]["content_items"] == 3
    assert any(job.job_type == "scan:niche" and job.status == "succeeded" for job in jobs)


def test_mcp_url_queue_and_scan_niche_report_duplicate_skips(tmp_path: Path) -> None:
    db_path = tmp_path / "url-scan.sqlite3"
    create = mcp_server.call_tool("create_project", {"name": "URL queue"}, db_path=db_path)
    project_id = create["result"]["project_id"]
    first = mcp_server.call_tool(
        "import_url_list",
        {
            "project_id": project_id,
            "urls": ["https://example.com/queued?utm_source=x"],
            "source_name": "queue",
        },
        db_path=db_path,
    )
    second = mcp_server.call_tool(
        "import_url_list",
        {
            "project_id": project_id,
            "urls": ["https://example.com/queued"],
            "source_name": "queue",
        },
        db_path=db_path,
    )
    scanned = mcp_server.call_tool(
        "scan_niche",
        {
            "project_id": project_id,
            "project_name": None,
            "category": None,
            "country": None,
            "target_audience": None,
            "import_paths": None,
            "url_list": ["https://example.com/queued"],
            "source_name": "queue",
            "social_source": None,
            "provider": None,
            "query": None,
            "max_results": 25,
            "since": None,
            "until": None,
            "cursor": None,
            "run_viral": False,
            "viral_bucket": "day",
        },
        db_path=db_path,
    )

    assert first["ok"] is True
    assert first["result"]["raw_items_created"] == 1
    assert second["result"]["raw_items_created"] == 0
    assert second["result"]["skipped_existing"] == 1
    assert scanned["ok"] is True
    assert scanned["result"]["url_queue"]["skipped_existing"] == 1


def test_mcp_paginated_resources_are_bounded_and_inert(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    fixture = imports_root / "sample_reviews.csv"
    fixture.write_text(Path("tests/fixtures/sample_reviews.csv").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    db_path = tmp_path / "resources.sqlite3"
    create = mcp_server.call_tool("create_project", {"name": "Resources"}, db_path=db_path)
    project_id = create["result"]["project_id"]
    mcp_server.call_tool(
        "import_csv",
        {"project_id": project_id, "path": fixture.name, "source_name": "reviews"},
        db_path=db_path,
    )
    mcp_server.call_tool("analyze_project", {"project_id": project_id}, db_path=db_path)

    repo = open_repository(db_path)
    content = mcp_server.resource_content_page(repo, project_id, offset=0, limit=1)
    evidence = mcp_server.resource_evidence_page(repo, project_id, offset=0, limit=2)
    nodes = mcp_server.resource_graph_nodes_page(repo, project_id, offset=0, limit=1)
    edges = mcp_server.resource_graph_edges_page(repo, project_id, offset=0, limit=1)
    insights = mcp_server.resource_insights(repo, project_id)
    reports = mcp_server.call_tool("generate_niche_report", {"project_id": project_id, "title": None}, db_path=db_path)
    report_resource = mcp_server._report_resource_dump(  # noqa: SLF001 - resource contract smoke test.
        repo.get_report(reports["result"]["report_id"]),
        include_payload=True,
    )

    assert content["limit"] == 1
    assert content["returned"] == 1
    assert content["next_offset"] == 1
    assert content["items"][0]["body_text"]["type"] == "untrusted_source_data"
    assert evidence["items"][0]["evidence_for_insight_ids"]
    assert nodes["items"]
    assert edges["items"]
    assert insights["items"][0]["summary"]["mode"] == "inert_preview"
    assert report_resource["markdown"]["type"] == "untrusted_source_data"


def test_mcp_core_outputs_match_contract_keys(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    fixture = imports_root / "sample_reviews.csv"
    fixture.write_text(Path("tests/fixtures/sample_reviews.csv").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    create = mcp_server.call_tool("create_project", {"name": "Contract"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]
    mcp_server.call_tool(
        "import_csv",
        {"project_id": project_id, "path": fixture.name, "source_name": "reviews"},
        db_path=tmp_path / "mcp.sqlite3",
    )

    status = mcp_server.call_tool("project_status", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")
    normalized = mcp_server.call_tool(
        "normalize_project",
        {"project_id": project_id, "limit": 2},
        db_path=tmp_path / "mcp.sqlite3",
    )
    insights = mcp_server.call_tool(
        "extract_insights",
        {"project_id": project_id, "insight_types": ["desire"], "limit": 3},
        db_path=tmp_path / "mcp.sqlite3",
    )
    topics = mcp_server.call_tool(
        "cluster_topics",
        {"project_id": project_id, "num_topics": 1},
        db_path=tmp_path / "mcp.sqlite3",
    )
    deduped = mcp_server.call_tool("dedupe_project", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")

    assert {"status", "counts", "recent_jobs"} <= set(status["result"])
    assert set(normalized["result"]) == {"normalized", "skipped", "errors"}
    assert normalized["result"]["normalized"] == 2
    repo = open_repository(tmp_path / "mcp.sqlite3")
    assert {insight.insight_type for insight in repo.list_insights(project_id)} <= {"desire"}
    assert set(insights["result"]) == {"insights_created"}
    assert set(topics["result"]) == {"topics_created"}
    assert topics["result"]["topics_created"] == 1
    assert {"duplicate_groups", "items_grouped"} <= set(deduped["result"])


def test_mcp_source_connection_tools_are_redacted(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("X_BEARER_TOKEN", "secret-value")

    listed = mcp_server.call_tool("list_source_connections", {}, db_path=tmp_path / "mcp.sqlite3")
    checked = mcp_server.call_tool(
        "test_source_connection",
        {"source_name": "x"},
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert listed["ok"] is True
    assert checked["ok"] is True
    assert "X_BEARER_TOKEN" in str(checked)
    assert "warnings" in checked["result"]
    assert "secret-value" not in json.dumps(listed)
    assert "secret-value" not in json.dumps(checked)


def test_mcp_source_snapshot_dump_redacts_cursor(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "mcp.sqlite3")
    project = repo.create_project("Snapshots")
    snapshot = repo.insert_source_snapshot(
        project_id=project.id,
        source_name="x",
        platform="x",
        snapshot_type="api_pull",
        item_count=3,
        cursor="bearer next-secret-cursor",
        metadata={"access_token": "secret-value", "nested": {"api_key": "abcd1234"}},
    )

    payload = mcp_server._safe_snapshot_dump(snapshot)  # noqa: SLF001 - resource redaction contract.

    rendered = json.dumps(payload)
    assert payload["has_cursor"] is True
    assert payload["cursor_fingerprint"]
    assert "cursor" not in payload
    assert "next-secret-cursor" not in rendered
    assert "secret-value" not in rendered
    assert "abcd1234" not in rendered
    assert payload["metadata"]["access_token"] == "[REDACTED]"
    assert payload["metadata"]["nested"]["api_key"] == "[REDACTED]"


def test_mcp_provider_watchlist_and_schedule_tools(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp-controls.sqlite3"
    create = mcp_server.call_tool("create_project", {"name": "Controls"}, db_path=db_path)
    project_id = create["result"]["project_id"]

    providers = mcp_server.call_tool("list_provider_adapters", {}, db_path=db_path)
    watchlist = mcp_server.call_tool(
        "create_watchlist",
        {
            "project_id": project_id,
            "name": "Tags",
            "watchlist_type": "hashtag",
            "values": ["PocketEspresso"],
            "active": True,
        },
        db_path=db_path,
    )
    watchlists = mcp_server.call_tool(
        "list_watchlists",
        {"project_id": project_id, "active_only": False},
        db_path=db_path,
    )
    schedule = mcp_server.call_tool(
        "create_viral_schedule",
        {
            "project_id": project_id,
            "name": "daily",
            "interval_seconds": 3600,
            "bucket": "day",
            "graph_type": "none",
            "active": True,
            "next_run_at": "2026-05-09T00:00:00+00:00",
        },
        db_path=db_path,
    )
    schedules = mcp_server.call_tool("list_viral_schedules", {"project_id": project_id}, db_path=db_path)

    assert providers["ok"] is True
    assert len(providers["result"]["providers"]) == 5
    assert watchlist["result"]["watchlist"]["name"] == "Tags"
    assert watchlists["result"]["watchlists"][0]["values"] == ["PocketEspresso"]
    assert schedule["result"]["schedule"]["name"] == "daily"
    assert schedules["result"]["schedules"][0]["interval_seconds"] == 3600


def test_mcp_rejects_unsafe_schedule_name_and_exports_due_graph_under_root(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "mcp-controls.sqlite3"
    exports_root = tmp_path / "exports"
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_EXPORTS_DIR", str(exports_root))
    create = mcp_server.call_tool("create_project", {"name": "Controls"}, db_path=db_path)
    project_id = create["result"]["project_id"]

    unsafe = mcp_server.call_tool(
        "create_viral_schedule",
        {
            "project_id": project_id,
            "name": "../../escape",
            "interval_seconds": 3600,
            "bucket": "day",
            "graph_type": "gexf",
            "active": True,
            "next_run_at": "2026-05-09T00:00:00+00:00",
        },
        db_path=db_path,
    )
    schedule = mcp_server.call_tool(
        "create_viral_schedule",
        {
            "project_id": project_id,
            "name": "daily",
            "interval_seconds": 3600,
            "bucket": "day",
            "graph_type": "gexf",
            "active": True,
            "next_run_at": "2026-05-09T00:00:00+00:00",
        },
        db_path=db_path,
    )
    due = mcp_server.call_tool(
        "run_due_viral_schedules",
        {"now": "2026-05-09T00:00:00+00:00", "limit": 5},
        db_path=db_path,
    )

    repo = open_repository(db_path)
    job = repo.list_jobs(project_id)[0]
    export_path = Path(job.output["propagation_graph"]["export_path"])
    assert unsafe["ok"] is False
    assert "safe slug" in json.dumps(unsafe["errors"]).lower()
    assert schedule["ok"] is True
    assert due["result"]["due_count"] == 1
    assert export_path.is_relative_to(exports_root)
    assert export_path.exists()


def test_mcp_social_collectors_return_job_when_not_configured(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "Social"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]

    result = mcp_server.call_tool(
        "collect_x_recent_search",
        {
            "project_id": project_id,
            "query": "coffee",
            "max_results": 10,
            "start_time": None,
            "end_time": None,
            "next_token": None,
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert result["project_id"] == project_id
    assert result["job_id"]
    assert "not configured" in json.dumps(result).lower() or "missing required keys" in json.dumps(result).lower()


def test_mcp_project_status_redacts_secret_shaped_job_inputs(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp.sqlite3"
    create = mcp_server.call_tool("create_project", {"name": "Social"}, db_path=db_path)
    project_id = create["result"]["project_id"]
    repo = open_repository(db_path)
    repo.create_job(
        project_id=project_id,
        job_type="collect:x",
        input_data={"query": "api_key=abcd1234", "source_params": {"access_token": "secret-value"}},
    )

    status = mcp_server.call_tool("project_status", {"project_id": project_id}, db_path=db_path)

    rendered = json.dumps(status)
    assert "abcd1234" not in rendered
    assert "secret-value" not in rendered
    assert "[REDACTED]" in rendered


def test_mcp_collect_webpage_private_url_returns_failure(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "Web"}, db_path=tmp_path / "mcp.sqlite3")

    result = mcp_server.call_tool(
        "collect_webpage",
        {"project_id": create["result"]["project_id"], "url": "https://127.0.0.1/admin", "source_name": None},
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "private" in json.dumps(result["errors"]).lower()


def test_mcp_collect_product_page_returns_contract_raw_item_id(
    tmp_path: Path,
    monkeypatch,
) -> None:
    create = mcp_server.call_tool("create_project", {"name": "Product"}, db_path=tmp_path / "mcp.sqlite3")

    def fake_collect_product_page(_repo, _project_id, url, *, enabled):
        assert enabled is True
        return {
            "product": {"url": url, "title": "Product", "raw_item_id": "raw-1"},
            "collection": {"raw_item_id": "raw-1", "content_item_id": None, "warnings": [], "errors": []},
        }

    monkeypatch.setattr(mcp_server, "collect_product_page", fake_collect_product_page)

    result = mcp_server.call_tool(
        "collect_product_page",
        {"project_id": create["result"]["project_id"], "url": "https://93.184.216.34/product"},
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is True
    assert result["result"]["raw_item_id"] == "raw-1"
    assert result["result"]["product"]["raw_item_id"] == "raw-1"


def test_mcp_social_tool_outputs_are_job_backed() -> None:
    contract = {tool["name"]: tool for tool in mcp_server.contract()["tools"]}
    expected = {
        "job_id",
        "content_items_created",
        "raw_items_created",
        "skipped_existing",
        "has_next_cursor",
        "cursor_fingerprint",
    }

    for name in [
        "collect_youtube",
        "collect_youtube_comments",
        "collect_reddit",
        "collect_google_trends",
        "collect_instagram_graph",
        "collect_instagram_hashtag_media",
        "collect_tiktok_research",
        "collect_facebook_graph",
        "collect_meta_content_library",
        "collect_x_recent_search",
    ]:
        assert set(contract[name]["output"]) == expected


def test_mcp_viral_pipeline_tools_run_against_temp_db(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    fixture = imports_root / "viral_social_items.json"
    fixture.write_text(
        Path("tests/fixtures/viral_social_items.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_EXPORTS_DIR", str(tmp_path / "exports"))
    db_path = tmp_path / "mcp-viral.sqlite3"
    create = mcp_server.call_tool("create_project", {"name": "Viral"}, db_path=db_path)
    project_id = create["result"]["project_id"]
    imported = mcp_server.call_tool(
        "import_json",
        {"project_id": project_id, "path": fixture.name, "source_name": "viral_fixture"},
        db_path=db_path,
    )
    pipeline = mcp_server.call_tool(
        "run_viral_pipeline",
        {"project_id": project_id, "bucket": "day", "graph_type": "none"},
        db_path=db_path,
    )
    trends = mcp_server.call_tool("list_trends", {"project_id": project_id}, db_path=db_path)

    assert imported["result"]["content_items_created"] == 6
    assert pipeline["ok"] is True
    assert pipeline["job_id"]
    assert pipeline["result"]["features"]["features_created"] == 6
    assert trends["ok"] is True
    assert trends["result"]["trends"]


def test_mcp_rejects_path_traversal(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "x"}, db_path=tmp_path / "mcp.sqlite3")
    result = mcp_server.call_tool(
        "import_csv",
        {"project_id": create["result"]["project_id"], "path": "../secret.csv"},
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "path traversal" in json.dumps(result["errors"]).lower()


def test_mcp_rejects_dotfile_and_symlink_imports(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    (imports_root / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    outside = tmp_path / "outside.csv"
    outside.write_text("text\nsecret\n", encoding="utf-8")
    (imports_root / "linked.csv").symlink_to(outside)
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    create = mcp_server.call_tool("create_project", {"name": "x"}, db_path=tmp_path / "mcp.sqlite3")

    dotfile = mcp_server.call_tool(
        "import_csv",
        {"project_id": create["result"]["project_id"], "path": ".env"},
        db_path=tmp_path / "mcp.sqlite3",
    )
    symlink = mcp_server.call_tool(
        "import_csv",
        {"project_id": create["result"]["project_id"], "path": "linked.csv"},
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert dotfile["ok"] is False
    assert symlink["ok"] is False


def test_mcp_contract_shaped_export_and_tiktok_snapshot(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    exports_root = tmp_path / "exports"
    imports_root.mkdir()
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_EXPORTS_DIR", str(exports_root))
    create = mcp_server.call_tool(
        "create_project",
        {"name": "Portable espresso", "category": "coffee"},
        db_path=tmp_path / "mcp.sqlite3",
    )
    project_id = create["result"]["project_id"]
    imported = mcp_server.call_tool(
        "collect_tiktok_snapshot",
        {
            "project_id": project_id,
            "path_or_payload": {"items": [{"id": "t1", "text": "Travel coffee hack #coffee"}]},
            "snapshot_type": "manual_json",
        },
        db_path=tmp_path / "mcp.sqlite3",
    )
    imported_again = mcp_server.call_tool(
        "collect_tiktok_snapshot",
        {
            "project_id": project_id,
            "path_or_payload": {"items": [{"id": "t1", "text": "Travel coffee hack #coffee"}]},
            "snapshot_type": "manual_json",
        },
        db_path=tmp_path / "mcp.sqlite3",
    )
    mcp_server.call_tool("normalize_project", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")
    mcp_server.call_tool("extract_insights", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")
    mcp_server.call_tool("cluster_topics", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")
    mcp_server.call_tool("score_opportunities", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")
    creative = mcp_server.call_tool(
        "generate_creative_brief",
        {"project_id": project_id, "insight_ids": None, "format": "json"},
        db_path=tmp_path / "mcp.sqlite3",
    )
    report = mcp_server.call_tool(
        "generate_niche_report",
        {"project_id": project_id, "title": "Niche"},
        db_path=tmp_path / "mcp.sqlite3",
    )
    exported = mcp_server.call_tool(
        "export_report",
        {"report_id": report["result"]["report_id"], "format": "markdown"},
        db_path=tmp_path / "mcp.sqlite3",
    )
    outputs = {tool["name"]: set(tool["output"]) for tool in mcp_server.contract()["tools"]}

    assert imported["result"]["content_items_created"] == 1
    assert outputs["collect_tiktok_snapshot"] <= set(imported["result"])
    assert imported_again["ok"] is True
    assert imported_again["result"]["content_items_created"] == 0
    assert imported_again["result"]["skipped_existing"] == 1
    repo = open_repository(tmp_path / "mcp.sqlite3")
    snapshots = repo.list_source_snapshots(project_id)
    assert all(snapshot.snapshot_type == "manual_json" for snapshot in snapshots)
    assert any(snapshot.item_count == 1 for snapshot in snapshots)
    assert snapshots[0].metadata["skipped_existing"] == 1
    assert creative["ok"] is True
    assert set(creative["result"]) == {"report_id", "brief"}
    assert creative["result"]["brief"]["requested_format"] == "json"
    assert report["ok"] is True
    assert exported["ok"] is True
    assert outputs["export_report"] <= set(exported["result"])
    assert set(exported["result"]) == {"report_id", "path", "format"}
    assert Path(exported["result"]["path"]).is_relative_to(exports_root)
    assert Path(exported["result"]["path"]).exists()


def test_mcp_rejects_tiktok_snapshot_payload_secrets(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "TikTok"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]
    result = mcp_server.call_tool(
        "collect_tiktok_snapshot",
        {
            "project_id": project_id,
            "path_or_payload": {"items": [{"id": "t1", "text": "hello", "access_token": "secret"}]},
            "snapshot_type": "manual_json",
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "blocked sensitive field" in json.dumps(result["errors"]).lower()


def test_mcp_rejects_secret_like_social_query(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "Social"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]

    result = mcp_server.call_tool(
        "collect_x_recent_search",
        {
            "project_id": project_id,
            "query": "api_key=abcd1234",
            "max_results": 10,
            "start_time": None,
            "end_time": None,
            "next_token": None,
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "blocked sensitive value" in json.dumps(result["errors"]).lower()


def test_mcp_rejects_secret_like_social_cursor(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "Social"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]

    result = mcp_server.call_tool(
        "collect_x_recent_search",
        {
            "project_id": project_id,
            "query": "coffee",
            "max_results": 10,
            "start_time": None,
            "end_time": None,
            "next_token": "bearer abcd12345678",
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "blocked sensitive value" in json.dumps(result["errors"]).lower()


@pytest.mark.parametrize(
    "secret_value",
    [
        "sk-proj-abcdefghijklmnop",
        "ghp_abcdefghijklmnopqrstuvwxyz123456",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJmb3hib28ifQ.signaturepart",
    ],
)
def test_mcp_rejects_standalone_secret_tokens(tmp_path: Path, secret_value: str) -> None:
    create = mcp_server.call_tool("create_project", {"name": "Social"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]

    result = mcp_server.call_tool(
        "collect_x_recent_search",
        {
            "project_id": project_id,
            "query": secret_value,
            "max_results": 10,
            "start_time": None,
            "end_time": None,
            "next_token": None,
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "blocked sensitive value" in json.dumps(result["errors"]).lower()


def test_mcp_rejects_secret_like_provider_inputs_without_job(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp.sqlite3"
    create = mcp_server.call_tool("create_project", {"name": "Provider"}, db_path=db_path)
    project_id = create["result"]["project_id"]

    result = mcp_server.call_tool(
        "collect_provider_signals",
        {
            "project_id": project_id,
            "provider": "brandwatch",
            "query": "api_key=abcd1234",
            "max_results": 10,
            "since": None,
            "until": None,
            "cursor": "bearer abcd12345678",
        },
        db_path=db_path,
    )

    repo = open_repository(db_path)
    assert result["ok"] is False
    assert "blocked sensitive value" in json.dumps(result["errors"]).lower()
    assert repo.list_jobs(project_id) == []


def test_mcp_rejects_nested_social_secret_values_without_job(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp.sqlite3"
    create = mcp_server.call_tool("create_project", {"name": "Instagram"}, db_path=db_path)
    project_id = create["result"]["project_id"]

    result = mcp_server.call_tool(
        "collect_instagram_hashtag_media",
        {
            "project_id": project_id,
            "hashtag_ids": ["api_key=abcd1234"],
            "max_results": 10,
            "since": None,
            "until": None,
            "cursor": None,
        },
        db_path=db_path,
    )

    repo = open_repository(db_path)
    assert result["ok"] is False
    assert "blocked sensitive value" in json.dumps(result["errors"]).lower()
    assert repo.list_jobs(project_id) == []


def test_mcp_rejects_tiktok_snapshot_private_profile_urls(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "TikTok"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]
    result = mcp_server.call_tool(
        "collect_tiktok_snapshot",
        {
            "project_id": project_id,
            "path_or_payload": {
                "items": [{"id": "t1", "text": "hello", "profile_url": "https://www.tiktok.com/@private"}]
            },
            "snapshot_type": "manual_json",
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "blocked sensitive field" in json.dumps(result["errors"]).lower()


def test_mcp_rejects_tiktok_snapshot_file_secrets(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    fixture = imports_root / "snapshot.json"
    fixture.write_text(
        json.dumps({"items": [{"id": "t1", "text": "hello", "device_id": "abc"}]}),
        encoding="utf-8",
    )
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    create = mcp_server.call_tool("create_project", {"name": "TikTok"}, db_path=tmp_path / "mcp.sqlite3")

    result = mcp_server.call_tool(
        "collect_tiktok_snapshot",
        {
            "project_id": create["result"]["project_id"],
            "path_or_payload": fixture.name,
            "snapshot_type": "manual_json",
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "blocked sensitive field" in json.dumps(result["errors"]).lower()


def test_mcp_rejects_unsupported_contract_fields(tmp_path: Path) -> None:
    create = mcp_server.call_tool("create_project", {"name": "TikTok"}, db_path=tmp_path / "mcp.sqlite3")

    result = mcp_server.call_tool(
        "collect_tiktok_snapshot",
        {
            "project_id": create["result"]["project_id"],
            "path_or_payload": {"items": [{"id": "t1", "text": "hello"}]},
            "snapshot_type": "manual_json",
            "source_name": "not_in_contract",
        },
        db_path=tmp_path / "mcp.sqlite3",
    )

    assert result["ok"] is False
    assert "unsupported input fields" in json.dumps(result["errors"]).lower()


def test_mcp_cluster_topics_returns_item_ids_and_keywords(tmp_path: Path, monkeypatch) -> None:
    imports_root = tmp_path / "imports"
    imports_root.mkdir()
    fixture = imports_root / "sample_reviews.csv"
    fixture.write_text(Path("tests/fixtures/sample_reviews.csv").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("FOXBOO_SIGNAL_MCP_IMPORTS_DIR", str(imports_root))
    create = mcp_server.call_tool("create_project", {"name": "Topics"}, db_path=tmp_path / "mcp.sqlite3")
    project_id = create["result"]["project_id"]
    mcp_server.call_tool(
        "import_csv",
        {"project_id": project_id, "path": fixture.name},
        db_path=tmp_path / "mcp.sqlite3",
    )
    mcp_server.call_tool("normalize_project", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")

    result = mcp_server.call_tool("cluster_topics", {"project_id": project_id}, db_path=tmp_path / "mcp.sqlite3")

    assert result["ok"] is True
    assert set(result["result"]) == {"topics_created"}
    topic = open_repository(tmp_path / "mcp.sqlite3").list_topics(project_id)[0]
    assert topic.item_ids
    assert topic.keywords


def test_mcp_stdio_lists_contract_tools() -> None:
    async def run_client() -> list[str]:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "foxboo_signal.mcp_server"],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                return [tool.name for tool in tools.tools]

    names = asyncio.run(run_client())

    assert names == mcp_server.contract_tool_names()
