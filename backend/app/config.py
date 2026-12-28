"""Settings from environment variables and the project's .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_ignore_empty=True, extra="ignore")

    database_url: str = f"sqlite:///{(ROOT / 'data' / 'app.db').as_posix()}"
    # Public address of the app: used in email links, host checks and cookie security.
    app_url: str = "http://127.0.0.1:8000"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    alert_from: str = ""
    check_interval_minutes: int = 60
    request_delay_seconds: float = 2.0
    run_scheduler: bool = True
    allow_registration: bool = True
    allow_private_urls: bool = False  # never enable on a shared server
    max_products_per_user: int = 50

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_password and (self.alert_from or self.smtp_user))


@lru_cache
def get_settings() -> Settings:
    return Settings()
