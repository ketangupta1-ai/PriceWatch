"""Settings read from environment variables and the project's .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    db_path: Path
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    alert_from: str = ""
    alert_to: str = ""
    check_interval_minutes: int = 60
    request_delay_seconds: float = 2.0

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and self.alert_to and (self.alert_from or self.smtp_user))


def load_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")

    def env(name: str, default: str = "") -> str:
        return os.environ.get(name, "").strip() or default

    return Settings(
        db_path=Path(env("DB_PATH", str(PROJECT_ROOT / "data" / "prices.db"))),
        smtp_host=env("SMTP_HOST"),
        smtp_port=int(env("SMTP_PORT", "587")),
        smtp_user=env("SMTP_USER"),
        smtp_password=env("SMTP_PASSWORD"),
        alert_from=env("ALERT_FROM"),
        alert_to=env("ALERT_TO"),
        check_interval_minutes=max(1, int(env("CHECK_INTERVAL_MINUTES", "60"))),
        request_delay_seconds=max(0.0, float(env("REQUEST_DELAY_SECONDS", "2"))),
    )
