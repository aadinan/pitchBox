"""Initial core models schema migration.

Revision ID: 001_core_models
Revises: None
Create Date: 2026-10-13 12:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from backend.app.models.base import GUID, TZDateTime

# revision identifiers, used by Alembic.
revision: str = "001_core_models"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Turfs Table
    op.create_table(
        "turfs",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("hourly_rate_standard", sa.Numeric(precision=10, scale=2), server_default="800.00", nullable=False),
        sa.Column("hourly_rate_prime", sa.Numeric(precision=10, scale=2), server_default="1200.00", nullable=False),
        sa.Column("rules_markdown", sa.Text(), nullable=True),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
    )

    # 2. Pitches / Courts Table
    op.create_table(
        "pitches",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("turf_id", GUID(), sa.ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("sport", sa.String(length=20), server_default="football", nullable=False),
        sa.Column("pitch_type", sa.String(length=20), server_default="7s", nullable=False),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
    )

    # 3. Turf Slots Table
    op.create_table(
        "turf_slots",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("turf_id", GUID(), sa.ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("pitch_id", GUID(), sa.ForeignKey("pitches.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("start_time", TZDateTime(), nullable=False),
        sa.Column("end_time", TZDateTime(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="AVAILABLE", nullable=False),
        sa.Column("locked_by_user_id", sa.String(length=50), nullable=True),
        sa.Column("hold_expires_at", TZDateTime(), nullable=True),
        sa.Column("price", sa.Numeric(precision=10, scale=2), server_default="1000.00", nullable=False),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "idx_slots_lookup",
        "turf_slots",
        ["turf_id", "pitch_id", "start_time", "status"],
    )

    # 4. Bookings Table
    op.create_table(
        "bookings",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("booking_ref", sa.String(length=20), unique=True, nullable=False),
        sa.Column("turf_id", GUID(), sa.ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("pitch_id", GUID(), sa.ForeignKey("pitches.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("slot_id", GUID(), sa.ForeignKey("turf_slots.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("customer_phone", sa.String(length=20), nullable=False),
        sa.Column("customer_name", sa.String(length=100), nullable=True),
        sa.Column("advance_paid", sa.Numeric(precision=10, scale=2), server_default="100.00", nullable=False),
        sa.Column("balance_due", sa.Numeric(precision=10, scale=2), server_default="900.00", nullable=False),
        sa.Column("payment_mode", sa.String(length=30), nullable=True),
        sa.Column("checkin_status", sa.String(length=20), server_default="PENDING", nullable=False),
        sa.Column("checkin_at", TZDateTime(), nullable=True),
        sa.Column("settled_at", TZDateTime(), nullable=True),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
    )

    # 5. Payments Table
    op.create_table(
        "payments",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("booking_id", GUID(), sa.ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("payment_mode", sa.String(length=30), server_default="UPI_ADVANCE", nullable=False),
        sa.Column("transaction_id", sa.String(length=100), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="COMPLETED", nullable=False),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
    )

    # 6. Turf Credit Vouchers Table
    op.create_table(
        "turf_credit_vouchers",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("turf_id", GUID(), sa.ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_phone", sa.String(length=20), nullable=False),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), server_default="80.00", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("expires_at", TZDateTime(), nullable=False),
        sa.Column("redeemed_booking_id", GUID(), sa.ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("redeemed_at", TZDateTime(), nullable=True),
    )
    op.create_index(
        "idx_vouchers_phone_turf",
        "turf_credit_vouchers",
        ["customer_phone", "turf_id", "status"],
    )

    # 7. Owner Auto-Offset Ledger Table
    op.create_table(
        "owner_auto_offset_ledger",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("turf_id", GUID(), sa.ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("booking_id", GUID(), sa.ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("platform_fee_due", sa.Numeric(precision=10, scale=2), server_default="20.00", nullable=False),
        sa.Column("offset_status", sa.String(length=20), server_default="OUTSTANDING", nullable=False),
        sa.Column("recovered_from_booking_id", GUID(), sa.ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("recovered_at", TZDateTime(), nullable=True),
    )
    op.create_index(
        "idx_auto_offset_turf_status",
        "owner_auto_offset_ledger",
        ["turf_id", "offset_status"],
    )

    # 8. Turf Escrow Ledger Table
    op.create_table(
        "turf_escrow_ledger",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("turf_id", GUID(), sa.ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("booking_id", GUID(), sa.ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("total_collected", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("platform_fee", sa.Numeric(precision=10, scale=2), server_default="20.00", nullable=False),
        sa.Column("turf_owner_share", sa.Numeric(precision=10, scale=2), server_default="80.00", nullable=False),
        sa.Column("settlement_status", sa.String(length=20), server_default="PENDING_KYC", nullable=False),
        sa.Column("disbursement_ref", sa.String(length=100), nullable=True),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("settled_at", TZDateTime(), nullable=True),
    )
    op.create_index(
        "idx_escrow_turf_status",
        "turf_escrow_ledger",
        ["turf_id", "settlement_status"],
    )

    # 9. Turf Balances Table
    op.create_table(
        "turf_balances",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("turf_id", GUID(), sa.ForeignKey("turfs.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("balance", sa.Numeric(precision=10, scale=2), server_default="0.00", nullable=False),
        sa.Column("platform_dues", sa.Numeric(precision=10, scale=2), server_default="0.00", nullable=False),
        sa.Column("total_withdrawn", sa.Numeric(precision=10, scale=2), server_default="0.00", nullable=False),
        sa.Column("last_payout_at", TZDateTime(), nullable=True),
        sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("turf_balances")
    op.drop_index("idx_escrow_turf_status", table_name="turf_escrow_ledger")
    op.drop_table("turf_escrow_ledger")
    op.drop_index("idx_auto_offset_turf_status", table_name="owner_auto_offset_ledger")
    op.drop_table("owner_auto_offset_ledger")
    op.drop_index("idx_vouchers_phone_turf", table_name="turf_credit_vouchers")
    op.drop_table("turf_credit_vouchers")
    op.drop_table("payments")
    op.drop_table("bookings")
    op.drop_index("idx_slots_lookup", table_name="turf_slots")
    op.drop_table("turf_slots")
    op.drop_table("pitches")
    op.drop_table("turfs")
