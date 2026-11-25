"""Make turf_escrow_ledger.booking_id nullable and widen pitches/ledger string columns.

Revision ID: 006_fix_pg_constraints
Revises: 005_booking_events
Create Date: 2026-11-25 14:40:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "006_fix_pg_constraints"
down_revision: Union[str, None] = "005_booking_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"

    if dialect_name == "sqlite":
        with op.batch_alter_table("turf_escrow_ledger") as batch_op:
            batch_op.alter_column("booking_id", nullable=True)
            batch_op.alter_column("settlement_status", type_=sa.String(length=32))
        with op.batch_alter_table("pitches") as batch_op:
            batch_op.alter_column("sport", type_=sa.String(length=64))
            batch_op.alter_column("pitch_type", type_=sa.String(length=64))
    else:
        op.alter_column("turf_escrow_ledger", "booking_id", nullable=True)
        op.alter_column(
            "turf_escrow_ledger",
            "settlement_status",
            existing_type=sa.String(length=20),
            type_=sa.String(length=32),
            existing_nullable=False,
        )
        op.alter_column(
            "pitches",
            "sport",
            existing_type=sa.String(length=20),
            type_=sa.String(length=64),
            existing_nullable=False,
        )
        op.alter_column(
            "pitches",
            "pitch_type",
            existing_type=sa.String(length=20),
            type_=sa.String(length=64),
            existing_nullable=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"

    if dialect_name != "sqlite":
        op.alter_column(
            "pitches",
            "pitch_type",
            existing_type=sa.String(length=64),
            type_=sa.String(length=20),
            existing_nullable=False,
        )
        op.alter_column(
            "pitches",
            "sport",
            existing_type=sa.String(length=64),
            type_=sa.String(length=20),
            existing_nullable=False,
        )
        op.alter_column(
            "turf_escrow_ledger",
            "settlement_status",
            existing_type=sa.String(length=32),
            type_=sa.String(length=20),
            existing_nullable=False,
        )
