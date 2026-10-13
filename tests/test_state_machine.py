"""Tests for slot state transitions, financial calculations, and vouchers."""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from server.db.models import (
    Turf,
    Court,
    TurfSlot,
    Booking,
    TurfCreditVoucher,
    OwnerAutoOffsetLedger,
    TurfEscrowLedger,
)
from server.db.state_machine import (
    confirm_booking_payment,
    handle_late_webhook,
    execute_tiered_cancellation,
    caretaker_checkin_match,
    caretaker_settle_match,
)


@pytest.mark.asyncio
async def test_linear_advance_payment_and_escrow(db_session):
    """Verifies 1-hour match linear advance (₹100) and balance due (₹1,100)."""
    turf = Turf(name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    slot = TurfSlot(
        turf_id=turf.id,
        court_id=court.id,
        start_time=datetime.now(timezone.utc) + timedelta(hours=4),
        end_time=datetime.now(timezone.utc) + timedelta(hours=5),
        status="HELD",
        hourly_rate=1200.00,
    )
    db_session.add(slot)
    await db_session.commit()

    # Customer pays ₹100 advance online
    booking = await confirm_booking_payment(
        session=db_session,
        slot_id=slot.slot_id,
        customer_phone="+919876543210",
        amount_paid=100.00,
        is_full_payment=False,
        duration_hours=1,
    )

    assert booking.advance_paid == 100.00
    assert booking.balance_due == 1100.00  # 1200 - 100
    assert booking.payment_mode == "ONLINE_ADVANCE"
    assert booking.booking_ref.startswith("#")

    # Verify Escrow ledger
    stmt_escrow = select(TurfEscrowLedger).where(TurfEscrowLedger.booking_id == booking.id)
    escrow = (await db_session.execute(stmt_escrow)).scalar_one()
    assert escrow.total_collected == 100.00
    assert escrow.platform_fee == 20.00
    assert escrow.turf_owner_share == 80.00  # Owner gets clean ₹80 net


@pytest.mark.asyncio
async def test_full_upfront_payment_auto_offset_ledger(db_session):
    """Verifies that paying full fee upfront registers ₹20 debt in OwnerAutoOffsetLedger."""
    turf = Turf(name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    slot = TurfSlot(
        turf_id=turf.id,
        court_id=court.id,
        start_time=datetime.now(timezone.utc) + timedelta(hours=6),
        end_time=datetime.now(timezone.utc) + timedelta(hours=7),
        status="HELD",
        hourly_rate=1200.00,
    )
    db_session.add(slot)
    await db_session.commit()

    # Customer pays full ₹1,200 fee upfront to owner QR
    booking = await confirm_booking_payment(
        session=db_session,
        slot_id=slot.slot_id,
        customer_phone="+919876543210",
        amount_paid=1200.00,
        is_full_payment=True,
        duration_hours=1,
    )

    assert booking.advance_paid == 1200.00
    assert booking.balance_due == 0.00
    assert booking.payment_mode == "FULL_UPFRONT"

    # Verify OwnerAutoOffsetLedger entry created
    stmt_offset = select(OwnerAutoOffsetLedger).where(OwnerAutoOffsetLedger.booking_id == booking.id)
    offset = (await db_session.execute(stmt_offset)).scalar_one()
    assert offset.platform_fee_due == 20.00
    assert offset.offset_status == "OUTSTANDING"


@pytest.mark.asyncio
async def test_tiered_cancellations(db_session):
    """Verifies all 3 tiers of cancellation: >24h, 12-24h, <12h."""
    turf = Turf(name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    now = datetime.now(timezone.utc)

    # 1. Tier 1 Test (> 24 hours)
    start_t1 = now + timedelta(hours=30)
    slot1 = TurfSlot(turf_id=turf.id, court_id=court.id, start_time=start_t1, end_time=start_t1+timedelta(hours=1), status="BOOKED")
    db_session.add(slot1)
    await db_session.flush()
    b1 = Booking(booking_ref="#T101", turf_id=turf.id, court_id=court.id, slot_id=slot1.slot_id, customer_phone="+919876543210", advance_paid=100.00)
    db_session.add(b1)
    await db_session.commit()

    res1 = await execute_tiered_cancellation(db_session, b1.id, current_time=now)
    assert res1["tier"] == 1
    assert res1["voucher_amount"] == 80.00  # Net advance
    assert res1["voucher_days"] == 30
    assert res1["platform_retained"] == 20.00

    # 2. Tier 2 Test (12 - 24 hours)
    start_t2 = now + timedelta(hours=18)
    slot2 = TurfSlot(turf_id=turf.id, court_id=court.id, start_time=start_t2, end_time=start_t2+timedelta(hours=1), status="BOOKED")
    db_session.add(slot2)
    await db_session.flush()
    b2 = Booking(booking_ref="#T202", turf_id=turf.id, court_id=court.id, slot_id=slot2.slot_id, customer_phone="+919876543210", advance_paid=100.00)
    db_session.add(b2)
    await db_session.commit()

    res2 = await execute_tiered_cancellation(db_session, b2.id, current_time=now)
    assert res2["tier"] == 2
    assert res2["voucher_amount"] == 40.00  # 50% net credit
    assert res2["owner_credited"] == 40.00
    assert res2["platform_retained"] == 20.00

    # 3. Tier 3 Test (< 12 hours)
    start_t3 = now + timedelta(hours=4)
    slot3 = TurfSlot(turf_id=turf.id, court_id=court.id, start_time=start_t3, end_time=start_t3+timedelta(hours=1), status="BOOKED")
    db_session.add(slot3)
    await db_session.flush()
    b3 = Booking(booking_ref="#T303", turf_id=turf.id, court_id=court.id, slot_id=slot3.slot_id, customer_phone="+919876543210", advance_paid=100.00)
    db_session.add(b3)
    await db_session.commit()

    res3 = await execute_tiered_cancellation(db_session, b3.id, current_time=now)
    assert res3["tier"] == 3
    assert res3["voucher_amount"] == 0.00
    assert res3["owner_credited"] == 80.00
    assert res3["flash_fill_eligible"] is True


@pytest.mark.asyncio
async def test_golden_match_pass_late_webhook(db_session):
    """Verifies that late webhooks issue a 30-day net ₹80 store credit voucher."""
    turf = Turf(name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.commit()

    voucher = await handle_late_webhook(
        session=db_session,
        turf_id=turf.id,
        customer_phone="+919876543210",
        advance_amount=100.00,
        duration_hours=1,
    )

    assert voucher.amount == 80.00  # 100 - 20 fee
    assert voucher.status == "ACTIVE"
    # Expiry is 30 days
    ttl_days = (voucher.expires_at - datetime.now(timezone.utc)).total_seconds() / 86400.0
    assert 29.0 <= ttl_days <= 31.0
