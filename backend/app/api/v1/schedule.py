"""PitchBox Schedule & Availability Grid API Endpoints.

Serves:
1. Cinema-style 800x600 PNG 7-day schedule images generated dynamically via PIL in < 30ms.
2. Single-day 800x1000 PNG mobile-optimized timeline schedule cards with zero glyph errors (no □).
3. Read-only public slot availability feed for the player booking portal.
"""
import uuid
import logging
from datetime import date, datetime, timezone, timedelta
from typing import Optional, Dict, Tuple, List, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import verify_match_pass_signature, mask_phone_number
from backend.app.models.booking import Booking
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.services.pil_grid import (
    IST,
    PILScheduleGridRenderer,
    build_day_slot_status_ist,
    build_week_slot_matrix_ist,
    to_ist,
)
from backend.app.services.whatsapp_deck import GROUND_CATALOG, GroundId

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Schedule Grid & Public Availability"])

_NO_CACHE_HEADER = "no-store, no-cache, must-revalidate, max-age=0"

_INACTIVE_PASS_STATUSES = frozenset({
    "CANCELLED",
    "FORFEITED",
    "NO_SHOW",
    "NO_SHOW_RELEASED",
})


class PublicSlotItem(BaseModel):
    slot_id: str
    pitch_type: str
    date: str          # YYYY-MM-DD
    start_time: str    # ISO
    end_time: str      # ISO
    status: Literal["AVAILABLE", "BOOKED", "HELD", "BLOCKED"]
    hourly_rate: float
    is_cross_midnight: bool


def map_to_public_status(raw_status: str) -> Literal["AVAILABLE", "BOOKED", "HELD", "BLOCKED"]:
    """Maps internal slot states to strictly one of 4 public-safe statuses."""
    normalized = (raw_status or "").upper()
    if normalized in ("AVAILABLE", "HELD", "BLOCKED"):
        return normalized  # type: ignore[return-value]
    return "BOOKED"


def _first_not_none(obj: object, *attrs: str):
    """Returns the first non-None attribute value from obj across candidate attribute names."""
    if obj is None:
        return None
    for attr in attrs:
        val = getattr(obj, attr, None)
        if val is not None:
            return val
    return None


@router.get("/public/availability", response_model=List[PublicSlotItem])
async def get_public_availability(
    turf_id: str = Query(..., description="Turf UUID"),
    days: int = Query(7, ge=1, description="Number of days to fetch (capped at 7)"),
    session: AsyncSession = Depends(get_db),
) -> List[PublicSlotItem]:
    """Returns a public-safe slot summary (no captain names, phones, or booking refs)."""
    effective_days = min(max(days, 1), 7)

    try:
        turf_uuid = uuid.UUID(turf_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid turf_id UUID format")

    turf = await session.get(Turf, turf_uuid)
    default_rate = float(turf.hourly_rate_standard) if turf and turf.hourly_rate_standard else 1200.0

    # Map pitch_id -> pitch name / sport type
    stmt_pitches = select(Pitch).where(Pitch.turf_id == turf_uuid)
    res_pitches = await session.execute(stmt_pitches)
    pitches = res_pitches.scalars().all()
    pitch_map: Dict[uuid.UUID, str] = {}
    for p in pitches:
        pitch_map[p.id] = getattr(p, "pitch_type", None) or getattr(p, "name", "7s Football")

    now_utc = datetime.now(timezone.utc)
    start_date = now_utc.date()
    end_date = start_date + timedelta(days=effective_days)

    start_dt = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=timezone.utc)
    end_dt = datetime(end_date.year, end_date.month, end_date.day, 0, 0, 0, tzinfo=timezone.utc)

    stmt_slots = (
        select(Slot)
        .where(
            Slot.turf_id == turf_uuid,
            Slot.start_time >= start_dt,
            Slot.start_time < end_dt,
        )
        .order_by(Slot.start_time.asc())
    )
    res_slots = await session.execute(stmt_slots)
    slots = res_slots.scalars().all()

    public_items: List[PublicSlotItem] = []
    for s in slots:
        slot_start: datetime = s.start_time
        slot_end: datetime = getattr(s, "end_time", None) or (slot_start + timedelta(hours=1))
        slot_date_str = slot_start.date().isoformat()
        if (slot_start.date() - start_date).days >= effective_days:
            continue

        pitch_label = (
            getattr(s, "pitch_type", None)
            or pitch_map.get(getattr(s, "pitch_id", None), "7s Football")
        )
        rate = float(getattr(s, "hourly_rate", None) or getattr(s, "price", None) or default_rate)
        is_cross_midnight = slot_end.date() > slot_start.date() or (0 <= slot_start.hour < 4)

        public_items.append(
            PublicSlotItem(
                slot_id=str(s.id),
                pitch_type=str(pitch_label),
                date=slot_date_str,
                start_time=slot_start.isoformat(),
                end_time=slot_end.isoformat(),
                status=map_to_public_status(str(s.status)),
                hourly_rate=rate,
                is_cross_midnight=is_cross_midnight,
            )
        )

    return public_items


