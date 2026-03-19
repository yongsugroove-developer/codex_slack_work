from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file="env.local", env_prefix="", extra="ignore")

    app_name: str = Field(default="Morning Mission", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_base_url: str = Field(default="http://localhost:8000", alias="APP_BASE_URL")
    app_database_path: str = Field(default="data/morning_mission.db", alias="APP_DATABASE_PATH")
    app_default_timezone: str = Field(default="Asia/Seoul", alias="APP_DEFAULT_TIMEZONE")

    google_client_id: str = Field(default="", alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(default="", alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(
        default="http://localhost:8000/auth/google/callback",
        alias="GOOGLE_REDIRECT_URI",
    )

    firebase_service_account_path: str = Field(default="", alias="FIREBASE_SERVICE_ACCOUNT_PATH")

    @property
    def database_path(self) -> Path:
        return Path(self.app_database_path)

    @property
    def firebase_credentials_path(self) -> Path | None:
        if not self.firebase_service_account_path.strip():
            return None
        return Path(self.firebase_service_account_path)


@lru_cache
def get_settings() -> Settings:
    return Settings()
