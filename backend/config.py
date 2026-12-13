
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    app_name: str = "AutoMIS Copilot"
    app_version: str = "2.0.0"
    app_env: str = "development"

    database_url: str = (
        f"sqlite:///{(PROJECT_ROOT / 'automis.db').as_posix()}"
    )

    secret_key: str | None = None
    access_token_expire_minutes: int = 30

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    max_upload_bytes: int = 200 * 1024 * 1024
    session_ttl_hours: int = 24

    model_config = SettingsConfigDict(
        extra="ignore",
        case_sensitive=False,
    )


settings = Settings()
