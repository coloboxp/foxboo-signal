from __future__ import annotations

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_root_env_example_exists_without_secret_values() -> None:
    env_example = ROOT / ".env.example"

    assert env_example.exists()
    text = env_example.read_text()
    for key in [
        "YOUTUBE_API_KEY",
        "REDDIT_CLIENT_SECRET",
        "TIKTOK_RESEARCH_CLIENT_SECRET",
        "META_GRAPH_ACCESS_TOKEN",
        "X_BEARER_TOKEN",
    ]:
        assert f"{key}=\n" in text


def test_social_source_registry_is_disabled_by_default() -> None:
    config = tomllib.loads((ROOT / "config/social_sources.example.toml").read_text())

    assert config["runtime"]["default_enabled"] is False
    assert config["library_verification"]["checked_at"] == "2026-05-09"
    assert config["priority"]["source_order"] == [
        "instagram",
        "tiktok",
        "facebook",
        "x",
        "youtube",
        "reddit",
        "google_trends",
    ]
    assert list(config["sources"]) == config["priority"]["source_order"]
    assert config["mcp"]["enabled"] is True
    assert "collect_youtube" in config["mcp"]["collector_tools"]
    assert "create_project" in config["mcp"]["core_tools_ready"]
    assert "instagram" in config["sources"]
    assert "facebook" in config["sources"]
    assert "meta_instagram" not in config["sources"]
    for source in config["sources"].values():
        assert source["enabled"] is False
        assert source["python_library"]
        assert source["python_import"]
        assert source["package_group"]
        assert source["env_keys"]
        assert source["blocked_inputs"]
        assert source["library_min_version"]
        assert source["verified_latest_version"]
        assert source["client_entrypoint"]
        assert source["api_surface"]
        assert source["self_setup_doc"]
        assert "auth_mode" in source
        assert "required_env_keys" in source
        assert "optional_env_keys" in source
        assert "credential_env_keys" in source
        assert "live_feature_keys" in source
        assert "default_parameters" in source
    assert config["sources"]["facebook"]["mcp_tools"] == ["collect_facebook_graph"]
    assert config["sources"]["facebook"]["guarded_mcp_tools"] == ["collect_meta_content_library"]


def test_social_source_registry_env_keys_are_documented() -> None:
    config = tomllib.loads((ROOT / "config/social_sources.example.toml").read_text())
    env_keys = _env_example_keys((ROOT / ".env.example").read_text())

    for source_name, source in config["sources"].items():
        for key in source["env_keys"]:
            assert key in env_keys, f"{source_name} env key {key} missing from .env.example"


def test_social_source_registry_captures_tiktok_resume_fields() -> None:
    config = tomllib.loads((ROOT / "config/social_sources.example.toml").read_text())
    tiktok = config["sources"]["tiktok"]

    assert tiktok["python_library"] == "httpx"
    assert tiktok["token_source"] == "client_access_token_from_tiktok_oauth_token_endpoint"
    assert tiktok["resume_fields"] == ["cursor", "search_id", "has_more"]
    for required_input in ["query", "max_count", "cursor", "search_id", "start_date", "end_date"]:
        assert required_input in tiktok["allowed_inputs"]


def test_social_source_library_versions_match_pyproject() -> None:
    config = tomllib.loads((ROOT / "config/social_sources.example.toml").read_text())
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    optional_dependencies = pyproject["project"]["optional-dependencies"]
    base_dependencies = pyproject["project"]["dependencies"]
    all_dependencies = base_dependencies + [
        dependency for group in optional_dependencies.values() for dependency in group
    ]
    floors = _dependency_floors(all_dependencies)

    for source in config["sources"].values():
        package = source["python_library"]
        assert floors[package] == source["library_min_version"]


def test_social_library_matrix_is_kept_with_registry() -> None:
    matrix = (ROOT / "docs/20_social_library_matrix.md").read_text()
    config = tomllib.loads((ROOT / "config/social_sources.example.toml").read_text())

    assert "Verified on 2026-05-09" in matrix
    for source_name, source in config["sources"].items():
        display = _source_display_name(source_name)
        assert display in matrix
        assert source["python_library"] in matrix
        assert source["client_entrypoint"] in matrix


def test_mcp_contract_has_machine_readable_safety_constraints() -> None:
    mcp_contract = json.loads((ROOT / "contracts/mcp_tools.json").read_text())
    constraints = mcp_contract["security_constraints"]

    assert constraints["paths"]["allow_absolute_paths"] is False
    assert constraints["paths"]["block_path_traversal"] is True
    assert constraints["urls"]["allowed_schemes"] == ["https"]
    assert constraints["urls"]["reject_private_networks"] is True
    assert constraints["urls"]["require_url_safety_validator"] is True
    assert constraints["secrets"]["never_accept_raw_secret_values_in_tool_input"] is True


def test_pyproject_has_m01_runtime_dependencies() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    base_dependencies = pyproject["project"]["dependencies"]
    optional_dependencies = pyproject["project"]["optional-dependencies"]

    for dependency in [
        "httpx>=0.28.1",
        "jsonschema>=4.26.0",
        "mcp>=1.27.0",
        "networkx>=3.6.1",
        "pydantic>=2.13.4",
        "python-dotenv>=1.2.2",
        "rich>=15.0.0",
        "typer>=0.25.1",
    ]:
        assert dependency in base_dependencies
    for group in ["dev", "config", "storage", "collectors", "analytics", "mcp", "dashboard", "media"]:
        assert group in optional_dependencies
    assert "google-api-python-client>=2.196.0" in optional_dependencies["collectors"]
    assert "facebook-business>=25.0.1" in optional_dependencies["collectors"]
    assert "praw>=7.8.1" in optional_dependencies["collectors"]
    assert "pytrends>=4.9.2" in optional_dependencies["collectors"]
    assert "tweepy>=4.16.0" in optional_dependencies["x"]


def _dependency_floors(dependencies: list[str]) -> dict[str, str]:
    floors = {}
    for dependency in dependencies:
        if ">=" not in dependency:
            continue
        name, version = dependency.split(">=", maxsplit=1)
        floors[name] = version
    return floors


def _env_example_keys(text: str) -> set[str]:
    keys = set()
    for line in text.splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _value = line.split("=", maxsplit=1)
        keys.add(key)
    return keys


def _source_display_name(source_name: str) -> str:
    return {
        "x": "Twitter/X",
        "tiktok": "TikTok",
        "youtube": "YouTube",
    }.get(source_name, source_name.replace("_", " ").title())