@router.get("/schedule/day-card/{turf_id}", response_class=Response)
@router.get("/schedule/day/{turf_id}", response_class=Response)
async def get_day_timeline_card_image(
    turf_id: uuid.UUID,
    ground_id: Optional[str] = Query("FULL_7S", description="Ground identifier (MCGA_5S, MCGB_5S, FULL_7S, MCGC_CRICKET)"),
    target_date: Optional[date] = Query(None, alias="date", description="Target calendar date (YYYY-MM-DD)"),
    session: AsyncSession = Depends(get_db),
):
    """Generates and returns an 800x1000 PNG single-day visual timeline card for mobile screens in < 30ms."""
    turf = await session.get(Turf, turf_id)
    turf_name = turf.name if turf else "GreenPlay Arena"

    gid = ground_id or GroundId.FULL_7S.value
    ground_info = GROUND_CATALOG.get(gid, GROUND_CATALOG[GroundId.FULL_7S.value])
    ground_name = ground_info["title"]
    rate = float(ground_info["hourly_rate"])

    match_d = target_date or datetime.now(IST).date()

    # Query existing slots for this IST day (00:00 IST on match_d through 04:00 IST next morning)
    day_start_ist = datetime(match_d.year, match_d.month, match_d.day, 0, 0, 0, tzinfo=IST)
    day_end_ist = day_start_ist + timedelta(days=1, hours=4)
    start_dt = day_start_ist.astimezone(timezone.utc)
    end_dt = day_end_ist.astimezone(timezone.utc)

    stmt_slots = (
        select(Slot)
        .where(
            Slot.turf_id == turf_id,
            Slot.end_time > start_dt,
            Slot.start_time < end_dt,
        )
    )
    res_slots = await session.execute(stmt_slots)
    db_slots = res_slots.scalars().all()

    slot_status_dict: Dict[str, str] = build_day_slot_status_ist(db_slots, match_d)

    from backend.app.services.tenant_config import get_turf_advance_per_hour
    adv_per_hour = await get_turf_advance_per_hour(session, turf_id)

    buffer, elapsed_ms = await run_in_threadpool(
        PILScheduleGridRenderer.render_day_timeline_card,
        venue_name=turf_name,
        ground_name=ground_name,
        match_date=match_d,
        slot_status_dict=slot_status_dict,
        hourly_rate=rate,
        advance_rate=adv_per_hour,
        cache_key=None,
    )

    return Response(
        content=buffer.getvalue(),
        media_type="image/png",
        headers={
            "X-Render-Time-Ms": f"{elapsed_ms:.2f}",
            "Cache-Control": _NO_CACHE_HEADER,
        },
    )


