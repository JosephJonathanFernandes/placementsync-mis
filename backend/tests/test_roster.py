"""Student roster: import/upsert, dry run, validation, search, detail and edit."""

from __future__ import annotations

import io

from openpyxl import Workbook

ROSTER_CSV = (
    "Student Name,Reg. No,Department,Email,Mobile,CGPA,Backlogs,Batch,Active\n"
    "Asha Rao,1RV21CS001,CSE,asha@college.edu,9876543210,8.7,0,2025-26,yes\n"
    "Ravi Kumar,1RV21CS002,ISE,ravi@college.edu,,7.25,1,2025-26,true\n"
)


def _import(client, csv_text: str, filename: str = "roster.csv", dry_run: bool | None = None):
    params = {"dry_run": "true"} if dry_run else ({"dry_run": "false"} if dry_run is False else {})
    return client.post(
        "/api/students/import",
        params=params,
        files={"file": (filename, csv_text, "text/csv")},
    )


def test_roster_template_download(client):
    response = client.get("/api/students/template")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "registration_number" in response.text
    assert "email" in response.text
    assert "cgpa" in response.text


def test_dry_run_previews_without_writing(client):
    preview = _import(client, ROSTER_CSV, dry_run=True)
    assert preview.status_code == 200
    result = preview.json()
    assert result["dry_run"] is True
    assert result["created"] == 2
    assert result["updated"] == 0
    assert [row["action"] for row in result["preview"]] == ["create", "create"]
    assert result["preview"][0]["registration_number"] == "1RV21CS001"
    assert result["preview"][0]["changed_fields"] == ["name", "branch", "email", "phone", "cgpa", "backlogs", "academic_year", "is_active"]

    # Nothing was written and no audit entry was produced.
    assert client.get("/api/students").json()["total"] == 0
    assert client.get("/api/audit", params={"table_name": "students"}).json() == []


def test_import_creates_students_with_master_data(client):
    response = _import(client, ROSTER_CSV)
    assert response.status_code == 200
    result = response.json()
    assert result["created"] == 2
    assert result["skipped"] == 0
    assert result["errors"] == []

    page = client.get("/api/students").json()
    assert page["total"] == 2
    by_reg = {student["registration_number"]: student for student in page["items"]}
    asha = by_reg["1RV21CS001"]
    assert asha["name"] == "Asha Rao"
    assert asha["branch"] == "CSE"
    assert asha["email"] == "asha@college.edu"
    assert asha["phone"] == "9876543210"
    assert asha["cgpa"] == 8.7
    assert asha["backlogs"] == 0
    assert asha["academic_year"] == "2025-26"
    assert asha["is_active"] is True

    ravi = by_reg["1RV21CS002"]
    assert ravi["phone"] is None
    assert ravi["cgpa"] == 7.25
    assert ravi["backlogs"] == 1

    logs = client.get("/api/audit", params={"table_name": "students"}).json()
    assert any(log["action"] == "roster_import" for log in logs)


def test_reimport_updates_by_registration_and_blank_cells_do_not_erase(client):
    assert _import(client, ROSTER_CSV).status_code == 200

    update_csv = (
        "name,registration_number,branch,email,phone,cgpa,backlogs,academic_year\n"
        "Asha Rao,1RV21CS001,CSE,,,9.1,,2025-27\n"
    )
    result = _import(client, update_csv).json()
    assert result["created"] == 0
    assert result["updated"] == 1
    assert result["unchanged"] == 0
    assert result["preview"][0]["changed_fields"] == ["cgpa", "academic_year"]

    asha = next(
        student
        for student in client.get("/api/students").json()["items"]
        if student["registration_number"] == "1RV21CS001"
    )
    assert asha["cgpa"] == 9.1
    assert asha["academic_year"] == "2025-27"
    # Blank cells leave curated values alone.
    assert asha["email"] == "asha@college.edu"
    assert asha["phone"] == "9876543210"
    assert asha["backlogs"] == 0

    again = _import(client, update_csv).json()
    assert again["updated"] == 0
    assert again["unchanged"] == 1
    assert again["preview"][0]["action"] == "unchanged"


def test_import_reports_validation_errors_without_losing_valid_rows(client):
    messy = (
        "name,registration_number,email,cgpa,backlogs,is_active\n"
        "Asha Rao,REG100,bad-email,8.5,0,yes\n"
        ",REG200,,7,0,yes\n"
        "No Reg,,,7,0,yes\n"
        ",REG100,,7,0,yes\n"
        "Bad Cgpa,REG300,,11,-1,maybe\n"
    )
    result = _import(client, messy).json()
    assert result["created"] == 2
    assert result["skipped"] == 3

    joined = "\n".join(result["errors"])
    assert "invalid email" in joined
    assert "missing student name" in joined
    assert "missing registration number" in joined
    assert "duplicate registration number REG100" in joined
    assert "outside 0-10" in joined
    assert "cannot be negative" in joined
    assert "could not read active status" in joined

    by_reg = {
        student["registration_number"]: student
        for student in client.get("/api/students").json()["items"]
    }
    assert by_reg["REG100"]["email"] is None
    assert by_reg["REG300"]["cgpa"] is None
    assert by_reg["REG300"]["backlogs"] is None
    # Unreadable active status falls back to the active default for a new row.
    assert by_reg["REG300"]["is_active"] is True


def test_missing_registration_column_is_explained(client):
    result = _import(client, "name,branch,email\nAsha,CSE,asha@college.edu\n").json()
    assert result["created"] == 0
    assert any("registration number column" in error for error in result["errors"])


def test_empty_or_legacy_files_are_rejected(client):
    empty = _import(client, "")
    assert empty.status_code == 400

    legacy = _import(client, "not an xlsx", filename="roster.xls")
    assert legacy.status_code == 400
    assert "save the roster as .xlsx or .csv" in legacy.json()["detail"]


