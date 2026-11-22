"""Multi-tenant core schema migration: customers table, customer_id FKs, and composite indexes.

Revision ID: 003_multi_tenant_customers
Revises: 002_audit_hardening
Create Date: 2026-11-23 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from backend.app.models.base import GUID, TZDateTime

# revision identifiers, used by Alembic.
revision: str = "003_multi_tenant_customers"
down_revision: Union[str, None] = "002_audit_hardening"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"
    insp = sa.inspect(bind) if bind is not None else None

    # 1. Create customers table
    tables = insp.get_table_names() if insp else []
    if "customers" not in tables:
        op.create_table(
            "customers",
            sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column(
                "subscription_status",
                sa.String(length=32),
                server_default="TRIAL",
                nullable=False,
            ),
            sa.Column("cashfree_vendor_id", sa.String(length=120), nullable=True),
            sa.Column("owner_user_id", sa.String(length=64), nullable=True),
            sa.Column(
                "is_demo",
                sa.Boolean(),
                server_default=sa.text("false" if dialect_name == "postgresql" else "0"),
                nullable=False,
            ),
            sa.Column(
                "is_active",
                sa.Boolean(),
                server_default=sa.text("true" if dialect_name == "postgresql" else "1"),
                nullable=False,
            ),
            sa.Column("created_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", TZDateTime(), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("cashfree_vendor_id", name="uq_customers_cashfree_vendor_id"),
        )

    # 2. Seed permanent Demo Customer
    demo_cust_exists = False
    if bind is not None:
        row = bind.execute(sa.text("SELECT id FROM customers WHERE id = 'cust_demo_001'")).fetchone()
        demo_cust_exists = row is not None

    if not demo_cust_exists:
        customers_table = sa.table(
            "customers",
            sa.column("id", sa.String),
            sa.column("name", sa.String),
            sa.column("subscription_status", sa.String),
            sa.column("cashfree_vendor_id", sa.String),
            sa.column("owner_user_id", sa.String),
            sa.column("is_demo", sa.Boolean),
            sa.column("is_active", sa.Boolean),
        )
        op.bulk_insert(
            customers_table,
            [
                {
                    "id": "cust_demo_001",
                    "name": "Greenfield Demo Sports Arena",
                    "subscription_status": "ACTIVE",
                    "cashfree_vendor_id": None,
                    "owner_user_id": None,
                    "is_demo": True,
                    "is_active": True,
                }
            ],
        )

    # 3. Add customer_id (nullable=True first) & new columns to turfs
    turf_cols = [c["name"] for c in insp.get_columns("turfs")] if insp else []
    if "customer_id" not in turf_cols:
        op.add_column("turfs", sa.Column("customer_id", sa.String(length=64), nullable=True))
    if "is_demo" not in turf_cols:
        op.add_column(
            "turfs",
            sa.Column(
                "is_demo",
                sa.Boolean(),
                server_default=sa.text("false" if dialect_name == "postgresql" else "0"),
                nullable=False,
            ),
        )
    if "whatsapp_phone_number_id" not in turf_cols:
        op.add_column(
            "turfs",
            sa.Column("whatsapp_phone_number_id", sa.String(length=64), nullable=True),
        )
    if "waba_access_token_enc" not in turf_cols:
        op.add_column("turfs", sa.Column("waba_access_token_enc", sa.Text(), nullable=True))

    pitches_cols = [c["name"] for c in insp.get_columns("pitches")] if insp else []
    if "customer_id" not in pitches_cols:
        op.add_column("pitches", sa.Column("customer_id", sa.String(length=64), nullable=True))

    bookings_cols = [c["name"] for c in insp.get_columns("bookings")] if insp else []
    if "customer_id" not in bookings_cols:
        op.add_column("bookings", sa.Column("customer_id", sa.String(length=64), nullable=True))

    pay_cols = [c["name"] for c in insp.get_columns("payments")] if insp else []
    if "turf_id" not in pay_cols:
        op.add_column("payments", sa.Column("turf_id", GUID(), nullable=True))
    if "customer_id" not in pay_cols:
        op.add_column("payments", sa.Column("customer_id", sa.String(length=64), nullable=True))

    escrow_cols = [c["name"] for c in insp.get_columns("turf_escrow_ledger")] if insp else []
    if "customer_id" not in escrow_cols:
        op.add_column(
            "turf_escrow_ledger",
            sa.Column("customer_id", sa.String(length=64), nullable=True),
        )

    balance_cols = [c["name"] for c in insp.get_columns("turf_balances")] if insp else []
    if "customer_id" not in balance_cols:
        op.add_column("turf_balances", sa.Column("customer_id", sa.String(length=64), nullable=True))

    # 4. Backfill existing rows to 'cust_demo_001' and default turf
    op.execute("UPDATE turfs SET customer_id = 'cust_demo_001' WHERE customer_id IS NULL;")
    op.execute("UPDATE pitches SET customer_id = 'cust_demo_001' WHERE customer_id IS NULL;")
    op.execute("UPDATE bookings SET customer_id = 'cust_demo_001' WHERE customer_id IS NULL;")
    op.execute("UPDATE payments SET customer_id = 'cust_demo_001' WHERE customer_id IS NULL;")
    op.execute("UPDATE turf_escrow_ledger SET customer_id = 'cust_demo_001' WHERE customer_id IS NULL;")
    op.execute("UPDATE turf_balances SET customer_id = 'cust_demo_001' WHERE customer_id IS NULL;")

    op.execute(
        """
        UPDATE payments
        SET turf_id = (SELECT turf_id FROM bookings WHERE bookings.id = payments.booking_id)
        WHERE payments.turf_id IS NULL AND payments.booking_id IS NOT NULL;
        """
    )
    op.execute(
        "UPDATE payments SET turf_id = '11111111-2222-3333-4444-555555555555' WHERE turf_id IS NULL;"
    )

    demo_turf_id = "11111111-2222-3333-4444-555555555555"
    if dialect_name == "postgresql":
        op.execute(f"UPDATE turfs SET is_demo = TRUE WHERE id = '{demo_turf_id}';")
    else:
        op.execute(f"UPDATE turfs SET is_demo = 1 WHERE id = '{demo_turf_id}';")

    # 5. Alter customer_id to nullable=False, create FKs, constraints, and composite indexes
    with op.batch_alter_table("turfs") as batch_op:
        batch_op.alter_column(
            "customer_id",
            existing_type=sa.String(length=64),
            nullable=False,
            server_default="cust_demo_001",
        )
        batch_op.create_foreign_key(
            "fk_turfs_customer_id", "customers", ["customer_id"], ["id"], ondelete="CASCADE"
        )
        batch_op.create_index("idx_turfs_customer_id", ["customer_id"])
        batch_op.create_unique_constraint(
            "uq_turfs_whatsapp_phone_number_id", ["whatsapp_phone_number_id"]
        )
        batch_op.create_index(
            "idx_turfs_whatsapp_phone_number_id", ["whatsapp_phone_number_id"]
        )

    with op.batch_alter_table("pitches") as batch_op:
        batch_op.alter_column(
            "customer_id",
            existing_type=sa.String(length=64),
            nullable=False,
            server_default="cust_demo_001",
        )
        batch_op.create_foreign_key(
            "fk_pitches_customer_id", "customers", ["customer_id"], ["id"], ondelete="CASCADE"
        )
        batch_op.create_index("idx_pitches_customer_turf", ["customer_id", "turf_id"])

    with op.batch_alter_table("bookings") as batch_op:
        batch_op.alter_column(
            "customer_id",
            existing_type=sa.String(length=64),
            nullable=False,
            server_default="cust_demo_001",
        )
        batch_op.create_foreign_key(
            "fk_bookings_customer_id", "customers", ["customer_id"], ["id"], ondelete="CASCADE"
        )
        batch_op.create_index("idx_bookings_customer_turf", ["customer_id", "turf_id"])

    with op.batch_alter_table("payments") as batch_op:
        batch_op.alter_column(
            "customer_id",
            existing_type=sa.String(length=64),
            nullable=False,
            server_default="cust_demo_001",
        )
        batch_op.create_foreign_key(
            "fk_payments_customer_id", "customers", ["customer_id"], ["id"], ondelete="CASCADE"
        )
        batch_op.create_foreign_key(
            "fk_payments_turf_id", "turfs", ["turf_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_index("idx_payments_customer_turf", ["customer_id", "turf_id"])

    with op.batch_alter_table("turf_escrow_ledger") as batch_op:
        batch_op.alter_column(
            "customer_id",
            existing_type=sa.String(length=64),
            nullable=False,
            server_default="cust_demo_001",
        )
        batch_op.create_foreign_key(
            "fk_turf_escrow_ledger_customer_id",
            "customers",
            ["customer_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("idx_turf_escrow_ledger_customer_turf", ["customer_id", "turf_id"])

    with op.batch_alter_table("turf_balances") as batch_op:
        batch_op.alter_column(
            "customer_id",
            existing_type=sa.String(length=64),
            nullable=False,
            server_default="cust_demo_001",
        )
        batch_op.create_foreign_key(
            "fk_turf_balances_customer_id",
            "customers",
            ["customer_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("idx_turf_balances_customer_turf", ["customer_id", "turf_id"])


def downgrade() -> None:
    # 1. Drop composite indexes
    op.drop_index("idx_turf_balances_customer_turf", table_name="turf_balances")
    op.drop_index("idx_turf_escrow_ledger_customer_turf", table_name="turf_escrow_ledger")
    op.drop_index("idx_payments_customer_turf", table_name="payments")
    op.drop_index("idx_bookings_customer_turf", table_name="bookings")
    op.drop_index("idx_pitches_customer_turf", table_name="pitches")
    op.drop_index("idx_turfs_whatsapp_phone_number_id", table_name="turfs")
    op.drop_index("idx_turfs_customer_id", table_name="turfs")

    # 2. Drop constraints & columns via batch_alter_table
    with op.batch_alter_table("turf_balances") as batch_op:
        batch_op.drop_constraint("fk_turf_balances_customer_id", type_="foreignkey")
        batch_op.drop_column("customer_id")

    with op.batch_alter_table("turf_escrow_ledger") as batch_op:
        batch_op.drop_constraint("fk_turf_escrow_ledger_customer_id", type_="foreignkey")
        batch_op.drop_column("customer_id")

    with op.batch_alter_table("payments") as batch_op:
        batch_op.drop_constraint("fk_payments_customer_id", type_="foreignkey")
        batch_op.drop_constraint("fk_payments_turf_id", type_="foreignkey")
        batch_op.drop_column("customer_id")
        batch_op.drop_column("turf_id")

    with op.batch_alter_table("bookings") as batch_op:
        batch_op.drop_constraint("fk_bookings_customer_id", type_="foreignkey")
        batch_op.drop_column("customer_id")

    with op.batch_alter_table("pitches") as batch_op:
        batch_op.drop_constraint("fk_pitches_customer_id", type_="foreignkey")
        batch_op.drop_column("customer_id")

    with op.batch_alter_table("turfs") as batch_op:
        batch_op.drop_constraint("uq_turfs_whatsapp_phone_number_id", type_="unique")
        batch_op.drop_constraint("fk_turfs_customer_id", type_="foreignkey")
        batch_op.drop_column("waba_access_token_enc")
        batch_op.drop_column("whatsapp_phone_number_id")
        batch_op.drop_column("is_demo")
        batch_op.drop_column("customer_id")

    # 3. Drop customers table
    op.drop_table("customers")
