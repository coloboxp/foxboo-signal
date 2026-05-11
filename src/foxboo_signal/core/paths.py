"""Filesystem path helpers for the local FoxBoo Signal runtime."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FoxBooSignalPaths:
    """Resolved local directories used by the application runtime."""

    home: Path

    @classmethod
    def from_home(cls, home: str | Path) -> "FoxBooSignalPaths":
        return cls(Path(home).expanduser().resolve())

    @property
    def config_file(self) -> Path:
        return self.home / "config.toml"

    @property
    def data_dir(self) -> Path:
        return self.home / "data"

    @property
    def cache_dir(self) -> Path:
        return self.home / "cache"

    @property
    def logs_dir(self) -> Path:
        return self.home / "logs"

    @property
    def imports_dir(self) -> Path:
        return self.home / "imports"

    @property
    def exports_dir(self) -> Path:
        return self.home / "exports"

    def ensure_dirs(self) -> "FoxBooSignalPaths":
        """Create standard runtime directories and return the same path set."""
        for path in [
            self.home,
            self.data_dir,
            self.cache_dir,
            self.logs_dir,
            self.imports_dir,
            self.exports_dir,
        ]:
            path.mkdir(parents=True, exist_ok=True)
        return self
