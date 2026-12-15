"""Bulk import: header aliases, duplicate handling and template."""

from __future__ import annotations

MESSY_CSV = (
    "Name,Reg. No,Dept,Role,CTC,Offer Date\n"
    "Ravi K,1RV21CS002,CSE,Software Engineer,7.5,15-01-2026\n"
    "Ravi K,1RV21CS002,CSE,Software Engineer,7.5,15-01-2026\n"
    "Sneha M,1RV21CS003,ISE,QA Engineer,6,bad-date\n"
)


def test_template_download(client):
    response = client.get("/api/bulk-import/template")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "student_name" in response.text
    assert "registration_number" in response.text


def test_import_with_header_aliases_and_duplicate_rows(client):
    response = client.post(
        "/api/bulk-import/csv",
        params={"company_name": "Acme Corp"},
        files={"file": ("messy.csv", MESSY_CSV, "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()

    assert result["imported"] == 2
    assert result["skipped_duplicates"] == 1
    assert result["total"] == 3
    # The unreadable date is reported but the row is still imported.
    assert any("bad-date" in error for error in result["errors"])

    records = client.get("/api/records").json()
    assert len(records) == 2
    packages = {record["student_name"]: record["package"] for record in records}
    assert packages["Ravi K"] == "7.5"


def test_reimport_skips_existing_rows(client):
    payload = (
        "student_name,registration_number,branch,job_role,package,selection_date\n"
        "Ravi K,1RV21CS002,CSE,SDE,7.5,2026-01-15\n"
    )
    for _ in range(2):
        response = client.post(
            "/api/bulk-import/csv",
            params={"company_name": "Acme Corp"},
            files={"file": ("data.csv", payload, "text/csv")},
        )
        assert response.status_code == 200

    assert client.get("/api/records").json() != []
    second = response.json()
    assert second["imported"] == 0
    assert second["skipped_duplicates"] == 1


def test_missing_name_column_is_explained(client):
    payload = "roll,branch,role\n1RV21CS002,CSE,SDE\n"
    response = client.post(
        "/api/bulk-import/csv",
        params={"company_name": "Acme Corp"},
        files={"file": ("data.csv", payload, "text/csv")},
    )
    assert response.status_code == 200
    assert any("student name column" in error for error in response.json()["errors"])


def test_empty_file_rejected(client):
    response = client.post(
        "/api/bulk-import/csv",
        params={"company_name": "Acme Corp"},
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert response.status_code == 400


def test_import_requires_officer(client, student_client):
    response = student_client.post(
        "/api/bulk-import/csv",
        params={"company_name": "Acme Corp"},
        files={"file": ("data.csv", MESSY_CSV, "text/csv")},
    )
    assert response.status_code == 401


def test_import_writes_audit_log(client):
    client.post(
        "/api/bulk-import/csv",
        params={"company_name": "Acme Corp"},
        files={"file": ("data.csv", MESSY_CSV, "text/csv")},
    )
    logs = client.get("/api/audit", params={"table_name": "placement_records"}).json()
    actions = [log["action"] for log in logs]
    assert "bulk_import" in actions
