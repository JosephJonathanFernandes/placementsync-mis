"""PDF report generation service (Phase 10).

Generates PDF reports for placement statistics:
- Placement register report
- Branch-wise statistics report
- Company-wise statistics report
- Package distribution report
- Year-over-year comparison
"""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
)

from app.core.database import get_session_factory
from app.core.logging import logger
from app.models.company import Company
from app.models.placement_record import PlacementRecord
from app.models.student import Student
from app.services.analytics_service import analytics_service
from sqlalchemy import func

from sqlalchemy.orm import Session


def _get_styles() -> dict[str, ParagraphStyle]:
    """Get custom paragraph styles."""
    styles = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CustomTitle",
            parent=styles["Title"],
            fontSize=20,
            textColor=colors.HexColor("#1e3a8a"),
            spaceAfter=12,
        ),
        "subtitle": ParagraphStyle(
            "CustomSubtitle",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#2563eb"),
            spaceAfter=8,
        ),
        "heading": ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading3"],
            fontSize=12,
            textColor=colors.HexColor("#374151"),
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "CustomBody",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#1f2937"),
            spaceAfter=6,
        ),
    }


def _header_footer(canvas, doc):
    """Add header and footer to each page."""
    canvas.saveState()
    # Header
    canvas.setFont("Helvetica-Bold", 10)
    canvas.setFillColor(colors.HexColor("#1e3a8a"))
    canvas.drawString(0.75 * inch, letter[1] - 0.5 * inch, "PlacementSync")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6b7280"))
    canvas.drawRightString(
        letter[0] - 0.75 * inch,
        letter[1] - 0.5 * inch,
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )
    # Footer
    canvas.setStrokeColor(colors.HexColor("#e5e7eb"))
    canvas.setLineWidth(0.5)
    canvas.line(0.75 * inch, 0.75 * inch, letter[0] - 0.75 * inch, 0.75 * inch)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6b7280"))
    canvas.drawString(0.75 * inch, 0.5 * inch, "PlacementSync - Confidential")
    canvas.drawRightString(
        letter[0] - 0.75 * inch, 0.5 * inch, f"Page {doc.page}"
    )
    canvas.restoreState()


def _table_style() -> TableStyle:
    """Create table style."""
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]
    )


