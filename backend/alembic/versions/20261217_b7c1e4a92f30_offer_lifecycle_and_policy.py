"""offer lifecycle and placement policy

Revision ID: b7c1e4a92f30
Revises: 9d2b66ed5521
Create Date: 2026-12-17 10:30:00.000000

Two changes (Phase 24):

* ``placement_records`` gains the offer lifecycle fields (status, deadline,
  joining date, note, who/when last changed it).
* ``placement_policies`` is a new singleton table holding the one-offer /
  dream-offer rule. ``one_offer_policy`` defaults to false so existing
  installations keep behaving exactly as before until an officer opts in.

No backfill is needed: every existing approved record becomes ``offered`` via
the column server default.
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b7c1e4a92f30"
down_revision: Union[str, None] = "9d2b66ed5521"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    recreate = "never" if op.get_context().as_sql else "auto"

    op.create_table(
        "placement_policies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "one_offer_policy",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("dream_offer_threshold", sa.Float(), nullable=True),
        sa.Column("dream_offer_delta", sa.Float(), nullable=True),
        sa.Column("policy_note", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table(
        "placement_records", schema=None, recreate=recreate
    ) as batch_op:
        batch_op.add_column(
            sa.Column(
                "offer_status",
                sa.String(length=20),
                server_default="offered",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("offer_deadline", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("joining_date", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("offer_status_note", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "offer_status_updated_at",
                sa.DateTime(timezone=True),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column(
                "offer_status_updated_by", sa.String(length=255), nullable=True
            )
        )


def downgrade() -> None:
    recreate = "never" if op.get_context().as_sql else "auto"

    with op.batch_alter_table(
        "placement_records", schema=None, recreate=recreate
    ) as batch_op:
        batch_op.drop_column("offer_status_updated_by")
        batch_op.drop_column("offer_status_updated_at")
        batch_op.drop_column("offer_status_note")
        batch_op.drop_column("joining_date")
        batch_op.drop_column("offer_deadline")
        batch_op.drop_column("offer_status")

    op.drop_table("placement_policies")
