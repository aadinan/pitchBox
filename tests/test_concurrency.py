"""Tests for atomic slot locking and concurrency protection."""
import uuid
import pytest
from datetime import datetime, timezone, timedelta
from server.db.models import Turf, Court, TurfSlot
from server.db.state_machine import atomic_hold_slot, SlotUnavailableError


@pytest.mark.asyncio
async def test_atomic_slot_locking_single_user(db_session):
    """Verifies that an open slot can be held for 5 minutes."""
    turf = Turf(name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    start_time = datetime.now(timezone.utc) + timedelta(hours=2)
    end_time = start_time + timedelta(hours=1)
    slot = TurfSlot(
        turf_id=turf.id,
        court_id=court.id,
        start_time=start_time,
        end_time=end_time,
        status="AVAILABLE",
        hourly_rate=1200.00,
    )
    db_session.add(slot)
    await db_session.commit()

    # User 1 acquires hold
    held_slot = await atomic_hold_slot(
        session=db_session,
        turf_id=turf.id,
        court_id=court.id,
        start_time=start_time,
        user_id="user_azd_92",
    )

    assert held_slot.status == "HELD"
    assert held_slot.locked_by_user_id == "user_azd_92"
    assert held_slot.hold_expires_at is not None
    # Verify hold window is ~5 minutes (300 seconds)
    ttl = (held_slot.hold_expires_at - datetime.now(timezone.utc)).total_seconds()
    assert 280 <= ttl <= 310


@pytest.mark.asyncio
async def test_double_booking_conflict_prevention(db_session):
    """Verifies that a second user cannot hold an already held slot."""
    turf = Turf(name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    start_time = datetime.now(timezone.utc) + timedelta(hours=3)
    end_time = start_time + timedelta(hours=1)
    slot = TurfSlot(
        turf_id=turf.id,
        court_id=court.id,
        start_time=start_time,
        end_time=end_time,
        status="AVAILABLE",
        hourly_rate=1200.00,
    )
    db_session.add(slot)
    await db_session.commit()

    # User 1 acquires hold
    await atomic_hold_slot(
        session=db_session,
        turf_id=turf.id,
        court_id=court.id,
        start_time=start_time,
        user_id="user_azd_92",
    )

    # User 2 attempts to lock the exact same slot -> Must raise SlotUnavailableError
    with pytest.raises(SlotUnavailableError):
        await atomic_hold_slot(
            session=db_session,
            turf_id=turf.id,
            court_id=court.id,
            start_time=start_time,
            user_id="user_rohan_44",
        )
