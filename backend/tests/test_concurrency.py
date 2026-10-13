"""PitchBox Concurrency and Slot State Machine Test Suite.

Proves zero double-booking race condition immunity under simultaneous
asyncio.gather booking attempts, validating FOR UPDATE SKIP LOCKED
locking semantics, hold expiration, and financial ledgers.
"""
import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Tuple, Optional

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.models.base import SlotStatus, CheckinStatus
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.ledger import TurfEscrowLedger, AutoOffsetLedger, TurfBalance
from backend.app.crud.booking import (
    reserve_slot_atomic,
    reserve_slot_by_time_atomic,
    release_expired_holds,
    release_hold,
    confirm_booking,
    SlotUnavailableError,
    InvalidHoldError,
)


@pytest.mark.asyncio
async def test_concurrent_reservation_single_slot_winner(
    session_factory: async_sessionmaker[AsyncSession],
    sample_facility,
):
    """Proves that under simultaneous requests for the exact same slot,

    exactly 1 hold succeeds and all remaining attempts are safely rejected.
    """
    turf = sample_facility["turf"]
    pitch = sample_facility["pitch"]

    # 1. Create a single AVAILABLE slot
    now = datetime.now(timezone.utc)
    slot_id = uuid.uuid4()
    async with session_factory() as session:
        slot = Slot(
            id=slot_id,
            turf_id=turf.id,
            pitch_id=pitch.id,
            start_time=now + timedelta(hours=2),
            end_time=now + timedelta(hours=3),
            status=SlotStatus.AVAILABLE.value,
            price=1000.00,
        )
        session.add(slot)
        await session.commit()

    # 2. Worker coroutine attempting to acquire the hold
    async def attempt_reserve(worker_id: str) -> Tuple[bool, str, Optional[Exception]]:
        async with session_factory() as worker_session:
            try:
                held_slot = await reserve_slot_atomic(
                    session=worker_session,
                    slot_id=slot_id,
                    user_id=worker_id,
                    hold_duration_minutes=10,
                )
                return True, worker_id, None
            except SlotUnavailableError as exc:
                return False, worker_id, exc
            except Exception as exc:
                return False, worker_id, exc

    # 3. Launch 20 concurrent reservation attempts via asyncio.gather
    concurrency_count = 20
    tasks = [attempt_reserve(f"user_squad_{i}") for i in range(concurrency_count)]
    results = await asyncio.gather(*tasks)

    # 4. Strict assertions: Exactly 1 winner, 19 rejections
    succeeded = [r for r in results if r[0]]
    failed = [r for r in results if not r[0]]

    assert len(succeeded) == 1, (
        f"CRITICAL: Expected exactly 1 winner, but got {len(succeeded)} winners!"
    )
    assert len(failed) == concurrency_count - 1

    winner_id = succeeded[0][1]

    # Verify that all failed attempts encountered SlotUnavailableError
    for _, _, exc in failed:
        assert isinstance(exc, SlotUnavailableError)

    # 5. Database state verification: The slot in DB is held by the winner with ~10m expiry
    async with session_factory() as session:
        persisted_slot = await session.get(Slot, slot_id)
        assert persisted_slot is not None
        assert persisted_slot.status == SlotStatus.HELD.value
        assert persisted_slot.locked_by_user_id == winner_id
        assert persisted_slot.hold_expires_at is not None

        ttl_seconds = (
            persisted_slot.hold_expires_at - datetime.now(timezone.utc)
        ).total_seconds()
        # Hold duration is 10 minutes (600s), allowing small execution delta
        assert 570 <= ttl_seconds <= 610


