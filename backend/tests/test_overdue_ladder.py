"""Tests for PitchBox 4-Stage Overdue Check-In Ladder in backend."""
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.services.overdue_ladder import OverdueLadderMonitor


@pytest.mark.asyncio
async def test_overdue_ladder_stages(db_session: AsyncSession):
    """Verifies ladder stage classification from T+5m SOS through T+15m auto-release."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Overdue Test Arena", phone="+919876543230")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 1", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    # Match 1: 6 minutes past kickoff (Stage 1)
    slot1 = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now - timedelta(minutes=6),
        end_time=now + timedelta(minutes=54),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot1)
    await db_session.flush()

    booking1 = Booking(
        booking_ref="#OD1",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot1.id,
        customer_phone="+919876543231",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking1)

    # Match 2: 12 minutes past kickoff (Stage 2)
    slot2 = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now - timedelta(minutes=12),
        end_time=now + timedelta(minutes=48),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot2)
    await db_session.flush()

    booking2 = Booking(
        booking_ref="#OD2",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot2.id,
        customer_phone="+919876543232",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking2)

    # Match 3: 16 minutes past kickoff (Stage 3 - ghosted, should auto-release)
    slot3 = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now - timedelta(minutes=16),
        end_time=now + timedelta(minutes=44),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot3)
    await db_session.flush()

    booking3 = Booking(
        booking_ref="#OD3",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot3.id,
        customer_phone="+919876543233",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking3)
    await db_session.commit()

    # Evaluate ladder
    actions = await OverdueLadderMonitor.evaluate_overdue_matches(db_session, current_time=now)
    assert len(actions) == 3

    stages = {a["booking_id"]: a["stage"] for a in actions}
    assert stages[str(booking1.id)] == 1
    assert stages[str(booking2.id)] == 2
    assert stages[str(booking3.id)] == 3

    # Verify slot 3 was auto-released to AVAILABLE
    await db_session.refresh(slot3)
    assert slot3.status == "AVAILABLE"
    await db_session.refresh(booking3)
    assert booking3.checkin_status == "NO_SHOW"