@router.get("/schedule/grid-image/{turf_id}", response_class=Response)
@router.get("/schedule/grid/{turf_id}", response_class=Response)
@router.get("/schedule/{turf_id}", response_class=Response)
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

    # 3. Compute Date Range (7 days in IST converted to UTC for DB query)
    if not start_date:
        start_date = datetime.now(IST).date()

    week_start_ist = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=IST)
    week_end_ist = week_start_ist + timedelta(days=7, hours=4)
    start_dt = week_start_ist.astimezone(timezone.utc)
    end_dt = week_end_ist.astimezone(timezone.utc)

    # 4. Fetch Slots
    stmt_slots = (
        select(Slot)
        .where(
            Slot.turf_id == turf_id,
            Slot.end_time > start_dt,
            Slot.start_time < end_dt,
        )
    )
    if pitch_id:
        stmt_slots = stmt_slots.where(Slot.pitch_id == pitch_id)

    res_slots = await session.execute(stmt_slots)
    slots = res_slots.scalars().all()

    # 5. Build IST Slot Status Matrix (expanding multi-hour slots across every covered hour)
    slot_matrix: Dict[Tuple[int, int], str] = build_week_slot_matrix_ist(slots, start_date)

    # 6. Render PIL Grid (no stale cache so live updates & IST timestamp render fresh)
    buffer, elapsed_ms = await run_in_threadpool(
        PILScheduleGridRenderer.render_7day_grid,
        turf_name=turf.name,
        pitch_name=pitch_name,
        start_date=start_date,
        slot_status_matrix=slot_matrix,
        standard_rate=float(turf.hourly_rate_standard),
        prime_rate=float(turf.hourly_rate_prime),
        cache_key=None,
    )

    return Response(
        content=buffer.getvalue(),
        media_type="image/png",
        headers={
            "X-Render-Time-Ms": f"{elapsed_ms:.2f}",
            "Cache-Control": _NO_CACHE_HEADER,
        },
    )