def test_excel_roster_import(client):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Name", "Roll Number", "Dept", "CGPA", "Backlogs", "Batch", "Enrolled"])
    sheet.append(["Meera Nair", "EC001", "ECE", 9.0, 0, "2025-26", True])
    buffer = io.BytesIO()
    workbook.save(buffer)

    response = client.post(
        "/api/students/import",
        files={
            "file": (
                "roster.xlsx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 1

    student = client.get("/api/students").json()["items"][0]
    assert student["registration_number"] == "EC001"
    assert student["branch"] == "ECE"
    assert student["cgpa"] == 9.0
    assert student["is_active"] is True


def test_import_requires_officer_role_and_authentication(client, client_no_auth, student_client):
    assert (
        client_no_auth.post(
            "/api/students/import",
            files={"file": ("roster.csv", ROSTER_CSV, "text/csv")},
        ).status_code
        == 401
    )
    assert (
        student_client.post(
            "/api/students/import",
            files={"file": ("roster.csv", ROSTER_CSV, "text/csv")},
        ).status_code
        == 401
    )

    created = client.post(
        "/api/auth/register",
        json={
            "username": "viewer_roster",
            "email": "viewer_roster@college.edu",
            "password": "viewerpass",
            "role": "viewer",
        },
    )
    assert created.status_code == 201
    token = client.post(
        "/api/auth/login",
        json={"username": "viewer_roster", "password": "viewerpass"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert (
        client.post(
            "/api/students/import",
            headers=headers,
            files={"file": ("roster.csv", ROSTER_CSV, "text/csv")},
        ).status_code
        == 403
    )
    # Viewers may still read the roster.
    listed = client.get("/api/students", headers=headers)
    assert listed.status_code == 200


def test_list_search_filters_and_pagination(client):
    assert _import(client, ROSTER_CSV).status_code == 200

    assert client.get("/api/students", params={"search": "asha"}).json()["total"] == 1
    assert client.get("/api/students", params={"search": "1RV21CS002"}).json()["total"] == 1
    assert client.get("/api/students", params={"branch": "ISE"}).json()["total"] == 1
    assert client.get("/api/students", params={"academic_year": "2025-26"}).json()["total"] == 2
    assert client.get("/api/students", params={"academic_year": "2024-25"}).json()["total"] == 0
    assert client.get("/api/students", params={"is_active": "false"}).json()["total"] == 0

    page = client.get("/api/students", params={"limit": 1, "skip": 1}).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
    assert page["items"][0]["name"] == "Ravi Kumar"


PLACEMENT_CSV = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Asha Rao,1RV21CS001,CSE,SDE,12,2026-01-15\n"
)


def test_detail_includes_placement_history_and_portal_link(client):
    # The register creates the student first; the roster import then enriches
    # the same row by registration number instead of duplicating it.
    imported = client.post(
        "/api/bulk-import/csv",
        params={"company_name": "Acme Corp"},
        files={"file": ("placements.csv", PLACEMENT_CSV, "text/csv")},
    )
    assert imported.status_code == 200
    assert _import(client, ROSTER_CSV).status_code == 200

    page = client.get("/api/students", params={"search": "1RV21CS001"}).json()
    assert page["total"] == 1
    student_id = page["items"][0]["id"]
    assert page["items"][0]["placement_count"] == 1

    detail = client.get(f"/api/students/{student_id}").json()
    assert detail["email"] == "asha@college.edu"
    assert len(detail["placements"]) == 1
    placement = detail["placements"][0]
    assert placement["company_name"] == "Acme Corp"
    assert placement["job_role"] == "SDE"
    assert placement["package"] == "12"
    assert placement["approval_status"] == "approved"

    # Once the student registers on the portal, the roster row surfaces it.
    register = client.post(
        "/api/auth/student/register",
        json={
            "email": "asha@college.edu",
            "password": "studentpass",
            "name": "Asha Rao",
            "roll_number": "1RV21CS001",
            "branch": "CSE",
        },
    )
    assert register.status_code == 201
    detail = client.get(f"/api/students/{student_id}").json()
    assert detail["has_portal_account"] is True
    assert detail["portal_verified"] is False

    assert client.get("/api/students/99999").status_code == 404


def test_officer_can_edit_master_data_with_audit_and_validation(client):
    assert _import(client, ROSTER_CSV).status_code == 200
    student_id = client.get("/api/students", params={"search": "Asha"}).json()["items"][0]["id"]

    response = client.put(
        f"/api/students/{student_id}",
        json={
            "cgpa": 9.2,
            "email": "asha.rao@college.edu",
            "phone": "",
            "is_active": False,
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["cgpa"] == 9.2
    assert updated["email"] == "asha.rao@college.edu"
    assert updated["phone"] is None
    assert updated["is_active"] is False

    logs = client.get(
        "/api/audit", params={"table_name": "students", "action": "update"}
    ).json()
    assert len(logs) == 1
    assert logs[0]["record_id"] == student_id

    # Persisted
    fresh = client.get(f"/api/students/{student_id}").json()
    assert fresh["cgpa"] == 9.2
    assert fresh["is_active"] is False

    assert client.put(f"/api/students/{student_id}", json={"email": "not-an-email"}).status_code == 422
    assert client.put(f"/api/students/{student_id}", json={"cgpa": 11}).status_code == 422
    assert client.put(f"/api/students/{student_id}", json={"backlogs": -1}).status_code == 422
    assert client.put(f"/api/students/{student_id}", json={"is_active": None}).status_code == 422
    assert client.put(f"/api/students/{student_id}", json={"name": ""}).status_code == 422
    assert client.put("/api/students/424242", json={"cgpa": 8}).status_code == 404
