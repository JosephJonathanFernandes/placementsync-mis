"""Institution report: cohort metrics, year filter, public aggregates and PDF."""

from __future__ import annotations

import json

from app.core.database import get_session_factory
from app.models.student_user import StudentUser
from app.models.tracking import (
    EntrepreneurshipTracking,
    GovernmentJobTracking,
    HigherStudiesTracking,
)

ROSTER = (
    "name,registration_number,branch,email,phone,cgpa,backlogs,academic_year,is_active\n"
    "Asha Rao,CS001,CSE,asha@college.edu,9000000001,8.7,0,2025-26,true\n"
    "Ravi Kumar,CS002,CSE,ravi@college.edu,9000000002,7.5,1,2025-26,true\n"
    "Neha Shah,CS003,CSE,neha@college.edu,9000000003,8.1,0,2025-26,true\n"
    "Meera Nair,EC001,ECE,meera@college.edu,9000000004,9.0,0,2025-26,true\n"
    "Sanjay P,EC002,ECE,sanjay@college.edu,9000000005,6.8,2,2024-25,false\n"
)

ACME = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Asha Rao,CS001,CSE,SDE,12,2026-01-15\n"
    "Ravi Kumar,CS002,CSE,SDE,8,2026-02-01\n"
)
BETA = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Ravi Kumar,CS002,CSE,Analyst,6,2026-02-10\n"
    "Meera Nair,EC001,ECE,Designer,18,2026-03-01\n"
)
GAMMA = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Sanjay P,EC002,ECE,Graduate Trainee,10,2026-03-05\n"
)


def _seed(client):
    roster = client.post(
        "/api/students/import",
        files={"file": ("roster.csv", ROSTER, "text/csv")},
    )
    assert roster.status_code == 200, roster.text
    assert roster.json()["created"] == 5

    for company, csv_text in (("Acme Corp", ACME), ("Beta Ltd", BETA), ("Gamma Inc", GAMMA)):
        response = client.post(
            "/api/bulk-import/csv",
            params={"company_name": company},
            files={"file": ("placements.csv", csv_text, "text/csv")},
        )
        assert response.status_code == 200, response.text


def _add_outcomes(academic_year: str = "2025-26") -> None:
    db = get_session_factory()()
    try:
        student = StudentUser(
            email="outcomes@college.edu",
            password_hash="not-used",
            name="Outcome Student",
            roll_number="OUT001",
            academic_year=academic_year,
        )
        db.add(student)
        db.flush()
        db.add(
            HigherStudiesTracking(
                student_id=student.id, exam_name="GRE", is_admitted=True
            )
        )
        db.add(
            GovernmentJobTracking(
                student_id=student.id, exam_name="UPSC", is_selected=True
            )
        )
        db.add(
            EntrepreneurshipTracking(
                student_id=student.id, startup_name="Campus Labs", is_active=True
            )
        )
        db.commit()
    finally:
        db.close()


def test_institution_report_all_years(client):
    _seed(client)
    report = client.get("/api/analytics/institution").json()

    assert report["academic_year"] is None
    assert report["scope"] == "All years"
    assert report["total_students"] == 5
    assert report["active_students"] == 4
    assert report["placed_students"] == 4
    assert report["total_offers"] == 5
    assert report["placement_rate"] == 80.0
    assert report["total_recruiters"] == 3
    assert report["highest_package"] == 18.0
    assert report["average_package"] == 10.8
    assert report["median_package"] == 10.0
    assert report["offers_per_student"] == 1.0
    assert report["offers_per_placed_student"] == 1.25
    assert report["available_academic_years"] == ["2025-26", "2024-25"]
    assert report["package_distribution"] == {
        "0-6 LPA": 0,
        "6-10 LPA": 2,
        "10-15 LPA": 2,
        "15-20 LPA": 1,
        "20+ LPA": 0,
    }

    branches = {row["branch"]: row for row in report["branch_stats"]}
    assert [row["branch"] for row in report["branch_stats"]] == ["ECE", "CSE"]
    assert branches["CSE"]["students"] == 3
    assert branches["CSE"]["active_students"] == 3
    assert branches["CSE"]["placed_students"] == 2
    assert branches["CSE"]["offers"] == 3
    assert branches["CSE"]["placement_rate"] == 66.67
    assert branches["CSE"]["highest_package"] == 12.0
    assert branches["CSE"]["average_package"] == 8.67
    assert branches["CSE"]["median_package"] == 8.0
    assert branches["ECE"]["students"] == 2
    assert branches["ECE"]["active_students"] == 1
    assert branches["ECE"]["placed_students"] == 2
    assert branches["ECE"]["placement_rate"] == 100.0
    assert branches["ECE"]["average_package"] == 14.0
    assert branches["ECE"]["median_package"] == 14.0

    recruiters = {row["company"]: row for row in report["top_recruiters"]}
    assert [row["company"] for row in report["top_recruiters"]] == [
        "Acme Corp",
        "Beta Ltd",
        "Gamma Inc",
    ]
    assert recruiters["Acme Corp"]["offers"] == 2
    assert recruiters["Acme Corp"]["unique_students"] == 2
    assert recruiters["Acme Corp"]["average_package"] == 10.0
    assert recruiters["Beta Ltd"]["highest_package"] == 18.0
    assert recruiters["Gamma Inc"]["unique_students"] == 1