@pytest.mark.asyncio
async def test_expired_hold_reclaimed_concurrently(
    session_factory: async_sessionmaker[AsyncSession],
    sample_facility,
):
    """Verifies that an expired hold (hold_expires_at < NOW) can be reclaimed

    concurrently, with exactly 1 new winner acquiring the slot.
    """
    turf = sample_facility["turf"]
    pitch = sample_facility["pitch"]

    now = datetime.now(timezone.utc)
    slot_id = uuid.uuid4()
    expired_time = now - timedelta(minutes=5)

    # 1. Create a slot currently HELD, but expired 5 minutes ago
    async with session_factory() as session:
        slot = Slot(
            id=slot_id,
            turf_id=turf.id,
            pitch_id=pitch.id,
            start_time=now + timedelta(hours=3),
            end_time=now + timedelta(hours=4),
            status=SlotStatus.HELD.value,
            locked_by_user_id="old_expired_user",
            hold_expires_at=expired_time,
            price=1200.00,
        )
        session.add(slot)
        await session.commit()

    # 2. Worker coroutine
    async def attempt_reclaim(worker_id: str) -> Tuple[bool, str, Optional[Exception]]:
        async with session_factory() as worker_session:
            try:
                await reserve_slot_atomic(
                    session=worker_session,
                    slot_id=slot_id,
                    user_id=worker_id,
                    hold_duration_minutes=10,
                )
                return True, worker_id, None
            except SlotUnavailableError as exc:
                return False, worker_id, exc

    # 3. Launch 15 concurrent reclaim attempts
    concurrency_count = 15
    tasks = [attempt_reclaim(f"new_user_{i}") for i in range(concurrency_count)]
    results = await asyncio.gather(*tasks)

    succeeded = [r for r in results if r[0]]
    failed = [r for r in results if not r[0]]

    assert len(succeeded) == 1
    assert len(failed) == concurrency_count - 1

    winner_id = succeeded[0][1]

    # 4. Confirm DB shows new winner and valid future expiry
    async with session_factory() as session:
        persisted_slot = await session.get(Slot, slot_id)
        assert persisted_slot.status == SlotStatus.HELD.value
        assert persisted_slot.locked_by_user_id == winner_id
        assert persisted_slot.hold_expires_at > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_release_expired_holds_atomic(
    db_session: AsyncSession,
    sample_facility,
):
    """Verifies that release_expired_holds releases only overdue holds,

    leaving active holds and available slots unaffected.
    """
    turf = sample_facility["turf"]
    pitch = sample_facility["pitch"]
    now = datetime.now(timezone.utc)

    # Slot 1: AVAILABLE
    s1 = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=1),
        end_time=now + timedelta(hours=2),
        status=SlotStatus.AVAILABLE.value,
    )
    # Slot 2: HELD - Active (expires in +8 minutes)
    s2 = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=2),
        end_time=now + timedelta(hours=3),
        status=SlotStatus.HELD.value,
        locked_by_user_id="active_user",
        hold_expires_at=now + timedelta(minutes=8),
    )
    # Slot 3: HELD - Expired (-3 minutes ago)
    s3 = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=3),
        end_time=now + timedelta(hours=4),
        status=SlotStatus.HELD.value,
        locked_by_user_id="expired_user_1",
        hold_expires_at=now - timedelta(minutes=3),
    )
    # Slot 4: HELD - Expired (-10 minutes ago)
    s4 = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=4),
        end_time=now + timedelta(hours=5),
        status=SlotStatus.HELD.value,
        locked_by_user_id="expired_user_2",
        hold_expires_at=now - timedelta(minutes=10),
    )

    db_session.add_all([s1, s2, s3, s4])
    await db_session.commit()

    # Run release_expired_holds
    released_count = await release_expired_holds(db_session, turf_id=turf.id)
    assert released_count == 2

    # Verify states
    await db_session.refresh(s1)
    await db_session.refresh(s2)
    await db_session.refresh(s3)
    await db_session.refresh(s4)

    assert s1.status == SlotStatus.AVAILABLE.value
    assert s2.status == SlotStatus.HELD.value
    assert s2.locked_by_user_id == "active_user"

    assert s3.status == SlotStatus.AVAILABLE.value
    assert s3.locked_by_user_id is None
    assert s3.hold_expires_at is None

    assert s4.status == SlotStatus.AVAILABLE.value
    assert s4.locked_by_user_id is None
    assert s4.hold_expires_at is None


@pytest.mark.asyncio
async def test_booked_slot_cannot_be_held(
    db_session: AsyncSession,
    sample_facility,
):
    """Verifies that an already BOOKED slot immediately rejects hold attempts."""
    turf = sample_facility["turf"]
    pitch = sample_facility["pitch"]
    now = datetime.now(timezone.utc)

    booked_slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=5),
        end_time=now + timedelta(hours=6),
        status=SlotStatus.BOOKED.value,
        locked_by_user_id="paying_captain",
        price=1000.00,
    )
    db_session.add(booked_slot)
    await db_session.commit()

    with pytest.raises(SlotUnavailableError):
        await reserve_slot_atomic(
            session=db_session,
            slot_id=booked_slot.id,
            user_id="intruder_user",
        )


