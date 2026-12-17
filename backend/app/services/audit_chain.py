"""Audit hash-chain verification (Phase 23).

The chain is written by ``app.models.audit_log``. This module only re-derives
it, so verification does not trust the stored hashes: every entry's content is
hashed again and compared with what was recorded, and each ``prev_hash`` must
equal the previous entry's ``entry_hash``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit_log import (
    GENESIS_HASH,
    AuditLog,
    audit_entry_hash,
)


def _result(
    *,
    valid: bool,
    total_entries: int,
    checked_entries: int,
    head_hash: str,
    first_invalid_id: int | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    return {
        "valid": valid,
        "algorithm": "sha256",
        "genesis_hash": GENESIS_HASH,
        "total_entries": total_entries,
        "checked_entries": checked_entries,
        "first_invalid_id": first_invalid_id,
        "reason": reason,
        "head_hash": head_hash if checked_entries else None,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


def verify_audit_chain(db: Session) -> dict[str, Any]:
    """Walk the audit log in id order and report the first broken link.

    Limitations, stated so the result is not over-trusted: the chain proves
    that no entry was modified, inserted or reordered **after** it was written,
    as long as the verifier is reading a database an attacker did not also
    rewrite end-to-end. Truncating the newest entries is not detectable without
    an external anchor.
    """
    entries = db.query(AuditLog).order_by(AuditLog.id.asc()).all()
    total = len(entries)
    prev_hash = GENESIS_HASH
    checked = 0

    for entry in entries:
        if entry.entry_hash is None or entry.prev_hash is None:
            return _result(
                valid=False,
                total_entries=total,
                checked_entries=checked,
                head_hash=prev_hash,
                first_invalid_id=entry.id,
                reason=(
                    "Entry has no chain hash. It was written outside the "
                    "application, or predates the migration backfill."
                ),
            )

        if entry.prev_hash != prev_hash:
            return _result(
                valid=False,
                total_entries=total,
                checked_entries=checked,
                head_hash=prev_hash,
                first_invalid_id=entry.id,
                reason=(
                    "prev_hash does not match the previous entry. An entry was "
                    "deleted, reordered or inserted in the middle of the log."
                ),
            )

        expected = audit_entry_hash(entry, entry.prev_hash)
        if entry.entry_hash != expected:
            return _result(
                valid=False,
                total_entries=total,
                checked_entries=checked,
                head_hash=prev_hash,
                first_invalid_id=entry.id,
                reason=(
                    "Entry content does not match its recorded hash. The row "
                    "was modified after it was written."
                ),
            )

        prev_hash = entry.entry_hash
        checked += 1

    return _result(
        valid=True,
        total_entries=total,
        checked_entries=checked,
        head_hash=prev_hash,
    )