def generate_placement_report(
    db: Session,
    company_filter: Optional[str] = None,
    branch_filter: Optional[str] = None,
    status_filter: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> bytes:
    """Generate a PDF placement register report."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="Placement Register Report",
        author="PlacementSync",
    )

    styles = _get_styles()
    elements: list = []

    # Title
    elements.append(Paragraph("Placement Register Report", styles["title"]))
    elements.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 12))

    # Summary stats
    total = db.query(PlacementRecord).filter(
        PlacementRecord.approval_status == "approved"
    )
    if company_filter:
        total = total.join(PlacementRecord.company).filter(
            Company.name.ilike(f"%{company_filter}%")
        )
    if branch_filter:
        total = total.join(PlacementRecord.student).filter(
            Student.branch.ilike(f"%{branch_filter}%")
        )
    if status_filter:
        total = total.filter(PlacementRecord.status == status_filter)
    if date_from:
        total = total.filter(PlacementRecord.selection_date >= date_from)
    if date_to:
        total = total.filter(PlacementRecord.selection_date <= date_to)

    total_count = total.count()
    unique_students = (
        total.with_entities(PlacementRecord.student_id).distinct().count()
    )
    total_companies = (
        db.query(Company)
        .join(PlacementRecord, PlacementRecord.company_id == Company.id)
        .filter(PlacementRecord.approval_status == "approved")
        .distinct()
        .count()
    )

    stats_data = [
        ["Metric", "Value"],
        ["Total Placements", str(total_count)],
        ["Unique Students", str(unique_students)],
        ["Total Companies", str(total_companies)],
    ]
    stats_table = Table(stats_data, colWidths=[2.5 * inch, 1.5 * inch])
    stats_table.setStyle(_table_style())
    elements.append(stats_table)
    elements.append(Spacer(1, 12))

    # Placement records table
    elements.append(Paragraph("Placement Records", styles["heading"]))
    records = total.order_by(PlacementRecord.created_at.desc()).limit(500).all()

    table_data = [
        ["Student", "Company", "Role", "Package", "Branch", "Date", "Status"],
    ]
    for r in records:
        table_data.append(
            [
                r.student.name if r.student else "—",
                r.company.name if r.company else "—",
                r.job_role or "—",
                r.package or "—",
                r.student.branch if r.student else "—",
                r.selection_date.strftime("%Y-%m-%d") if r.selection_date else "—",
                r.status,
            ]
        )

    records_table = Table(table_data, colWidths=[1.2 * inch, 1.3 * inch, 1.0 * inch, 0.8 * inch, 0.7 * inch, 0.8 * inch, 0.7 * inch])
    records_table.setStyle(_table_style())
    elements.append(records_table)
    elements.append(Spacer(1, 12))

    # Branch statistics
    elements.append(Paragraph("Branch-wise Statistics", styles["heading"]))
    branch_rows = (
        db.query(Student.branch, func.count(PlacementRecord.id))
        .join(PlacementRecord, PlacementRecord.student_id == Student.id)
        .filter(PlacementRecord.approval_status == "approved")
        .group_by(Student.branch)
        .all()
    )
    branch_data = [["Branch", "Placements"]]
    for branch, count in branch_rows:
        branch_data.append([branch or "Unknown", str(count)])
    branch_table = Table(branch_data, colWidths=[2.0 * inch, 1.0 * inch])
    branch_table.setStyle(_table_style())
    elements.append(branch_table)
    elements.append(Spacer(1, 12))

    # Company statistics
    elements.append(Paragraph("Company-wise Statistics", styles["heading"]))
    company_rows = (
        db.query(Company.name, func.count(PlacementRecord.id))
        .join(PlacementRecord, PlacementRecord.company_id == Company.id)
        .filter(PlacementRecord.approval_status == "approved")
        .group_by(Company.name)
        .all()
    )
    company_data = [["Company", "Placements"]]
    for company, count in company_rows:
        company_data.append([company, str(count)])
    company_table = Table(company_data, colWidths=[2.0 * inch, 1.0 * inch])
    company_table.setStyle(_table_style())
    elements.append(company_table)

    doc.build(elements, onFirstPage=_header_footer, onLaterPages=_header_footer)
    buffer.seek(0)
    return buffer.read()


def _format_number(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value)


def generate_institution_report(
    db: Session,
    academic_year: Optional[str] = None,
) -> bytes:
    """Generate the institution-wide placement pack as a PDF.

    Mirrors ``GET /api/analytics/institution`` exactly: the same service builds
    the numbers, so the PDF and the on-screen report cannot disagree.
    """
    report = analytics_service.get_institution_report(db, academic_year)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="Institution Placement Report",
        author="PlacementSync",
    )

    styles = _get_styles()
    elements: list = []

    elements.append(Paragraph("Institution Placement Report", styles["title"]))
    elements.append(Paragraph(f"Scope: {report['scope']}", styles["subtitle"]))
    elements.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
            f" · Source: {report['source']}",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 12))

    summary_data = [
        ["Metric", "Value"],
        ["Students on roster", str(report["total_students"])],
        ["Active students", str(report["active_students"])],
        ["Students placed", str(report["placed_students"])],
        ["Placement rate", f"{report['placement_rate']}%"],
        ["Total offers", str(report["total_offers"])],
        ["Recruiters", str(report["total_recruiters"])],
        ["Offers per student", _format_number(report["offers_per_student"])],
        [
            "Offers per placed student",
            _format_number(report["offers_per_placed_student"]),
        ],
        ["Highest package (LPA)", _format_number(report["highest_package"])],
        ["Average package (LPA)", _format_number(report["average_package"])],
        ["Median package (LPA)", _format_number(report["median_package"])],
    ]
    summary_table = Table(summary_data, colWidths=[3.2 * inch, 1.6 * inch])
    summary_table.setStyle(_table_style())
    elements.append(summary_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Branch-wise Placement", styles["heading"]))
    if report["branch_stats"]:
        branch_data = [
            [
                "Branch",
                "Students",
                "Placed",
                "Rate %",
                "Avg LPA",
                "Median LPA",
                "Highest LPA",
                "Offers",
            ]
        ]
        for row in report["branch_stats"]:
            branch_data.append(
                [
                    row["branch"],
                    str(row["students"]),
                    str(row["placed_students"]),
                    f"{row['placement_rate']}",
                    _format_number(row["average_package"]),
                    _format_number(row["median_package"]),
                    _format_number(row["highest_package"]),
                    str(row["offers"]),
                ]
            )
        branch_table = Table(
            branch_data,
            colWidths=[
                1.2 * inch,
                0.7 * inch,
                0.6 * inch,
                0.7 * inch,
                0.8 * inch,
                0.8 * inch,
                0.8 * inch,
                0.6 * inch,
            ],
        )
        branch_table.setStyle(_table_style())
        elements.append(branch_table)
    else:
        elements.append(
            Paragraph("No students on the roster for this scope.", styles["body"])
        )
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Top Recruiters", styles["heading"]))
    if report["top_recruiters"]:
        recruiter_data = [
            ["Company", "Offers", "Students", "Avg LPA", "Highest LPA"]
        ]
        for row in report["top_recruiters"]:
            recruiter_data.append(
                [
                    row["company"],
                    str(row["offers"]),
                    str(row["unique_students"]),
                    _format_number(row["average_package"]),
                    _format_number(row["highest_package"]),
                ]
            )
        recruiter_table = Table(
            recruiter_data,
            colWidths=[2.6 * inch, 0.8 * inch, 0.9 * inch, 0.9 * inch, 1.0 * inch],
        )
        recruiter_table.setStyle(_table_style())
        elements.append(recruiter_table)
    else:
        elements.append(
            Paragraph("No approved offers for this scope.", styles["body"])
        )
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Offer Outcomes", styles["heading"]))
    lifecycle = report["offer_lifecycle"]
    status_counts = lifecycle["by_status"]
    offer_data = [
        ["Stage", "Value"],
        ["Offered", str(status_counts.get("offered", 0))],
        ["Accepted", str(status_counts.get("accepted", 0))],
        ["Declined", str(status_counts.get("declined", 0))],
        ["Joined", str(status_counts.get("joined", 0))],
        ["Revoked", str(status_counts.get("revoked", 0))],
        ["Students with offers", str(lifecycle["students_with_offers"])],
        ["Students accepted", str(lifecycle["students_accepted"])],
        ["Students joined", str(lifecycle["students_joined"])],
        ["Acceptance rate", f"{lifecycle['acceptance_rate']}%"],
        ["Joining rate", f"{lifecycle['joining_rate']}%"],
    ]
    offer_table = Table(offer_data, colWidths=[2.2 * inch, 1.2 * inch])
    offer_table.setStyle(_table_style())
    elements.append(offer_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Package Distribution", styles["heading"]))
    distribution_data = [["Package band", "Offers"]]
    for band, count in report["package_distribution"].items():
        distribution_data.append([band, str(count)])
    distribution_table = Table(distribution_data, colWidths=[2.2 * inch, 1.0 * inch])
    distribution_table.setStyle(_table_style())
    elements.append(distribution_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Other Outcomes", styles["heading"]))
    outcomes = report["outcomes"]
    outcome_data = [
        ["Outcome", "Count"],
        ["Higher studies admitted", str(outcomes["higher_studies_admitted"])],
        ["Government jobs selected", str(outcomes["government_jobs_selected"])],
        ["Active startups", str(outcomes["active_startups"])],
    ]
    outcome_table = Table(outcome_data, colWidths=[3.0 * inch, 1.0 * inch])
    outcome_table.setStyle(_table_style())
    elements.append(outcome_table)

    doc.build(elements, onFirstPage=_header_footer, onLaterPages=_header_footer)
    buffer.seek(0)
    return buffer.read()


def generate_company_report(
    db: Session,
    company_name: str,
) -> bytes:
    """Generate a PDF report for a specific company."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=f"Company Report: {company_name}",
        author="PlacementSync",
    )

    styles = _get_styles()
    elements: list = []

    elements.append(Paragraph(f"Company Report: {company_name}", styles["title"]))
    elements.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 12))

    company = db.query(Company).filter(Company.name == company_name).first()
    if not company:
        elements.append(Paragraph("Company not found.", styles["body"]))
        doc.build(elements, onFirstPage=_header_footer, onLaterPages=_header_footer)
        buffer.seek(0)
        return buffer.read()

    records = (
        db.query(PlacementRecord)
        .join(PlacementRecord.company)
        .filter(
            PlacementRecord.company_id == company.id,
            PlacementRecord.approval_status == "approved",
        )
        .all()
    )

    stats_data = [
        ["Metric", "Value"],
        ["Company", company.name],
        ["Total Placements", str(len(records))],
        ["Unique Students", str(len(set(r.student_id for r in records)))],
    ]
    stats_table = Table(stats_data, colWidths=[2.5 * inch, 1.5 * inch])
    stats_table.setStyle(_table_style())
    elements.append(stats_table)
    elements.append(Spacer(1, 12))

    # Records
    elements.append(Paragraph("Placed Students", styles["heading"]))
    table_data = [
        ["Student", "Branch", "Role", "Package", "Date", "Status"],
    ]
    for r in records:
        table_data.append(
            [
                r.student.name if r.student else "—",
                r.student.branch if r.student else "—",
                r.job_role or "—",
                r.package or "—",
                r.selection_date.strftime("%Y-%m-%d") if r.selection_date else "—",
                r.status,
            ]
        )

    records_table = Table(table_data, colWidths=[1.5 * inch, 0.8 * inch, 1.2 * inch, 0.8 * inch, 0.8 * inch, 0.7 * inch])
    records_table.setStyle(_table_style())
    elements.append(records_table)

    doc.build(elements, onFirstPage=_header_footer, onLaterPages=_header_footer)
    buffer.seek(0)
    return buffer.read()


