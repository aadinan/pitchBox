"""Multi-Hour (2hr+) & FULL_7S <-> MCGA/MCGB Linked-Ground Verification Tests."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from backend.app.api.v1.caretaker import IST, _BOOKING_EXT_METADATA, _resolve_ground_name
from backend.app.api.v1.whatsapp import BOOKING_ENGINE
from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.models.customer import Customer
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf


async def _seed_venue(db_session) -> tuple[uuid.UUID, str]:
    cust = (
        await db_session.execute(select(Customer).where(Customer.id == "cust_demo_001"))
    ).scalar_one_or_none()
    if cust is None:
        db_session.add(
            Customer(
                id="cust_demo_001",
                name="Demo Venue Co",
                subscription_status="ACTIVE",
                is_demo=True,
                is_active=True,
            )
        )
    turf = (
        await db_session.execute(select(Turf).where(Turf.id == DEFAULT_TURF_ID))
    ).scalar_one_or_none()
    if turf is None:
        db_session.add(
            Turf(
                id=DEFAULT_TURF_ID,
                customer_id="cust_demo_001",
                name="GreenPlay Arena",
                phone="+919876543210",
                is_demo=True,
            )
        )
    await db_session.commit()
    target_date = (datetime.now(IST).date() + timedelta(days=3)).isoformat()
    return DEFAULT_TURF_ID, target_date


@pytest.mark.asyncio
async def test_two_hour_mcga_booking_blocks_both_hours_on_mcga_and_full_7s(
    client: AsyncClient, db_session
):
    """Requirement 1: 2-hour booking on MCGA marks both hours BOOKED on MCGA and blocks FULL_7S."""
    _BOOKING_EXT_METADATA.clear()
    turf_id, date_str = await _seed_venue(db_session)

    d_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
    st_ist = datetime(d_obj.year, d_obj.month, d_obj.day, 20, 0, tzinfo=IST)
    et_ist = st_ist + timedelta(hours=2)

    resp = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGA",
            "customer_name": "Arjun 2H",
            "customer_phone": "+919811112222",
            "start_time": st_ist.astimezone(timezone.utc).isoformat(),
            "end_time": et_ist.astimezone(timezone.utc).isoformat(),
            "price_per_hour": 1000.0,
            "discount": 0.0,
            "advance_paid": 200.0,
        },
    )
    assert resp.status_code == 201, resp.text

    # Verify 2 distinct 1-hour Slot rows created on MCGA
    slots_res = await db_session.execute(select(Slot).where(Slot.turf_id == turf_id))
    db_slots = list(slots_res.scalars().all())
    assert len(db_slots) == 2
    assert all(s.status == "BOOKED" for s in db_slots)

    # Query CRM slots for MCGA -> both 8:00 PM - 9:00 PM & 9:00 PM - 10:00 PM are BOOKED
    mcga_resp = await client.get(f"/api/v1/crm/slots/{turf_id}?ground_id=MCGA&date={date_str}")
    assert mcga_resp.status_code == 200
    mcga_slots = {s["time_range"]: s["status"] for s in mcga_resp.json()}
    assert mcga_slots["8:00 PM - 9:00 PM"] == "BOOKED"
    assert mcga_slots["9:00 PM - 10:00 PM"] == "BOOKED"

    # Query CRM slots for FULL_7S -> both hours are BOOKED
    full_resp = await client.get(f"/api/v1/crm/slots/{turf_id}?ground_id=FULL_7S&date={date_str}")
    assert full_resp.status_code == 200
    full_slots = {s["time_range"]: s["status"] for s in full_resp.json()}
    assert full_slots["8:00 PM - 9:00 PM"] == "BOOKED"
    assert full_slots["9:00 PM - 10:00 PM"] == "BOOKED"


@pytest.mark.asyncio
async def test_two_hour_full_7s_locks_four_slots_blocks_conflicts_and_frees_on_cancel(
    client: AsyncClient, db_session
):
    """Requirements 2 & 3: 2-hr FULL_7S locks 4 unit slots (MCGA & MCGB x 2 hrs),
    returns 409 on MCGA/MCGB conflict during either hour, and frees all 4 on cancel."""
    _BOOKING_EXT_METADATA.clear()
    BOOKING_ENGINE._get_inventory(DEFAULT_TURF_ID)._locks.clear()
    turf_id, date_str = await _seed_venue(db_session)

    d_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
    st_ist = datetime(d_obj.year, d_obj.month, d_obj.day, 22, 0, tzinfo=IST)
    et_ist = st_ist + timedelta(hours=2)  # 10:00 PM - 12:00 AM

    create_resp = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "FULL_7S",
            "customer_name": "Full 7s Squad",
            "customer_phone": "+919822223333",
            "start_time": st_ist.astimezone(timezone.utc).isoformat(),
            "end_time": et_ist.astimezone(timezone.utc).isoformat(),
            "price_per_hour": 1400.0,
            "discount": 0.0,
            "advance_paid": 200.0,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    booking_id = create_resp.json()["booking_id"]

    # Verify 4 unit 1-hour Slot rows (MCGA x 2 + MCGB x 2), zero synthetic FULL_7S pitch
    db_slots = list((await db_session.execute(select(Slot).where(Slot.turf_id == turf_id))).scalars().all())
    assert len(db_slots) == 4
    assert all(s.status == "BOOKED" and str(s.booking_id) == booking_id for s in db_slots)

    from backend.app.api.v1.caretaker import coerce_uuid

    pitches = list((await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_id))).scalars().all())
    assert all("full" not in (p.name or "").lower() for p in pitches)
    assert {s.pitch_id for s in db_slots} == {
        coerce_uuid(f"{turf_id}-MCGA"),
        coerce_uuid(f"{turf_id}-MCGB"),
    }

    # Both MCGA and MCGB show both hours BOOKED with Full 7s label
    for g_code in ("MCGA", "MCGB"):
        g_resp = await client.get(f"/api/v1/crm/slots/{turf_id}?ground_id={g_code}&date={date_str}")
        assert g_resp.status_code == 200
        slot_map = {s["time_range"]: s for s in g_resp.json()}
        assert slot_map["10:00 PM - 11:00 PM"]["status"] == "BOOKED"
        assert slot_map["11:00 PM - 12:00 AM"]["status"] == "BOOKED"
        assert "Full 7s" in (slot_map["10:00 PM - 11:00 PM"].get("customer_name") or "")

    # Attempting to book MCGA during hour 1 OR MCGB during hour 2 returns 409 Conflict
    c1 = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGA",
            "customer_name": "Overlap A",
            "customer_phone": "+919800001111",
            "start_time": st_ist.astimezone(timezone.utc).isoformat(),
            "end_time": (st_ist + timedelta(hours=1)).astimezone(timezone.utc).isoformat(),
            "price_per_hour": 800.0,
        },
    )
    assert c1.status_code == 409

    c2 = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGB",
            "customer_name": "Overlap B",
            "customer_phone": "+919800002222",
            "start_time": (st_ist + timedelta(hours=1)).astimezone(timezone.utc).isoformat(),
            "end_time": et_ist.astimezone(timezone.utc).isoformat(),
            "price_per_hour": 800.0,
        },
    )
    assert c2.status_code == 409

    # Cancel the 2-hr FULL_7S booking -> frees all 4 slots in CRM & WhatsApp
    cancel_resp = await client.post(f"/api/v1/crm/bookings/{booking_id}/cancel")
    assert cancel_resp.status_code == 200, cancel_resp.text

    db_session.expire_all()
    freed_slots = list((await db_session.execute(select(Slot).where(Slot.turf_id == turf_id))).scalars().all())
    assert len(freed_slots) == 4
    assert all(s.status == "AVAILABLE" and s.booking_id is None for s in freed_slots)

    inv = BOOKING_ENGINE._get_inventory(DEFAULT_TURF_ID)
    assert inv.is_available("MCGA", date_str, "22:00", 120) is True
    assert inv.is_available("MCGB", date_str, "22:00", 120) is True
    assert inv.is_available("FULL_7S", date_str, "22:00", 120) is True

    for g_code in ("MCGA", "MCGB", "FULL_7S"):
        g_resp = await client.get(f"/api/v1/crm/slots/{turf_id}?ground_id={g_code}&date={date_str}")
        slot_map = {s["time_range"]: s["status"] for s in g_resp.json()}
        assert slot_map["10:00 PM - 11:00 PM"] == "AVAILABLE"
        assert slot_map["11:00 PM - 12:00 AM"] == "AVAILABLE"
