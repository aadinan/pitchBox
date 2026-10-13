"""Tests for 4-Stage Overdue Ladder and Monday Financial Audit Script."""
import pytest
from datetime import datetime, timezone, timedelta
from server.db.models import (
    Turf,
    Court,
    TurfSlot,
    Booking,
    OwnerAutoOffsetLedger,
    TurfEscrowLedger,
)
from server.services.overdue_ladder import OverdueLadderMonitor
from server.scripts.monday_audit import run_monday_audit


@pytest.mark.asyncio
async def test_overdue_ladder_stages(db_session):
    """Verifies T+5m Stage 1 SOS, T+10m Stage 2 Prompt, and T+15m Auto-Release."""
    turf = Turf(name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    now = datetime.now(timezone.utc)

    # Slot 1: Kickoff was 7 minutes ago -> Stage 1 (T+5m)
    s1 = TurfSlot(turf_id=turf.id, court_id=court.id, start_time=now - timedelta(minutes=7), end_time=now + timedelta(minutes=53), status="BOOKED")
    db_session.add(s1)
    await db_session.flush()
    b1 = Booking(booking_ref="#OD1", turf_id=turf.id, court_id=court.id, slot_id=s1.slot_id, customer_phone="+919876543210", checkin_status="PENDING")
    db_session.add(b1)

    # Slot 2: Kickoff was 12 minutes ago -> Stage 2 (T+10m)
    s2 = TurfSlot(turf_id=turf.id, court_id=court.id, start_time=now - timedelta(minutes=12), end_time=now + timedelta(minutes=48), status="BOOKED")
    db_session.add(s2)
    await db_session.flush()
    b2 = Booking(booking_ref="#OD2", turf_id=turf.id, court_id=court.id, slot_id=s2.slot_id, customer_phone="+919876543210", checkin_status="PENDING")
    db_session.add(b2)

    # Slot 3: Kickoff was 18 minutes ago -> Stage 3 (T+15m+ Auto-Release)
    s3 = TurfSlot(turf_id=turf.id, court_id=court.id, start_time=now - timedelta(minutes=18), end_time=now + timedelta(minutes=42), status="BOOKED")
    db_session.add(s3)
    await db_session.flush()
    b3 = Booking(booking_ref="#OD3", turf_id=turf.id, court_id=court.id, slot_id=s3.slot_id, customer_phone="+919876543210", checkin_status="PENDING")
    db_session.add(b3)

    await db_session.commit()

    actions = await OverdueLadderMonitor.evaluate_overdue_matches(db_session, current_time=now)
    assert len(actions) == 3

    # Check Stage 1 action
    a1 = next(a for a in actions if a["booking_id"] == str(b1.id))
    assert a1["stage"] == 1
    assert a1["action"] == "PROMPT_FIRST_CALL"

    # Check Stage 2 action
    a2 = next(a for a in actions if a["booking_id"] == str(b2.id))
    assert a2["stage"] == 2
    assert a2["action"] == "PROMPT_SECOND_CALL_OR_RELEASE"

    # Check Stage 3 action
    a3 = next(a for a in actions if a["booking_id"] == str(b3.id))
    assert a3["stage"] == 3
    assert a3["action"] == "AUTO_RELEASE_FLASH_FILL"

    # Verify slot was released
    await db_session.refresh(s3)
    await db_session.refresh(b3)
    assert s3.status == "AVAILABLE"
    assert b3.checkin_status == "NO_SHOW"