def test_institution_report_filters_by_academic_year(client):
    _seed(client)

    current = client.get(
        "/api/analytics/institution", params={"academic_year": "2025-26"}
    ).json()
    assert current["scope"] == "2025-26"
    assert current["total_students"] == 4
    assert current["active_students"] == 4
    assert current["placed_students"] == 3
    assert current["total_offers"] == 4
    assert current["placement_rate"] == 75.0
    assert current["highest_package"] == 18.0
    assert current["average_package"] == 11.0
    assert current["median_package"] == 10.0
    assert current["total_recruiters"] == 2
    assert current["offers_per_placed_student"] == 1.33
    branches = {row["branch"]: row for row in current["branch_stats"]}
    assert branches["CSE"]["students"] == 3
    assert branches["ECE"]["students"] == 1
    assert branches["ECE"]["offers"] == 1

    previous = client.get(
        "/api/analytics/institution", params={"academic_year": "2024-25"}
    ).json()
    assert previous["total_students"] == 1
    assert previous["active_students"] == 0
    assert previous["placed_students"] == 1
    assert previous["placement_rate"] == 100.0
    assert previous["highest_package"] == 10.0
    assert previous["total_recruiters"] == 1
    assert previous["branch_stats"][0]["active_students"] == 0

    empty = client.get(
        "/api/analytics/institution", params={"academic_year": "2023-24"}
    ).json()
    assert empty["total_students"] == 0
    assert empty["placement_rate"] == 0.0
    assert empty["branch_stats"] == []
    assert empty["top_recruiters"] == []
    assert empty["highest_package"] is None


def test_institution_report_counts_other_outcomes(client):
    _seed(client)
    _add_outcomes("2025-26")

    report = client.get("/api/analytics/institution").json()
    assert report["outcomes"] == {
        "higher_studies_admitted": 1,
        "government_jobs_selected": 1,
        "active_startups": 1,
    }

    current = client.get(
        "/api/analytics/institution", params={"academic_year": "2025-26"}
    ).json()
    assert current["outcomes"]["higher_studies_admitted"] == 1

    previous = client.get(
        "/api/analytics/institution", params={"academic_year": "2024-25"}
    ).json()
    assert previous["outcomes"] == {
        "higher_studies_admitted": 0,
        "government_jobs_selected": 0,
        "active_startups": 0,
    }


def test_public_stats_are_aggregate_only_and_need_no_auth(client, client_no_auth):
    _seed(client)

    response = client_no_auth.get("/api/public/placement-stats")
    assert response.status_code == 200
    stats = response.json()
    assert stats["total_students"] == 5
    assert stats["placed_students"] == 4
    assert stats["placement_rate"] == 80.0
    assert stats["total_offers"] == 5
    assert stats["median_package"] == 10.0
    assert len(stats["branch_stats"]) == 2
    assert stats["top_recruiters"][0]["company"] == "Acme Corp"

    serialised = json.dumps(stats)
    for personal in (
        "Asha",
        "Ravi",
        "Meera",
        "CS001",
        "asha@college.edu",
        "9000000001",
    ):
        assert personal not in serialised
    assert "student_name" not in stats
    assert "email" not in serialised

    filtered = client_no_auth.get(
        "/api/public/placement-stats", params={"academic_year": "2025-26"}
    ).json()
    assert filtered["total_students"] == 4
    assert filtered["placement_rate"] == 75.0


def test_empty_database_report_has_no_division_by_zero(client):
    report = client.get("/api/analytics/institution").json()
    assert report["total_students"] == 0
    assert report["placed_students"] == 0
    assert report["placement_rate"] == 0.0
    assert report["offers_per_student"] == 0.0
    assert report["offers_per_placed_student"] == 0.0
    assert report["highest_package"] is None
    assert report["branch_stats"] == []
    assert report["top_recruiters"] == []

    pdf = client.get("/api/reports/institution")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_institution_pdf(client, client_no_auth):
    _seed(client)

    response = client.get("/api/reports/institution")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert "institution_report.pdf" in response.headers["content-disposition"]

    filtered = client.get(
        "/api/reports/institution", params={"academic_year": "2025-26"}
    )
    assert filtered.status_code == 200
    assert filtered.content.startswith(b"%PDF")
    assert "institution_report_2025-26.pdf" in filtered.headers["content-disposition"]

    assert client_no_auth.get("/api/reports/institution").status_code == 401


def test_institution_report_is_officer_only(client):
    created = client.post(
        "/api/auth/register",
        json={
            "username": "viewer_institution",
            "email": "viewer_institution@college.edu",
            "password": "viewerpass",
            "role": "viewer",
        },
    )
    assert created.status_code == 201
    token = client.post(
        "/api/auth/login",
        json={"username": "viewer_institution", "password": "viewerpass"},
    ).json()["access_token"]

    assert (
        client.get(
            "/api/analytics/institution",
            headers={"Authorization": f"Bearer {token}"},
        ).status_code
        == 403
    )
