"""Tests for PitchBox Payments & Reconciliation Endpoints in backend."""
import uuid
from datetime import datetime, timezone, timedelta
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.voucher import CreditVoucher
from backend.app.models.ledger import AutoOffsetLedger


@pytest.mark.asyncio
async def test_create_payment_order_advance(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies UPI order generation for linear ₹100 token advance."""
    now = datetime.now(timezone.utc)
    turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Koramangala Arena", phone="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 1", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=2),
        end_time=now + timedelta(hours=3),
        price=1000.00,
        status="AVAILABLE",
    )
    db_session.add(slot)
    await db_session.commit()

    resp = await async_client.post(
        "/api/v1/payments/create-order",
        json={
            "slot_id": str(slot.id),
            "turf_id": str(turf.id),
            "customer_phone": "+919876543210",
            "duration_hours": 1,
            "is_full_payment": False,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["amount_rupees"] == 100.0
    assert "upi://pay?" in data["upi_intent_string"]
    assert str(slot.id)[:8] in data["order_id"]


@pytest.mark.asyncio
async def test_create_payment_order_full(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies UPI order generation for full upfront payment."""
    now = datetime.now(timezone.utc)
    turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Indiranagar Turf", phone="+919876543211")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch A", sport="cricket")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=4),
        end_time=now + timedelta(hours=6),
        price=1200.00,
        status="AVAILABLE",
    )
    db_session.add(slot)
    await db_session.commit()

    resp = await async_client.post(
        "/api/v1/payments/create-order",
        json={
            "slot_id": str(slot.id),
            "turf_id": str(turf.id),
            "customer_phone": "+919876543211",
            "duration_hours": 2,
            "is_full_payment": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["amount_rupees"] == 2400.0


@pytest.mark.asyncio
async def test_payment_webhook_confirm_booking(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies successful payment webhook locks slot and returns booking confirmation."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="HSR Layout Arena", phone="+919876543212")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 1", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=3),
        end_time=now + timedelta(hours=4),
        price=1000.00,
        status="HELD",
        hold_expires_at=now + timedelta(minutes=10),
    )
    db_session.add(slot)
    await db_session.commit()

    webhook_payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_test123",
                    "amount": 10000,
                    "contact": "+919988776655",
                    "notes": {
                        "slot_id": str(slot.id),
                        "turf_id": str(turf.id),
                        "is_full_payment": "false",
                    },
                }
            }
        },
    }

    resp = await async_client.post("/api/v1/payments/webhook", json=webhook_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "confirmed"
    assert "booking_ref" in data
    assert data["balance_due"] == 900.0

    # Verify slot is BOOKED in database
    await db_session.refresh(slot)
    assert slot.status == "BOOKED"


@pytest.mark.asyncio
async def test_payment_webhook_golden_match_pass_late(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies that payment on already booked/expired slot issues Golden Match Pass voucher."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Whitefield Sports Hub", phone="+919876543213")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 2", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=1),
        end_time=now + timedelta(hours=2),
        price=1000.00,
        status="BOOKED",  # Already taken by another customer
    )
    db_session.add(slot)
    await db_session.commit()

    webhook_payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_late_456",
                    "amount": 10000,  # ₹100
                    "contact": "+919900112233",
                    "notes": {
                        "slot_id": str(slot.id),
                        "turf_id": str(turf.id),
                        "is_full_payment": "false",
                    },
                }
            }
        },
    }

    resp = await async_client.post("/api/v1/payments/webhook", json=webhook_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("voucher_issued", "resolved_as_credit")
    assert data["amount"] == 80.0  # ₹100 advance - ₹20 platform fee = ₹80 net voucher
    assert "voucher_id" in data

    # Verify voucher in DB
    voucher_stmt = select(CreditVoucher).where(CreditVoucher.id == uuid.UUID(data["voucher_id"]))
    res = await db_session.execute(voucher_stmt)
    voucher = res.scalar_one_or_none()
    assert voucher is not None
    assert voucher.customer_phone == "+919900112233"
    assert float(voucher.amount) == 80.0
