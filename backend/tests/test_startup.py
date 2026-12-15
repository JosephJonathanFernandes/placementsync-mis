"""Application startup: the app must boot exactly as `uvicorn app.main:app` runs it.

The rest of the suite talks to ``TestClient(app)`` without a context manager,
which does **not** run startup/shutdown handlers. A missing import in the
startup path therefore passed every test while the real server refused to boot.
These tests run the lifespan for real.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_lifespan_starts_and_stops_cleanly():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["database"] == "connected"


def _capture_scheduling(monkeypatch):
    """Replace the real scheduler with a recorder so no job thread is started."""
    from app.services.scheduler_service import service as scheduler_service

    calls: list[tuple[int, int]] = []
    monkeypatch.setattr(scheduler_service.scheduler, "start", lambda: None)
    monkeypatch.setattr(
        scheduler_service.scheduler,
        "schedule_user",
        lambda user_id, interval_minutes=15: calls.append((user_id, interval_minutes)),
    )
    return scheduler_service, calls


def test_users_without_gmail_credentials_are_not_scheduled(client, monkeypatch):
    """Regression: every active user used to get a job that failed each interval."""
    scheduler_service, calls = _capture_scheduling(monkeypatch)

    scheduler_service.start_scheduler()

    assert calls == []


def test_connected_user_is_scheduled_with_their_interval(client, monkeypatch):
    from app.core.database import get_session_factory
    from app.core.security import encrypt
    from app.models.gmail_credentials import GmailCredential
    from app.models.user import User

    db = get_session_factory()()
    try:
        user = db.query(User).first()
        user.polling_enabled = True
        user.poll_interval_minutes = 30
        db.add(
            GmailCredential(
                user_id=user.id,
                email_address="office@college.edu",
                access_token_encrypted=encrypt("access-token"),
                refresh_token_encrypted=encrypt("refresh-token"),
                is_active=True,
            )
        )
        db.commit()
        user_id = user.id
    finally:
        db.close()

    scheduler_service, calls = _capture_scheduling(monkeypatch)

    scheduler_service.start_scheduler()

    assert calls == [(user_id, 30)]


def test_polling_disabled_user_is_not_scheduled(client, monkeypatch):
    from app.core.database import get_session_factory
    from app.core.security import encrypt
    from app.models.gmail_credentials import GmailCredential
    from app.models.user import User

    db = get_session_factory()()
    try:
        user = db.query(User).first()
        user.polling_enabled = False
        db.add(
            GmailCredential(
                user_id=user.id,
                email_address="office@college.edu",
                access_token_encrypted=encrypt("access-token"),
                refresh_token_encrypted=encrypt("refresh-token"),
                is_active=True,
            )
        )
        db.commit()
    finally:
        db.close()

    scheduler_service, calls = _capture_scheduling(monkeypatch)

    scheduler_service.start_scheduler()

    assert calls == []


def test_development_generates_an_ephemeral_secret_key(monkeypatch):
    """A fresh clone must boot without a hand-written SECRET_KEY."""
    from app.core import config

    monkeypatch.setattr(config.settings, "app_env", "development")
    monkeypatch.setattr(config.settings, "secret_key", "change-me-in-production")

    config.validate_settings()

    assert config.settings.secret_key not in config.INSECURE_SECRET_KEYS


def test_production_requires_an_explicit_secret_key(monkeypatch):
    from app.core import config

    monkeypatch.setattr(config.settings, "app_env", "production")
    monkeypatch.setattr(config.settings, "secret_key", "change-me-in-production")
    monkeypatch.setattr(config.settings, "google_client_id", "client-id")
    monkeypatch.setattr(config.settings, "google_client_secret", "client-secret")
    monkeypatch.setattr(config.settings, "debug", False)

    with pytest.raises(ValueError, match="SECRET_KEY"):
        config.validate_settings()
