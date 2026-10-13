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

    # Validate image dimensions and format
    img_bytes = resp.content
    assert len(img_bytes) > 0
    img = Image.open(io.BytesIO(img_bytes))
    assert img.size == (800, 600)
    assert img.format == "PNG"


@pytest.mark.asyncio
async def test_get_schedule_grid_nonexistent_turf(async_client: AsyncClient):
    """Verifies 404 response for nonexistent turf facility."""
    fake_id = "00000000-0000-0000-0000-000000000000"
    resp = await async_client.get(f"/api/v1/schedule/grid/{fake_id}")
    assert resp.status_code == 404
