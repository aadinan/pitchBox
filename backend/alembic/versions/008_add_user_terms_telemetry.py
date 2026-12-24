"""Add electronic terms acceptance telemetry columns to users table.

Revision ID: 008_user_terms_telemetry
Revises: 007_add_reschedule_advance_split_fields
Create Date: 2026-12-24
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "008_user_terms_telemetry"
down_revision: Union[str, None] = "007_add_reschedule_advance_split_fields"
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


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_table(inspector, "users"):
        op.create_table(
            "users",
            sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False, server_default="Staff Member"),
            sa.Column("mobile", sa.String(length=20), nullable=False),
            sa.Column("role", sa.String(length=32), nullable=False, server_default="CARETAKER"),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="Active"),
            sa.Column("customer_id", sa.String(length=64), nullable=True),
            sa.Column("turf_id", sa.String(length=64), nullable=True),
            sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("terms_version", sa.String(length=32), nullable=True, server_default="2026-12-v2"),
            sa.Column("terms_accepted_ip", sa.String(length=64), nullable=True),
            sa.Column("terms_accepted_ua", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("idx_users_mobile", "users", ["mobile"])
        op.create_index("idx_users_customer_id", "users", ["customer_id"])
        return

    if not _has_column(inspector, "users", "terms_accepted_at"):
        op.add_column(
            "users",
            sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True),
        )
    if not _has_column(inspector, "users", "terms_version"):
        op.add_column(
            "users",
            sa.Column("terms_version", sa.String(length=32), nullable=True, server_default="2026-12-v2"),
        )
    if not _has_column(inspector, "users", "terms_accepted_ip"):
        op.add_column(
            "users",
            sa.Column("terms_accepted_ip", sa.String(length=64), nullable=True),
        )
    if not _has_column(inspector, "users", "terms_accepted_ua"):
        op.add_column(
            "users",
            sa.Column("terms_accepted_ua", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_table(inspector, "users"):
        return

    if _has_column(inspector, "users", "terms_accepted_ua"):
        op.drop_column("users", "terms_accepted_ua")
    if _has_column(inspector, "users", "terms_accepted_ip"):
        op.drop_column("users", "terms_accepted_ip")
    if _has_column(inspector, "users", "terms_version"):
        op.drop_column("users", "terms_version")
    if _has_column(inspector, "users", "terms_accepted_at"):
        op.drop_column("users", "terms_accepted_at")
