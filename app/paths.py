"""Filesystem locations used by the application."""

from __future__ import annotations

import os
from pathlib import Path

from app.constants import APP_ID, DATABASE_FILENAME

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"


def _xdg_directory(environment_variable: str, fallback: Path) -> Path:
    value = os.environ.get(environment_variable)
    return Path(value).expanduser() if value else fallback


DATA_DIR = _xdg_directory("XDG_DATA_HOME", Path.home() / ".local" / "share") / APP_ID
CACHE_DIR = _xdg_directory("XDG_CACHE_HOME", Path.home() / ".cache") / APP_ID
DATABASE_PATH = DATA_DIR / DATABASE_FILENAME


def ensure_runtime_directories() -> None:
    """Create private application directories when they are first needed."""
    DATA_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    CACHE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
