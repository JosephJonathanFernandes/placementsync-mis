"""Offer lifecycle and one-offer / dream-offer policy (Phase 24).

Two related pieces of business logic live here:

* **Policy evaluation** — when a student already holds an active offer, decide
  whether a new offer is allowed. The rule is deliberately transparent and
  rule-based (no model): a new package is allowed when the policy is off, when
  the student has no active offer, when it meets the configured dream-offer
  threshold, or when it is at least ``dream_offer_delta`` above the student's
  best current package.
* **Status changes** — every offer moves through ``offered -> accepted /
  declined / joined / revoked``. The helper here applies a change and writes an
  audit entry so the officer and student paths behave identically.

Only *approved* register records count. A pending student submission is not an
offer yet and never blocks anything.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.placement_policy import PlacementPolicy
from app.models.placement_record import PlacementRecord
from app.services.analytics_service import parse_package

OFFER_STATUSES = ("offered", "accepted", "declined", "joined", "revoked")
ACTIVE_OFFER_STATUSES = ("offered", "accepted", "joined")
DEFAULT_OFFER_STATUS = "offered"

POLICY_SINGLETON_ID = 1

_UNSET = object()


def get_or_create_policy(db: Session) -> PlacementPolicy:
    """Return the singleton policy row, creating the default one if needed.

    The row is flushed but not committed; the caller owns the transaction. That
    keeps a failed request from leaving a half-written policy behind and lets
    the submission/approval paths reuse the same session.
    """
    policy = (
        db.query(PlacementPolicy)
        .filter(PlacementPolicy.id == POLICY_SINGLETON_ID)
        .first()
    )
    if policy is None:
        policy = PlacementPolicy(
            id=POLICY_SINGLETON_ID,
            one_offer_policy=False,
        )
        db.add(policy)
        db.flush()
    return policy


def policy_payload(policy: PlacementPolicy) -> dict[str, Any]:
    return {
        "one_offer_policy": bool(policy.one_offer_policy),
        "dream_offer_threshold": policy.dream_offer_threshold,
        "dream_offer_delta": policy.dream_offer_delta,
        "policy_note": policy.policy_note,
        "updated_by": policy.updated_by,
        "updated_at": policy.updated_at,
    }


def active_offers(
    db: Session,
    student_id: int,
    *,
    exclude_record_id: int | None = None,
) -> list[PlacementRecord]:
    """Approved offers that still count against the one-offer policy."""
    query = db.query(PlacementRecord).filter(
        PlacementRecord.student_id == student_id,
        PlacementRecord.approval_status == "approved",
        PlacementRecord.offer_status.in_(ACTIVE_OFFER_STATUSES),
    )
    if exclude_record_id is not None:
        query = query.filter(PlacementRecord.id != exclude_record_id)
    return query.order_by(PlacementRecord.id.asc()).all()


def _offer_summary(record: PlacementRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "company_name": record.company.name if record.company else None,
        "job_role": record.job_role,
        "package": record.package,
        "offer_status": record.offer_status,
        "offer_deadline": record.offer_deadline,
        "joining_date": record.joining_date,
    }


def evaluate_offer(
    db: Session,
    student_id: int,
    package: str | float | None,
    *,
    exclude_record_id: int | None = None,
) -> dict[str, Any]:
    """Decide whether a new offer may be recorded for ``student_id``.

    The returned dictionary is safe to show to a student: it explains the rule
    that applied without exposing anyone else's data.
    """
    policy = get_or_create_policy(db)
    current = active_offers(db, student_id, exclude_record_id=exclude_record_id)
    new_package = (
        float(package) if isinstance(package, (int, float)) else parse_package(package)
    )
    best_current = None
    for record in current:
        value = parse_package(record.package)
        if value is not None and (best_current is None or value > best_current):
            best_current = value

    result: dict[str, Any] = {
        "allowed": True,
        "reason": "",
        "new_package": new_package,
        "best_current_package": best_current,
        "active_offer_count": len(current),
        "active_offers": [_offer_summary(record) for record in current],
        "policy": {
            "one_offer_policy": bool(policy.one_offer_policy),
            "dream_offer_threshold": policy.dream_offer_threshold,
            "dream_offer_delta": policy.dream_offer_delta,
            "policy_note": policy.policy_note,
        },
    }

    if not policy.one_offer_policy:
        result["reason"] = "One-offer policy is off."
        return result
    if not current:
        result["reason"] = "The student does not hold an active offer."
        return result

    if new_package is None:
        result["allowed"] = False
        result["reason"] = (
            "The student already holds an active offer and the new package "
            "could not be read, so the dream-offer exception cannot be checked."
        )
        return result

    threshold = policy.dream_offer_threshold
    if threshold is not None and new_package >= threshold:
        result["reason"] = (
            f"New package {new_package:g} LPA meets the dream-offer threshold "
            f"of {threshold:g} LPA."
        )
        return result

    delta = policy.dream_offer_delta
    if (
        delta is not None
        and best_current is not None
        and new_package >= best_current + delta
    ):
        result["reason"] = (
            f"New package {new_package:g} LPA is at least {delta:g} LPA above the "
            f"current best of {best_current:g} LPA."
        )
        return result

    best_text = f"{best_current:g} LPA" if best_current is not None else "an active offer"
    result["allowed"] = False
    result["reason"] = (
        f"The student already holds {best_text}. The one-offer policy only "
        "allows a dream offer: raise the package to the dream threshold or at "
        "least the configured delta above the current best, or ask the "
        "placement office to override."
    )
    return result


def apply_offer_status(
    db: Session,
    record: PlacementRecord,
    *,
    status: str,
    actor: str,
    note: str | None = None,
    offer_deadline: Any = _UNSET,
    joining_date: Any = _UNSET,
    action: str = "offer_status",
    extra: dict[str, Any] | None = None,
) -> PlacementRecord:
    """Apply an offer status change and append an audit entry.

    ``offer_deadline``/``joining_date`` use a sentinel so a caller can leave the
    existing value alone while another can explicitly clear it with ``None``.
    """
    normalised = (status or "").strip().lower()
    if normalised not in OFFER_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(OFFER_STATUSES)}")

    old_values = {
        "offer_status": record.offer_status,
        "offer_deadline": record.offer_deadline,
        "joining_date": record.joining_date,
        "offer_status_note": record.offer_status_note,
    }

    record.offer_status = normalised
    record.offer_status_note = note
    record.offer_status_updated_at = datetime.now(timezone.utc)
    record.offer_status_updated_by = actor
    if offer_deadline is not _UNSET:
        record.offer_deadline = offer_deadline
    if joining_date is not _UNSET:
        record.joining_date = joining_date

    new_values = {
        "offer_status": record.offer_status,
        "offer_deadline": record.offer_deadline,
        "joining_date": record.joining_date,
        "offer_status_note": record.offer_status_note,
    }
    if extra:
        new_values.update(extra)

    db.add(
        AuditLog(
            table_name="placement_records",
            record_id=record.id,
            action=action,
            old_values=json.dumps(old_values, default=str),
            new_values=json.dumps(new_values, default=str),
            changed_by=actor,
        )
    )
    return record
