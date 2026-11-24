"""Tests for PitchBox Caretaker CRM API & Workflow Endpoints in backend."""
import uuid
from datetime import datetime, timezone, timedelta
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking


@pytest.mark.asyncio
async def test_caretaker_get_slots(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies caretaker calendar slot listing."""
    now = datetime.now(timezone.utc)
    turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Bellandur Turf", phone="+919876543220")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch A", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=1),
        end_time=now + timedelta(hours=2),
        price=1000.00,
        status="AVAILABLE",
    )
    db_session.add(slot)
    await db_session.commit()

    resp = await async_client.get(f"/api/v1/crm/slots/{turf.id}?days=2")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert any(s["slot_id"] == str(slot.id) for s in data)


@pytest.mark.asyncio
async def test_caretaker_live_ping_lock(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies live-ping locks available slot for 5 minutes and rejects occupied slot."""
    now = datetime.now(timezone.utc)
    turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Sarjapur Sports Ground", phone="+919876543221")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 1", sport="cricket")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=2),
        end_time=now + timedelta(hours=3),
        price=1200.00,
        status="AVAILABLE",
    )
    db_session.add(slot)
    await db_session.commit()

    # 1. Live ping on available slot
    resp1 = await async_client.post(
        "/api/v1/crm/live-ping",
        json={
            "slot_id": str(slot.id),
            "turf_id": str(turf.id),
            "mode": "UPI_SOUNDBOX",
        },
    )
    assert resp1.status_code == 200
    assert resp1.json()["can_proceed"] is True
    assert resp1.json()["status"] == "HELD"

    # Refresh slot to verify hold state
    await db_session.refresh(slot)
    assert slot.status == "HELD"
    assert slot.hold_expires_at is not None

    # 2. Live ping on already locked slot
    resp2 = await async_client.post(
        "/api/v1/crm/live-ping",
        json={
            "slot_id": str(slot.id),
            "turf_id": str(turf.id),
            "mode": "CASH",
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["can_proceed"] is False


@pytest.mark.asyncio
async def test_caretaker_checkin_and_settle(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies full match lifecycle from check-in [⚽ On Ground] to balance settlement."""
    now = datetime.now(timezone.utc)
    turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Marathahalli Pitch", phone="+919876543222")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 1", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now - timedelta(minutes=2),
        end_time=now + timedelta(minutes=58),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#MTH101",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot.id,
        customer_phone="+919876543222",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking)
    await db_session.commit()

    # 1. Caretaker Check-in
    resp_checkin = await async_client.post(
        "/api/v1/crm/checkin",
        json={"booking_id": str(booking.id)},
    )
    assert resp_checkin.status_code == 200
    assert resp_checkin.json()["status"] == "in_play"

    await db_session.refresh(slot)
    assert slot.status == "IN_PLAY"

    # 2. Caretaker Settlement
    resp_settle = await async_client.post(
        "/api/v1/crm/settle",
        json={
            "booking_id": str(booking.id),
            "payment_mode": "UPI_SOUNDBOX",
            "settled_amount": 900.00,
        },
    )
    assert resp_settle.status_code == 200
    assert resp_settle.json()["status"] == "completed"

    await db_session.refresh(slot)
    assert slot.status == "COMPLETED"


@pytest.mark.asyncio
async def test_caretaker_offline_settlement_drain(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies reconciliation of buffered offline settlements from IndexedDB."""
    now = datetime.now(timezone.utc)
    turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Electronic City Turf", phone="+919876543223")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch B", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now - timedelta(hours=1),
        end_time=now,
        price=800.00,
        status="IN_PLAY",
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#EC999",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot.id,
        customer_phone="+919876543223",
        advance_paid=100.00,
        balance_due=700.00,
        checkin_status="ON_GROUND",
    )
    db_session.add(booking)
    await db_session.commit()

    batch_payload = {
        "turf_id": str(turf.id),
        "settlements": [
            {
                "booking_id": str(booking.id),
                "payment_mode": "CASH",
                "settled_amount": 700.00,
                "local_timestamp": now.isoformat(),
                "swipe_token": "SWIPE_TOKEN_123",
            }
        ],
    }

    resp = await async_client.post("/api/v1/crm/settle-offline", json=batch_payload)
    assert resp.status_code == 200
    assert resp.json()["reconciled_count"] == 1

    await db_session.refresh(slot)
    assert slot.status == "COMPLETED"
