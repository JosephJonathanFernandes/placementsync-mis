"""Application configuration loaded from environment variables."""

import logging
import secrets
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "PlacementSync"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "change-me-in-production"

    database_url: str = "sqlite:///./placement_sync.db"

    # Run pending Alembic migrations when the application starts. Disable when
    # several workers start at once and migrations are run separately.
    auto_migrate: bool = True

    excel_file_path: str = "./exports/placement_register.xlsx"

    academic_year: str = "2024-25"

    # Gmail OAuth (Phase 2)
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/auth/gmail/callback"
    frontend_url: str = "http://localhost:5173"

    # Optional LLM extraction provider (not required for core operation)
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    log_level: str = "INFO"
    log_file: str = "./logs/placement_sync.log"

    # SMTP Configuration (for sending emails)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True

    # Deadline reminder scanner (Phase 26). Times are local server time.
    reminders_enabled: bool = True
    reminder_hour: int = 8
    reminder_minute: int = 0

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


INSECURE_SECRET_KEYS = {"", "change-me-in-production"}


def validate_settings() -> None:
    """Validate configuration on startup and fail fast on anything unsafe.

    In development a missing SECRET_KEY is replaced with a random ephemeral
    value (tokens then stop working after a restart, which is acceptable
    locally). In production an explicit key is required — there is no fallback.
    """
    s = get_settings()
    issues: list[str] = []

    if s.app_env == "production":
        if s.secret_key in INSECURE_SECRET_KEYS:
            issues.append(
                "SECRET_KEY must be set to a secure value in production "
                "(generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\")"
            )
        if not s.google_client_id or not s.google_client_secret:
            issues.append("GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET required in production")
        if s.debug:
            issues.append("DEBUG must be False in production")
    elif s.secret_key in INSECURE_SECRET_KEYS:
        s.secret_key = secrets.token_urlsafe(48)
        logging.getLogger("placementsync").warning(
            "SECRET_KEY is not set; generated an ephemeral key for this run. "
            "Set SECRET_KEY in .env so sessions survive a restart."
        )

    if issues:
        raise ValueError("Configuration validation failed:\n" + "\n".join(f"  - {i}" for i in issues))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
