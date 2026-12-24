"""Tests for Schedule Grid API endpoint in backend."""
import io
from datetime import datetime, timezone, timedelta
from PIL import Image
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot


@pytest.mark.asyncio
async def test_get_schedule_grid_image_endpoint(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies that schedule grid endpoint returns dynamic 800x600 PNG with timing headers."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Kanteerava Arena", phone="+919876543240")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch A", sport="football")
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

    resp = await async_client.get(f"/api/v1/schedule/grid/{turf.id}")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert "X-Render-Time-Ms" in resp.headers
    assert resp.headers.get("cache-control") == "no-store, no-cache, must-revalidate, max-age=0"

    # Validate image dimensions and format
    img_bytes = resp.content
    assert len(img_bytes) > 0
    img = Image.open(io.BytesIO(img_bytes))
    assert img.size == (800, 600)
    assert img.format == "PNG"


@pytest.mark.asyncio
async def test_day_card_no_cache_and_utc_to_ist_2hr_booking(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies /schedule/day-card converts a 2-hour UTC slot (10 PM - 12 AM IST) and sets no-store Cache-Control."""
    turf = Turf(name="IST Arena", phone="+919876543241")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 7s", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    # 10:00 PM - 12:00 AM IST on 2026-12-24
    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=datetime(2026, 12, 24, 16, 30, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 12, 24, 18, 30, 0, tzinfo=timezone.utc),
        price=2400.00,
        status="BOOKED",
    )
    db_session.add(slot)
    await db_session.commit()

    resp = await async_client.get(
        f"/api/v1/schedule/day-card/{turf.id}?ground_id=FULL_7S&date=2026-12-24&ts=1735000000"
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert resp.headers.get("cache-control") == "no-store, no-cache, must-revalidate, max-age=0"

    img = Image.open(io.BytesIO(resp.content))
    assert img.size == (800, 1000)
    assert img.format == "PNG"


@pytest.mark.asyncio
async def test_get_schedule_grid_nonexistent_turf(async_client: AsyncClient):
    """Verifies 404 response for nonexistent turf facility."""
    fake_id = "00000000-0000-0000-0000-000000000000"
    resp = await async_client.get(f"/api/v1/schedule/grid/{fake_id}")
    assert resp.status_code == 404
