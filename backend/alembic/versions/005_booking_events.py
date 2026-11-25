"""Add append-only booking_events observability table.

Revision ID: 005_booking_events
Revises: 004_missing_booking_slot_cols
Create Date: 2026-11-25 13:45:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from backend.app.models.base import GUID, TZDateTime

# revision identifiers, used by Alembic.
revision: str = "005_booking_events"
down_revision: Union[str, None] = "004_missing_booking_slot_cols"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind) if bind is not None else None
    existing_tables = set(insp.get_table_names()) if insp is not None else set()

    if "booking_events" not in existing_tables:
        op.create_table(
            "booking_events",
            sa.Column(
                "id",
                sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                primary_key=True,
                autoincrement=True,
            ),
            sa.Column("customer_id", sa.String(length=64), nullable=True),
            sa.Column("turf_id", GUID(), nullable=True),
            sa.Column(
                "is_demo",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
            sa.Column("booking_ref", sa.String(length=64), nullable=False),
            sa.Column(
                "booking_id",
                GUID(),
                sa.ForeignKey("bookings.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("channel", sa.String(length=24), nullable=False),
            sa.Column("stage", sa.String(length=40), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("error_code", sa.String(length=64), nullable=True),
            sa.Column("latency_ms", sa.Integer(), nullable=True),
            sa.Column(
                "payload_json",
                sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
                nullable=True,
            ),
            sa.Column(
                "created_at",
                TZDateTime(),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        op.create_index("ix_booking_events_customer_id", "booking_events", ["customer_id"])
        op.create_index("ix_booking_events_turf_id", "booking_events", ["turf_id"])
        op.create_index("ix_booking_events_booking_ref", "booking_events", ["booking_ref"])
        op.create_index("ix_booking_events_booking_id", "booking_events", ["booking_id"])
        op.create_index("ix_booking_events_created_at", "booking_events", ["created_at"])
        op.create_index(
            "ix_booking_events_ref_created",
            "booking_events",
            ["booking_ref", "created_at"],
        )
        op.create_index(
            "ix_booking_events_turf_stage_status_created",
            "booking_events",
            ["turf_id", "stage", "status", "created_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind) if bind is not None else None
    existing_tables = set(insp.get_table_names()) if insp is not None else set()

    if "booking_events" in existing_tables:
        op.drop_index("ix_booking_events_turf_stage_status_created", table_name="booking_events")
        op.drop_index("ix_booking_events_ref_created", table_name="booking_events")
        op.drop_index("ix_booking_events_created_at", table_name="booking_events")
        op.drop_index("ix_booking_events_booking_id", table_name="booking_events")
        op.drop_index("ix_booking_events_booking_ref", table_name="booking_events")
        op.drop_index("ix_booking_events_turf_id", table_name="booking_events")
        op.drop_index("ix_booking_events_customer_id", table_name="booking_events")
        op.drop_table("booking_events")
