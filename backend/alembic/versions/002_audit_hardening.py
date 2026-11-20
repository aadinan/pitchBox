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
    insp = sa.inspect(bind) if bind is not None else None

    # 1. Add platform_revenue column to turf_balances if missing
    tb_cols = [c["name"] for c in insp.get_columns("turf_balances")] if insp else []
    if "platform_revenue" not in tb_cols:
        op.add_column(
            "turf_balances",
            sa.Column(
                "platform_revenue",
                sa.Numeric(precision=12, scale=2),
                server_default="0.00",
                nullable=False,
            ),
        )

    # 2. Add settled_amount, settlement_mode, ground_id, total_amount, discount, and notes to bookings if missing
    bk_cols = [c["name"] for c in insp.get_columns("bookings")] if insp else []
    if "settled_amount" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column("settled_amount", sa.Numeric(precision=10, scale=2), nullable=True),
        )
    if "settlement_mode" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column("settlement_mode", sa.String(length=30), nullable=True),
        )
    if "ground_id" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column("ground_id", sa.String(length=30), nullable=True),
        )
    if "total_amount" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column(
                "total_amount",
                sa.Numeric(precision=10, scale=2),
                server_default="1000.00",
                nullable=False,
            ),
        )
    if "discount" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column(
                "discount",
                sa.Numeric(precision=10, scale=2),
                server_default="0.00",
                nullable=False,
            ),
        )
    if "notes" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column("notes", sa.String(length=500), nullable=True),
        )

    # 3. Add UNIQUE constraint on payments.transaction_id and make booking_id nullable for voucher audit payments
    pay_unique = [c["name"] for c in insp.get_unique_constraints("payments")] if insp else []
    if "uq_payments_transaction_id" not in pay_unique:
        if dialect_name == "sqlite":
            with op.batch_alter_table("payments") as batch_op:
                batch_op.alter_column("booking_id", nullable=True)
                batch_op.create_unique_constraint("uq_payments_transaction_id", ["transaction_id"])
        else:
            op.alter_column("payments", "booking_id", nullable=True)
            op.create_unique_constraint(
                "uq_payments_transaction_id", "payments", ["transaction_id"]
            )

    # 4. Add partial unique index on bookings(slot_id) and performance lookup indexes
    # First, cancel any historical duplicate/expired holds so the unique index can be created cleanly
    if dialect_name == "postgresql":
        op.execute(
            """
            UPDATE bookings
            SET checkin_status = 'CANCELLED'
            WHERE checkin_status = 'HELD'
              AND id NOT IN (
                  SELECT DISTINCT ON (slot_id) id
                  FROM bookings
                  WHERE checkin_status = 'HELD'
                  ORDER BY slot_id, created_at DESC
              );
            """
        )
    bk_indexes = [ix["name"] for ix in insp.get_indexes("bookings")] if insp else []
    if "uq_active_booking_per_slot" not in bk_indexes:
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
    if "idx_bookings_lookup" not in bk_indexes:
        op.create_index(
            "idx_bookings_lookup",
            "bookings",
            ["turf_id", "slot_id", "customer_phone", "created_at"],
        )
    pay_indexes = [ix["name"] for ix in insp.get_indexes("payments")] if insp else []
    if "idx_payments_booking_id" not in pay_indexes:
        op.create_index(
            "idx_payments_booking_id",
            "payments",
            ["booking_id"],
        )

    # 5. Add PostgreSQL btree_gist extension and exclusion constraint on turf_slots
    if dialect_name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")
        op.execute("UPDATE turf_slots SET end_time = start_time + INTERVAL '1 hour' WHERE (end_time - start_time) > INTERVAL '1 hour';")
        op.execute("ALTER TABLE turf_slots DROP CONSTRAINT IF EXISTS excl_pitch_active_time_overlap;")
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

    op.drop_index("idx_payments_booking_id", table_name="payments")
    op.drop_index("idx_bookings_lookup", table_name="bookings")
    op.drop_index("uq_active_booking_per_slot", table_name="bookings")

    if dialect_name == "sqlite":
        with op.batch_alter_table("payments") as batch_op:
            batch_op.drop_constraint("uq_payments_transaction_id", type_="unique")
    else:
        op.drop_constraint("uq_payments_transaction_id", "payments", type_="unique")

    op.drop_column("bookings", "notes")
    op.drop_column("bookings", "discount")
    op.drop_column("bookings", "total_amount")
    op.drop_column("bookings", "ground_id")
    op.drop_column("bookings", "settlement_mode")
    op.drop_column("bookings", "settled_amount")
    op.drop_column("turf_balances", "platform_revenue")
