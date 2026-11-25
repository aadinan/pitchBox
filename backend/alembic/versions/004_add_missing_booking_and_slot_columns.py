"""Add missing booking (duration_minutes, unit_rate_snapshot) and turf_slots (booking_id) columns.

Revision ID: 004_missing_booking_slot_cols
Revises: 003_multi_tenant_customers
Create Date: 2026-11-25 12:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from backend.app.models.base import GUID

# revision identifiers, used by Alembic.
revision: str = "004_missing_booking_slot_cols"
down_revision: Union[str, None] = "003_multi_tenant_customers"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"
    insp = sa.inspect(bind) if bind is not None else None

    bk_cols = [c["name"] for c in insp.get_columns("bookings")] if insp else []
    if "duration_minutes" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column(
                "duration_minutes",
                sa.Integer(),
                server_default="60",
                nullable=False,
            ),
        )
    if "unit_rate_snapshot" not in bk_cols:
        op.add_column(
            "bookings",
            sa.Column("unit_rate_snapshot", sa.Numeric(precision=10, scale=2), nullable=True),
        )

    slot_cols = [c["name"] for c in insp.get_columns("turf_slots")] if insp else []
    if "booking_id" not in slot_cols:
        op.add_column(
            "turf_slots",
            sa.Column("booking_id", GUID(), nullable=True),
        )
        if dialect_name != "sqlite":
            op.create_foreign_key(
                "fk_turf_slots_booking_id",
                "turf_slots",
                "bookings",
                ["booking_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"
    insp = sa.inspect(bind) if bind is not None else None

    slot_cols = [c["name"] for c in insp.get_columns("turf_slots")] if insp else []
    if "booking_id" in slot_cols:
        if dialect_name != "sqlite":
            op.drop_constraint("fk_turf_slots_booking_id", "turf_slots", type_="foreignkey")
        op.drop_column("turf_slots", "booking_id")

    bk_cols = [c["name"] for c in insp.get_columns("bookings")] if insp else []
    if "unit_rate_snapshot" in bk_cols:
        op.drop_column("bookings", "unit_rate_snapshot")
    if "duration_minutes" in bk_cols:
        op.drop_column("bookings", "duration_minutes")
