"""Placement drives: creation, eligibility enforcement and pipeline movement."""

from __future__ import annotations


def _create_drive(client, **overrides):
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
    return client.post("/api/drives", json=payload)


def test_student_cannot_create_drive(student_client):
    response = _create_drive(student_client)
    assert response.status_code == 401


def test_officer_creates_and_updates_drive(client):
    created = _create_drive(client)
    assert created.status_code == 201
    drive = created.json()
    assert drive["company_name"] == "Beta Ltd"

    listed = client.get("/api/drives").json()
    assert len(listed) == 1

    updated = client.put(f"/api/drives/{drive['id']}", json={"status": "ongoing"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "ongoing"

    assert len(client.get("/api/drives/open").json()) == 1


def test_ineligible_student_is_blocked_by_cgpa(client, student_client):
    created = _create_drive(client, min_cgpa="9.5")
    drive_id = created.json()["id"]

    response = student_client.post(f"/api/drives/{drive_id}/apply")
    assert response.status_code == 400
    assert "cgpa" in response.json()["detail"].lower()


def test_ineligible_student_is_blocked_by_branch(client, student_client):
    created = _create_drive(client, eligible_branches="ME,CE")
    drive_id = created.json()["id"]

    response = student_client.post(f"/api/drives/{drive_id}/apply")
    assert response.status_code == 400
    assert "branch" in response.json()["detail"].lower()


def test_student_applies_and_officer_advances_pipeline(client, student_client):
    drive_id = _create_drive(client).json()["id"]

    applied = student_client.post(f"/api/drives/{drive_id}/apply")
    assert applied.status_code == 201
    assert applied.json()["status"] == "applied"

    duplicate = student_client.post(f"/api/drives/{drive_id}/apply")
    assert duplicate.status_code == 400

    # Regression: /my/applications must not be captured by /{drive_id}.
    mine = student_client.get("/api/drives/my/applications")
    assert mine.status_code == 200
    assert len(mine.json()) == 1

    applications = client.get(f"/api/drives/{drive_id}/applications").json()
    assert len(applications) == 1
    assert applications[0]["roll_number"] == "1RV21CS001"

    application_id = applications[0]["id"]
    moved = client.patch(
        f"/api/drives/{drive_id}/applications/{application_id}",
        json={"status": "shortlisted"},
    )
    assert moved.status_code == 200
    assert moved.json()["status"] == "shortlisted"

    invalid = client.patch(
        f"/api/drives/{drive_id}/applications/{application_id}",
        json={"status": "hired"},
    )
    assert invalid.status_code == 400


def test_drive_stages(client):
    drive_id = _create_drive(client).json()["id"]

    stage = client.post(
        f"/api/drives/{drive_id}/stages",
        json={"drive_id": drive_id, "stage_name": "online_test", "stage_date": "2026-01-20T10:00:00"},
    )
    assert stage.status_code == 201

    stages = client.get(f"/api/drives/{drive_id}/stages").json()
    assert len(stages) == 1
    assert stages[0]["stage_name"] == "online_test"


def test_missing_drive_returns_404(client):
    assert client.get("/api/drives/9999").status_code == 404


def test_student_can_list_open_drives(client, student_client):
    """Regression: /drives/open used a staff-only dependency, so students saw 401."""
    _create_drive(client)
    response = student_client.get("/api/drives/open")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_unauthenticated_actor_cannot_list_open_drives(client_no_auth):
    assert client_no_auth.get("/api/drives/open").status_code == 401
