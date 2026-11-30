"""Runtime configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    db_path: Path
    sample_data_dir: Path
    log_level: str
    stale_days: int
    closing_soon_days: int


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}") from exc


def _path_env(name: str, default: Path) -> Path:
    raw = os.getenv(name, "").strip()
    path = Path(raw) if raw else default
    return path if path.is_absolute() else PROJECT_ROOT / path


def get_settings() -> Settings:
    return Settings(
        db_path=_path_env("CRM_DB_PATH", PROJECT_ROOT / "data" / "crm.db"),
        sample_data_dir=_path_env("CRM_SAMPLE_DATA_DIR", PROJECT_ROOT / "data" / "sample"),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        stale_days=_int_env("STALE_OPPORTUNITY_DAYS", 14),
        closing_soon_days=_int_env("CLOSING_SOON_DAYS", 7),
    )
