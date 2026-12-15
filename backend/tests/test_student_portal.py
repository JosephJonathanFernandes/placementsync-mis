"""Student portal: registration, submissions, approvals and offer letters."""

from __future__ import annotations


def test_student_registration_and_login(client_no_auth):
    response = client_no_auth.post(
        "/api/auth/student/register",
        json={
            "email": "ravi@college.edu",
            "password": "secret123",
            "name": "Ravi Kumar",
            "roll_number": "1RV21CS002",
            "branch": "CSE",
            "cgpa": "7.9",
        },
    )
    assert response.status_code == 201
    assert response.json()["roll_number"] == "1RV21CS002"

    duplicate = client_no_auth.post(
        "/api/auth/student/register",
        json={
            "email": "other@college.edu",
            "password": "secret123",
            "name": "Someone Else",
            "roll_number": "1RV21CS002",
        },
    )
    assert duplicate.status_code == 400

    login = client_no_auth.post(
        "/api/auth/student/login",
        json={"email": "ravi@college.edu", "password": "secret123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_unverified_student_cannot_submit(client):
    client.post(
        "/api/auth/student/register",
        json={
            "email": "pending@college.edu",
            "password": "secret123",
            "name": "Pending Student",
            "roll_number": "1RV21CS099",
        },
    )
    from fastapi.testclient import TestClient

    from app.main import app

    login = client.post(
        "/api/auth/student/login",
        json={"email": "pending@college.edu", "password": "secret123"},
    )
    student = TestClient(app)
    student.headers.update(
        {"Authorization": f"Bearer {login.json()['access_token']}"}
    )

    response = student.post(
        "/api/student/submissions",
        json={"company_name": "Acme", "job_role": "SDE", "package": "10"},
    )
    assert response.status_code == 403
    assert "not verified" in response.json()["detail"].lower()


def test_submission_requires_officer_approval(client, student_client):
    created = student_client.post(
        "/api/student/submissions",
        json={
            "company_name": "Acme Corp",
            "job_role": "Software Engineer",
            "package": "12 LPA",
            "status": "Selected",
        },
    )
    assert created.status_code == 201
    record = created.json()
    assert record["approval_status"] == "pending"

    # Nothing enters the official register before approval.
    assert student_client.get("/api/student/official-records").json() == []
    assert client.get("/api/records").json() == []

    pending = client.get("/api/verification/submissions").json()
    assert len(pending) == 1
    assert pending[0]["company_name"] == "Acme Corp"

    approved = client.post(
        f"/api/verification/submissions/{record['id']}/approve"
    )
    assert approved.status_code == 200

    official = student_client.get("/api/student/official-records").json()
    assert len(official) == 1
    assert official[0]["company_name"] == "Acme Corp"

    register = client.get("/api/records").json()
    assert len(register) == 1
    assert register[0]["company_name"] == "Acme Corp"


def test_duplicate_submission_is_rejected(client, student_client):
    payload = {"company_name": "Beta Ltd", "job_role": "Analyst", "package": "8"}
    assert student_client.post("/api/student/submissions", json=payload).status_code == 201
    duplicate = student_client.post("/api/student/submissions", json=payload)
    assert duplicate.status_code == 409


def test_officer_can_reject_submission(client, student_client):
    created = student_client.post(
        "/api/student/submissions",
        json={"company_name": "Gamma Inc", "job_role": "Intern"},
    )
    record_id = created.json()["id"]

    rejected = client.post(
        f"/api/verification/submissions/{record_id}/reject",
        params={"reason": "Not in the offer list"},
    )
    assert rejected.status_code == 200
    assert student_client.get("/api/student/official-records").json() == []


def test_tracker_crud(student_client):
    created = student_client.post(
        "/api/student/placements",
        json={"company_name": "Delta", "job_role": "SDE", "status": "applied"},
    )
    assert created.status_code == 201
    record_id = created.json()["id"]

    updated = student_client.put(
        f"/api/student/placements/{record_id}", json={"status": "interviewed"}
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "interviewed"

    assert student_client.get("/api/student/placements").json()[0]["status"] == "interviewed"

    assert student_client.delete(f"/api/student/placements/{record_id}").status_code == 200
    assert student_client.get("/api/student/placements").json() == []


def test_offer_letter_upload_and_public_verification(client, student_client):
    rejected = student_client.post(
        "/api/student/offer-letters",
        params={"company_name": "Acme"},
        files={"file": ("notes.txt", b"not an offer", "text/plain")},
    )
    assert rejected.status_code == 400

    uploaded = student_client.post(
        "/api/student/offer-letters",
        params={"company_name": "Acme"},
        files={"file": ("offer.pdf", b"%PDF-1.4 test", "application/pdf")},
    )
    assert uploaded.status_code == 201
    code = uploaded.json()["verification_code"]

    public = client_no_auth_verify(client, code)
    assert public.status_code == 200
    assert public.json()["valid"] is False
    assert public.json()["student_roll_number"] == "1RV21CS001"

    letters = client.get("/api/verification/offer-letters").json()
    letter_id = letters[0]["id"]
    assert client.post(f"/api/verification/offer-letters/{letter_id}/verify").status_code == 200

    public = client_no_auth_verify(client, code)
    assert public.json()["valid"] is True


def client_no_auth_verify(client, code):
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app).get(f"/api/student/verify/{code}")


def test_profile_reports_register_linkage(client, student_client):
    profile = student_client.get("/api/student/profile").json()
    assert profile["roll_number"] == "1RV21CS001"

    # Submitting creates the register row, so the account becomes linked.
    student_client.post(
        "/api/student/submissions",
        json={"company_name": "Linker Ltd", "job_role": "SDE"},
    )
    profile = student_client.get("/api/student/profile").json()
    assert profile["register_linked"] is True

    dashboard = student_client.get("/api/student/dashboard").json()
    assert dashboard["stats"]["submissions_pending"] == 1
