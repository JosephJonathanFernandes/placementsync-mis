"""Bulk import service for CSV/Excel placement data."""

from __future__ import annotations

import csv
import io
from typing import Any

import pandas as pd

from app.core.database import get_session_factory
from app.core.logging import logger
from app.models.email import Email
from app.models.extraction_result import ExtractionResult
from app.models.placement_record import PlacementRecord
from app.models.student import Student


class BulkImportService:
    """Import placement records from CSV or Excel files."""

    @staticmethod
    def import_from_csv(
        db,
        csv_data: str,
        company_name: str,
        status: str = "Selected",
    ) -> dict:
        """Import placement records from CSV data.

        Expected CSV columns: student_name, registration_number, branch, job_role, package, selection_date
        """
        imported = 0
        errors: list[str] = []

        df = pd.read_csv(io.StringIO(csv_data))

        for idx, row in df.iterrows():
            try:
                student_name = str(row.get("student_name", "")).strip()
                reg_number = str(row.get("registration_number", "")).strip()
                branch = str(row.get("branch", "")).strip()
                job_role = str(row.get("job_role", "")).strip()
                package = str(row.get("package", "")).strip()
                selection_date = str(row.get("selection_date", "")).strip()

                if not student_name:
                    errors.append(f"Row {idx + 2}: Missing student name")
                    continue

                # Find or create student
                student = db.query(Student).filter(
                    Student.name == student_name,
                    Student.registration_number == reg_number,
                ).first()

                if not student:
                    student = Student(
                        name=student_name,
                        registration_number=reg_number if reg_number else None,
                        branch=branch if branch else None,
                    )
                    db.add(student)
                    db.flush()

                # Check for existing placement record
                existing_record = (
                    db.query(PlacementRecord)
                    .filter(
                        PlacementRecord.student_id == student.id,
                        PlacementRecord.company_id == None,  # Will set company below
                    )
                    .first()
                )

                # Find or create company
                company = (
                    db.query(Company)
                    .filter(Company.name == company_name)
                    .first()
                )
                if not company:
                    company = Company(name=company_name)
                    db.add(company)
                    db.flush()

                record = PlacementRecord(
                    student_id=student.id,
                    company_id=company.id,
                    job_role=job_role,
                    package=package,
                    selection_date=selection_date,
                    status=status,
                    approval_status="approved",
                    extraction_result_id=None,
                )
                db.add(record)
                imported += 1

            except Exception as exc:
                logger.exception("Failed to import row %d", idx + 2)
                errors.append(f"Row {idx + 2}: {str(exc)}")

        db.commit()

        return {
            "imported": imported,
            "errors": errors,
            "total": len(df),
        }

    @staticmethod
    def import_from_excel(
        db,
        excel_data: bytes,
        company_name: str,
        status: str = "Selected",
    ) -> dict:
        """Import placement records from Excel file data."""
        df = pd.read_excel(io.BytesIO(excel_data))
        return BulkImportService.import_from_csv(
            db, df.to_csv(index=False), company_name, status
        )


def bulk_import_from_csv(
    db,
    csv_data: str,
    company_name: str,
    status: str = "Selected",
) -> dict:
    """Convenience function for bulk CSV import."""
    return BulkImportService.import_from_csv(db, csv_data, company_name, status)


def bulk_import_from_excel(
    db,
    excel_data: bytes,
    company_name: str,
    status: str = "Selected",
) -> dict:
    """Convenience function for bulk Excel import."""
    return BulkImportService.import_from_excel(db, excel_data, company_name, status)
