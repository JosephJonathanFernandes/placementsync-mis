"""Placement offer policy (Phase 24).

A placement office usually has a rule about how many offers a student may hold
and when a *better* offer is allowed to replace an existing one. Those rules
live in one singleton row (``id = 1``) so the policy is versioned with the
database instead of being hard-coded.

``one_offer_policy`` defaults to ``False`` on purpose: upgrading an existing
installation must not suddenly start rejecting student submissions. A college
turns the rule on from the Offers page once it is ready.
"""

from __future__ import annotations

from sqlalchemy import Boolean, Float, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class PlacementPolicy(Base, TimestampMixin):
    """Singleton offer policy (only the row with ``id = 1`` is used)."""

    __tablename__ = "placement_policies"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    one_offer_policy: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # A new offer at or above this package is always a "dream offer" and is
    # allowed even when the one-offer policy is active.
    dream_offer_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Alternatively, an offer at least this much better than the student's best
    # current package is allowed.
    dream_offer_delta: Mapped[float | None] = mapped_column(Float, nullable=True)
    policy_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(255), nullable=True)

    def __repr__(self) -> str:
        return (
            f"<PlacementPolicy(one_offer={self.one_offer_policy}, "
            f"threshold={self.dream_offer_threshold}, delta={self.dream_offer_delta})>"
        )
