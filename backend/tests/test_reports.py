"""PDF reports: generation, filtering and the status-parameter regression."""

from __future__ import annotations

CSV = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Asha Rao,1RV21CS001,CSE,SDE,12,2026-01-15\n"
    "Ravi Kumar,1RV21CS002,CSE,Analyst,8,2026-01-20\n"
)


def _seed(client):
    response = client.post(
        "/api/bulk-import/csv",
        params={"company_name": "Acme Corp"},
        files={"file": ("data.csv", CSV, "text/csv")},
    )
    assert response.status_code == 200


def test_placement_report_is_a_pdf(client):
    _seed(client)
    response = client.get("/api/reports/placement")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_placement_report_with_status_filter(client):
    """Regression: the `status` query parameter used to shadow fastapi.status."""
    _seed(client)
    response = client.get("/api/reports/placement", params={"status": "Selected"})
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")


def test_company_and_branch_reports(client):
    _seed(client)

    company = client.get("/api/reports/company/Acme Corp")
    assert company.status_code == 200
    assert company.content.startswith(b"%PDF")

    branch = client.get("/api/reports/branch/CSE")
    assert branch.status_code == 200
    assert branch.content.startswith(b"%PDF")


def test_reports_require_authentication(client_no_auth):
    assert client_no_auth.get("/api/reports/placement").status_code == 401
