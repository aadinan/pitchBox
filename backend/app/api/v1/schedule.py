"""PitchBox Schedule & Availability Grid API Endpoints.

Serves cinema-style 800x600 PNG schedule images generated dynamically via PIL in < 30ms.
"""
import uuid
import logging
from datetime import date, datetime, timezone, timedelta
from typing import Optional, Dict, Tuple
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.database import get_db
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.services.pil_grid import PILScheduleGridRenderer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/schedule", tags=["Schedule Grid"])


@router.get("/grid/{turf_id}", response_class=Response)
@router.get("/{turf_id}", response_class=Response)
async def get_schedule_grid_image(
    turf_id: uuid.UUID,
    pitch_id: Optional[uuid.UUID] = Query(None, description="Optional pitch UUID to scope grid"),
    start_date: Optional[date] = Query(None, description="Starting calendar date (YYYY-MM-DD)"),
    session: AsyncSession = Depends(get_db),
):
    """Generates and returns an 800x600 PNG week-at-a-glance schedule image in < 30ms."""
    # 1. Fetch Turf Facility
    turf = await session.get(Turf, turf_id)
    if not turf:
        raise HTTPException(status_code=404, detail="Turf not found")

    # 2. Fetch Pitch
    pitch_name = "Main Court"
    if pitch_id:
        pitch = await session.get(Pitch, pitch_id)
        if pitch:
            pitch_name = pitch.name
    else:
        # Default to first pitch of the turf
        stmt_pitch = select(Pitch).where(Pitch.turf_id == turf_id).limit(1)
        res_pitch = await session.execute(stmt_pitch)
        first_pitch = res_pitch.scalar_one_or_none()
        if first_pitch:
            pitch_id = first_pitch.id
            pitch_name = first_pitch.name

    # 3. Compute Date Range (7 days)
    if not start_date:
        start_date = datetime.now(timezone.utc).date()
    end_date = start_date + timedelta(days=7)

    start_dt = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=timezone.utc)
    end_dt = datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=timezone.utc)

    # 4. Fetch Slots
    stmt_slots = (
        select(Slot)
        .where(
            Slot.turf_id == turf_id,
            Slot.start_time >= start_dt,
            Slot.start_time <= end_dt,
        )
    )
    if pitch_id:
        stmt_slots = stmt_slots.where(Slot.pitch_id == pitch_id)

    res_slots = await session.execute(stmt_slots)
    slots = res_slots.scalars().all()

    # 5. Build Slot Status Matrix
    slot_matrix: Dict[Tuple[int, int], str] = {}
    for slot in slots:
        day_offset = (slot.start_time.date() - start_date).days
        hour = slot.start_time.hour
        if 0 <= day_offset < 7 and 6 <= hour <= 24:
            slot_matrix[(day_offset, hour)] = slot.status

    cache_key = f"{turf_id}:{pitch_id}:{start_date.isoformat()}"

    # 6. Render PIL Grid
    buffer, elapsed_ms = PILScheduleGridRenderer.render_7day_grid(
        turf_name=turf.name,
        pitch_name=pitch_name,
        start_date=start_date,
        slot_status_matrix=slot_matrix,
        standard_rate=float(turf.hourly_rate_standard),
        prime_rate=float(turf.hourly_rate_prime),
        cache_key=cache_key,
    )

    return Response(
        content=buffer.getvalue(),
        media_type="image/png",
        headers={
            "X-Render-Time-Ms": f"{elapsed_ms:.2f}",
            "Cache-Control": "public, max-age=60",
        },
    )
