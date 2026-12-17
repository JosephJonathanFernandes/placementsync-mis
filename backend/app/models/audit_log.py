"""Audit log model with a tamper-evident hash chain.

Every entry stores ``prev_hash`` (the ``entry_hash`` of the previous entry, or
the genesis value for the first one) and ``entry_hash`` — SHA-256 over the
canonical JSON payload of the entry's content plus ``prev_hash``. Changing any
recorded field, deleting a middle entry or reordering the log breaks the chain,
which ``GET /api/audit/verify`` reports.

The chain is assigned in a ``before_flush`` listener rather than at insert
time: a single commit can add several audit rows, and SQLAlchemy may batch
their INSERTs. Querying the previous hash inside the flush would not see the
earlier row in that batch, so the whole batch is chained in Python first.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, event, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.models.base import Base, TimestampMixin

GENESIS_HASH = "0" * 64


def compute_entry_hash(
    *,
    table_name: str,
    record_id: int | None,
    action: str,
    old_values: str | None,
    new_values: str | None,
    changed_by: str | None,
    prev_hash: str,
) -> str:
    """Hash the content fields of one audit entry, chained to ``prev_hash``.

    ``old_values``/``new_values`` are hashed as their stored text so the hash
    can be recomputed after a round-trip through SQLite or PostgreSQL without
    re-serialising JSON.
    """
    payload = json.dumps(
        {
            "table_name": table_name,
            "record_id": record_id,
            "action": action,
            "old_values": old_values if old_values is not None else "{}",
            "new_values": new_values if new_values is not None else "{}",
            "changed_by": changed_by,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(f"{prev_hash}|{payload}".encode("utf-8")).hexdigest()


def audit_entry_hash(entry: "AuditLog", prev_hash: str) -> str:
    """Recompute the expected hash of a loaded ``AuditLog`` row."""
    return compute_entry_hash(
        table_name=entry.table_name,
        record_id=entry.record_id,
        action=entry.action,
        old_values=entry.old_values,
        new_values=entry.new_values,
        changed_by=entry.changed_by,
        prev_hash=prev_hash,
    )


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    table_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    record_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    old_values: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    new_values: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    changed_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changed_at: Mapped[str | None] = mapped_column(DateTime(timezone=True), nullable=True)

    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entry_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    def get_old_values(self) -> dict[str, Any]:
        try:
            return json.loads(self.old_values or "{}")
        except (json.JSONDecodeError, TypeError):
            return {}

    def get_new_values(self) -> dict[str, Any]:
        try:
            return json.loads(self.new_values or "{}")
        except (json.JSONDecodeError, TypeError):
            return {}

    def __repr__(self) -> str:
        return f"<AuditLog(id={self.id}, table={self.table_name}, action={self.action})>"


@event.listens_for(Session, "before_flush")
def _chain_new_audit_entries(session: Session, flush_context, instances) -> None:
    """Link every new ``AuditLog`` in this flush onto the existing chain."""
    pending = [obj for obj in session.new if isinstance(obj, AuditLog)]
    if not pending:
        return

    # Lock the tail row where the dialect supports it so two concurrent
    # transactions cannot both chain onto the same hash. SQLite ignores
    # FOR UPDATE (it serialises writers anyway).
    previous = session.execute(
        select(AuditLog.entry_hash)
        .where(AuditLog.entry_hash.is_not(None))
        .order_by(AuditLog.id.desc())
        .limit(1)
        .with_for_update()
    ).scalar_one_or_none()
    prev_hash = previous or GENESIS_HASH

    for entry in pending:
        if entry.old_values is None:
            entry.old_values = "{}"
        if entry.new_values is None:
            entry.new_values = "{}"
        entry.prev_hash = prev_hash
        entry.entry_hash = audit_entry_hash(entry, prev_hash)
        prev_hash = entry.entry_hash
