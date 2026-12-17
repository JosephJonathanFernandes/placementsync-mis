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
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from app.models.company import Company
from app.models.placement_record import PlacementRecord
from app.models.student import Student
from app.models.student_user import StudentPlacementRecord, StudentUser
from app.models.tracking import (
    EntrepreneurshipTracking,
    GovernmentJobTracking,
    HigherStudiesTracking,
)

APPROVED = "approved"

PACKAGE_BANDS = ["0-6 LPA", "6-10 LPA", "10-15 LPA", "15-20 LPA", "20+ LPA"]

OFFER_STATUSES = ["offered", "accepted", "declined", "joined", "revoked"]
ACTIVE_OFFER_STATUSES = {"offered", "accepted", "joined"}
ACCEPTED_OFFER_STATUSES = {"accepted", "joined"}


def offer_status_of(record: PlacementRecord) -> str:
    status = (getattr(record, "offer_status", None) or "offered").strip().lower()
    return status if status in OFFER_STATUSES else "offered"


def _offer_lifecycle(records: list[PlacementRecord]) -> dict[str, Any]:
    """Aggregate offer outcomes for a scoped set of approved records."""
    counts = {status: 0 for status in OFFER_STATUSES}
    for record in records:
        counts[offer_status_of(record)] += 1

    student_ids = {record.student_id for record in records}
    accepted_ids = {
        record.student_id
        for record in records
        if offer_status_of(record) in ACCEPTED_OFFER_STATUSES
    }
    joined_ids = {
        record.student_id
        for record in records
        if offer_status_of(record) == "joined"
    }
    return {
        "total_offers": len(records),
        "by_status": counts,
        "students_with_offers": len(student_ids),
        "students_accepted": len(accepted_ids),
        "students_joined": len(joined_ids),
        "acceptance_rate": (
            round(len(accepted_ids) / len(student_ids) * 100, 2)
            if student_ids
            else 0.0
        ),
        "joining_rate": (
            round(len(joined_ids) / len(student_ids) * 100, 2)
            if student_ids
            else 0.0
        ),
    }


def _scoped_records(db, academic_year: str | None) -> list[PlacementRecord]:
    if not academic_year:
        return _approved_records(db)
    student_ids = [
        sid
        for (sid,) in db.query(Student.id)
        .filter(Student.academic_year == academic_year)
        .all()
    ]
    if not student_ids:
        return []
    return (
        db.query(PlacementRecord)
        .filter(
            PlacementRecord.approval_status == APPROVED,
            PlacementRecord.student_id.in_(student_ids),
        )
        .all()
    )


def package_band(value: float) -> str:
    """Map a numeric package to the histogram band used across the UI."""
    if value < 6:
        return "0-6 LPA"
    if value < 10:
        return "6-10 LPA"
    if value < 15:
        return "10-15 LPA"
    if value < 20:
        return "15-20 LPA"
    return "20+ LPA"


