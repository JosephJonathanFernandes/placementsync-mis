"""Tamper-evident audit chain: linking, verification and tamper detection."""

from __future__ import annotations

from sqlalchemy import text

from app.core.database import get_engine, get_session_factory
from app.models.audit_log import GENESIS_HASH, AuditLog

CSV = (
    "student_name,registration_number,branch,job_role,package,selection_date\n"
    "Asha Rao,1RV21CS001,CSE,SDE,12,2026-01-15\n"
)


def _add_audit_entry(client, company: str) -> None:
    response = client.post(
        "/api/bulk-import/csv",
        params={"company_name": company},
        files={"file": ("data.csv", CSV, "text/csv")},
    )
    assert response.status_code == 200, response.text


def _audit_rows() -> list[AuditLog]:
    db = get_session_factory()()
    try:
        return db.query(AuditLog).order_by(AuditLog.id.asc()).all()
    finally:
        db.close()


def test_empty_audit_log_verifies(client):
    result = client.get("/api/audit/verify").json()
    assert result["valid"] is True
    assert result["total_entries"] == 0
    assert result["checked_entries"] == 0
    assert result["head_hash"] is None
    assert result["genesis_hash"] == GENESIS_HASH
    assert result["first_invalid_id"] is None
    assert result["reason"] is None


def test_verify_requires_authentication(client_no_auth):
    assert client_no_auth.get("/api/audit/verify").status_code == 401


def test_entries_are_chained_in_order(client):
    _add_audit_entry(client, "Acme Corp")
    _add_audit_entry(client, "Beta Ltd")
    _add_audit_entry(client, "Gamma Inc")

    rows = _audit_rows()
    assert len(rows) == 3
    assert rows[0].prev_hash == GENESIS_HASH
    assert all(len(row.entry_hash) == 64 for row in rows)
    for previous, current in zip(rows, rows[1:]):
        assert current.prev_hash == previous.entry_hash
        assert current.entry_hash != previous.entry_hash

    # The list endpoint exposes the hashes so an external tool can verify too.
    listed = client.get("/api/audit").json()
    by_id = {entry["id"]: entry for entry in listed}
    assert by_id[rows[0].id]["prev_hash"] == GENESIS_HASH
    assert by_id[rows[-1].id]["entry_hash"] == rows[-1].entry_hash

    result = client.get("/api/audit/verify").json()
    assert result["valid"] is True
    assert result["total_entries"] == 3
    assert result["checked_entries"] == 3
    assert result["head_hash"] == rows[-1].entry_hash


def test_multiple_entries_in_one_commit_are_chained(clean_db):
    db = get_session_factory()()
    try:
        db.add_all(
            [
                AuditLog(table_name="students", action="update", new_values='{"a": 1}', changed_by="officer"),
                AuditLog(table_name="students", action="update", new_values='{"a": 2}', changed_by="officer"),
                AuditLog(table_name="students", action="update", new_values='{"a": 3}', changed_by="officer"),
            ]
        )
        db.commit()
    finally:
        db.close()

    rows = _audit_rows()
    assert len(rows) == 3
    previous = GENESIS_HASH
    for row in rows:
        assert row.prev_hash == previous
        assert row.entry_hash is not None
        previous = row.entry_hash


def test_modified_entry_is_detected(client):
    _add_audit_entry(client, "Acme Corp")
    _add_audit_entry(client, "Beta Ltd")
    _add_audit_entry(client, "Gamma Inc")
    rows = _audit_rows()
    assert len(rows) == 3
    target = rows[1]

    db = get_session_factory()()
    try:
        db.query(AuditLog).filter(AuditLog.id == target.id).update(
            {AuditLog.new_values: '{"tampered": true}'}
        )
        db.commit()
    finally:
        db.close()

    result = client.get("/api/audit/verify").json()
    assert result["valid"] is False
    assert result["first_invalid_id"] == target.id
    assert result["checked_entries"] == 1
    assert "modified" in result["reason"]
    assert result["total_entries"] == 3


def test_deleted_middle_entry_is_detected(client):
    _add_audit_entry(client, "Acme Corp")
    _add_audit_entry(client, "Beta Ltd")
    _add_audit_entry(client, "Gamma Inc")
    rows = _audit_rows()
    assert len(rows) == 3

    db = get_session_factory()()
    try:
        db.query(AuditLog).filter(AuditLog.id == rows[1].id).delete()
        db.commit()
    finally:
        db.close()

    result = client.get("/api/audit/verify").json()
    assert result["valid"] is False
    assert result["first_invalid_id"] == rows[2].id
    assert result["checked_entries"] == 1
    assert "prev_hash" in result["reason"]


def test_raw_insert_without_hash_is_flagged(client):
    _add_audit_entry(client, "Acme Corp")
    rows = _audit_rows()
    assert len(rows) == 1

    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO audit_logs (table_name, action, old_values, new_values) "
                "VALUES ('students', 'sneaky_insert', '{}', '{}')"
            )
        )
        injected_id = connection.execute(
            text("SELECT MAX(id) FROM audit_logs")
        ).scalar()

    result = client.get("/api/audit/verify").json()
    assert result["valid"] is False
    assert result["first_invalid_id"] == injected_id
    assert result["checked_entries"] == 1
    assert "no chain hash" in result["reason"]


def test_changing_actor_or_target_is_detected(client):
    _add_audit_entry(client, "Acme Corp")
    target = _audit_rows()[0]

    db = get_session_factory()()
    try:
        db.query(AuditLog).filter(AuditLog.id == target.id).update(
            {AuditLog.changed_by: "someone_else"}
        )
        db.commit()
    finally:
        db.close()

    result = client.get("/api/audit/verify").json()
    assert result["valid"] is False
    assert result["first_invalid_id"] == target.id
