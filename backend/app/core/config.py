from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "AgencyFlow AI API"
    app_env: str = "development"
    database_url: str = "sqlite:///./agencyflow_dev.db"
    cors_origins: str = "http://localhost:3000"
    webhook_secret: str = "dev_webhook_secret_change_me_in_production"
    n8n_webhook_url: str = "http://localhost:5678/webhook/lead-intake"
    n8n_send_email_webhook_url: str = "http://localhost:5678/webhook/send-approved-email"
    n8n_timeout_seconds: float = 4.0
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    gemini_timeout_seconds: float = 15.0
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    smtp_timeout_seconds: float = 10.0
    smtp_from: str = "hello@agencyflow.io"

    model_config = SettingsConfigDict(
        env_file=(".env", str(ROOT_ENV_FILE)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
