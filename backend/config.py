"""Application configuration for AnastoSense."""
from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings with safe local defaults."""

    app_name: str = "AnastoSense — Perioperative Anastomotic Surveillance CDSS"
    app_version: str = "1.0.0"
    env: str = os.getenv("ANASTOSENSE_ENV", "development")
    host: str = os.getenv("ANASTOSENSE_HOST", "127.0.0.1")
    port: int = int(os.getenv("ANASTOSENSE_PORT", "8000"))
    db_path: str = os.getenv("ANASTOSENSE_DB_PATH", str(BASE_DIR / "anastosense.db"))
    ml_seed: int = int(os.getenv("ANASTOSENSE_ML_SEED", "42"))
    simulator_interval_sec: float = float(os.getenv("ANASTOSENSE_SIMULATOR_INTERVAL_SEC", "3.0"))
    allowed_origins_raw: str = os.getenv(
        "ANASTOSENSE_ALLOWED_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000",
    )

    model_config = SettingsConfigDict(env_prefix="ANASTOSENSE_", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        origins = [origin.strip() for origin in self.allowed_origins_raw.split(",") if origin.strip()]
        render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
        if render_url and render_url not in origins:
            origins.append(render_url)
        return origins

    @property
    def research_dir(self) -> Path:
        return BASE_DIR / "research"

    @property
    def ml_dir(self) -> Path:
        return BASE_DIR / "ml"

    @property
    def iot_dir(self) -> Path:
        return BASE_DIR / "iot"

    @property
    def demo_dir(self) -> Path:
        return BASE_DIR / "demo"


settings = Settings()
