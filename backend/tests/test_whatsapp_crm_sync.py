"""Integration test verifying WhatsApp booking synchronization with Caretaker CRM Calendar and Booking List."""
import uuid
import pytest
from datetime import datetime, timezone, timedelta

from backend.app.services.whatsapp_deck import (
    BookingSessionState,
    LinkedInventoryManager,
)
from backend.app.api.v1.whatsapp import INVENTORY_MANAGER
from backend.app.api.v1.caretaker import record_whatsapp_booking_to_store


@pytest.mark.asyncio
async def test_whatsapp_multihour_booking_reflects_in_crm_and_slots(async_client, sample_facility, db_session):
    """Verifies that a 3-hour WhatsApp booking on MCGC (9:00 PM - 12:00 AM)
    persists into the unified store and marks all 3 hourly slots as BOOKED."""
    phone = "919876500111"
    today_str = datetime.now(timezone.utc).date().isoformat()
    turf = sample_facility["turf"]

    session = BookingSessionState(
        customer_phone=phone,
        turf_id=turf.id,
        ground_id="MCGC",
        date=today_str,
        start_time="21:00",
        duration_minutes=180,
        hourly_rate=1000.0,
        booking_ref="#896D40",
    )
    session.recalculate_pricing()

    # 1. Acquire hold and confirm in LinkedInventoryManager
    ok, held_ids, _ = INVENTORY_MANAGER.acquire_hold(
        ground_id="MCGC",
        date_str=today_str,
        start_time_24="21:00",
        duration_minutes=180,
        customer_phone=phone,
    )
    assert ok is True
    INVENTORY_MANAGER.confirm_customer_holds(phone)

    # 2. Record to canonical unified store
    meta = await record_whatsapp_booking_to_store(
        session,
        status_str="Confirmed",
        paid_full=False,
        txn_ref="PBX715331",
        db=db_session,
    )
    assert meta is not None
    assert meta["booking_ref"] == "#896D40"
    assert meta["ground_id"] == "MCGC"
    assert meta["source"] == "WHATSAPP"
    assert meta["total_amount"] == 3000.0
    assert meta["advance_paid"] == 300.0
    assert meta["due_balance"] == 2700.0

    # 3. Query GET /api/v1/crm/bookings
    res = await async_client.get(f"/api/v1/crm/bookings?turf_id={turf.id}")
    assert res.status_code == 200
    bookings = res.json()
    assert any(b["booking_ref"] == "#896D40" and b["source"] == "WHATSAPP" for b in bookings)

    # 4. Query GET /api/v1/slots for MCGC on today's date
    slots_res = await async_client.get(f"/api/v1/slots?ground_id=MCGC&date={today_str}&days=1")
    assert slots_res.status_code == 200
    slots = slots_res.json()

    # Find 21:00, 22:00, 23:00 slots
    h21 = next((s for s in slots if "09:00 PM" in s.get("time_range", "") or "21:00" in s.get("start_time", "")), None)
    h22 = next((s for s in slots if "10:00 PM" in s.get("time_range", "") or "22:00" in s.get("start_time", "")), None)
    h23 = next((s for s in slots if "11:00 PM" in s.get("time_range", "") or "23:00" in s.get("start_time", "")), None)

    assert h21 is not None
    assert h22 is not None
    assert h23 is not None

    assert h21["status"] == "BOOKED"
    assert h22["status"] == "BOOKED"
    assert h23["status"] == "BOOKED"
    assert h21["booking_ref"] == "#896D40"


@pytest.mark.asyncio
async def test_crm_bookings_date_filter(async_client, sample_facility):
    """Verifies that GET /api/v1/crm/bookings filters correctly by date."""
    turf = sample_facility["turf"]
    today_str = datetime.now(timezone.utc).date().isoformat()
    future_str = (datetime.now(timezone.utc).date() + timedelta(days=20)).isoformat()

    res = await async_client.get(f"/api/v1/crm/bookings?turf_id={turf.id}&date={today_str}")
    assert res.status_code == 200
    for b in res.json():
        assert b["date"] == today_str

    res_future = await async_client.get(f"/api/v1/crm/bookings?turf_id={turf.id}&date={future_str}")
    assert res_future.status_code == 200
    assert len(res_future.json()) == 0
