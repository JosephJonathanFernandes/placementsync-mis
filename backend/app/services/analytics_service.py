"""Advanced analytics service (Phase 21).

All aggregation is done with portable SQLAlchemy plus small Python passes over
the result set. That keeps the exact same code working on SQLite (local) and
PostgreSQL (production), which ``date_trunc`` / ``strftime`` do not.

The register is the source of truth: analytics read from ``placement_records``
joined to ``students`` and ``companies``. Portal accounts are reported
separately and never inflate placement numbers.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from app.models.company import Company
from app.models.placement_record import PlacementRecord
from app.models.student import Student
from app.models.student_user import StudentPlacementRecord, StudentUser

APPROVED = "approved"


def parse_package(value: str | None) -> float | None:
    """Pull the first number out of a free-text package such as '12 LPA'."""
    if not value:
        return None
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", str(value))
    return float(match.group(1)) if match else None


def _approved_records(db) -> list[PlacementRecord]:
    return (
        db.query(PlacementRecord)
        .filter(PlacementRecord.approval_status == APPROVED)
        .all()
    )


class AnalyticsService:
    """Analytics engine for placement data."""

    @staticmethod
    def get_dashboard_stats(db) -> dict[str, Any]:
        records = _approved_records(db)
        total_students = db.query(Student).count()

        placed_student_ids = {record.student_id for record in records}
        packages = [
            value
            for value in (parse_package(record.package) for record in records)
            if value is not None
        ]

        branch_counts: Counter[str] = Counter()
        for record in records:
            branch = record.student.branch if record.student else None
            branch_counts[branch or "Unknown"] += 1

        company_counts: Counter[str] = Counter()
        for record in records:
            company = record.company.name if record.company else None
            company_counts[company or "Unknown"] += 1

        portal_accounts = db.query(StudentUser).count()
        pending_submissions = (
            db.query(PlacementRecord)
            .filter(PlacementRecord.approval_status == "pending")
            .count()
        )

        return {
            "total_students": total_students,
            "total_placements": len(records),
            "unique_students_placed": len(placed_student_ids),
            "total_companies": len(company_counts),
            "placement_rate": (
                round(len(placed_student_ids) / total_students * 100, 2)
                if total_students
                else 0.0
            ),
            "highest_package": max(packages) if packages else None,
            "average_package": (
                round(sum(packages) / len(packages), 2) if packages else None
            ),
            "portal_accounts": portal_accounts,
            "pending_submissions": pending_submissions,
            "branch_statistics": [
                {"branch": branch, "count": count}
                for branch, count in branch_counts.most_common()
            ],
            "company_statistics": [
                {"company": company, "count": count}
                for company, count in company_counts.most_common(20)
            ],
        }

    @staticmethod
    def get_placement_trends(db, months: int = 12) -> dict[str, Any]:
        """Placements per month for the last ``months`` months."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=30 * months)
        buckets: Counter[str] = Counter()

        for record in _approved_records(db):
            when = record.selection_date or record.created_at
            if when is None:
                continue
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            if when < cutoff:
                continue
            buckets[when.strftime("%Y-%m")] += 1

        labels = sorted(buckets)
        return {"labels": labels, "values": [buckets[label] for label in labels]}

    @staticmethod
    def get_package_distribution(db) -> dict[str, int]:
        """Histogram of package bands (numeric values only)."""
        bands = ["0-6 LPA", "6-10 LPA", "10-15 LPA", "15-20 LPA", "20+ LPA"]
        histogram = {band: 0 for band in bands}

        for record in _approved_records(db):
            value = parse_package(record.package)
            if value is None:
                continue
            if value < 6:
                histogram["0-6 LPA"] += 1
            elif value < 10:
                histogram["6-10 LPA"] += 1
            elif value < 15:
                histogram["10-15 LPA"] += 1
            elif value < 20:
                histogram["15-20 LPA"] += 1
            else:
                histogram["20+ LPA"] += 1

        return histogram

    @staticmethod
    def get_company_repeat_hiring(db) -> list[dict[str, Any]]:
        """Companies with more than one approved placement."""
        counts = Counter(
            record.company.name
            for record in _approved_records(db)
            if record.company is not None
        )
        return [
            {"company": company, "placements": count}
            for company, count in counts.most_common(20)
            if count > 1
        ]

    @staticmethod
    def get_academic_year_comparison(db) -> dict[str, Any]:
        """Placements per calendar year, derived from the selection date."""
        buckets: Counter[str] = Counter()
        for record in _approved_records(db):
            when = record.selection_date
            if when is None:
                continue
            buckets[str(when.year)] += 1

        labels = sorted(buckets)
        return {"labels": labels, "values": [buckets[label] for label in labels]}

    @staticmethod
    def get_branch_wise_package(db) -> list[dict[str, Any]]:
        """Average and highest package per branch."""
        by_branch: dict[str, list[float]] = defaultdict(list)
        for record in _approved_records(db):
            value = parse_package(record.package)
            if value is None:
                continue
            branch = record.student.branch if record.student else None
            by_branch[branch or "Unknown"].append(value)

        rows = []
        for branch, values in by_branch.items():
            rows.append(
                {
                    "branch": branch,
                    "average_package": round(sum(values) / len(values), 2),
                    "highest_package": max(values),
                    "count": len(values),
                }
            )
        return sorted(rows, key=lambda row: row["average_package"], reverse=True)

    @staticmethod
    def get_funnel(db) -> dict[str, Any]:
        """Application funnel from the student tracker plus register outcomes."""
        tracker = db.query(StudentPlacementRecord).all()
        stages = ["applied", "interviewed", "selected", "offered", "joined", "rejected"]
        tracker_counts = Counter((entry.status or "applied").lower() for entry in tracker)

        submissions = db.query(PlacementRecord).all()
        submission_counts = Counter(record.approval_status for record in submissions)

        return {
            "stages": [
                {"stage": stage.title(), "count": tracker_counts.get(stage, 0)}
                for stage in stages
            ],
            "submissions": {
                "pending": submission_counts.get("pending", 0),
                "approved": submission_counts.get(APPROVED, 0),
                "rejected": submission_counts.get("rejected", 0),
            },
        }

    @staticmethod
    def get_placement_prediction(db, student_id: int) -> dict[str, Any]:
        """Heuristic placement readiness score for a student portal account.

        This is a transparent rule-based score, not a model: every factor that
        contributed is returned so an officer can audit it.
        """
        student = db.query(StudentUser).filter(StudentUser.id == student_id).first()
        if not student:
            return {"error": "Student not found"}

        score = 0
        factors: list[str] = []

        cgpa: float | None = None
        if student.cgpa:
            try:
                cgpa = float(student.cgpa)
            except (TypeError, ValueError):
                cgpa = None
        if cgpa is not None:
            if cgpa >= 8.0:
                score += 35
                factors.append("CGPA 8.0 or above (+35)")
            elif cgpa >= 7.0:
                score += 25
                factors.append("CGPA between 7.0 and 8.0 (+25)")
            elif cgpa >= 6.0:
                score += 15
                factors.append("CGPA between 6.0 and 7.0 (+15)")
            else:
                factors.append("CGPA below 6.0 (+0)")

        tracker_entries = (
            db.query(StudentPlacementRecord)
            .filter(StudentPlacementRecord.student_id == student.id)
            .count()
        )
        if tracker_entries:
            score += 20
            factors.append(f"Tracking {tracker_entries} application(s) (+20)")

        selected = (
            db.query(StudentPlacementRecord)
            .filter(
                StudentPlacementRecord.student_id == student.id,
                StudentPlacementRecord.status.in_(["selected", "offered", "joined"]),
            )
            .count()
        )
        if selected:
            score += 30
            factors.append("Already selected by a company (+30)")

        if (student.branch or "").upper() in {"CSE", "IT", "ECE", "AIML", "DS"}:
            score += 15
            factors.append("High-demand branch (+15)")

        probability = max(0, min(100, score))
        return {
            "student_id": student.id,
            "student_name": student.name,
            "placement_probability": probability,
            "factors": factors,
            "recommendation": (
                "Strong placement readiness"
                if probability >= 70
                else "Moderate readiness, keep applying"
                if probability >= 40
                else "Needs support: CGPA and applications"
            ),
        }


analytics_service = AnalyticsService()
