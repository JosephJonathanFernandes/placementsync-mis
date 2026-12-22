"""Pytest configuration: isolated SQLite database for the test suite."""

import os

# Point the application at a test database before any application module is
# imported, so pydantic-settings and SQLAlchemy pick it up.
os.environ["DATABASE_URL"] = "sqlite:///./.test_placement_sync.db"
os.environ["EXCEL_FILE_PATH"] = "./.test_placement_register.xlsx"
os.environ["LOG_FILE"] = "./.test_placement_sync.log"
os.environ["GOOGLE_CLIENT_ID"] = "test-client-id.apps.googleusercontent.com"
os.environ["GOOGLE_CLIENT_SECRET"] = "test-client-secret"
os.environ["GOOGLE_REDIRECT_URI"] = "http://localhost:8000/api/auth/gmail/callback"
os.environ["FRONTEND_URL"] = "http://localhost:5173"
os.environ["SECRET_KEY"] = "test-secret-key-do-not-use-in-production"
os.environ["APP_ENV"] = "testing"
os.environ["DEBUG"] = "false"

from app.core.database import Base, get_engine, reset_engine  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth_service.service import hash_password  # noqa: E402

_TABLES = [
    "notifications",
    "offer_letters",
    "student_placement_records",
    "drive_applications",
    "drive_stages",
    "placement_drives",
    "communication_logs",
    "email_templates",
    "sms_templates",
    "whatsapp_templates",
    "student_eligibility",
    "alumni_tracking",
    "higher_studies_tracking",
    "entrepreneurship_tracking",
    "government_job_tracking",
    "student_users",
    "audit_logs",
    "placement_policies",
    "placement_records",
    "extraction_results",
    "emails",
    "students",
    "companies",
    "users",
    "gmail_credentials",
]


@pytest.fixture(scope="session", autouse=True)
def bootstrap_database():
    reset_engine()
    db_file = ".test_placement_sync.db"
    if os.path.exists(db_file):
        os.remove(db_file)
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    yield
    reset_engine()
    if os.path.exists(db_file):
        os.remove(db_file)


@pytest.fixture
def clean_db():
    """Drop all rows from every table before and after each test."""
    from sqlalchemy import text

    engine = get_engine()
    with engine.begin() as conn:
        for table in _TABLES:
            conn.execute(text(f"DELETE FROM {table}"))
        conn.commit()
    yield
    engine = get_engine()
    with engine.begin() as conn:
        for table in _TABLES:
            conn.execute(text(f"DELETE FROM {table}"))
        conn.commit()


@pytest.fixture
def client(clean_db):
    """Return a TestClient with an authenticated admin user."""
    from app.core.database import get_session_factory

    # Create a test admin user
    session_factory = get_session_factory()
    db = session_factory()
    try:
        user = User(
            username="testuser",
            email="test@test.com",
            password_hash=hash_password("testpass"),
            role="admin",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id
        username = user.username
    finally:
        db.close()

    # Login to get a token
    login_resp = TestClient(app).post(
        "/api/auth/login",
        json={"username": username, "password": "testpass"},
    )
    token = login_resp.json()["access_token"]

    # Create a client with the auth header
    c = TestClient(app)
    c.headers.update({"Authorization": f"Bearer {token}"})
    return c


@pytest.fixture
def client_no_auth():
    """Return a TestClient without authentication (for testing 401 responses)."""
    return TestClient(app)


@pytest.fixture
def student_client(client):
    """Return a verified student client plus the officer client used to verify it."""
    register = client.post(
        "/api/auth/student/register",
        json={
            "email": "asha@college.edu",
            "password": "studentpass",
            "name": "Asha Rao",
            "roll_number": "1RV21CS001",
            "branch": "CSE",
            "academic_year": "2024-25",
            "cgpa": "8.7",
        },
    )
    assert register.status_code == 201, register.text

    login = client.post(
        "/api/auth/student/login",
        json={"email": "asha@college.edu", "password": "studentpass"},
    )
    assert login.status_code == 200, login.text

    student = TestClient(app)
    student.headers.update(
        {"Authorization": f"Bearer {login.json()['access_token']}"}
    )

    verify = client.post(
        f"/api/verification/students/{register.json()['id']}/verify"
    )
    assert verify.status_code == 200, verify.text
    return student