@pytest.mark.asyncio
async def test_concurrent_reservations_distinct_slots(
    session_factory: async_sessionmaker[AsyncSession],
    sample_facility,
):
    """Verifies that simultaneous reservations for different slots

    all succeed independently without interference.
    """
    turf = sample_facility["turf"]
    pitch = sample_facility["pitch"]
    now = datetime.now(timezone.utc)

    slot_ids: List[uuid.UUID] = []
    async with session_factory() as session:
        for i in range(5):
            s_id = uuid.uuid4()
            s = Slot(
                id=s_id,
                turf_id=turf.id,
                pitch_id=pitch.id,
                start_time=now + timedelta(hours=i + 1),
                end_time=now + timedelta(hours=i + 2),
                status=SlotStatus.AVAILABLE.value,
                price=800.00,
            )
            session.add(s)
            slot_ids.append(s_id)
        await session.commit()

    async def reserve_distinct(slot_id: uuid.UUID, user_id: str) -> bool:
        async with session_factory() as worker_session:
            held = await reserve_slot_atomic(
                session=worker_session,
                slot_id=slot_id,
                user_id=user_id,
            )
            return held.status == SlotStatus.HELD.value

    tasks = [reserve_distinct(slot_ids[i], f"user_{i}") for i in range(5)]
    results = await asyncio.gather(*tasks)

    assert all(results)
    assert len(results) == 5


@pytest.mark.asyncio
async def test_confirm_booking_advances_and_financial_ledgers(
    db_session: AsyncSession,
    sample_facility,
):
    """Verifies that confirming booking updates the slot to BOOKED and

    accurately populates the anti-leakage advance and escrow ledger records.
    """
    turf = sample_facility["turf"]
    pitch = sample_facility["pitch"]
    now = datetime.now(timezone.utc)

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=6),
        end_time=now + timedelta(hours=7),
        status=SlotStatus.AVAILABLE.value,
        price=1000.00,
    )
    db_session.add(slot)
    await db_session.commit()

    # User acquires hold
    await reserve_slot_atomic(
        session=db_session,
        slot_id=slot.id,
        user_id="user_player_92",
        hold_duration_minutes=10,
    )

    # Customer pays ₹100 linear advance
    booking = await confirm_booking(
        session=db_session,
        slot_id=slot.id,
        customer_phone="+919876543210",
        advance_paid=100.00,
        customer_name="Azd",
        transaction_id="TXN_UPI_999",
    )

    assert booking is not None
    assert booking.advance_paid == 100.00
    assert booking.balance_due == 900.00
    assert booking.checkin_status == CheckinStatus.PENDING.value

    # Slot must now be BOOKED
    await db_session.refresh(slot)
    assert slot.status == SlotStatus.BOOKED.value
    assert slot.hold_expires_at is None

    # Escrow ledger check: ₹20 platform fee, ₹80 owner share
    escrow_stmt = select(TurfEscrowLedger).where(TurfEscrowLedger.booking_id == booking.id)
    escrow_res = await db_session.execute(escrow_stmt)
    escrow = escrow_res.scalar_one()

    assert escrow.total_collected == 100.00
    assert escrow.platform_fee == 20.00
    assert escrow.turf_owner_share == 80.00
    assert escrow.settlement_status == "PENDING_KYC"


@pytest.mark.asyncio
async def test_confirm_booking_full_payment_auto_offset_ledger(
    db_session: AsyncSession,
    sample_facility,
):
    """Verifies that paying 100% upfront logs ₹20 platform fee liability

    into the owner_auto_offset_ledger.
    """
    turf = sample_facility["turf"]
    pitch = sample_facility["pitch"]
    now = datetime.now(timezone.utc)

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=8),
        end_time=now + timedelta(hours=9),
        status=SlotStatus.AVAILABLE.value,
        price=1200.00,
    )
    db_session.add(slot)
    await db_session.commit()

    await reserve_slot_atomic(
        session=db_session,
        slot_id=slot.id,
        user_id="user_player_full",
    )

    booking = await confirm_booking(
        session=db_session,
        slot_id=slot.id,
        customer_phone="+919876543210",
        is_full_payment=True,
    )

    assert booking.advance_paid == 1200.00
    assert booking.balance_due == 0.00

    # Auto-offset ledger check
    offset_stmt = select(AutoOffsetLedger).where(AutoOffsetLedger.booking_id == booking.id)
    offset_res = await db_session.execute(offset_stmt)
    offset = offset_res.scalar_one()

    assert offset.platform_fee_due == 20.00
    assert offset.offset_status == "OUTSTANDING"
