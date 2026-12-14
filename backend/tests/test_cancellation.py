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
from backend.app.crud.booking import execute_tiered_cancellation, reschedule_booking, SlotStateError


@pytest.mark.asyncio
async def test_cancellation_tier1_over_24h(db_session: AsyncSession):
    """Verifies >24h cancellation generates 100% Store Credit Voucher/Coupon Code and frees slot."""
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
    assert result["voucher_amount"] == 100.0
    assert result["voucher_code"].startswith("BMP-")
    assert result["platform_retained"] == 0.0
    assert result["status"] == "VOUCHER_ISSUED"

    # Verify slot is AVAILABLE
    await db_session.refresh(slot)
    assert slot.status == "AVAILABLE"

    # Verify voucher created in DB with 100% advance
    voucher_stmt = select(CreditVoucher).where(CreditVoucher.customer_phone == "+919876543250")
    res = await db_session.execute(voucher_stmt)
    voucher = res.scalar_one_or_none()
    assert voucher is not None
    assert float(voucher.amount) == 100.0
    assert voucher.code == result["voucher_code"]


@pytest.mark.asyncio
async def test_cancellation_tier2_between_12h_and_24h(db_session: AsyncSession):
    """Verifies 12-24h cancellation gives no refund (0 voucher), credits owner net advance, and notes reschedule eligibility."""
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
    assert result["voucher_amount"] == 0.0
    assert result["refund_eligible"] is False
    assert result["reschedule_allowed"] is True
    assert result["remaining_reschedules"] == 2
    assert result["owner_credited"] == 80.0
    assert result["platform_retained"] == 20.0

    # Verify slot is AVAILABLE
    await db_session.refresh(slot)
    assert slot.status == "AVAILABLE"

    # Verify TurfBalance credited ₹80
    await db_session.refresh(turf_bal)
    assert float(turf_bal.balance) == 80.0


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


@pytest.mark.asyncio
async def test_reschedule_policy_max_two_and_under_12h_blocked(db_session: AsyncSession):
    """Verifies reschedule works up to 2 times in >=12h window, blocks 3rd, and blocks <12h."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Koramangala Turf 4", phone="+919876543253")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 4", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    # Kickoff in 18 hours (12-24h window)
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
        booking_ref="#RESCH1",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot.id,
        customer_phone="+919876543253",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking)
    await db_session.commit()

    # Reschedule #1 (18h -> 20h)
    r1 = await reschedule_booking(
        db_session,
        booking.id,
        new_start_time=now + timedelta(hours=20),
        new_end_time=now + timedelta(hours=21),
        current_time=now,
        enforce_policy=True,
    )
    assert r1["reschedule_count"] == 1
    assert r1["remaining_reschedules"] == 1

    # Reschedule #2 (20h -> 22h)
    r2 = await reschedule_booking(
        db_session,
        booking.id,
        new_start_time=now + timedelta(hours=22),
        new_end_time=now + timedelta(hours=23),
        current_time=now,
        enforce_policy=True,
    )
    assert r2["reschedule_count"] == 2
    assert r2["remaining_reschedules"] == 0

    # Reschedule #3 -> blocked (max 2)
    with pytest.raises(SlotStateError, match="Maximum reschedule limit"):
        await reschedule_booking(
            db_session,
            booking.id,
            new_start_time=now + timedelta(hours=24),
            new_end_time=now + timedelta(hours=25),
            current_time=now,
            enforce_policy=True,
        )

    # New booking <12h before kickoff -> blocked immediately
    slot_late = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=6),
        end_time=now + timedelta(hours=7),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot_late)
    await db_session.flush()

    booking_late = Booking(
        booking_ref="#RESCH2",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot_late.id,
        customer_phone="+919876543253",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking_late)
    await db_session.commit()

    with pytest.raises(SlotStateError, match="within 12 hours"):
        await reschedule_booking(
            db_session,
            booking_late.id,
            new_start_time=now + timedelta(hours=30),
            new_end_time=now + timedelta(hours=31),
            current_time=now,
            enforce_policy=True,
        )


def test_whatsapp_deck_welcome_and_hold_policy_and_dynamic_advance():
    """Verifies cleaned welcome message, dynamic advance_per_hour, legal disclaimer, and no upi://pay."""
    from backend.app.services.whatsapp_deck import (
        BookingSessionState,
        WhatsAppDeckBuilder,
    )

    welcome = WhatsAppDeckBuilder.build_step1_ground_list(
        recipient_phone="919876543210",
        venue_name="GreenField Sports Arena",
        advance_per_hour=150.0,
    )
    body_text = welcome["interactive"]["body"]["text"]
    assert "Welcome to 🏟️ GreenField Sports Arena!" in body_text
    assert "₹150/hr advance" in body_text
    assert "header" not in welcome["interactive"]
    assert "footer" not in welcome["interactive"]
    assert "or simply type/voice" not in body_text

    session = BookingSessionState(
        customer_phone="919876543210",
        ground_id="MCGA",
        date="2026-12-14",
        start_time="18:00",
        duration_minutes=60,
        advance_per_hour=150.0,
    )
    day_parts = WhatsAppDeckBuilder.build_step3_daypart_buttons(
        recipient_phone="919876543210",
        session=session,
    )
    assert "Or type an exact time" not in day_parts["interactive"]["body"]["text"]

    hold = WhatsAppDeckBuilder.build_step5_preview_and_payment_deck(
        recipient_phone="919876543210",
        session=session,
    )
    hold_body = hold["interactive"]["body"]["text"]
    assert "*Advance to Lock:* *₹150*" in hold_body
    assert "By paying, you agree to our Terms, Privacy & Cancellation Policy" in hold_body
    assert "(https://boxmypitch.in/terms), (https://boxmypitch.in/privacy), (https://boxmypitch.in/refund-policy)" in hold_body
    assert "upi://pay" not in hold_body
