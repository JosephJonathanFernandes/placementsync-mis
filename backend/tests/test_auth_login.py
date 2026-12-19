"""Staff login accepts either username or email (Phase 25 follow-up).

The login form used to be an ``<input type="email">`` labelled "Email" while
the API only matched ``User.username``, so staff accounts whose username was
not an email address could not sign in through the UI. These tests pin the
backend half of the fix: both identifiers authenticate, email matching is
case-insensitive, and bad credentials/inactive accounts still fail.
"""

from app.core.database import get_session_factory
from app.main import app
from app.models.user import User
from app.services.auth_service.service import hash_password
from fastapi.testclient import TestClient


def _create_user(username: str, email: str, password: str = "testpass", is_active: bool = True) -> None:
    session_factory = get_session_factory()
    db = session_factory()
    try:
        db.add(
            User(
                username=username,
                email=email,
                password_hash=hash_password(password),
                role="placement_officer",
                is_active=is_active,
            )
        )
        db.commit()
    finally:
        db.close()


def test_login_accepts_username_or_email(clean_db):
    _create_user("priya.officer", "Priya.Officer@College.edu")
    anonymous = TestClient(app)

    by_username = anonymous.post(
        "/api/auth/login",
        json={"username": "priya.officer", "password": "testpass"},
    )
    assert by_username.status_code == 200, by_username.text
    assert by_username.json()["access_token"]
    assert anonymous.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {by_username.json()['access_token']}"},
    ).json()["username"] == "priya.officer"

    # Email works too, including different casing and surrounding whitespace.
    by_email = anonymous.post(
        "/api/auth/login",
        json={"username": "  priya.officer@college.edu ", "password": "testpass"},
    )
    assert by_email.status_code == 200, by_email.text
    assert by_email.json()["access_token"]

    wrong_password = anonymous.post(
        "/api/auth/login",
        json={"username": "priya.officer@college.edu", "password": "nope"},
    )
    assert wrong_password.status_code == 401

    unknown = anonymous.post(
        "/api/auth/login",
        json={"username": "nobody@college.edu", "password": "testpass"},
    )
    assert unknown.status_code == 401


def test_login_by_email_still_rejects_inactive_account(clean_db):
    _create_user("former.officer", "former.officer@college.edu", is_active=False)
    anonymous = TestClient(app)

    response = anonymous.post(
        "/api/auth/login",
        json={"username": "former.officer@college.edu", "password": "testpass"},
    )
    assert response.status_code == 401
    assert "inactive" in response.json()["detail"].lower()


def test_first_user_bootstraps_admin_then_registration_is_closed(clean_db):
    anonymous = TestClient(app)

    first = anonymous.post(
        "/api/auth/register",
        json={
            "username": "bootstrap.admin",
            "email": "bootstrap.admin@college.edu",
            "password": "BootPass123!",
            "role": "viewer",
        },
    )
    assert first.status_code == 201, first.text
    # The first account is forced to admin regardless of the requested role.
    assert first.json()["role"] == "admin"

    # Once a user exists, anonymous self-registration is refused.
    second = anonymous.post(
        "/api/auth/register",
        json={
            "username": "sneaky.viewer",
            "email": "sneaky.viewer@college.edu",
            "password": "SneakyPass123!",
            "role": "viewer",
        },
    )
    assert second.status_code == 401

    invalid = anonymous.post(
        "/api/auth/register",
        headers={"Authorization": "Bearer not-a-real-token"},
        json={
            "username": "sneaky.viewer",
            "email": "sneaky.viewer@college.edu",
            "password": "SneakyPass123!",
            "role": "viewer",
        },
    )
    assert invalid.status_code == 401


def test_only_admins_can_create_additional_accounts(clean_db):
    anonymous = TestClient(app)
    admin_reg = anonymous.post(
        "/api/auth/register",
        json={
            "username": "real.admin",
            "email": "real.admin@college.edu",
            "password": "AdminPass123!",
            "role": "admin",
        },
    )
    assert admin_reg.status_code == 201, admin_reg.text
    admin_token = anonymous.post(
        "/api/auth/login",
        json={"username": "real.admin", "password": "AdminPass123!"},
    ).json()["access_token"]

    created = anonymous.post(
        "/api/auth/register",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "username": "new.viewer",
            "email": "new.viewer@college.edu",
            "password": "ViewerPass123!",
            "role": "viewer",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "viewer"

    viewer_token = anonymous.post(
        "/api/auth/login",
        json={"username": "new.viewer", "password": "ViewerPass123!"},
    ).json()["access_token"]
    non_admin = anonymous.post(
        "/api/auth/register",
        headers={"Authorization": f"Bearer {viewer_token}"},
        json={
            "username": "another.viewer",
            "email": "another.viewer@college.edu",
            "password": "ViewerPass123!",
            "role": "viewer",
        },
    )
    assert non_admin.status_code == 403
    assert "admin" in non_admin.json()["detail"].lower()
