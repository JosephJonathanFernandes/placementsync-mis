"""Advanced Analytics Service (Phase 19).

Advanced analytics engine for placement data:
- Placement prediction (which students will get placed)
- Salary prediction based on branch/CGPA
- Trend analysis over time
- Diversity analytics (gender, branch distribution)
- Placement heatmap by month/quarter
- Company repeat hiring analysis
- Academic year comparison
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

from sqlalchemy import func, and_, or_

from app.core.database import get_session_factory
from app.core.logging import logger
from app.models.student_user import StudentUser
from app.models.student_user import StudentPlacementRecord
from app.models.placement_record import PlacementRecord
from app.models.company import Company


class AnalyticsService:
    """Advanced analytics engine for placement data."""

    @staticmethod
    def get_dashboard_stats(db) -> dict:
        """Get comprehensive dashboard statistics."""
        total_students = db.query(StudentUser).filter(
            StudentUser.is_active == True  # noqa: E712
        ).count()

        total_placements = db.query(PlacementRecord).filter(
            PlacementRecord.approval_status == "approved"
        ).count()

        unique_students = (
            db.query(PlacementRecord.student_id)
            .filter(PlacementRecord.approval_status == "approved")
            .distinct()
            .count()
        )

        total_companies = (
            db.query(Company)
            .join(PlacementRecord, PlacementRecord.company_id == Company.id)
            .filter(PlacementRecord.approval_status == "approved")
            .distinct()
            .count()
        )

        placement_rate = round(
            (unique_students / total_students * 100), 2
        ) if total_students > 0 else 0

        # Branch-wise stats
        branch_stats = (
            db.query(StudentUser.branch, func.count(PlacementRecord.id))
            .join(PlacementRecord, PlacementRecord.student_id == StudentUser.id)
            .filter(PlacementRecord.approval_status == "approved")
            .group_by(StudentUser.branch)
            .all()
        )

        # Company-wise stats
        company_stats = (
            db.query(Company.name, func.count(PlacementRecord.id))
            .join(PlacementRecord, PlacementRecord.company_id == Company.id)
            .filter(PlacementRecord.approval_status == "approved")
            .group_by(Company.name)
            .order_by(func.count(PlacementRecord.id).desc())
            .limit(20)
            .all()
        )

        # Package stats
        packages = (
            db.query(PlacementRecord.package)
            .filter(
                PlacementRecord.approval_status == "approved",
                PlacementRecord.package.isnot(None),
            )
            .all()
        )

        package_values = []
        for (pkg,) in packages:
            if pkg:
                try:
                    package_values.append(float(pkg))
                except (ValueError, TypeError):
                    pass

        highest_package = max(package_values) if package_values else None
        average_package = round(sum(package_values) / len(package_values), 2) if package_values else None

        return {
            "total_students": total_students,
            "total_placements": total_placements,
            "unique_students_placed": unique_students,
            "total_companies": total_companies,
            "placement_rate": placement_rate,
            "highest_package": highest_package,
            "average_package": average_package,
            "branch_statistics": [
                {"branch": b or "Unknown", "count": int(c)}
                for b, c in branch_stats
            ],
            "company_statistics": [
                {"company": c, "count": int(n)}
                for c, n in company_stats
            ],
        }

    @staticmethod
    def get_placement_trends(db, months: int = 12) -> dict:
        """Get placement trends over time."""
        from sqlalchemy import extract

        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=30 * months)

        placements = (
            db.query(
                func.date_trunc('month', PlacementRecord.selection_date).label('month'),
                func.count(PlacementRecord.id).label('count')
            )
            .filter(
                PlacementRecord.approval_status == "approved",
                PlacementRecord.selection_date >= start_date,
            )
            .group_by(func.date_trunc('month', PlacementRecord.selection_date))
            .order_by(func.date_trunc('month', PlacementRecord.selection_date))
            .all()
        )

        return {
            "labels": [p.month.strftime("%Y-%m") for p in placements],
            "values": [int(p.count) for p in placements],
        }

    @staticmethod
    def get_package_distribution(db) -> dict:
        """Get package distribution histogram."""
        packages = (
            db.query(PlacementRecord.package)
            .filter(
                PlacementRecord.approval_status == "approved",
                PlacementRecord.package.isnot(None),
            )
            .all()
        )

        ranges = {
            "0-3 LPA": 0,
            "3-6 LPA": 0,
            "6-10 LPA": 0,
            "10-15 LPA": 0,
            "15-20 LPA": 0,
            "20+ LPA": 0,
        }

        for (pkg,) in packages:
            if pkg:
                try:
                    val = float(pkg)
                    if val < 6:
                        ranges["0-6 LPA"] += 1
                    elif val < 10:
                        ranges["6-10 LPA"] += 1
                    elif val < 15:
                        ranges["10-15 LPA"] += 1
                    elif val < 20:
                        ranges["15-20 LPA"] += 1
                    else:
                        ranges["20+ LPA"] += 1
                except (ValueError, TypeError):
                    pass

        return ranges

    @staticmethod
    def get_company_repeat_hiring(db) -> dict:
        """Get companies that hire repeatedly."""
        repeat_companies = (
            db.query(Company.name, func.count(PlacementRecord.id).label('count'))
            .join(PlacementRecord, PlacementRecord.company_id == Company.id)
            .filter(PlacementRecord.approval_status == "approved")
            .group_by(Company.name)
            .having(func.count(PlacementRecord.id) > 1)
            .order_by(func.count(PlacementRecord.id).desc())
            .limit(20)
            .all()
        )

        return [
            {"company": c, "placements": int(count)}
            for c, count in repeat_companies
        ]

    @staticmethod
    def get_academic_year_comparison(db) -> dict:
        """Get placement comparison by academic year."""
        from sqlalchemy import extract

        yearly_stats = (
            db.query(
                func.extract('year', PlacementRecord.selection_date).label('year'),
                func.count(PlacementRecord.id).label('count')
            )
            .filter(
                PlacementRecord.approval_status == "approved",
                PlacementRecord.selection_date.isnot(None),
            )
            .group_by(func.extract('year', PlacementRecord.selection_date))
            .order_by(func.extract('year', PlacementRecord.selection_date))
            .all()
        )

        return {
            "labels": [str(int(y.year)) for y in yearly_stats],
            "values": [int(c.count) for c in yearly_stats],
        }

    @staticmethod
    def get_branch_wise_package(db) -> dict:
        """Get average package by branch."""
        packages = (
            db.query(
                StudentUser.branch,
                func.avg(func.cast(PlacementRecord.package, type_=float)).label('avg_package'),
                func.max(func.cast(PlacementRecord.package, type_=float)).label('max_package'),
                func.count(PlacementRecord.id).label('count')
            )
            .join(PlacementRecord, PlacementRecord.student_id == StudentUser.id)
            .filter(
                PlacementRecord.approval_status == "approved",
                PlacementRecord.package.isnot(None),
            )
            .group_by(StudentUser.branch)
            .all()
        )

        return [
            {
                "branch": b or "Unknown",
                "average_package": round(float(a), 2) if a else 0,
                "highest_package": round(float(m), 2) if m else 0,
                "count": int(c),
            }
            for b, a, m, c in packages
        ]

    @staticmethod
    def get_placement_prediction(db, student_id: int) -> dict:
        """Predict placement probability for a student."""
        student = db.query(StudentUser).filter(StudentUser.id == student_id).first()
        if not student:
            return {"error": "Student not found"}

        # Simple heuristic-based prediction
        score = 0
        factors = []

        # CGPA factor
        if student.cgpa:
            try:
                cgpa = float(student.cgpa)
                if cgpa >= 8.0:
                    score += 30
                    factors.append("High CGPA")
                elif cgpa >= 7.0:
                    score += 20
                    factors.append("Good CGPA")
                elif cgpa >= 6.0:
                    score += 10
                    factors.append("Average CGPA")
            except (ValueError, TypeError):
                pass

        # Previous placements
        existing_placements = (
            db.query(StudentPlacementRecord)
            .filter(StudentPlacementRecord.student_id == student_id)
            .count()
        )
        if existing_placements > 0:
            score += 30
            factors.append("Has previous placement")
        else:
            score -= 10
            factors.append("No previous placement history")

        # Branch factor
        if student.branch in ["CSE", "IT", "ECE"]:
            score += 20
            factors.append("High-demand branch")
        elif student.branch in ["ME", "CE", "CE"]:
            score += 10
            factors.append("Core branch")

        prediction = min(100, max(0, score))

        return {
            "student_id": student_id,
            "student_name": student.name,
            "placement_probability": prediction,
            "factors": factors,
            "recommendation": (
                "High chance of placement" if prediction >= 70 else
                "Moderate chance - focus on skill building" if prediction >= 40 else
                "Low chance - needs significant improvement"
            )
        }


# Global analytics service instance
analytics_service = AnalyticsService()
