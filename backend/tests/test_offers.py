"""Offer lifecycle, one-offer/dream-offer policy and offer analytics (Phase 24)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.core.database import get_session_factory
from app.main import app
from app.models.audit_log import AuditLog
from app.models.student import Student


def _set_policy(client, **fields):
    payload = {"one_offer_policy": True}
    payload.update(fields)
    response = client.put("/api/policy", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _submit(student_client, company="Acme Corp", role="SDE", package="8 LPA"):
    payload = {
        "company_name": company,
        "job_role": role,
        "package": package,
        "status": "Selected",
    }
    return student_client.post("/api/student/submissions", json=payload)


def _create_approved_offer(
    client, student_client, company="Acme Corp", role="SDE", package="8 LPA"
):
    created = _submit(student_client, company, role, package)
    assert created.status_code == 201, created.text
    record_id = created.json()["id"]
    approved = client.post(f"/api/verification/submissions/{record_id}/approve")
    assert approved.status_code == 200, approved.text
    return approved.json()["record"]


def _register_student_id(registration_number="1RV21CS001"):
    db = get_session_factory()()
    try:
        student = (
            db.query(Student)
            .filter(Student.registration_number == registration_number)
            .first()
        )
        assert student is not None
        return student.id
    finally:
        db.close()


def test_policy_defaults_and_officer_update(client):
    default = client.get("/api/policy").json()
    assert default["one_offer_policy"] is False
    assert default["dream_offer_threshold"] is None
    assert default["dream_offer_delta"] is None

    updated = _set_policy(
        client,
        dream_offer_threshold=15,
        dream_offer_delta=3,
        policy_note="  College rule: one offer, dream offers allowed  ",
    )
    assert updated["one_offer_policy"] is True
    assert updated["dream_offer_threshold"] == 15.0
    assert updated["dream_offer_delta"] == 3.0
    assert updated["policy_note"] == "College rule: one offer, dream offers allowed"
    assert updated["updated_by"] == "testuser"

    fetched = client.get("/api/policy").json()
    assert fetched["one_offer_policy"] is True
    assert fetched["dream_offer_threshold"] == 15.0

    logs = client.get(
        "/api/audit", params={"table_name": "placement_policies"}
    ).json()
    assert len(logs) == 1
    assert logs[0]["action"] == "update"
    assert logs[0]["changed_by"] == "testuser"

    bad = client.put("/api/policy", json={"dream_offer_threshold": -1})
    assert bad.status_code == 422
    assert client.get("/api/audit/verify").json()["valid"] is True


def test_policy_permissions(client, client_no_auth, student_client):
    assert client_no_auth.get("/api/policy").status_code == 401
    assert (
        student_client.put("/api/policy", json={"one_offer_policy": True}).status_code
        == 401
    )

    created = client.post(
        "/api/auth/register",
        json={
            "username": "viewer_policy",
            "email": "viewer_policy@college.edu",
            "password": "viewerpass",
            "role": "viewer",
        },
    )
    assert created.status_code == 201
    token = client.post(
        "/api/auth/login",
        json={"username": "viewer_policy", "password": "viewerpass"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/policy", headers=headers).status_code == 200
    assert (
        client.put(
            "/api/policy", json={"one_offer_policy": True}, headers=headers
        ).status_code
        == 403
    )


def test_default_policy_off_does_not_block_existing_workflow(client, student_client):
    assert client.get("/api/policy").json()["one_offer_policy"] is False
    _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")
    second = _submit(student_client, "Beta Ltd", "Analyst", "6 LPA")
    assert second.status_code == 201
    approved = client.post(
        f"/api/verification/submissions/{second.json()['id']}/approve"
    )
    assert approved.status_code == 200
    assert approved.json()["record"]["offer_status"] == "offered"


def test_one_offer_policy_blocks_second_offer_until_dream_rule_matches(
    client, student_client
):
    _set_policy(client)
    first = _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")
    assert first["offer_status"] == "offered"

    blocked = _submit(student_client, "Beta Ltd", "Analyst", "10 LPA")
    assert blocked.status_code == 400
    assert "one-offer policy" in blocked.json()["detail"].lower()
    assert len(student_client.get("/api/student/submissions").json()) == 1

    # A package-less second submission cannot prove the dream exception.
    no_package = _submit(student_client, "Gamma Inc", "Intern", None)
    assert no_package.status_code == 400

    # Threshold above the current best unlocks the second offer.
    _set_policy(client, dream_offer_threshold=12)
    allowed = _submit(student_client, "Beta Ltd", "Analyst", "12 LPA")
    assert allowed.status_code == 201
    assert allowed.json()["offer_status"] == "offered"

    # Pending submissions are not active offers, so the first 8 LPA offer is
    # still the only blocker. A delta of 3 requires >= 11 LPA.
    _set_policy(client, dream_offer_threshold=None, dream_offer_delta=3)
    assert _submit(student_client, "Delta", "Role A", "10 LPA").status_code == 400
    assert _submit(student_client, "Epsilon", "Role B", "11 LPA").status_code == 201


def test_offer_status_patch_audit_and_declined_offer_unblocks(client, student_client):
    _set_policy(client)
    first = _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")

    bad = client.patch(
        f"/api/records/{first['id']}/offer-status",
        json={"offer_status": "hired"},
    )
    assert bad.status_code == 400

    deadline = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    joining = (datetime.now(timezone.utc) + timedelta(days=60)).isoformat()
    patched = client.patch(
        f"/api/records/{first['id']}/offer-status",
        json={
            "offer_status": "accepted",
            "note": "Student confirmed",
            "offer_deadline": deadline,
            "joining_date": joining,
        },
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["offer_status"] == "accepted"
    assert body["offer_status_note"] == "Student confirmed"
    assert body["offer_status_updated_by"] == "testuser"
    assert body["offer_deadline"] is not None
    assert body["joining_date"] is not None

    # Accepted is still an active offer.
    assert _submit(student_client, "Beta Ltd", "Analyst", "9 LPA").status_code == 400

    declined = client.patch(
        f"/api/records/{first['id']}/offer-status",
        json={"offer_status": "declined", "note": "Going elsewhere"},
    )
    assert declined.status_code == 200
    assert declined.json()["offer_status"] == "declined"
    # Fields omitted from the payload are left untouched.
    assert declined.json()["offer_deadline"] is not None
    assert declined.json()["joining_date"] is not None

    second = _submit(student_client, "Beta Ltd", "Analyst", "9 LPA")
    assert second.status_code == 201

    logs = client.get(
        "/api/audit", params={"table_name": "placement_records"}
    ).json()
    offer_actions = [log for log in logs if log["action"] == "offer_status"]
    assert len(offer_actions) == 2
    assert client.get("/api/audit/verify").json()["valid"] is True


def test_approval_rechecks_policy_and_override_requires_reason(client, student_client):
    _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")
    pending = _submit(student_client, "Beta Ltd", "Analyst", "9 LPA")
    assert pending.status_code == 201
    record_id = pending.json()["id"]

    # Policy is enabled after the student already submitted.
    _set_policy(client)

    blocked = client.post(f"/api/verification/submissions/{record_id}/approve")
    assert blocked.status_code == 409
    assert "one-offer policy" in blocked.json()["detail"].lower()
    assert (
        client.get("/api/verification/submissions", params={"approval_status": "pending"})
        .json()[0]["id"]
        == record_id
    )

    no_reason = client.post(
        f"/api/verification/submissions/{record_id}/approve",
        params={"override": "true"},
    )
    assert no_reason.status_code == 400
    assert "reason" in no_reason.json()["detail"].lower()

    approved = client.post(
        f"/api/verification/submissions/{record_id}/approve",
        params={"override": "true", "reason": "Student is a special case"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["record"]["approval_status"] == "approved"

    db = get_session_factory()()
    try:
        row = (
            db.query(AuditLog)
            .filter(AuditLog.table_name == "placement_records", AuditLog.action == "approve")
            .order_by(AuditLog.id.desc())
            .first()
        )
        values = json.loads(row.new_values)
        assert values["policy_override"] is True
        assert values["policy_override_reason"] == "Student is a special case"
    finally:
        db.close()

    assert client.get("/api/audit/verify").json()["valid"] is True


def test_student_can_accept_or_decline_only_own_approved_offer(client, student_client):
    first = _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")

    # A second portal account must not touch Asha's offer.
    registered = client.post(
        "/api/auth/student/register",
        json={
            "email": "ravi@college.edu",
            "password": "studentpass",
            "name": "Ravi Kumar",
            "roll_number": "1RV21CS002",
            "branch": "CSE",
        },
    )
    assert registered.status_code == 201
    token = client.post(
        "/api/auth/student/login",
        json={"email": "ravi@college.edu", "password": "studentpass"},
    ).json()["access_token"]
    ravi = TestClient(app)
    ravi.headers.update({"Authorization": f"Bearer {token}"})

    assert ravi.post(
        f"/api/student/offers/{first['id']}/respond",
        json={"offer_status": "accepted"},
    ).status_code == 404

    # Students cannot set officer-only lifecycle states.
    invalid = student_client.post(
        f"/api/student/offers/{first['id']}/respond",
        json={"offer_status": "joined"},
    )
    assert invalid.status_code == 400

    accepted = student_client.post(
        f"/api/student/offers/{first['id']}/respond",
        json={"offer_status": "accepted", "note": "Happy to join"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["offer_status"] == "accepted"
    assert accepted.json()["offer_status_updated_by"] == "asha@college.edu"
    assert accepted.json()["offer_status_note"] == "Happy to join"

    declined = student_client.post(
        f"/api/student/offers/{first['id']}/respond",
        json={"offer_status": "declined", "note": "Changed my mind"},
    )
    assert declined.status_code == 200
    assert declined.json()["offer_status"] == "declined"

    logs = client.get(
        "/api/audit", params={"table_name": "placement_records"}
    ).json()
    student_actions = [
        log for log in logs if log["action"] == "student_offer_response"
    ]
    assert len(student_actions) == 2
    assert student_actions[0]["changed_by"] == "asha@college.edu"

    # A pending submission is not an offer yet.
    pending = _submit(student_client, "Pending Ltd", "Analyst", "7 LPA")
    assert pending.status_code == 201
    assert student_client.post(
        f"/api/student/offers/{pending.json()['id']}/respond",
        json={"offer_status": "accepted"},
    ).status_code == 404


def test_policy_check_preview(client, student_client):
    _set_policy(client, dream_offer_threshold=15)
    first = _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")
    student_id = _register_student_id()

    low = client.get(
        "/api/policy/check",
        params={"student_id": student_id, "package": "10 LPA"},
    ).json()
    assert low["allowed"] is False
    assert low["best_current_package"] == 8.0
    assert low["active_offer_count"] == 1
    assert low["active_offers"][0]["company_name"] == "Acme Corp"

    high = client.get(
        "/api/policy/check",
        params={"student_id": student_id, "package": "15 LPA"},
    ).json()
    assert high["allowed"] is True
    assert "threshold" in high["reason"].lower()

    excluded = client.get(
        "/api/policy/check",
        params={
            "student_id": student_id,
            "package": "5 LPA",
            "exclude_record_id": first["id"],
        },
    ).json()
    assert excluded["allowed"] is True

    missing = client.get(
        "/api/policy/check", params={"student_id": 99999, "package": "5"}
    )
    assert missing.status_code == 404


def test_verification_queue_exposes_policy_preview(client, student_client):
    _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")
    pending = _submit(student_client, "Beta Ltd", "Analyst", "9 LPA")
    assert pending.status_code == 201
    record_id = pending.json()["id"]

    # The policy is switched on after submission, which is exactly the case the
    # queue preview exists to flag before the officer clicks Approve.
    _set_policy(client)

    rows = client.get(
        "/api/verification/submissions", params={"approval_status": "pending"}
    ).json()
    row = next(item for item in rows if item["id"] == record_id)
    assert row["policy"]["one_offer_policy"] is True
    assert row["policy"]["allowed"] is False
    assert row["policy"]["active_offer_count"] == 1
    assert row["policy"]["best_current_package"] == 8.0
    assert "already holds" in row["policy"]["reason"].lower()

    # Approved records carry no pending-decision preview.
    all_rows = client.get(
        "/api/verification/submissions", params={"approval_status": "all"}
    ).json()
    approved = next(item for item in all_rows if item["approval_status"] == "approved")
    assert approved["policy"] is None

    # Turning the policy off makes the same pending row preview as allowed.
    _set_policy(client, one_offer_policy=False)
    rows = client.get(
        "/api/verification/submissions", params={"approval_status": "pending"}
    ).json()
    row = next(item for item in rows if item["id"] == record_id)
    assert row["policy"]["one_offer_policy"] is False
    assert row["policy"]["allowed"] is True


def test_student_offer_policy_preview(client, student_client):
    _set_policy(client, dream_offer_threshold=15)
    _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")

    low = student_client.get(
        "/api/student/offer-policy", params={"package": "10 LPA"}
    )
    assert low.status_code == 200, low.text
    body = low.json()
    assert body["register_linked"] is True
    assert body["allowed"] is False
    assert body["best_current_package"] == 8.0
    assert body["active_offer_count"] == 1
    assert body["policy"]["one_offer_policy"] is True

    high = student_client.get(
        "/api/student/offer-policy", params={"package": "15 LPA"}
    ).json()
    assert high["allowed"] is True
    assert "threshold" in high["reason"].lower()

    no_package = student_client.get("/api/student/offer-policy").json()
    assert no_package["allowed"] is False
    assert "could not be read" in no_package["reason"].lower()

    # A student whose roll number is not in the register gets a clear answer
    # instead of a misleading pass or a 404.
    registered = client.post(
        "/api/auth/student/register",
        json={
            "email": "unlinked@college.edu",
            "password": "studentpass",
            "name": "Unlinked Student",
            "roll_number": "1RV21CS999",
            "branch": "CSE",
        },
    )
    assert registered.status_code == 201, registered.text
    token = client.post(
        "/api/auth/student/login",
        json={"email": "unlinked@college.edu", "password": "studentpass"},
    ).json()["access_token"]
    other = TestClient(app)
    other.headers.update({"Authorization": f"Bearer {token}"})

    unlinked = other.get(
        "/api/student/offer-policy", params={"package": "12 LPA"}
    )
    assert unlinked.status_code == 200, unlinked.text
    assert unlinked.json()["register_linked"] is False
    assert unlinked.json()["allowed"] is True
    assert "not linked" in unlinked.json()["reason"].lower()


def test_drive_apply_respects_one_offer_policy(client, student_client):
    _set_policy(client)
    _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")

    drive = client.post(
        "/api/drives",
        json={
            "company_name": "Beta Ltd",
            "job_role": "Analyst",
            "package_max": "10",
            "eligible_branches": "CSE",
        },
    ).json()
    blocked = student_client.post(f"/api/drives/{drive['id']}/apply")
    assert blocked.status_code == 400
    assert "one-offer policy" in blocked.json()["detail"].lower()

    # Drives without a readable package skip the policy check.
    no_package = client.post(
        "/api/drives",
        json={
            "company_name": "Gamma Inc",
            "job_role": "Intern",
            "package_max": "Negotiable",
            "eligible_branches": "CSE",
        },
    ).json()
    assert student_client.post(f"/api/drives/{no_package['id']}/apply").status_code == 201

    # A delta of 2 makes an 11 LPA drive a qualifying dream offer over 8 LPA.
    _set_policy(client, dream_offer_delta=2)
    better = client.post(
        "/api/drives",
        json={
            "company_name": "Delta Corp",
            "job_role": "SDE",
            "package_max": "11",
            "eligible_branches": "CSE",
        },
    ).json()
    assert student_client.post(f"/api/drives/{better['id']}/apply").status_code == 201


ROSTER = (
    "name,registration_number,branch,email,phone,cgpa,backlogs,academic_year,is_active\n"
    "Asha Rao,CS001,CSE,asha@college.edu,9000000001,8.7,0,2025-26,true\n"
    "Ravi Kumar,CS002,CSE,ravi@college.edu,9000000002,7.5,1,2025-26,true\n"
    "Meera Nair,EC001,ECE,meera@college.edu,9000000004,9.0,0,2025-26,true\n"
)
ACME = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Asha Rao,CS001,CSE,SDE,12,2026-01-15\n"
    "Ravi Kumar,CS002,CSE,SDE,7,2026-02-01\n"
)
BETA = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Asha Rao,CS001,CSE,Analyst,8,2026-02-10\n"
)
GAMMA = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Meera Nair,EC001,ECE,Designer,18,2026-03-01\n"
)


def _seed_offer_lifecycle(client):
    roster = client.post(
        "/api/students/import",
        files={"file": ("roster.csv", ROSTER, "text/csv")},
    )
    assert roster.status_code == 200, roster.text
    for company, csv_text in (("Acme Corp", ACME), ("Beta Ltd", BETA), ("Gamma Inc", GAMMA)):
        response = client.post(
            "/api/bulk-import/csv",
            params={"company_name": company},
            files={"file": ("placements.csv", csv_text, "text/csv")},
        )
        assert response.status_code == 200, response.text

    records = client.get("/api/records").json()

    def _find(company, registration):
        return next(
            record
            for record in records
            if record["company_name"] == company
            and record["student_registration_number"] == registration
        )

    future = (datetime.now(timezone.utc) + timedelta(days=9)).isoformat()
    far_future = (datetime.now(timezone.utc) + timedelta(days=90)).isoformat()

    asha_acme = _find("Acme Corp", "CS001")
    asha_beta = _find("Beta Ltd", "CS001")
    ravi_acme = _find("Acme Corp", "CS002")
    meera_gamma = _find("Gamma Inc", "EC001")

    assert client.patch(
        f"/api/records/{asha_acme['id']}/offer-status",
        json={"offer_status": "accepted", "offer_deadline": far_future},
    ).status_code == 200
    assert client.patch(
        f"/api/records/{asha_beta['id']}/offer-status",
        json={"offer_status": "declined", "offer_deadline": far_future},
    ).status_code == 200
    assert client.patch(
        f"/api/records/{ravi_acme['id']}/offer-status",
        json={"offer_status": "offered", "offer_deadline": future},
    ).status_code == 200
    assert client.patch(
        f"/api/records/{meera_gamma['id']}/offer-status",
        json={"offer_status": "joined"},
    ).status_code == 200


def test_offer_analytics(client):
    _seed_offer_lifecycle(client)

    analytics = client.get("/api/analytics/offers").json()
    assert analytics["scope"] == "All years"
    assert analytics["total_offers"] == 4
    assert analytics["offers_by_status"] == {
        "offered": 1,
        "accepted": 1,
        "declined": 1,
        "joined": 1,
        "revoked": 0,
    }
    assert analytics["students_with_offers"] == 3
    assert analytics["students_accepted"] == 2
    assert analytics["students_joined"] == 1
    assert analytics["acceptance_rate"] == 66.67
    assert analytics["joining_rate"] == 33.33

    branches = {row["branch"]: row for row in analytics["by_branch"]}
    assert branches["CSE"]["offers"] == 3
    assert branches["CSE"]["students_accepted"] == 1
    assert branches["CSE"]["students_joined"] == 0
    assert branches["CSE"]["acceptance_rate"] == 50.0
    assert branches["ECE"]["offers"] == 1
    assert branches["ECE"]["students_accepted"] == 1
    assert branches["ECE"]["students_joined"] == 1
    assert branches["ECE"]["acceptance_rate"] == 100.0

    companies = {row["company"]: row for row in analytics["by_company"]}
    assert companies["Acme Corp"]["offers"] == 2
    assert companies["Acme Corp"]["students_accepted"] == 1
    assert companies["Beta Ltd"]["by_status"]["declined"] == 1
    assert companies["Gamma Inc"]["students_joined"] == 1

    # Only active offers with a future deadline appear, soonest first. Asha's
    # accepted offer counts as active; her declined Beta offer does not.
    upcoming = analytics["upcoming_deadlines"]
    assert len(upcoming) == 2
    assert [row["student_name"] for row in upcoming] == ["Ravi Kumar", "Asha Rao"]
    assert upcoming[0]["company_name"] == "Acme Corp"
    assert upcoming[0]["days_left"] >= 8
    assert upcoming[1]["days_left"] >= 89
    assert all(row["company_name"] != "Beta Ltd" for row in upcoming)
    assert upcoming[0]["offer_deadline"] is not None

    filtered = client.get(
        "/api/analytics/offers", params={"academic_year": "2025-26"}
    ).json()
    assert filtered["total_offers"] == 4
    empty = client.get(
        "/api/analytics/offers", params={"academic_year": "2024-25"}
    ).json()
    assert empty["total_offers"] == 0
    assert empty["offers_by_status"]["offered"] == 0
    assert empty["acceptance_rate"] == 0.0
    assert empty["by_branch"] == []
    assert empty["upcoming_deadlines"] == []


def test_institution_and_public_report_include_offer_lifecycle(client, client_no_auth):
    _seed_offer_lifecycle(client)

    report = client.get("/api/analytics/institution").json()
    lifecycle = report["offer_lifecycle"]
    assert lifecycle["total_offers"] == 4
    assert lifecycle["by_status"]["joined"] == 1
    assert lifecycle["students_with_offers"] == 3
    assert lifecycle["students_accepted"] == 2
    assert lifecycle["students_joined"] == 1
    assert lifecycle["acceptance_rate"] == 66.67
    assert lifecycle["joining_rate"] == 33.33

    public = client_no_auth.get("/api/public/placement-stats").json()
    assert public["offer_lifecycle"] == lifecycle
    serialised = json.dumps(public)
    for personal in ("Asha", "Ravi", "Meera", "CS001", "asha@college.edu"):
        assert personal not in serialised

    pdf = client.get("/api/reports/institution")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_register_and_student_detail_include_offer_fields(client, student_client):
    first = _create_approved_offer(client, student_client, "Acme Corp", "SDE", "8 LPA")
    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    patched = client.patch(
        f"/api/records/{first['id']}/offer-status",
        json={"offer_status": "accepted", "offer_deadline": deadline},
    )
    assert patched.status_code == 200

    records = client.get("/api/records").json()
    assert records[0]["offer_status"] == "accepted"
    assert records[0]["offer_status_updated_by"] == "testuser"
    assert records[0]["offer_deadline"] is not None

    official = student_client.get("/api/student/official-records").json()
    assert official[0]["offer_status"] == "accepted"

    detail = client.get(f"/api/students/{records[0]['student_id']}").json()
    history = detail["placements"][0]
    assert history["offer_status"] == "accepted"
    assert history["offer_deadline"] is not None
