"""Tests for Phase 1A Milestone 1: Multi-Tenant Models and Alembic Migration 003."""
import os
import tempfile
import uuid
from decimal import Decimal
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from alembic.config import Config
from alembic import command

from backend.app.models.customer import Customer
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.booking import Booking
from backend.app.models.payment import Payment
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger


@pytest.mark.asyncio
async def test_customer_model_creation_and_fields(db_session: AsyncSession):
    """Test creating a Customer tenant with all fields and defaults."""
    customer = Customer(
        id="cust_test_001",
        name="Test Sports Club",
        subscription_status="ACTIVE",
        cashfree_vendor_id="cf_vendor_123",
        owner_user_id="user_owner_001",
        is_demo=False,
        is_active=True,
    )
    db_session.add(customer)
    await db_session.commit()
    await db_session.refresh(customer)

    assert customer.id == "cust_test_001"
    assert customer.name == "Test Sports Club"
    assert customer.subscription_status == "ACTIVE"
    assert customer.cashfree_vendor_id == "cf_vendor_123"
    assert customer.owner_user_id == "user_owner_001"
    assert customer.is_demo is False
    assert customer.is_active is True
    assert customer.created_at is not None
    assert customer.updated_at is not None


@pytest.mark.asyncio
async def test_customer_turf_relationship_and_cascade(db_session: AsyncSession):
    """Test Customer -> Turf relationship and cascade deletion."""
    customer = Customer(
        id="cust_rel_001",
        name="Relationship Test Arena",
        subscription_status="TRIAL",
    )
    db_session.add(customer)
    await db_session.flush()

    turf = Turf(
        id=uuid.uuid4(),
        customer_id=customer.id,
        name="Cascade Turf A",
        phone="919999988888",
        is_demo=False,
        whatsapp_phone_number_id="waba_phone_12345",
        waba_access_token_enc="enc_token_xyz",
    )
    db_session.add(turf)
    await db_session.commit()

    # Query customer with turfs
    result = await db_session.execute(
        select(Customer).where(Customer.id == "cust_rel_001")
    )
    queried_customer = result.scalar_one()
    assert len(queried_customer.turfs) == 1
    assert queried_customer.turfs[0].name == "Cascade Turf A"
    assert queried_customer.turfs[0].whatsapp_phone_number_id == "waba_phone_12345"

    # Delete customer and verify cascade
    await db_session.delete(queried_customer)
    await db_session.commit()

    turf_result = await db_session.execute(
        select(Turf).where(Turf.customer_id == "cust_rel_001")
    )
    assert turf_result.scalars().all() == []


@pytest.mark.asyncio
async def test_models_customer_id_default_and_composite_index(db_session: AsyncSession):
    """Verify customer_id defaults and table indexes on dependent models."""
    customer = Customer(
        id="cust_demo_001",
        name="Default Demo Arena",
    )
    db_session.add(customer)
    await db_session.flush()

    turf = Turf(
        name="Default Turf",
        phone="919111122222",
    )
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(
        turf_id=turf.id,
        name="Pitch 1",
    )
    db_session.add(pitch)
    await db_session.flush()

    assert turf.customer_id == "cust_demo_001"
    assert pitch.customer_id == "cust_demo_001"

    payment = Payment(
        turf_id=turf.id,
        amount=Decimal("100.00"),
    )
    db_session.add(payment)
    await db_session.flush()

    assert payment.customer_id == "cust_demo_001"
    assert payment.turf_id == turf.id

    # Check __table_args__ indexes
    pitch_index_names = [idx.name for idx in Pitch.__table_args__ if hasattr(idx, "name")]
    assert "idx_pitches_customer_turf" in pitch_index_names

    booking_index_names = [idx.name for idx in Booking.__table_args__ if hasattr(idx, "name")]
    assert "idx_bookings_customer_turf" in booking_index_names

    payment_index_names = [idx.name for idx in Payment.__table_args__ if hasattr(idx, "name")]
    assert "idx_payments_customer_turf" in payment_index_names

    balance_index_names = [idx.name for idx in TurfBalance.__table_args__ if hasattr(idx, "name")]
    assert "idx_turf_balances_customer_turf" in balance_index_names

    escrow_index_names = [idx.name for idx in TurfEscrowLedger.__table_args__ if hasattr(idx, "name")]
    assert "idx_turf_escrow_ledger_customer_turf" in escrow_index_names


def test_alembic_003_migration_cycle():
    """Verify Alembic migration 003 can upgrade to head, downgrade to 002, and re-upgrade."""
    from backend.app.core.config import settings

    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    old_db_url = os.environ.get("DATABASE_URL")
    old_settings_url = settings.DATABASE_URL
    sqlite_url = f"sqlite+aiosqlite:///{db_path}"
    try:
        os.environ["DATABASE_URL"] = sqlite_url
        settings.DATABASE_URL = sqlite_url
        alembic_cfg = Config("backend/alembic.ini", attributes={"configure_logger": False})

        # Upgrade head
        command.upgrade(alembic_cfg, "head")

        # Downgrade to 002_audit_hardening
        command.downgrade(alembic_cfg, "002_audit_hardening")

        # Re-upgrade to head
        command.upgrade(alembic_cfg, "head")
    finally:
        settings.DATABASE_URL = old_settings_url
        if old_db_url is not None:
            os.environ["DATABASE_URL"] = old_db_url
        else:
            os.environ.pop("DATABASE_URL", None)
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except OSError:
                pass
