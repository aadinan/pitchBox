"""Tests for Public Player Booking Portal Availability API (/api/v1/public/availability)."""
import uuid
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.v1.schedule import router as schedule_router
from backend.app.core.database import get_db


def _build_mock_slot(
    turf_id: uuid.UUID,
    pitch_id: uuid.UUID,
    start_time: datetime,
    status: str,
    hourly_rate: float = 1200.0,
):
    return SimpleNamespace(
        id=uuid.uuid4(),
        turf_id=turf_id,
        pitch_id=pitch_id,
        pitch_type="7s Football",
        start_time=start_time,
        end_time=start_time + timedelta(hours=1),
        status=status,
        hourly_rate=hourly_rate,
        captain_name="Secret Captain Name",
        captain_phone="+919876543210",
        booking_ref="PB-SECRET-999",
    )


def _create_test_client(slots_to_return):
    app = FastAPI()
    app.include_router(schedule_router, prefix="/api/v1")

    turf_id = uuid.UUID("11111111-2222-3333-4444-555555555555")
    pitch_id = uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")

    mock_session = AsyncMock()
    mock_session.get.return_value = SimpleNamespace(
        id=turf_id,
        name="Neon Arena",
        hourly_rate_standard=1000.0,
        hourly_rate_prime=1200.0,
    )

    pitches_result = MagicMock()
    pitches_result.scalars.return_value.all.return_value = [
        SimpleNamespace(id=pitch_id, name="7s Football", pitch_type="7s Football")
    ]

    slots_result = MagicMock()
    slots_result.scalars.return_value.all.return_value = slots_to_return

    mock_session.execute.side_effect = [pitches_result, slots_result]

    async def override_get_db():
        yield mock_session

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), turf_id, pitch_id


def test_public_slots_returns_only_4_status_values():
    turf_id = uuid.UUID("11111111-2222-3333-4444-555555555555")
    pitch_id = uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    base_time = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)

    internal_statuses = [
        "AVAILABLE",
        "HELD",
        "BLOCKED",
        "BOOKED",
        "IN_PLAY",
        "LATE_OVERDUE",
        "COMPLETED",
        "NO_SHOW_RELEASED",
    ]
    mock_slots = [
        _build_mock_slot(turf_id, pitch_id, base_time + timedelta(hours=i), st)
        for i, st in enumerate(internal_statuses)
    ]

    client, _, _ = _create_test_client(mock_slots)
    resp = client.get(f"/api/v1/public/availability?turf_id={turf_id}&days=7")
    assert resp.status_code == 200

    data = resp.json()
    assert len(data) == len(internal_statuses)

    allowed = {"AVAILABLE", "BOOKED", "HELD", "BLOCKED"}
    returned_statuses = [item["status"] for item in data]
    for st in returned_statuses:
        assert st in allowed

    # Verify IN_PLAY, LATE_OVERDUE, COMPLETED map to BOOKED
    assert returned_statuses[0] == "AVAILABLE"
    assert returned_statuses[1] == "HELD"
    assert returned_statuses[2] == "BLOCKED"
    assert returned_statuses[3] == "BOOKED"
    assert returned_statuses[4] == "BOOKED"
    assert returned_statuses[5] == "BOOKED"
    assert returned_statuses[6] == "BOOKED"


def test_public_slots_hides_captain_info():
    turf_id = uuid.UUID("11111111-2222-3333-4444-555555555555")
    pitch_id = uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    base_time = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)

    mock_slots = [
        _build_mock_slot(turf_id, pitch_id, base_time, "IN_PLAY"),
        _build_mock_slot(turf_id, pitch_id, base_time + timedelta(hours=1), "BOOKED"),
    ]

    client, _, _ = _create_test_client(mock_slots)
    resp = client.get(f"/api/v1/public/availability?turf_id={turf_id}")
    assert resp.status_code == 200

    raw_text = resp.text
    assert "Secret Captain Name" not in raw_text
    assert "+919876543210" not in raw_text
    assert "PB-SECRET-999" not in raw_text

    for item in resp.json():
        assert "captain_name" not in item
        assert "captain_phone" not in item
        assert "booking_ref" not in item
        assert "booking" not in item


def test_public_slots_limited_to_7_days():
    turf_id = uuid.UUID("11111111-2222-3333-4444-555555555555")
    pitch_id = uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    now_utc = datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)

    # Create 10 days of slots (days 0 through 9)
    mock_slots = [
        _build_mock_slot(turf_id, pitch_id, now_utc + timedelta(days=day_offset), "AVAILABLE")
        for day_offset in range(10)
    ]

    # Request days=14 -> must cap at 7 days
    client, _, _ = _create_test_client(mock_slots)
    resp = client.get(f"/api/v1/public/availability?turf_id={turf_id}&days=14")
    assert resp.status_code == 200

    data = resp.json()
    assert len(data) == 7
    unique_dates = {item["date"] for item in data}
    assert len(unique_dates) <= 7
