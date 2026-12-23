"""Phase 27 enhancements: record corrections, drive lifecycle, inbox controls."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.core.database import get_session_factory
from app.main import app
from app.models.audit_log import AuditLog


def _viewer(client) -> TestClient:
    created = client.post(
        "/api/auth/register",
        json={
            "username": "viewer27",
            "email": "viewer27@college.edu",
            "password": "viewerpass",
            "role": "viewer",
        },
    )
    assert created.status_code == 201, created.text
    login = client.post(
        "/api/auth/login",
        json={"username": "viewer27", "password": "viewerpass"},
    )
    assert login.status_code == 200, login.text
    viewer = TestClient(app)
    viewer.headers.update(
        {"Authorization": f"Bearer {login.json()['access_token']}"}
    )
    return viewer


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


def _approved_record(client, student_client, company="Acme Corp", role="SDE", package="8 LPA"):
    record = _submit(student_client, company, role, package)
    approved = client.post(f"/api/verification/submissions/{record['id']}/approve")
    assert approved.status_code == 200, approved.text
    return record


def _notifications(caller, **params) -> list[dict]:
    response = caller.get("/api/notifications", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _drive_payload(**overrides) -> dict:
    payload = {
        "company_name": "Beta Ltd",
        "job_role": "Analyst",
        "min_cgpa": "7.0",
        "eligible_branches": "CSE,IT",
        "eligible_academic_years": "2024-25",
        "package_max": "9",
        "job_type": "full_time",
    }
    payload.update(overrides)
    return payload


def _audit_row(table_name: str, action: str, record_id: int | None = None) -> AuditLog:
    db = get_session_factory()()
    try:
        query = db.query(AuditLog).filter(
            AuditLog.table_name == table_name,
            AuditLog.action == action,
        )
        if record_id is not None:
            query = query.filter(AuditLog.record_id == record_id)
        row = query.order_by(AuditLog.id.desc()).first()
        assert row is not None, f"missing audit row {table_name}/{action}"
        # Detach values we need before the session closes.
        db.expunge(row)
        return row
    finally:
        db.close()


def test_officer_corrects_record_with_audit_and_student_notification(
    client, student_client
):
    record = _approved_record(client, student_client)
    record_id = record["id"]
    student_before = _notifications(student_client)
    assert any(row["event_type"] == "submission_approved" for row in student_before)

    corrected = client.patch(
        f"/api/records/{record_id}",
        json={
            "job_role": "Senior SDE",
            "package": "12 LPA",
            "status": "Placed",
            "selection_date": "2026-02-01T00:00:00Z",
        },
    )
    assert corrected.status_code == 200, corrected.text
    body = corrected.json()
    assert body["job_role"] == "Senior SDE"
    assert body["package"] == "12 LPA"
    assert body["status"] == "Placed"
    assert body["selection_date"].startswith("2026-02-01")
    assert body["approval_status"] == "approved"

    fetched = client.get(f"/api/records/{record_id}").json()
    assert fetched["job_role"] == "Senior SDE"
    assert fetched["package"] == "12 LPA"

    listed = client.get("/api/audit", params={"table_name": "placement_records", "action": "correct"}).json()
    assert len(listed) == 1
    assert listed[0]["record_id"] == record_id
    assert listed[0]["changed_by"] == "testuser"

    row = _audit_row("placement_records", "correct", record_id)
    assert row.changed_by == "testuser"
    assert row.get_old_values() == {
        "job_role": "SDE",
        "package": "8 LPA",
        "status": "Selected",
        "selection_date": None,
    }
    assert row.get_new_values() == {
        "job_role": "Senior SDE",
        "package": "12 LPA",
        "status": "Placed",
        "selection_date": "2026-02-01T00:00:00+00:00",
    }
    assert client.get("/api/audit/verify").json()["valid"] is True

    corrected_notes = [
        note
        for note in _notifications(student_client)
        if note["event_type"] == "record_corrected"
    ]
    assert len(corrected_notes) == 1
    student_note = corrected_notes[0]
    assert student_note["audience"] == "student"
    assert student_note["is_read"] is False
    assert "Acme Corp" in student_note["title"]
    assert "Senior SDE" in student_note["message"]
    assert "12 LPA" in student_note["message"]
    assert "2026-02-01" in student_note["message"]
    assert student_note["link"] == "/student"

    # Re-sending identical values (including the same instant in UTC) is rejected
    # rather than writing an empty audit entry.
    same = client.patch(
        f"/api/records/{record_id}",
        json={
            "job_role": "Senior SDE",
            "package": "12 LPA",
            "status": "Placed",
            "selection_date": "2026-02-01T00:00:00Z",
        },
    )
    assert same.status_code == 400
    assert "no changes" in same.json()["detail"].lower()

    # Explicit null clears an optional field.
    cleared = client.patch(f"/api/records/{record_id}", json={"package": None})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["package"] is None
    clear_row = _audit_row("placement_records", "correct", record_id)
    assert clear_row.get_new_values() == {"package": None}
    assert clear_row.get_old_values() == {"package": "12 LPA"}

    # Blank status is rejected; approval-only or empty payloads are rejected.
    assert (
        client.patch(f"/api/records/{record_id}", json={"status": "   "}).status_code
        == 400
    )
    assert client.patch(f"/api/records/{record_id}", json={}).status_code == 400
    assert (
        client.patch(
            f"/api/records/{record_id}", json={"approval_status": "rejected"}
        ).status_code
        == 400
    )
    assert client.get(f"/api/records/{record_id}").json()["approval_status"] == "approved"


def test_record_correction_permissions_pending_guard_and_duplicate_role(
    client, client_no_auth, student_client
):
    first = _approved_record(client, student_client, "Acme Corp", "SDE", "8 LPA")
    second = _approved_record(client, student_client, "Acme Corp", "Analyst", "6 LPA")
    pending = _submit(student_client, "Gamma Labs", "Intern", "3 LPA")

    viewer = _viewer(client)
    assert (
        viewer.patch(f"/api/records/{first['id']}", json={"package": "10 LPA"}).status_code
        == 403
    )
    # A student JWT is not a staff credential, so staff-only routes reject it as 401.
    assert (
        student_client.patch(
            f"/api/records/{first['id']}", json={"package": "10 LPA"}
        ).status_code
        == 401
    )
    assert (
        client_no_auth.patch(
            f"/api/records/{first['id']}", json={"package": "10 LPA"}
        ).status_code
        == 401
    )
    assert (
        client.patch(f"/api/records/99999", json={"package": "10 LPA"}).status_code
        == 404
    )
    assert (
        client.patch(f"/api/records/{pending['id']}", json={"package": "4 LPA"}).status_code
        == 400
    )
    assert client.get(f"/api/records/{pending['id']}").json()["approval_status"] == "pending"

    # The (student, company, role) unique key still applies to corrections.
    duplicate = client.patch(
        f"/api/records/{second['id']}", json={"job_role": "SDE"}
    )
    assert duplicate.status_code == 409
    assert "same role" in duplicate.json()["detail"]
    assert client.get(f"/api/records/{second['id']}").json()["job_role"] == "Analyst"

    # Offer status filter on the register list.
    accepted = client.patch(
        f"/api/records/{first['id']}/offer-status",
        json={"offer_status": "accepted"},
    )
    assert accepted.status_code == 200, accepted.text
    accepted_rows = client.get("/api/records", params={"offer_status": "accepted"}).json()
    assert [row["id"] for row in accepted_rows] == [first["id"]]
    offered_rows = client.get("/api/records", params={"offer_status": "offered"}).json()
    assert [row["id"] for row in offered_rows] == [second["id"]]


def test_drive_validation_audit_and_student_stage_notifications(
    client, student_client
):
    # Creation validation: known enums only, non-blank company name.
    assert (
        client.post("/api/drives", json=_drive_payload(status="postponed")).status_code
        == 422
    )
    assert (
        client.post("/api/drives", json=_drive_payload(job_type="contract")).status_code
        == 422
    )
    assert (
        client.post("/api/drives", json=_drive_payload(company_name="   ")).status_code
        == 422
    )

    created = client.post(
        "/api/drives",
        json=_drive_payload(registration_end="2026-12-31T23:59:00Z"),
    )
    assert created.status_code == 201, created.text
    drive = created.json()
    drive_id = drive["id"]
    create_audit = _audit_row("placement_drives", "create", drive_id)
    assert create_audit.changed_by == "testuser"
    assert json.loads(create_audit.new_values)["company_name"] == "Beta Ltd"

    assert (
        client.put(f"/api/drives/{drive_id}", json={"status": "weird"}).status_code
        == 422
    )
    assert (
        client.put(f"/api/drives/{drive_id}", json={"status": None}).status_code
        == 400
    )
    updated = client.put(
        f"/api/drives/{drive_id}", json={"status": "ongoing", "job_role": "Engineer"}
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "ongoing"
    assert updated.json()["job_role"] == "Engineer"
    update_audit = _audit_row("placement_drives", "update", drive_id)
    assert json.loads(update_audit.old_values)["status"] == "scheduled"
    assert json.loads(update_audit.new_values) == {
        "status": "ongoing",
        "job_role": "Engineer",
    }

    applied = student_client.post(f"/api/drives/{drive_id}/apply")
    assert applied.status_code == 201, applied.text
    application_id = applied.json()["id"]
    apply_audit = _audit_row("drive_applications", "create", application_id)
    assert apply_audit.changed_by == "asha@college.edu"

    before = [
        row
        for row in _notifications(student_client)
        if row["event_type"] == "drive_application_updated"
    ]
    assert before == []

    moved = client.patch(
        f"/api/drives/{drive_id}/applications/{application_id}",
        json={"status": "shortlisted"},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["status"] == "shortlisted"

    stage_notes = [
        row
        for row in _notifications(student_client)
        if row["event_type"] == "drive_application_updated"
    ]
    assert len(stage_notes) == 1
    note = stage_notes[0]
    assert note["audience"] == "student"
    assert note["category"] == "drive"
    assert "Beta Ltd" in note["title"]
    assert "applied to shortlisted" in note["message"]
    stage_audit = _audit_row("drive_applications", "update", application_id)
    assert json.loads(stage_audit.old_values) == {"status": "applied"}
    assert json.loads(stage_audit.new_values) == {"status": "shortlisted"}

    # Setting the same stage again is a no-op (no duplicate note or audit row).
    repeated = client.patch(
        f"/api/drives/{drive_id}/applications/{application_id}",
        json={"status": "shortlisted"},
    )
    assert repeated.status_code == 200
    assert (
        len(
            [
                row
                for row in _notifications(student_client)
                if row["event_type"] == "drive_application_updated"
            ]
        )
        == 1
    )
    db = get_session_factory()()
    try:
        update_count = (
            db.query(AuditLog)
            .filter(
                AuditLog.table_name == "drive_applications",
                AuditLog.action == "update",
                AuditLog.record_id == application_id,
            )
            .count()
        )
    finally:
        db.close()
    assert update_count == 1

    deleted = client.delete(f"/api/drives/{drive_id}")
    assert deleted.status_code == 200
    delete_audit = _audit_row("placement_drives", "delete", drive_id)
    assert json.loads(delete_audit.old_values)["company_name"] == "Beta Ltd"
    assert client.get("/api/audit/verify").json()["valid"] is True


def test_student_withdraws_drive_application_and_can_reapply(client, student_client):
    now = datetime.now(timezone.utc)
    future = (now + timedelta(days=5)).isoformat()
    past = (now - timedelta(days=1)).isoformat()

    def create_drive(company: str, **overrides) -> int:
        response = client.post(
            "/api/drives",
            json=_drive_payload(
                company_name=company,
                registration_end=future,
                **overrides,
            ),
        )
        assert response.status_code == 201, response.text
        return response.json()["id"]

    drive_id = create_drive("Delta Corp")
    assert (
        student_client.delete(f"/api/drives/{drive_id}/applications/me").status_code
        == 404
    )

    applied = student_client.post(f"/api/drives/{drive_id}/apply")
    assert applied.status_code == 201, applied.text
    application_id = applied.json()["id"]

    withdrawn = student_client.delete(f"/api/drives/{drive_id}/applications/me")
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["drive_id"] == drive_id
    assert student_client.get("/api/drives/my/applications").json() == []
    assert client.get(f"/api/drives/{drive_id}/applications").json() == []

    withdrawal_audit = _audit_row("drive_applications", "withdraw", application_id)
    assert withdrawal_audit.changed_by == "asha@college.edu"
    assert json.loads(withdrawal_audit.old_values) == {
        "drive_id": drive_id,
        "student_id": applied.json()["student_id"],
        "status": "applied",
    }
    assert (
        len(
            [
                row
                for row in _notifications(client)
                if row["event_type"] == "drive_application_withdrawn"
            ]
        )
        == 1
    )

    # Re-applying while registration is open is allowed.
    reapplied = student_client.post(f"/api/drives/{drive_id}/apply")
    assert reapplied.status_code == 201, reapplied.text

    # Closed registration blocks withdrawal.
    closed_drive = create_drive("Closed Corp")
    assert student_client.post(f"/api/drives/{closed_drive}/apply").status_code == 201
    closed_update = client.put(
        f"/api/drives/{closed_drive}", json={"registration_end": past}
    )
    assert closed_update.status_code == 200, closed_update.text
    closed_withdraw = student_client.delete(f"/api/drives/{closed_drive}/applications/me")
    assert closed_withdraw.status_code == 400
    assert "closed" in closed_withdraw.json()["detail"].lower()

    # Final decisions cannot be withdrawn.
    final_drive = create_drive("Final Corp")
    final_app = student_client.post(f"/api/drives/{final_drive}/apply")
    assert final_app.status_code == 201
    final_app_id = final_app.json()["id"]
    selected = client.patch(
        f"/api/drives/{final_drive}/applications/{final_app_id}",
        json={"status": "selected"},
    )
    assert selected.status_code == 200
    final_withdraw = student_client.delete(f"/api/drives/{final_drive}/applications/me")
    assert final_withdraw.status_code == 400
    assert "final decision" in final_withdraw.json()["detail"].lower()

    # Completed or cancelled drives cannot be withdrawn from.
    done_drive = create_drive("Done Corp")
    assert student_client.post(f"/api/drives/{done_drive}/apply").status_code == 201
    assert client.put(f"/api/drives/{done_drive}", json={"status": "completed"}).status_code == 200
    done_withdraw = student_client.delete(f"/api/drives/{done_drive}/applications/me")
    assert done_withdraw.status_code == 400
    assert "no longer be withdrawn" in done_withdraw.json()["detail"].lower()


def test_notification_category_filter_unread_toggle_and_clear_read(
    client, client_no_auth, student_client
):
    _submit(student_client)
    now = datetime.now(timezone.utc)
    created = client.post(
        "/api/drives",
        json=_drive_payload(
            company_name="Reminder Co",
            registration_end=(now + timedelta(days=5)).isoformat(),
        ),
    )
    assert created.status_code == 201, created.text
    scan = client.post("/api/notifications/reminders/run")
    assert scan.status_code == 200, scan.text

    admin_rows = _notifications(client)
    verification_rows = [
        row for row in admin_rows if row["category"] == "verification"
    ]
    drive_rows = [row for row in admin_rows if row["category"] == "drive"]
    assert len(verification_rows) >= 1
    assert len(drive_rows) == 1
    assert _notifications(client, category="verification") == [
        row for row in admin_rows if row["category"] == "verification"
    ]
    assert [row["id"] for row in _notifications(client, category="drive")] == [
        drive_rows[0]["id"]
    ]
    assert _notifications(client, category="not-a-category") == []

    unread_before = client.get("/api/notifications/unread-count").json()["unread"]
    target = verification_rows[0]
    assert (
        client.post(f"/api/notifications/{target['id']}/read").status_code == 200
    )
    assert (
        client.get("/api/notifications/unread-count").json()["unread"]
        == unread_before - 1
    )

    # Mark unread restores the counter and clears read_at; repeating is a no-op.
    unread = client.post(f"/api/notifications/{target['id']}/unread")
    assert unread.status_code == 200, unread.text
    assert unread.json()["is_read"] is False
    assert unread.json()["read_at"] is None
    assert (
        client.get("/api/notifications/unread-count").json()["unread"]
        == unread_before
    )
    unread_again = client.post(f"/api/notifications/{target['id']}/unread")
    assert unread_again.status_code == 200
    assert (
        client.get("/api/notifications/unread-count").json()["unread"]
        == unread_before
    )

    # Another user (student or officer) cannot toggle this staff notification.
    assert (
        student_client.post(f"/api/notifications/{target['id']}/unread").status_code
        == 404
    )

    # unread_only and category combine.
    assert client.post(f"/api/notifications/{drive_rows[0]['id']}/read").status_code == 200
    assert _notifications(client, unread_only=True, category="drive") == []
    assert [row["id"] for row in _notifications(client, category="drive")] == [
        drive_rows[0]["id"]
    ]

    # Prepare the student's inbox with at least one read row.
    student_rows = _notifications(student_client)
    assert len(student_rows) >= 2
    assert (
        student_client.post(
            f"/api/notifications/{student_rows[0]['id']}/read"
        ).status_code
        == 200
    )
    student_unread_before = student_client.get(
        "/api/notifications/unread-count"
    ).json()["unread"]

    # Mark the rest of the admin's inbox read so a clear has something to remove.
    client.post("/api/notifications/read-all")
    admin_read_count = len(_notifications(client))
    assert admin_read_count >= 2
    cleared = client.delete("/api/notifications/read")
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["deleted"] == admin_read_count
    assert cleared.json()["unread"] == 0
    assert _notifications(client) == []

    # The student's inbox (including their read row) was untouched.
    student_after = _notifications(student_client)
    assert [row["id"] for row in student_after] == [
        row["id"] for row in student_rows
    ]
    assert (
        student_client.get("/api/notifications/unread-count").json()["unread"]
        == student_unread_before
    )

    student_cleared = student_client.delete("/api/notifications/read")
    assert student_cleared.status_code == 200, student_cleared.text
    assert student_cleared.json()["deleted"] == 1
    assert student_cleared.json()["unread"] == student_unread_before
    remaining = _notifications(student_client)
    assert all(row["is_read"] is False for row in remaining)

    assert client_no_auth.delete("/api/notifications/read").status_code == 401
    assert (
        client_no_auth.post(f"/api/notifications/{target['id']}/unread").status_code
        == 401
    )
