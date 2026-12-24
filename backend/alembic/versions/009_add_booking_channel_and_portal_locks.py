"""Add booking_channel to bookings, public portal metadata to turfs, and portal_slot_locks table.

Revision ID: 009_booking_channel_portal
Revises: 008_user_terms_telemetry
Create Date: 2026-12-24
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "009_booking_channel_portal"
down_revision: Union[str, None] = "008_user_terms_telemetry"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(inspector, table_name: str) -> bool:
    try:
        return table_name in inspector.get_table_names()
    except Exception:
        return False


def _has_column(inspector, table_name: str, col_name: str) -> bool:
    try:
        cols = [c["name"] for c in inspector.get_columns(table_name)]
        return col_name in cols
    except Exception:
        return False


def _has_index(inspector, table_name: str, idx_name: str) -> bool:
    try:
        return any(idx.get("name") == idx_name for idx in inspector.get_indexes(table_name))
    except Exception:
        return False


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Add booking_channel column to bookings & backfill safely
    if _has_table(inspector, "bookings"):
        if not _has_column(inspector, "bookings", "booking_channel"):
            op.add_column(
                "bookings",
                sa.Column(
                    "booking_channel",
                    sa.String(length=24),
                    nullable=False,
                    server_default="WHATSAPP",
                ),
            )
        if not _has_index(inspector, "bookings", "idx_bookings_channel"):
            op.create_index("idx_bookings_channel", "bookings", ["booking_channel"])

        # Safe deterministic backfill for pre-existing rows
        op.execute(
            sa.text(
                """
                UPDATE bookings
                SET booking_channel = CASE
                    WHEN LOWER(COALESCE(notes, '')) LIKE '%web_portal%'
                      OR LOWER(COALESCE(notes, '')) LIKE '%web portal%'
                      THEN 'WEB_PORTAL'
                    WHEN LOWER(COALESCE(notes, '')) LIKE '%whatsapp%'
                      OR UPPER(COALESCE(payment_mode, '')) IN ('UPI_ADVANCE', 'UPI_FULL', 'CASHFREE_UPI')
                      THEN 'WHATSAPP'
                    WHEN LOWER(COALESCE(notes, '')) LIKE '%crm%'
                      OR LOWER(COALESCE(notes, '')) LIKE '%admin%'
                      THEN 'CRM'
                    WHEN UPPER(COALESCE(payment_mode, '')) IN ('CASH', 'UPI_SOUNDBOX', 'SPLIT')
                      THEN 'WALK_IN'
                    ELSE 'WHATSAPP'
                END
                WHERE booking_channel IS NULL OR booking_channel = ''
                """
            )
        )

    # 2. Add optional public portal metadata columns to turfs
    if _has_table(inspector, "turfs"):
        turf_cols = [
            ("slug", sa.String(length=120), True, None),
            ("city", sa.String(length=80), True, None),
            ("area", sa.String(length=120), True, None),
            ("thumbnail_url", sa.String(length=500), True, None),
            ("maps_url", sa.String(length=500), True, None),
            ("is_public", sa.Boolean(), False, sa.text("true")),
        ]
        for col_name, col_type, nullable, default_expr in turf_cols:
            if not _has_column(inspector, "turfs", col_name):
                op.add_column(
                    "turfs",
                    sa.Column(
                        col_name,
                        col_type,
                        nullable=nullable,
                        server_default=default_expr,
                    ),
                )
        if not _has_index(inspector, "turfs", "uq_turfs_slug"):
            op.create_index("uq_turfs_slug", "turfs", ["slug"], unique=True)
        if not _has_index(inspector, "turfs", "idx_turfs_city"):
            op.create_index("idx_turfs_city", "turfs", ["city"])

    # 3. Create durable portal_slot_locks table
    if not _has_table(inspector, "portal_slot_locks"):
        op.create_table(
            "portal_slot_locks",
            sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
            sa.Column("turf_id", sa.String(length=36) if bind.dialect.name != "postgresql" else sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("pitch_id", sa.String(length=36) if bind.dialect.name != "postgresql" else sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("pitches.id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_id", sa.String(length=64), nullable=False, server_default="cust_demo_001"),
            sa.Column("date", sa.String(length=10), nullable=False),
            sa.Column("start_times_json", sa.Text(), nullable=False),
            sa.Column("slot_ids_json", sa.Text(), nullable=False),
            sa.Column("hours", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("customer_name", sa.String(length=100), nullable=False),
            sa.Column("customer_phone", sa.String(length=20), nullable=False),
            sa.Column("payment_mode", sa.String(length=16), nullable=False, server_default="ADVANCE"),
            sa.Column("total_tariff", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
            sa.Column("advance_per_hour", sa.Numeric(10, 2), nullable=False, server_default="100.00"),
            sa.Column("platform_fee", sa.Numeric(10, 2), nullable=False, server_default="20.00"),
            sa.Column("discount_amount", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
            sa.Column("payable_amount", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
            sa.Column("balance_due", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
            sa.Column("coupon_code", sa.String(length=64), nullable=True),
            sa.Column("voucher_id", sa.String(length=36) if bind.dialect.name != "postgresql" else sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("turf_credit_vouchers.id", ondelete="SET NULL"), nullable=True),
            sa.Column("cashfree_order_id", sa.String(length=100), nullable=True, unique=True),
            sa.Column("payment_session_id", sa.String(length=255), nullable=True),
            sa.Column("payment_link", sa.String(length=500), nullable=True),
            sa.Column("cashfree_env", sa.String(length=16), nullable=False, server_default="sandbox"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="LOCKED"),
            sa.Column("booking_id", sa.String(length=36) if bind.dialect.name != "postgresql" else sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True),
            sa.Column("booking_ref", sa.String(length=24), nullable=True),
            sa.Column("txn_ref", sa.String(length=100), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("idx_portal_locks_status_expires", "portal_slot_locks", ["status", "expires_at"])
        op.create_index("idx_portal_locks_turf_pitch_date", "portal_slot_locks", ["turf_id", "pitch_id", "date"])
        op.create_index("idx_portal_locks_cf_order", "portal_slot_locks", ["cashfree_order_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if _has_table(inspector, "portal_slot_locks"):
        op.drop_table("portal_slot_locks")

    if _has_table(inspector, "turfs"):
        for idx in ("uq_turfs_slug", "idx_turfs_city"):
            if _has_index(inspector, "turfs", idx):
                op.drop_index(idx, table_name="turfs")
        for col in ("is_public", "maps_url", "thumbnail_url", "area", "city", "slug"):
            if _has_column(inspector, "turfs", col):
                op.drop_column("turfs", col)

    if _has_table(inspector, "bookings"):
        if _has_index(inspector, "bookings", "idx_bookings_channel"):
            op.drop_index("idx_bookings_channel", table_name="bookings")
        if _has_column(inspector, "bookings", "booking_channel"):
            op.drop_column("bookings", "booking_channel")
