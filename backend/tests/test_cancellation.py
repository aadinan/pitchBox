"""Tests for PitchBox 3-Tier Cancellation Policy in backend."""
import uuid
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.voucher import CreditVoucher
from backend.app.models.ledger import TurfBalance
from backend.app.crud.booking import execute_tiered_cancellation


@pytest.mark.asyncio
async def test_cancellation_tier1_over_24h(db_session: AsyncSession):
    """Verifies >24h cancellation generates full net ₹80/hr voucher and frees slot."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Koramangala Turf 1", phone="+919876543250")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 1", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    # Kickoff in 30 hours (>24h)
    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=30),
        end_time=now + timedelta(hours=31),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#CANC1",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot.id,
        customer_phone="+919876543250",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking)
    await db_session.commit()

    result = await execute_tiered_cancellation(db_session, booking.id, current_time=now)
    assert result["tier"] == 1
    assert result["voucher_amount"] == 80.0
    assert result["platform_retained"] == 20.0
    assert result["status"] == "VOUCHER_ISSUED"

    # Verify slot is AVAILABLE
    await db_session.refresh(slot)
    assert slot.status == "AVAILABLE"

    # Verify voucher created in DB
    voucher_stmt = select(CreditVoucher).where(CreditVoucher.customer_phone == "+919876543250")
    res = await db_session.execute(voucher_stmt)
    voucher = res.scalar_one_or_none()
    assert voucher is not None
    assert float(voucher.amount) == 80.0


@pytest.mark.asyncio
async def test_cancellation_tier2_between_12h_and_24h(db_session: AsyncSession):
    """Verifies 12-24h cancellation splits net advance: 50% voucher, 50% owner credit."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Koramangala Turf 2", phone="+919876543251")
    db_session.add(turf)
    await db_session.flush()

    turf_bal = TurfBalance(turf_id=turf.id, balance=0.00, platform_dues=0.00)
    db_session.add(turf_bal)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 2", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    # Kickoff in 18 hours (between 12h and 24h)
    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=18),
        end_time=now + timedelta(hours=19),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#CANC2",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot.id,
        customer_phone="+919876543251",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking)
    await db_session.commit()

    result = await execute_tiered_cancellation(db_session, booking.id, current_time=now)
    assert result["tier"] == 2
    assert result["voucher_amount"] == 40.0
    assert result["owner_credited"] == 40.0
    assert result["platform_retained"] == 20.0

    # Verify slot is AVAILABLE
    await db_session.refresh(slot)
    assert slot.status == "AVAILABLE"

    # Verify TurfBalance credited ₹40
    await db_session.refresh(turf_bal)
    assert float(turf_bal.balance) == 40.0


@pytest.mark.asyncio
async def test_cancellation_tier3_under_12h(db_session: AsyncSession):
    """Verifies <12h cancellation gives 0% refund, forfeits net advance to owner, and flags Flash Fill."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Koramangala Turf 3", phone="+919876543252")
    db_session.add(turf)
    await db_session.flush()

    turf_bal = TurfBalance(turf_id=turf.id, balance=0.00, platform_dues=0.00)
    db_session.add(turf_bal)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 3", sport="cricket")
    db_session.add(pitch)
    await db_session.flush()

    # Kickoff in 4 hours (<12h)
    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=4),
        end_time=now + timedelta(hours=5),
        price=1200.00,
        status="BOOKED",
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#CANC3",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot.id,
        customer_phone="+919876543252",
        advance_paid=100.00,
        balance_due=1100.00,
        checkin_status="PENDING",
    )
    db_session.add(booking)
    await db_session.commit()

    result = await execute_tiered_cancellation(db_session, booking.id, current_time=now)
    assert result["tier"] == 3
    assert result["voucher_amount"] == 0.0
    assert result["owner_credited"] == 80.0
    assert result["flash_fill_eligible"] is True

    # Verify slot is AVAILABLE
    await db_session.refresh(slot)
    assert slot.status == "AVAILABLE"

    # Verify TurfBalance credited ₹80
    await db_session.refresh(turf_bal)
    assert float(turf_bal.balance) == 80.0
