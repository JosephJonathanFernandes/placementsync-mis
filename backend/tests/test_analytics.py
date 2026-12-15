"""Analytics: portable aggregation, package parsing and access control."""

from __future__ import annotations

CSV_ACME = (
    "student_name,Reg. No,Branch,Role,CTC,Date\n"
    "Asha Rao,1RV21CS001,CSE,SDE,12,2026-01-15\n"
    "Ravi Kumar,1RV21CS002,CSE,Analyst,8.5,2026-02-01\n"
)
CSV_BETA = (
    "student_name,Reg. No,Branch,Role,CTC,Date\n"
    "Meera Nair,1RV21EC010,ECE,Designer,18,2026-02-10\n"
)
CSV_GAMMA = (
    "student_name,Reg. No,Branch,Role,CTC,Date\n"
    "Sanjay P,1RV21ME020,ME,Graduate Trainee,Not disclosed,2026-03-01\n"
)


def _import(client, csv_text: str, company: str):
    return client.post(
        "/api/bulk-import/csv",
        params={"company_name": company},
        files={"file": ("data.csv", csv_text, "text/csv")},
    )


def _seed(client):
    assert _import(client, CSV_ACME, "Acme Corp").status_code == 200
    assert _import(client, CSV_BETA, "Beta Ltd").status_code == 200
    assert _import(client, CSV_GAMMA, "Gamma Inc").status_code == 200


def test_dashboard_aggregates_register(client):
    _seed(client)
    stats = client.get("/api/analytics/dashboard").json()

    assert stats["total_placements"] == 4
    assert stats["total_students"] == 4
    assert stats["unique_students_placed"] == 4
    assert stats["total_companies"] == 3
    assert stats["highest_package"] == 18.0
    # "Not disclosed" is ignored rather than treated as zero.
    assert stats["average_package"] == 12.83
    assert stats["placement_rate"] == 100.0

    companies = {row["company"]: row["count"] for row in stats["company_statistics"]}
    assert companies["Acme Corp"] == 2
    branches = {row["branch"]: row["count"] for row in stats["branch_statistics"]}
    assert branches["CSE"] == 2


def test_package_distribution_bands(client):
    _seed(client)
    distribution = client.get("/api/analytics/packages").json()
    assert distribution["6-10 LPA"] == 1
    assert distribution["10-15 LPA"] == 1
    assert distribution["15-20 LPA"] == 1
    assert distribution["0-6 LPA"] == 0


def test_branch_packages_and_repeat_hiring(client):
    _seed(client)
    rows = client.get("/api/analytics/branches").json()
    by_branch = {row["branch"]: row for row in rows}
    assert by_branch["CSE"]["average_package"] == 10.25
    assert by_branch["CSE"]["highest_package"] == 12.0
    assert by_branch["CSE"]["count"] == 2

    repeat = client.get("/api/analytics/companies/repeat").json()
    assert [row["company"] for row in repeat] == ["Acme Corp"]
    assert repeat[0]["placements"] == 2


def test_trends_and_year_comparison(client):
    _seed(client)
    trends = client.get("/api/analytics/trends", params={"months": 24}).json()
    assert trends["labels"] == sorted(trends["labels"])
    assert sum(trends["values"]) == 4

    years = client.get("/api/analytics/years").json()
    assert years["labels"] == ["2026"]
    assert years["values"] == [4]


def test_funnel_counts_submissions(client, student_client):
    student_client.post(
        "/api/student/submissions",
        json={"company_name": "Acme Corp", "job_role": "SDE", "package": "12"},
    )
    student_client.post(
        "/api/student/placements",
        json={"company_name": "Beta Ltd", "status": "interviewed"},
    )

    funnel = client.get("/api/analytics/funnel").json()
    assert funnel["submissions"]["pending"] == 1
    assert funnel["submissions"]["approved"] == 0
    stages = {row["stage"]: row["count"] for row in funnel["stages"]}
    assert stages["Interviewed"] == 1


def test_prediction_is_transparent(client, student_client):
    profile_id = student_client.get("/api/student/profile").json()["id"]
    prediction = client.get(f"/api/analytics/predict/{profile_id}").json()

    assert prediction["student_name"] == "Asha Rao"
    assert 0 <= prediction["placement_probability"] <= 100
    assert prediction["factors"]
    assert prediction["recommendation"]


def test_prediction_unknown_student(client):
    response = client.get("/api/analytics/predict/9999").json()
    assert response.get("error") == "Student not found"


def test_viewer_cannot_read_officer_analytics(client):
    created = client.post(
        "/api/auth/register",
        json={
            "username": "viewer1",
            "email": "viewer1@college.edu",
            "password": "viewerpass",
            "role": "viewer",
        },
    )
    assert created.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={"username": "viewer1", "password": "viewerpass"},
    )
    token = login.json()["access_token"]

    response = client.get(
        "/api/analytics/dashboard",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
