"""Application settings loaded from environment variables (or defaults)."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DataSentinel API"
    app_version: str = "0.4.0"

    # Defaults to local SQLite for zero-setup development/testing.
    # Set DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/datasentinel for PostgreSQL.
    database_url: str = "sqlite:///./data/datasentinel.db"

    # Local directory where uploaded CSV files are stored (replaced/backed by MinIO in Phase 6).
    upload_dir: Path = Path("./data/uploads")

    # Redis broker & result backend for Celery workers (Phase 5).
    redis_url: str = "redis://localhost:6379/0"
    celery_beat_interval_seconds: int = 60


settings = Settings()
