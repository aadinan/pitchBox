"""PitchBox Seed Data Fixtures.

Provides reproducible initial dataset for development, staging, and integration testing,
featuring multi-court turf facilities, slots spanning all FSM states, vouchers, and ledgers.
"""
import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List

from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.base import (
    SlotStatus,
    PaymentStatus,
    PaymentMode,
    VoucherStatus,
    CheckinStatus,
)
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.payment import Payment
from backend.app.models.voucher import CreditVoucher
from backend.app.models.ledger import (
    TurfBalance,
    TurfEscrowLedger,
    AutoOffsetLedger,
)


def get_seed_fixtures() -> Dict[str, Any]:
    """Builds an in-memory dictionary of interconnected seed entity instances."""
    now = datetime.now(timezone.utc)
    base_date = now.replace(minute=0, second=0, microsecond=0)

    # 1. Main Turf
    turf_id = uuid.uuid4()
    turf = Turf(
        id=turf_id,
        name="GreenPlay Arena Koramangala",
        phone="+919876543210",
        hourly_rate_standard=800.00,
        hourly_rate_prime=1200.00,
        rules_markdown="# GreenPlay Arena Rules\n1. No metal studs allowed.\n2. Arrive 10m before kickoff.",
        created_at=now,
        updated_at=now,
    )

    # 2. Pitches / Courts
    pitch_a_id = uuid.uuid4()
    pitch_a = Pitch(
        id=pitch_a_id,
        turf_id=turf_id,
        name="Pitch A (7s Football)",
        sport="football",
        pitch_type="7s",
        created_at=now,
        updated_at=now,
    )

    pitch_b_id = uuid.uuid4()
    pitch_b = Pitch(
        id=pitch_b_id,
        turf_id=turf_id,
        name="Court B (Box Cricket)",
        sport="cricket",
        pitch_type="box",
        created_at=now,
        updated_at=now,
    )

    pitches = [pitch_a, pitch_b]
    slots: List[Slot] = []
    bookings: List[Booking] = []
    payments: List[Payment] = []
    escrow_entries: List[TurfEscrowLedger] = []
    offset_entries: List[AutoOffsetLedger] = []

    # 3. Hourly Slots for Today & Tomorrow (48 slots per pitch)
    for p_idx, pitch in enumerate(pitches):
        for h in range(1, 25):
            slot_start = base_date + timedelta(hours=h)
            slot_end = slot_start + timedelta(hours=1)
            hour_of_day = slot_start.hour
            is_prime = 18 <= hour_of_day or hour_of_day < 3
            rate = 1200.00 if is_prime else 800.00

            # State assignment for testing realistic scenarios
            if h == 1:
                # Active HELD slot (expires in 8 minutes)
                status = SlotStatus.HELD.value
                locked_by = "user_hold_active_1"
                hold_exp = now + timedelta(minutes=8)
            elif h == 2:
                # Expired HELD slot (expired 5 minutes ago)
                status = SlotStatus.HELD.value
                locked_by = "user_hold_expired_2"
                hold_exp = now - timedelta(minutes=5)
            elif h == 3:
                # Confirmed BOOKED slot
                status = SlotStatus.BOOKED.value
                locked_by = "user_booked_3"
                hold_exp = None
            else:
                status = SlotStatus.AVAILABLE.value
                locked_by = None
                hold_exp = None

            slot = Slot(
                id=uuid.uuid4(),
                turf_id=turf_id,
                pitch_id=pitch.id,
                start_time=slot_start,
                end_time=slot_end,
                status=status,
                locked_by_user_id=locked_by,
                hold_expires_at=hold_exp,
                price=rate,
                created_at=now,
                updated_at=now,
            )
            slots.append(slot)

            if status == SlotStatus.BOOKED.value and p_idx == 0:
                # Associate a real booking record with slot h=3
                b_id = uuid.uuid4()
                booking = Booking(
                    id=b_id,
                    booking_ref="#GP9201",
                    turf_id=turf_id,
                    pitch_id=pitch.id,
                    slot_id=slot.id,
                    customer_phone="+919876543210",
                    customer_name="Azd Player",
                    advance_paid=100.00,
                    balance_due=rate - 100.00,
                    payment_mode=PaymentMode.UPI_ADVANCE.value,
                    checkin_status=CheckinStatus.PENDING.value,
                    created_at=now,
                    updated_at=now,
                )
                bookings.append(booking)

                payment = Payment(
                    id=uuid.uuid4(),
                    booking_id=b_id,
                    amount=100.00,
                    payment_mode=PaymentMode.UPI_ADVANCE.value,
                    transaction_id="TXN_SEED_9901",
                    status=PaymentStatus.COMPLETED.value,
                    created_at=now,
                    updated_at=now,
                )
                payments.append(payment)

                escrow = TurfEscrowLedger(
                    id=uuid.uuid4(),
                    turf_id=turf_id,
                    booking_id=b_id,
                    total_collected=100.00,
                    platform_fee=20.00,
                    turf_owner_share=80.00,
                    settlement_status="PENDING_KYC",
                    created_at=now,
                )
                escrow_entries.append(escrow)

    # 4. Store Credit Voucher (Golden Match Pass / 30-Day Expiry)
    voucher = CreditVoucher(
        id=uuid.uuid4(),
        turf_id=turf_id,
        customer_phone="+919876543210",
        amount=80.00,
        status=VoucherStatus.ACTIVE.value,
        expires_at=now + timedelta(days=30),
        created_at=now,
    )

    # 5. Turf Balance Aggregate
    balance = TurfBalance(
        id=uuid.uuid4(),
        turf_id=turf_id,
        balance=80.00,
        platform_dues=20.00,
        total_withdrawn=0.00,
        created_at=now,
        updated_at=now,
    )

    return {
        "turf": turf,
        "pitches": pitches,
        "slots": slots,
        "bookings": bookings,
        "payments": payments,
        "vouchers": [voucher],
        "escrow_entries": escrow_entries,
        "offset_entries": offset_entries,
        "balance": balance,
    }


async def seed_database(session: AsyncSession) -> Dict[str, Any]:
    """Persists all seed data fixtures into the provided database session."""
    fixtures = get_seed_fixtures()

    session.add(fixtures["turf"])
    await session.flush()

    for pitch in fixtures["pitches"]:
        session.add(pitch)
    await session.flush()

    for slot in fixtures["slots"]:
        session.add(slot)
    await session.flush()

    for booking in fixtures["bookings"]:
        session.add(booking)
    await session.flush()

    for payment in fixtures["payments"]:
        session.add(payment)

    for voucher in fixtures["vouchers"]:
        session.add(voucher)

    for escrow in fixtures["escrow_entries"]:
        session.add(escrow)

    session.add(fixtures["balance"])

    await session.commit()
    return fixtures


if __name__ == "__main__":
    from backend.app.core.database import async_session_factory

    async def main():
        print("🌱 Seeding database fixtures...")
        async with async_session_factory() as session:
            res = await seed_database(session)
            print(f"✅ Successfully seeded:")
            print(f"   - Turf: {res['turf'].name}")
            print(f"   - Pitches: {len(res['pitches'])}")
            print(f"   - Slots: {len(res['slots'])}")
            print(f"   - Bookings: {len(res['bookings'])}")
            print(f"   - Vouchers: {len(res['vouchers'])}")

    asyncio.run(main())
