"""SQLite connection and migration helpers."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from foxboo_signal.core.settings import FoxBooSettings, load_settings

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = ROOT / "schemas" / "schema.sql"


def default_db_path(settings: FoxBooSettings | None = None) -> Path:
    runtime_settings = settings or load_settings()
    return runtime_settings.paths.data_dir / "foxboo-signal.sqlite3"


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path).expanduser() if db_path else default_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def init_db(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA_PATH.read_text())
    connection.commit()
