"""Persistent notifications, inbox scoping and deadline reminders (Phase 26)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_session_factory
from app.main import app
from app.models.notification import Notification
from app.services.notification_service.store import create_notification


def _second_officer(client) -> TestClient:
    created = client.post(
        "/api/auth/register",
        json={
            "username": "officer2",
            "email": "officer2@college.edu",
            "password": "officerpass",
            "role": "placement_officer",
        },
    )
    assert created.status_code == 201, created.text
    login = client.post(
        "/api/auth/login",
        json={"username": "officer2", "password": "officerpass"},
    )
    assert login.status_code == 200, login.text
    officer = TestClient(app)
    officer.headers.update(
        {"Authorization": f"Bearer {login.json()['access_token']}"}
    )
    return officer


def _notifications(caller, **params) -> list[dict]:
    response = caller.get("/api/notifications", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _events(caller, event_type: str, **params) -> list[dict]:
    return [
        row
        for row in _notifications(caller, **params)
        if row["event_type"] == event_type
    ]


def _submit(student_client, company="Acme Corp", role="SDE", package="8 LPA"):
    response = student_client.post(
        "/api/student/submissions",
        json={
            "company_name": company,
            "job_role": role,
            "package": package,
            "status": "Selected",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _as_of_param(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_submission_creates_persistent_staff_inbox_and_respects_scoping(
    client, student_client
):
    officer = _second_officer(client)
    record = _submit(student_client)

    for caller in (client, officer):
        rows = _events(caller, "new_submission")
        assert len(rows) == 1
        row = rows[0]
        assert row["audience"] == "staff"
        assert row["category"] == "verification"
        assert row["link"] == "/verification"
        assert "Asha Rao" in row["message"]
        assert "Acme Corp" in row["message"]
        assert row["is_read"] is False

    admin_rows = _notifications(client)
    assert client.get("/api/notifications/unread-count").json() == {
        "unread": len(admin_rows)
    }
    unread_before = client.get("/api/notifications/unread-count").json()["unread"]

    # Marking one read is idempotent and updates the counter.
    notification_id = _events(client, "new_submission")[0]["id"]
    read = client.post(f"/api/notifications/{notification_id}/read")
    assert read.status_code == 200, read.text
    assert read.json()["is_read"] is True
    assert read.json()["read_at"] is not None
    assert (
        client.get("/api/notifications/unread-count").json()["unread"]
        == unread_before - 1
    )

    # The student has their own welcome notification and cannot touch staff rows.
    student_events = {row["event_type"] for row in _notifications(student_client)}
    assert "student_verified" in student_events
    assert "new_submission" not in student_events
    forbidden = student_client.post(f"/api/notifications/{notification_id}/read")
    assert forbidden.status_code == 404

    # A second officer has an independent copy, still unread.
    officer_rows = _events(officer, "new_submission")
    assert len(officer_rows) == 1
    assert officer_rows[0]["is_read"] is False
    assert officer_rows[0]["id"] != notification_id

    # The submission is still pending - notifications never bypass verification.
    assert record["approval_status"] == "pending"


def test_approval_rejection_and_student_response_are_durable(client, student_client):
    officer = _second_officer(client)
    record = _submit(student_client, "Acme Corp", "SDE", "8 LPA")

    approved = client.post(f"/api/verification/submissions/{record['id']}/approve")
    assert approved.status_code == 200, approved.text

    # The approving officer is not notified about their own action, but the
    # other officer and the student both are.
    admin_approvals = _events(client, "submission_approved")
    assert admin_approvals == []
    officer_approvals = _events(officer, "submission_approved")
    assert len(officer_approvals) == 1
    assert "Asha Rao" in officer_approvals[0]["message"]

    student_approvals = _events(student_client, "submission_approved")
    assert len(student_approvals) == 1
    approval = student_approvals[0]
    assert approval["audience"] == "student"
    assert approval["category"] == "verification"
    assert "Acme Corp" in approval["title"]
    assert "official placement register" in approval["message"]

    # Another officer cannot mark the student's notification read.
    assert (
        officer.post(f"/api/notifications/{approval['id']}/read").status_code
        == 404
    )

    student_read = student_client.post(f"/api/notifications/{approval['id']}/read")
    assert student_read.status_code == 200
    assert student_read.json()["is_read"] is True

    # Accepting the offer notifies both officers.
    accepted = student_client.post(
        f"/api/student/offers/{record['id']}/respond",
        json={"offer_status": "accepted", "note": "Happy to join"},
    )
    assert accepted.status_code == 200, accepted.text
    for caller in (client, officer):
        responses = _events(caller, "student_offer_response")
        assert len(responses) == 1
        assert "accepted" in responses[0]["title"].lower()
        assert "Happy to join" in responses[0]["message"]

    # Rejecting a later submission delivers the reason to the student.
    second = _submit(student_client, "Beta Ltd", "Analyst", "6 LPA")
    rejected = client.post(
        f"/api/verification/submissions/{second['id']}/reject",
        params={"reason": "Company confirmation pending"},
    )
    assert rejected.status_code == 200, rejected.text
    student_rejections = _events(student_client, "submission_rejected")
    assert len(student_rejections) == 1
    assert "Company confirmation pending" in student_rejections[0]["message"]
    assert student_rejections[0]["severity"] == "warning"
    assert len(_events(officer, "submission_rejected")) == 1

    # Read-all only affects the caller's own inbox.
    before_officer = _notifications(officer, unread_only=True)
    marked = student_client.post("/api/notifications/read-all")
    assert marked.status_code == 200
    assert marked.json()["updated"] >= 2
    assert student_client.get("/api/notifications/unread-count").json() == {
        "unread": 0
    }
    assert all(row["is_read"] for row in _notifications(student_client))
    assert len(_notifications(officer, unread_only=True)) == len(before_officer)


def test_offer_deadline_reminders_are_banded_and_idempotent(client, student_client):
    officer = _second_officer(client)
    record = _submit(student_client, "Acme Corp", "SDE", "8 LPA")
    assert (
        client.post(f"/api/verification/submissions/{record['id']}/approve")
        .status_code
        == 200
    )

    deadline = datetime(2026, 1, 17, 9, 0, tzinfo=timezone.utc)
    patched = client.patch(
        f"/api/records/{record['id']}/offer-status",
        json={"offer_status": "offered", "offer_deadline": deadline.isoformat()},
    )
    assert patched.status_code == 200, patched.text

    def run(as_of: datetime) -> dict:
        response = client.post(
            "/api/notifications/reminders/run",
            params={"as_of": _as_of_param(as_of)},
        )
        assert response.status_code == 200, response.text
        return response.json()

    # Ten days out is outside the look-ahead window.
    early = run(deadline - timedelta(days=10))
    assert early["created"] == 0

    # Exactly seven days: admin + second officer + Asha (1 staff copy each).
    seven = run(deadline - timedelta(days=7))
    assert seven["offer_reminders"] == 3
    assert seven["staff_notifications"] == 2
    assert seven["student_notifications"] == 1

    # Re-running the same band creates nothing.
    assert run(deadline - timedelta(days=7))["created"] == 0

    for caller in (client, officer):
        reminders = _events(caller, "offer_deadline_reminder")
        assert len(reminders) == 1
        assert "Acme Corp" in reminders[0]["title"]
        assert "17 Jan 2026" in reminders[0]["message"]
        assert reminders[0]["link"] == "/offers"

    student_reminders = _events(student_client, "offer_deadline_reminder")
    assert len(student_reminders) == 1
    assert student_reminders[0]["audience"] == "student"
    assert "Accept or decline" in student_reminders[0]["message"]

    # Closer deadlines produce one new reminder per band, never duplicates.
    assert run(deadline - timedelta(days=3))["offer_reminders"] == 3
    assert run(deadline - timedelta(days=3))["created"] == 0
    assert run(deadline - timedelta(days=1))["offer_reminders"] == 3
    assert run(deadline)["offer_reminders"] == 3
    assert run(deadline + timedelta(days=1))["offer_reminders"] == 3
    assert run(deadline + timedelta(days=1))["created"] == 0

    bands = {
        row["title"].split(":")[0]
        for row in _events(student_client, "offer_deadline_reminder")
    }
    assert bands == {
        "Offer deadline due in 7 days",
        "Offer deadline due in 3 days",
        "Offer deadline due tomorrow",
        "Offer deadline due today",
        "Offer deadline overdue",
    }
    overdue = _events(student_client, "offer_deadline_reminder")[0]
    assert overdue["severity"] == "warning"

    # Once the student accepts, no later band reminds anyone about this offer.
    accepted = student_client.post(
        f"/api/student/offers/{record['id']}/respond",
        json={"offer_status": "accepted"},
    )
    assert accepted.status_code == 200, accepted.text
    assert run(deadline + timedelta(days=2))["offer_reminders"] == 0


def test_drive_reminders_reach_only_eligible_students_who_have_not_applied(
    client, student_client
):
    now = datetime.now(timezone.utc)
    deadline = now + timedelta(days=5)
    deadline_iso = deadline.isoformat()

    def create_drive(company: str, branches: str = "CSE") -> dict:
        response = client.post(
            "/api/drives",
            json={
                "company_name": company,
                "job_role": "SDE",
                "min_cgpa": "7.0",
                "eligible_branches": branches,
                "eligible_academic_years": "2024-25",
                "registration_end": deadline_iso,
                "job_type": "full_time",
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    open_drive = create_drive("Acme Corp")
    ineligible_drive = create_drive("Mech Works", "ME,CE")
    applied_drive = create_drive("Gamma Labs")

    # A second verified CSE student who has not applied anywhere.
    registered = client.post(
        "/api/auth/student/register",
        json={
            "email": "ravi@college.edu",
            "password": "studentpass",
            "name": "Ravi Kumar",
            "roll_number": "1RV21CS002",
            "branch": "CSE",
            "academic_year": "2024-25",
            "cgpa": "8.0",
        },
    )
    assert registered.status_code == 201, registered.text
    assert (
        client.post(f"/api/verification/students/{registered.json()['id']}/verify")
        .status_code
        == 200
    )
    login = client.post(
        "/api/auth/student/login",
        json={"email": "ravi@college.edu", "password": "studentpass"},
    )
    ravi = TestClient(app)
    ravi.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})

    applied = student_client.post(f"/api/drives/{applied_drive['id']}/apply")
    assert applied.status_code == 201, applied.text

    # Applying notified staff about the application; clear it from assertions.
    assert len(_events(client, "drive_application_received")) == 1

    first = client.post(
        "/api/notifications/reminders/run",
        params={"as_of": _as_of_param(now)},
    )
    assert first.status_code == 200, first.text
    summary = first.json()
    # Staff: one copy per drive (3). Students: Asha -> Acme (1), Ravi -> Acme + Gamma (2).
    assert summary["drive_reminders"] == 6
    assert summary["staff_notifications"] == 3
    assert summary["student_notifications"] == 3

    asha_reminders = _events(student_client, "drive_registration_reminder")
    assert [row["title"] for row in asha_reminders] == [
        "Drive registration due in 5 days: Acme Corp"
    ]
    assert "closes on" in asha_reminders[0]["message"]
    assert "Drive registration due in 5 days: Acme Corp" in asha_reminders[0]["title"]

    ravi_reminders = _events(ravi, "drive_registration_reminder")
    assert {row["title"].split(": ", 1)[1] for row in ravi_reminders} == {
        "Acme Corp",
        "Gamma Labs",
    }

    staff_reminders = _events(client, "drive_registration_reminder")
    assert {row["title"].split(": ", 1)[1] for row in staff_reminders} == {
        "Acme Corp",
        "Mech Works",
        "Gamma Labs",
    }

    # Re-running is a no-op.
    second = client.post(
        "/api/notifications/reminders/run",
        params={"as_of": _as_of_param(now)},
    )
    assert second.json()["created"] == 0

    # Once registration is overdue, staff are told but students are not spammed
    # with an application link that no longer works.
    overdue = client.post(
        "/api/notifications/reminders/run",
        params={"as_of": _as_of_param(deadline + timedelta(days=2))},
    )
    assert overdue.status_code == 200
    overdue_summary = overdue.json()
    assert overdue_summary["student_notifications"] == 0
    assert overdue_summary["staff_notifications"] == 3
    overdue_staff = [
        row
        for row in _events(client, "drive_registration_reminder")
        if "overdue" in row["title"]
    ]
    assert len(overdue_staff) == 3

    # The application record is unaffected by reminder runs.
    assert len(student_client.get("/api/drives/my/applications").json()) == 1
    assert ineligible_drive["id"] != open_drive["id"]


def test_notification_permissions_and_recipient_constraint(
    client, client_no_auth, student_client
):
    assert client_no_auth.get("/api/notifications").status_code == 401
    assert client_no_auth.get("/api/notifications/unread-count").status_code == 401
    assert (
        student_client.post("/api/notifications/reminders/run").status_code == 401
    )

    created = client.post(
        "/api/auth/register",
        json={
            "username": "viewer_inbox",
            "email": "viewer_inbox@college.edu",
            "password": "viewerpass",
            "role": "viewer",
        },
    )
    assert created.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"username": "viewer_inbox", "password": "viewerpass"},
    )
    viewer = TestClient(app)
    viewer.headers.update(
        {"Authorization": f"Bearer {login.json()['access_token']}"}
    )
    assert _notifications(viewer) == []
    assert viewer.get("/api/notifications/unread-count").json() == {"unread": 0}
    assert viewer.post("/api/notifications/reminders/run").status_code == 403

    # The model helper refuses ambiguous rows; the DB constraint backs it up.
    db = get_session_factory()()
    try:
        with pytest.raises(ValueError):
            create_notification(
                db,
                audience="staff",
                category="system",
                event_type="bad",
                title="No recipient",
                message="Missing recipient",
            )
        with pytest.raises(ValueError):
            create_notification(
                db,
                audience="staff",
                category="system",
                event_type="bad",
                title="Two recipients",
                message="Ambiguous recipient",
                recipient_user_id=1,
                recipient_student_id=1,
            )
        db.add(
            Notification(
                audience="staff",
                category="system",
                event_type="bad",
                title="No recipient",
                message="Constraint must reject this row",
            )
        )
        with pytest.raises(Exception):
            db.commit()
        db.rollback()
    finally:
        db.close()