def _package_summary(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"highest": None, "average": None, "median": None}
    return {
        "highest": max(values),
        "average": round(sum(values) / len(values), 2),
        "median": round(float(statistics.median(values)), 2),
    }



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
        histogram = {band: 0 for band in PACKAGE_BANDS}

        for record in _approved_records(db):
            value = parse_package(record.package)
            if value is None:
                continue
            histogram[package_band(value)] += 1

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
    def get_offer_analytics(
        db, academic_year: str | None = None
    ) -> dict[str, Any]:
        """Offer lifecycle analytics: status counts, student rates and breakdowns.

        Rates are student-based: a student who accepted one offer and declined
        another counts once in the numerator. Only approved register records are
        included, so pending submissions never appear as offers.
        """
        records = _scoped_records(db, academic_year)
        lifecycle = _offer_lifecycle(records)
        now = datetime.now(timezone.utc)

        def _breakdown(name_key: str, key_fn) -> list[dict[str, Any]]:
            groups: dict[str, list[PlacementRecord]] = defaultdict(list)
            for record in records:
                groups[key_fn(record)].append(record)
            rows: list[dict[str, Any]] = []
            for name, group in groups.items():
                student_ids = {record.student_id for record in group}
                counts = {status: 0 for status in OFFER_STATUSES}
                for record in group:
                    counts[offer_status_of(record)] += 1
                accepted = {
                    record.student_id
                    for record in group
                    if offer_status_of(record) in ACCEPTED_OFFER_STATUSES
                }
                joined = {
                    record.student_id
                    for record in group
                    if offer_status_of(record) == "joined"
                }
                rows.append(
                    {
                        name_key: name,
                        "offers": len(group),
                        "by_status": counts,
                        "students_accepted": len(accepted),
                        "students_joined": len(joined),
                        "acceptance_rate": (
                            round(len(accepted) / len(student_ids) * 100, 2)
                            if student_ids
                            else 0.0
                        ),
                    }
                )
            rows.sort(key=lambda row: (-row["offers"], str(row[name_key])))
            return rows

        upcoming: list[dict[str, Any]] = []
        for record in records:
            if (
                offer_status_of(record) not in ACTIVE_OFFER_STATUSES
                or record.offer_deadline is None
            ):
                continue
            deadline = record.offer_deadline
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            if deadline < now:
                continue
            upcoming.append(
                {
                    "id": record.id,
                    "company_name": record.company.name if record.company else None,
                    "student_name": record.student.name if record.student else None,
                    "registration_number": (
                        record.student.registration_number if record.student else None
                    ),
                    "job_role": record.job_role,
                    "package": record.package,
                    "offer_status": offer_status_of(record),
                    "offer_deadline": deadline,
                    "days_left": max(0, (deadline - now).days),
                }
            )
        upcoming.sort(key=lambda row: row["offer_deadline"])

        available_years = [
            year
            for (year,) in db.query(Student.academic_year)
            .filter(Student.academic_year.is_not(None))
            .distinct()
            .order_by(Student.academic_year.desc())
            .all()
        ]

        return {
            "academic_year": academic_year,
            "scope": academic_year or "All years",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "available_academic_years": available_years,
            "total_offers": lifecycle["total_offers"],
            "offers_by_status": lifecycle["by_status"],
            "students_with_offers": lifecycle["students_with_offers"],
            "students_accepted": lifecycle["students_accepted"],
            "students_joined": lifecycle["students_joined"],
            "acceptance_rate": lifecycle["acceptance_rate"],
            "joining_rate": lifecycle["joining_rate"],
            "by_branch": _breakdown(
                "branch",
                lambda record: (
                    (record.student.branch if record.student else None) or "Unknown"
                ),
            ),
            "by_company": _breakdown(
                "company",
                lambda record: (
                    (record.company.name if record.company else None) or "Unknown"
                ),
            ),
            "upcoming_deadlines": upcoming[:20],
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


    @staticmethod
    def get_institution_report(db, academic_year: str | None = None) -> dict[str, Any]:
        """Institution-wide placement pack (NAAC/NIRF style).

        The cohort is the roster: students, optionally filtered by
        ``academic_year``. Only approved register records count as offers, so a
        pending student submission never inflates an official number. Personal
        data is deliberately absent — this is the same shape the public endpoint
        exposes, with extra internal detail.
        """
        student_query = db.query(Student)
        if academic_year:
            student_query = student_query.filter(Student.academic_year == academic_year)
        students = student_query.all()
        student_ids = {student.id for student in students}

        if academic_year:
            records = (
                db.query(PlacementRecord)
                .filter(
                    PlacementRecord.approval_status == APPROVED,
                    PlacementRecord.student_id.in_(student_ids),
                )
                .all()
                if student_ids
                else []
            )
        else:
            records = _approved_records(db)

        packages = [
            value
            for value in (parse_package(record.package) for record in records)
            if value is not None
        ]
        summary = _package_summary(packages)

        placed_ids = {record.student_id for record in records}
        total_students = len(students)
        active_students = sum(1 for student in students if student.is_active)

        distribution = {band: 0 for band in PACKAGE_BANDS}
        for value in packages:
            distribution[package_band(value)] += 1

        # Branches come from the roster, so a branch with zero placements still
        # appears in the report instead of silently disappearing.
        branch_names = {(student.branch or "Unknown") for student in students}
        for record in records:
            if record.student is not None:
                branch_names.add(record.student.branch or "Unknown")

        branch_stats: list[dict[str, Any]] = []
        for branch in sorted(branch_names):
            branch_students = [
                student
                for student in students
                if (student.branch or "Unknown") == branch
            ]
            branch_records = [
                record
                for record in records
                if ((record.student.branch if record.student else None) or "Unknown")
                == branch
            ]
            branch_packages = [
                value
                for value in (parse_package(record.package) for record in branch_records)
                if value is not None
            ]
            branch_summary = _package_summary(branch_packages)
            placed = len({record.student_id for record in branch_records})
            branch_stats.append(
                {
                    "branch": branch,
                    "students": len(branch_students),
                    "active_students": sum(
                        1 for student in branch_students if student.is_active
                    ),
                    "placed_students": placed,
                    "offers": len(branch_records),
                    "placement_rate": (
                        round(placed / len(branch_students) * 100, 2)
                        if branch_students
                        else 0.0
                    ),
                    "highest_package": branch_summary["highest"],
                    "average_package": branch_summary["average"],
                    "median_package": branch_summary["median"],
                }
            )
        branch_stats.sort(key=lambda row: (-row["placement_rate"], row["branch"]))

        recruiter_records: dict[str, list[PlacementRecord]] = defaultdict(list)
        for record in records:
            company = record.company.name if record.company else "Unknown"
            recruiter_records[company].append(record)

        top_recruiters: list[dict[str, Any]] = []
        for company, company_records in recruiter_records.items():
            company_packages = [
                value
                for value in (parse_package(record.package) for record in company_records)
                if value is not None
            ]
            company_summary = _package_summary(company_packages)
            top_recruiters.append(
                {
                    "company": company,
                    "offers": len(company_records),
                    "unique_students": len(
                        {record.student_id for record in company_records}
                    ),
                    "highest_package": company_summary["highest"],
                    "average_package": company_summary["average"],
                }
            )
        top_recruiters.sort(key=lambda row: (-row["offers"], row["company"]))
        top_recruiters = top_recruiters[:10]

        def _outcome_count(model, condition) -> int:
            query = db.query(model).filter(condition)
            if academic_year:
                query = query.join(
                    StudentUser, model.student_id == StudentUser.id
                ).filter(StudentUser.academic_year == academic_year)
            return query.count()

        available_years = [
            year
            for (year,) in db.query(Student.academic_year)
            .filter(Student.academic_year.is_not(None))
            .distinct()
            .order_by(Student.academic_year.desc())
            .all()
        ]

        return {
            "academic_year": academic_year,
            "scope": academic_year or "All years",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "Approved placement register records",
            "available_academic_years": available_years,
            "total_students": total_students,
            "active_students": active_students,
            "placed_students": len(placed_ids),
            "total_offers": len(records),
            "placement_rate": (
                round(len(placed_ids) / total_students * 100, 2)
                if total_students
                else 0.0
            ),
            "total_recruiters": len(recruiter_records),
            "highest_package": summary["highest"],
            "average_package": summary["average"],
            "median_package": summary["median"],
            "offers_per_student": (
                round(len(records) / total_students, 2) if total_students else 0.0
            ),
            "offers_per_placed_student": (
                round(len(records) / len(placed_ids), 2) if placed_ids else 0.0
            ),
            "package_distribution": distribution,
            "branch_stats": branch_stats,
            "top_recruiters": top_recruiters,
            "offer_lifecycle": _offer_lifecycle(records),
            "outcomes": {
                "higher_studies_admitted": _outcome_count(
                    HigherStudiesTracking,
                    HigherStudiesTracking.is_admitted.is_(True),
                ),
                "government_jobs_selected": _outcome_count(
                    GovernmentJobTracking,
                    GovernmentJobTracking.is_selected.is_(True),
                ),
                "active_startups": _outcome_count(
                    EntrepreneurshipTracking,
                    EntrepreneurshipTracking.is_active.is_(True),
                ),
            },
        }

    @staticmethod
    def get_public_placement_stats(db, academic_year: str | None = None) -> dict[str, Any]:
        """Aggregate-only slice of the institution report for a public page.

        Whitelisted explicitly so a future field on the internal report cannot
        leak student-level data onto an unauthenticated endpoint.
        """
        report = AnalyticsService.get_institution_report(db, academic_year)
        return {
            "academic_year": report["academic_year"],
            "scope": report["scope"],
            "generated_at": report["generated_at"],
            "available_academic_years": report["available_academic_years"],
            "total_students": report["total_students"],
            "placed_students": report["placed_students"],
            "total_offers": report["total_offers"],
            "placement_rate": report["placement_rate"],
            "total_recruiters": report["total_recruiters"],
            "highest_package": report["highest_package"],
            "average_package": report["average_package"],
            "median_package": report["median_package"],
            "offers_per_student": report["offers_per_student"],
            "offers_per_placed_student": report["offers_per_placed_student"],
            "package_distribution": report["package_distribution"],
            "offer_lifecycle": report["offer_lifecycle"],
            "branch_stats": [
                {
                    "branch": row["branch"],
                    "students": row["students"],
                    "placed_students": row["placed_students"],
                    "offers": row["offers"],
                    "placement_rate": row["placement_rate"],
                    "highest_package": row["highest_package"],
                    "average_package": row["average_package"],
                    "median_package": row["median_package"],
                }
                for row in report["branch_stats"]
            ],
            "top_recruiters": [
                {
                    "company": row["company"],
                    "offers": row["offers"],
                    "unique_students": row["unique_students"],
                    "highest_package": row["highest_package"],
                }
                for row in report["top_recruiters"]
            ],
            "outcomes": report["outcomes"],
        }


analytics_service = AnalyticsService()

