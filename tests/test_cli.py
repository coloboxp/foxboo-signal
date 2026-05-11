from __future__ import annotations

import os
import json
import subprocess
import sys
from pathlib import Path

from typer.testing import CliRunner

from foxboo_signal import __version__
from foxboo_signal.cli import app

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def _pythonpath_env() -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", ""),
        "PYTHONIOENCODING": "utf-8",
    }
    env["PYTHONPATH"] = str(SRC)
    return env


def test_cli_version_option() -> None:
    result = CliRunner().invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_cli_version_command() -> None:
    result = CliRunner().invoke(app, ["version"])

    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_python_module_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "foxboo_signal", "--version"],
        cwd=ROOT,
        env=_pythonpath_env(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == __version__


def test_python_module_no_args_prints_help() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "foxboo_signal"],
        cwd=ROOT,
        env=_pythonpath_env(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0
    assert "Usage:" in result.stdout


def test_distribution_name_module_shim_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "foxboo-signal", "--version"],
        cwd=ROOT,
        env=_pythonpath_env(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == __version__


def test_distribution_name_module_shim_no_args_prints_help() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "foxboo-signal"],
        cwd=ROOT,
        env=_pythonpath_env(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0
    assert "Usage:" in result.stdout


def test_cli_mvp_workflow(tmp_path: Path) -> None:
    db_path = tmp_path / "cli.sqlite3"
    graph_path = tmp_path / "graph.gexf"
    report_path = tmp_path / "report.md"

    created = _run_module(
        [
            "project",
            "create",
            "Portable espresso",
            "--category",
            "coffee gear",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    assert created.returncode == 0
    project_id = json.loads(created.stdout)["project_id"]

    imported = _run_module(
        [
            "import",
            "csv",
            project_id,
            str(ROOT / "tests" / "fixtures" / "sample_reviews.csv"),
            "--source",
            "sample_reviews",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    analyzed = _run_module(
        ["analyze", project_id, "--graph-out", str(graph_path), "--db", str(db_path), "--json"],
    )
    reported = _run_module(
        ["report", "niche", project_id, "--out", str(report_path), "--db", str(db_path), "--json"],
    )

    assert imported.returncode == 0
    assert json.loads(imported.stdout)["content_items_created"] == 3
    assert analyzed.returncode == 0
    assert json.loads(analyzed.stdout)["result"]["insights"] >= 3
    assert graph_path.exists()
    assert reported.returncode == 0
    assert report_path.exists()


def test_cli_url_import_reports_duplicate_skips(tmp_path: Path) -> None:
    db_path = tmp_path / "cli-urls.sqlite3"
    created = _run_module(
        [
            "project",
            "create",
            "Queued URLs",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    assert created.returncode == 0
    project_id = json.loads(created.stdout)["project_id"]

    first = _run_module(
        [
            "import",
            "urls",
            project_id,
            "https://example.com/post?utm_source=x",
            "--source",
            "queue",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    second = _run_module(
        [
            "import",
            "urls",
            project_id,
            "https://example.com/post",
            "--source",
            "queue",
            "--db",
            str(db_path),
            "--json",
        ],
    )

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert json.loads(first.stdout)["raw_items_created"] == 1
    assert json.loads(second.stdout)["raw_items_created"] == 0
    assert json.loads(second.stdout)["skipped_existing"] == 1


def test_cli_scan_niche_command(tmp_path: Path) -> None:
    db_path = tmp_path / "scan.sqlite3"
    report_path = tmp_path / "scan-report.md"

    scanned = _run_module(
        [
            "scan",
            "niche",
            "--project-name",
            "Scan coffee",
            "--category",
            "coffee",
            "--import",
            str(ROOT / "tests" / "fixtures" / "sample_reviews.csv"),
            "--source",
            "sample_reviews",
            "--out",
            str(report_path),
            "--db",
            str(db_path),
            "--json",
        ],
    )

    assert scanned.returncode == 0, scanned.stderr
    payload = json.loads(scanned.stdout)
    assert payload["ok"] is True
    assert payload["job_id"]
    assert payload["result"]["imports"][0]["content_items_created"] == 3
    assert payload["result"]["analysis"]["job_id"]
    assert payload["result"]["report"]["report_preview"]["type"] == "untrusted_source_data"
    assert report_path.exists()


def test_cli_viral_workflow(tmp_path: Path) -> None:
    db_path = tmp_path / "cli-viral.sqlite3"
    graph_path = tmp_path / "viral.gexf"

    created = _run_module(
        [
            "project",
            "create",
            "Viral coffee",
            "--category",
            "coffee",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    assert created.returncode == 0
    project_id = json.loads(created.stdout)["project_id"]
    imported = _run_module(
        [
            "import",
            "json",
            project_id,
            str(ROOT / "tests" / "fixtures" / "viral_social_items.json"),
            "--source",
            "viral_fixture",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    provider_list = _run_module(["viral", "provider", "list", "--json"])
    watchlist = _run_module(
        [
            "viral",
            "watchlist",
            "create",
            project_id,
            "Priority tags",
            "--type",
            "hashtag",
            "--value",
            "PocketEspresso",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    schedule = _run_module(
        [
            "viral",
            "schedule",
            "create",
            project_id,
            "daily",
            "--interval-seconds",
            "3600",
            "--graph-type",
            "none",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    provider_collect = _run_module(
        [
            "viral",
            "provider",
            "collect",
            project_id,
            "brandwatch",
            "--query",
            "PocketEspresso",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    viral = _run_module(
        [
            "viral",
            "run",
            project_id,
            "--graph-out",
            str(graph_path),
            "--db",
            str(db_path),
            "--json",
        ],
    )

    assert imported.returncode == 0
    assert provider_list.returncode == 0, provider_list.stderr
    assert len(json.loads(provider_list.stdout)["providers"]) == 5
    assert watchlist.returncode == 0, watchlist.stderr
    assert json.loads(watchlist.stdout)["result"]["watchlist"]["values"] == ["PocketEspresso"]
    assert schedule.returncode == 0, schedule.stderr
    assert json.loads(schedule.stdout)["result"]["schedule"]["interval_seconds"] == 3600
    assert provider_collect.returncode == 0, provider_collect.stderr
    assert json.loads(provider_collect.stdout)["ok"] is False
    assert json.loads(provider_collect.stdout)["job_id"]
    assert viral.returncode == 0, viral.stderr
    payload = json.loads(viral.stdout)
    assert payload["job_id"]
    assert payload["result"]["features"]["features_created"] == 6
    assert payload["result"]["candidates"]["candidates_created"] >= 3
    assert payload["result"]["observations"]["observations_created"] >= 1
    assert payload["result"]["origins"]["origins_created"] >= 1
    assert payload["result"]["propagation_graph"]["nodes"] > 0
    assert payload["result"]["scores"]["scores_created"] >= 2
    assert payload["result"]["report"]["report_id"]
    assert graph_path.exists()


def _run_module(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "foxboo_signal", *args],
        cwd=ROOT,
        env=_pythonpath_env(),
        text=True,
        capture_output=True,
        check=False,
    )