@router.get("/schedule/match-pass/{booking_ref_or_id}", response_class=Response)
@router.get("/schedule/match-pass", response_class=Response)
async def get_match_pass_image(
    booking_ref_or_id: Optional[str] = None,
    booking_ref: Optional[str] = Query(None),
    sig: Optional[str] = Query(None, description="HMAC-SHA256 signature for booking_ref"),
    session: AsyncSession = Depends(get_db),
):
    """Generates and returns an 800x900 PNG shareable Match Pass graphic with QR verification block in < 30ms.
    Protected by an HMAC-SHA256 ?sig= query signature over booking_ref, derived strictly from PostgreSQL,
    and masks captain phone PII.
    """
    ref_lookup = booking_ref_or_id or booking_ref
    if not ref_lookup:
        raise HTTPException(status_code=400, detail="booking_ref is required")
    clean_ref = ref_lookup.replace("#", "").strip()

    if not verify_match_pass_signature(clean_ref, sig, settings.SECRET_KEY):
        raise HTTPException(status_code=403, detail="Invalid or missing match-pass signature")

    # Strictly load Booking from PostgreSQL by booking_ref, #booking_ref, or UUID
    lookup_conditions = [
        Booking.booking_ref == clean_ref,
        Booking.booking_ref == f"#{clean_ref}",
    ]
    try:
        booking_uuid = uuid.UUID(clean_ref)
        lookup_conditions.append(Booking.id == booking_uuid)
    except ValueError:
        pass

    stmt_booking = select(Booking).where(or_(*lookup_conditions)).limit(1)
    res_booking = await session.execute(stmt_booking)
    booking = res_booking.scalar_one_or_none()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    raw_checkin_status = booking.checkin_status
    normalized_checkin_status = (
        str(raw_checkin_status.value)
        if hasattr(raw_checkin_status, "value")
        else str(raw_checkin_status or "")
    ).upper()
    if normalized_checkin_status in _INACTIVE_PASS_STATUSES:
        raise HTTPException(status_code=404, detail="Booking is no longer active")

    # Load associated Slot, Pitch, and Turf strictly from PostgreSQL
    slot: Optional[Slot] = None
    slot_id = getattr(booking, "slot_id", None)
    if slot_id:
        slot = await session.get(Slot, slot_id)
    elif hasattr(Slot, "booking_id"):
        res_slot = await session.execute(
            select(Slot).where(Slot.booking_id == booking.id).limit(1)
        )
        slot = res_slot.scalar_one_or_none()

    pitch: Optional[Pitch] = None
    pitch_id = getattr(booking, "pitch_id", None) or (getattr(slot, "pitch_id", None) if slot else None)
    if pitch_id:
        pitch = await session.get(Pitch, pitch_id)

    turf: Optional[Turf] = None
    turf_id = (
        getattr(booking, "turf_id", None)
        or (getattr(slot, "turf_id", None) if slot else None)
        or (getattr(pitch, "turf_id", None) if pitch else None)
    )
    if turf_id:
        turf = await session.get(Turf, turf_id)

    db_booking_ref = (getattr(booking, "booking_ref", None) or clean_ref).replace("#", "").strip()

    v_name = (turf.name if turf and turf.name else None) or "GreenPlay Sports Arena"
    g_name = (
        (pitch.name if pitch and getattr(pitch, "name", None) else None)
        or (getattr(pitch, "pitch_type", None) if pitch else None)
        or (getattr(slot, "pitch_type", None) if slot else None)
        or getattr(booking, "pitch_type", None)
        or "Main Court"
    )

    slot_start = getattr(slot, "start_time", None) if slot else getattr(booking, "start_time", None)
    slot_end = getattr(slot, "end_time", None) if slot else getattr(booking, "end_time", None)
    if isinstance(slot_start, datetime):
        slot_start_ist = to_ist(slot_start)
        m_date = slot_start_ist.strftime("%a, %d %b %Y")
        s_time = slot_start_ist.strftime("%I:%M %p")
        if isinstance(slot_end, datetime):
            e_time = to_ist(slot_end).strftime("%I:%M %p")
        else:
            e_time = (slot_start_ist + timedelta(hours=1)).strftime("%I:%M %p")
    else:
        raw_date = getattr(booking, "match_date", None) or getattr(booking, "date", None)
        if isinstance(raw_date, datetime):
            m_date = to_ist(raw_date).strftime("%a, %d %b %Y")
        elif isinstance(raw_date, date):
            m_date = raw_date.strftime("%a, %d %b %Y")
        else:
            m_date = str(raw_date) if raw_date else datetime.now(IST).strftime("%a, %d %b %Y")
        s_time = str(slot_start) if slot_start else "00:00"
        e_time = str(slot_end) if slot_end else "01:00"

    capt_name = (
        getattr(booking, "customer_name", None)
        or getattr(booking, "captain_name", None)
        or getattr(booking, "player_name", None)
        or "Captain"
    )
    raw_phone = (
        getattr(booking, "customer_phone", None)
        or getattr(booking, "captain_phone", None)
        or getattr(booking, "player_phone", None)
        or getattr(booking, "phone", None)
        or ""
    )
    capt_phone = mask_phone_number(str(raw_phone))

    raw_total = _first_not_none(booking, "total_amount", "total_fee", "amount")
    if raw_total is None:
        raw_total = _first_not_none(slot, "hourly_rate", "price")
    if raw_total is None:
        raw_total = _first_not_none(turf, "hourly_rate_standard")
    tot_fee = float(raw_total) if raw_total is not None else 0.0

    raw_paid = _first_not_none(
        booking,
        "advance_paid",
        "paid_amount",
        "amount_paid",
        "deposit_paid",
        "paid_online",
    )
    paid_online = float(raw_paid) if raw_paid is not None else 0.0

    raw_due = _first_not_none(
        booking,
        "balance_due",
        "due_balance",
        "remaining_balance",
        "balance_amount",
    )
    bal_due = float(raw_due) if raw_due is not None else max(0.0, tot_fee - paid_online)

    txn_ref = (
        getattr(booking, "razorpay_payment_id", None)
        or getattr(booking, "payment_reference", None)
        or getattr(booking, "txn_ref", None)
        or getattr(booking, "upi_ref", None)
        or getattr(booking, "transaction_id", None)
        or f"PBX{db_booking_ref}"
    )

    buffer, elapsed_ms = await run_in_threadpool(
        PILScheduleGridRenderer.generate_match_pass_image,
        venue_name=str(v_name),
        booking_ref=db_booking_ref,
        ground_name=str(g_name),
        match_date=m_date,
        start_time=s_time,
        end_time=e_time,
        captain_name=str(capt_name),
        captain_phone=capt_phone,
        total_fee=tot_fee,
        paid_online=paid_online,
        balance_due=bal_due,
        txn_ref=str(txn_ref),
    )

    return Response(
        content=buffer.getvalue(),
        media_type="image/png",
        headers={
            "X-Render-Time-Ms": f"{elapsed_ms:.2f}",
            "Cache-Control": _NO_CACHE_HEADER,
        },
    )