def generate_branch_report(
    db: Session,
    branch_name: str,
) -> bytes:
    """Generate a PDF report for a specific branch."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=f"Branch Report: {branch_name}",
        author="PlacementSync",
    )

    styles = _get_styles()
    elements: list = []

    elements.append(Paragraph(f"Branch Report: {branch_name}", styles["title"]))
    elements.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 12))

    records = (
        db.query(PlacementRecord)
        .join(PlacementRecord.student)
        .filter(
            PlacementRecord.approval_status == "approved",
            Student.branch == branch_name,
        )
        .all()
    )

    stats_data = [
        ["Metric", "Value"],
        ["Branch", branch_name],
        ["Total Placements", str(len(records))],
        ["Unique Students", str(len(set(r.student_id for r in records)))],
    ]
    stats_table = Table(stats_data, colWidths=[2.5 * inch, 1.5 * inch])
    stats_table.setStyle(_table_style())
    elements.append(stats_table)
    elements.append(Spacer(1, 12))

    elements.append(Paragraph("Placed Students", styles["heading"]))
    table_data = [
        ["Student", "Company", "Role", "Package", "Date", "Status"],
    ]
    for r in records:
        table_data.append(
            [
                r.student.name if r.student else "—",
                r.company.name if r.company else "—",
                r.job_role or "—",
                r.package or "—",
                r.selection_date.strftime("%Y-%m-%d") if r.selection_date else "—",
                r.status,
            ]
        )

    records_table = Table(table_data, colWidths=[1.5 * inch, 1.3 * inch, 1.0 * inch, 0.8 * inch, 0.8 * inch, 0.7 * inch])
    records_table.setStyle(_table_style())
    elements.append(records_table)

    doc.build(elements, onFirstPage=_header_footer, onLaterPages=_header_footer)
    buffer.seek(0)
    return buffer.read()
