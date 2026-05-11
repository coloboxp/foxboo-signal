from __future__ import annotations

from pathlib import Path

from foxboo_signal.core.paths import FoxBooSignalPaths
import pytest
from pydantic import ValidationError

from foxboo_signal.core.settings import FoxBooSettings, load_settings


def test_settings_load_from_env_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("FOXBOO_SIGNAL_HOME", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                f"FOXBOO_SIGNAL_HOME={tmp_path / 'home'}",
                "FOXBOO_SIGNAL_LLM_PROVIDER=fake",
                "FOXBOO_SIGNAL_HTTP_TIMEOUT_SECONDS=7",
                "OMLX_MODEL=test-model",
            ]
        )
    )

    settings = load_settings(env_file=env_file)

    assert settings.home == tmp_path / "home"
    assert settings.llm_provider == "fake"
    assert settings.http_timeout_seconds == 7
    assert settings.omlx_model == "test-model"


def test_environment_overrides_home_config_toml(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    config_file = home / "config.toml"
    config_file.write_text(
        "\n".join(
            [
                "[settings]",
                "llm_provider = 'omlx_openai'",
                "omlx_model = 'toml-model'",
            ]
        )
    )
    monkeypatch.setenv("FOXBOO_SIGNAL_HOME", str(home))
    monkeypatch.setenv("OMLX_MODEL", "env-model")

    settings = load_settings(env_file=None)

    assert settings.llm_provider == "omlx_openai"
    assert settings.omlx_model == "env-model"


def test_generic_environment_variables_do_not_override_settings(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "os-home"))
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setenv("HTTP_TIMEOUT_SECONDS", "1")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    settings = load_settings(env_file=None)

    assert settings.home == tmp_path / "os-home" / ".foxboo-signal"
    assert settings.llm_provider == "omlx_openai"
    assert settings.http_timeout_seconds == 30
    assert settings.log_level == "INFO"


def test_remote_llm_url_requires_explicit_allow_flag() -> None:
    with pytest.raises(ValidationError):
        FoxBooSettings(omlx_openai_base_url="https://llm.example.com/v1")

    settings = FoxBooSettings(
        omlx_openai_base_url="https://llm.example.com/v1",
        allow_remote_llm=True,
    )

    assert settings.allow_remote_llm is True


def test_paths_helper_creates_runtime_dirs(tmp_path: Path) -> None:
    paths = FoxBooSignalPaths.from_home(tmp_path / "runtime").ensure_dirs()

    assert paths.home.exists()
    assert paths.data_dir.exists()
    assert paths.logs_dir.exists()
    assert paths.imports_dir.exists()
    assert paths.exports_dir.exists()
