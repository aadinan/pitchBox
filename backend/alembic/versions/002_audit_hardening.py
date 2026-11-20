"""Audit hardening schema migration: financial persistence, webhook deduplication, and overlap constraints.

Revision ID: 002_audit_hardening
Revises: 001_core_models
Create Date: 2026-10-14 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "002_audit_hardening"
down_revision: Union[str, None] = "001_core_models"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"

    # 1. Add platform_revenue column to turf_balances
    op.add_column(
        "turf_balances",
        sa.Column(
            "platform_revenue",
            sa.Numeric(precision=12, scale=2),
            server_default="0.00",
            nullable=False,
        ),
    )

    # 2. Add settled_amount and settlement_mode to bookings
    op.add_column(
        "bookings",
        sa.Column("settled_amount", sa.Numeric(precision=10, scale=2), nullable=True),
    )
    op.add_column(
        "bookings",
        sa.Column("settlement_mode", sa.String(length=30), nullable=True),
    )

    # 3. Add UNIQUE constraint on payments.transaction_id and make booking_id nullable for voucher audit payments
    if dialect_name == "sqlite":
        with op.batch_alter_table("payments") as batch_op:
            batch_op.alter_column("booking_id", nullable=True)
            batch_op.create_unique_constraint("uq_payments_transaction_id", ["transaction_id"])
    else:
        op.alter_column("payments", "booking_id", nullable=True)
        op.create_unique_constraint(
            "uq_payments_transaction_id", "payments", ["transaction_id"]
        )

    # 4. Add partial unique index on bookings(slot_id) for active reservations
    active_booking_filter = sa.text(
        "checkin_status NOT IN ('CANCELLED', 'FORFEITED', 'NO_SHOW')"
    )
    op.create_index(
        "uq_active_booking_per_slot",
        "bookings",
        ["slot_id"],
        unique=True,
        postgresql_where=active_booking_filter,
    )

    # 5. Add PostgreSQL btree_gist extension and exclusion constraint on turf_slots
    if dialect_name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")
        op.execute(
            """
            ALTER TABLE turf_slots
            ADD CONSTRAINT excl_pitch_active_time_overlap
            EXCLUDE USING gist (
                turf_id WITH =,
                pitch_id WITH =,
                tstzrange(start_time, end_time, '[)') WITH &&
            )
            WHERE (status IN ('HELD', 'BOOKED', 'IN_PLAY', 'LATE_OVERDUE'));
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"

    if dialect_name == "postgresql":
        op.execute(
            "ALTER TABLE turf_slots DROP CONSTRAINT IF EXISTS excl_pitch_active_time_overlap;"
        )

    op.drop_index("uq_active_booking_per_slot", table_name="bookings")

    if dialect_name == "sqlite":
        with op.batch_alter_table("payments") as batch_op:
            batch_op.drop_constraint("uq_payments_transaction_id", type_="unique")
    else:
        op.drop_constraint("uq_payments_transaction_id", "payments", type_="unique")

    op.drop_column("bookings", "settlement_mode")
    op.drop_column("bookings", "settled_amount")
    op.drop_column("turf_balances", "platform_revenue")
