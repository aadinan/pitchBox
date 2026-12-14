"""Add reschedule_count, split payment amounts, tenant advance_per_hour, and voucher code.

Revision ID: 007_add_reschedule_advance_split_fields
Revises: 006_fix_pg_constraints
Create Date: 2026-12-14
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "007_add_reschedule_advance_split_fields"
down_revision: Union[str, None] = "006_fix_pg_constraints"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector, table_name: str, col_name: str) -> bool:
    try:
        cols = [c["name"] for c in inspector.get_columns(table_name)]
        return col_name in cols
    except Exception:
        return False


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_column(inspector, "bookings", "reschedule_count"):
        op.add_column(
            "bookings",
            sa.Column("reschedule_count", sa.Integer(), nullable=False, server_default="0"),
        )
    if not _has_column(inspector, "bookings", "cash_amount"):
        op.add_column(
            "bookings",
            sa.Column("cash_amount", sa.Numeric(10, 2), nullable=True),
        )
    if not _has_column(inspector, "bookings", "upi_amount"):
        op.add_column(
            "bookings",
            sa.Column("upi_amount", sa.Numeric(10, 2), nullable=True),
        )
    if not _has_column(inspector, "turfs", "advance_per_hour"):
        op.add_column(
            "turfs",
            sa.Column(
                "advance_per_hour",
                sa.Numeric(10, 2),
                nullable=False,
                server_default="100.00",
            ),
        )
    if not _has_column(inspector, "turf_credit_vouchers", "code"):
        op.add_column(
            "turf_credit_vouchers",
            sa.Column("code", sa.String(64), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if _has_column(inspector, "turf_credit_vouchers", "code"):
        op.drop_column("turf_credit_vouchers", "code")
    if _has_column(inspector, "turfs", "advance_per_hour"):
        op.drop_column("turfs", "advance_per_hour")
    if _has_column(inspector, "bookings", "upi_amount"):
        op.drop_column("bookings", "upi_amount")
    if _has_column(inspector, "bookings", "cash_amount"):
        op.drop_column("bookings", "cash_amount")
    if _has_column(inspector, "bookings", "reschedule_count"):
        op.drop_column("bookings", "reschedule_count")
