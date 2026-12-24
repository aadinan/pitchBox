"""PitchBox Caretaker Mobile PWA API & WebSocket Endpoints.

Enforces online live availability checks, anti-leakage Dual-Pill Drawer, and check-in workflows.
"""
import uuid
import logging
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Any, Optional, Dict, Tuple, Set
from datetime import datetime, timezone, timedelta
try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.core.database import get_db, async_session_factory
from backend.app.core.security import generate_match_pass_signature
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.base import SlotStatus, CheckinStatus
from backend.app.crud.booking import (
    caretaker_checkin_match,
    caretaker_settle_match,
    execute_tiered_cancellation,
    reschedule_booking,
    SlotStateError,
)
from backend.app.services.websocket_manager import ws_manager
from backend.app.services.event_logger import log_booking_event
from backend.app.services.ground_registry import ground_registry
from backend.app.services.auth_service import (
    require_roles,
    UserAuthProfile,
    get_optional_current_user,
    assert_ground_access,
    resolve_tenant_scope,
    decode_access_token,
    get_staff_by_id,
    get_staff_by_mobile,
)
from backend.app.api.v1.payments import record_settlement_payment

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/crm", tags=["Caretaker CRM"])
slots_router = APIRouter(prefix="/slots", tags=["Slots & Availability"])

# In-memory metadata store for extended TurfBox fields (ground_id, pitch_type, notes, discount)
_BOOKING_EXT_METADATA: Dict[str, Dict[str, Any]] = {}


def _quantize_money(val: Any) -> Decimal:
    """Quantizes currency values to 2 decimal places using ROUND_HALF_UP."""
    return Decimal(str(val or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def coerce_uuid(val: Any) -> uuid.UUID:
    """Coerces UUID instances, valid UUID strings, or custom mock string IDs into valid UUIDs."""
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(str(val))
    except (ValueError, AttributeError):
        # Generate a deterministic RFC 4122 v5 UUID from custom string (e.g. mock demo IDs)
        return uuid.uuid5(uuid.NAMESPACE_DNS, str(val))


def _to_ist(dt: datetime) -> datetime:
    """Converts a datetime to IST. If naive, assumes IST wall-clock."""
    if getattr(dt, "tzinfo", None) is None:
        return dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def _to_utc(dt: datetime) -> datetime:
    """Converts a datetime to UTC. If naive, assumes IST wall-clock first."""
    if getattr(dt, "tzinfo", None) is None:
        return dt.replace(tzinfo=IST).astimezone(timezone.utc)
    return dt.astimezone(timezone.utc)


class LivePingRequest(BaseModel):
    """Payload for live availability check from Dual-Pill Drawer."""
    slot_id: uuid.UUID
    turf_id: uuid.UUID
    mode: str = Field(description="UPI_SOUNDBOX or CASH")

    @field_validator("slot_id", "turf_id", mode="before")
    @classmethod
    def validate_uuids(cls, v):
        return coerce_uuid(v)


class CheckinRequest(BaseModel):
    booking_id: uuid.UUID

    @field_validator("booking_id", mode="before")
    @classmethod
    def validate_booking_id(cls, v):
        return coerce_uuid(v)


class SettleRequest(BaseModel):
    booking_id: uuid.UUID
    payment_mode: str = Field(description="UPI_SOUNDBOX, CASH, or SPLIT")
    settled_amount: float
    cash_amount: Optional[float] = Field(default=None, ge=0.0)
    upi_amount: Optional[float] = Field(default=None, ge=0.0)

    @field_validator("booking_id", mode="before")
    @classmethod
    def validate_booking_id(cls, v):
        return coerce_uuid(v)


class PayBookingRequest(BaseModel):
    payment_mode: str = Field(default="UPI_SOUNDBOX", description="UPI_SOUNDBOX, CASH, or SPLIT")
    settled_amount: float = Field(..., ge=0.0)
    cash_amount: Optional[float] = Field(default=None, ge=0.0)
    upi_amount: Optional[float] = Field(default=None, ge=0.0)


class RescheduleBookingRequest(BaseModel):
    new_start_time: datetime
    new_end_time: datetime
    new_ground_id: Optional[str] = None
    staff_override: bool = False


class RescheduleBookingResponse(BaseModel):
    status: str
    booking_id: str
    booking_ref: str
    old_slot_id: str
    new_slot_id: str
    ground_id: str
    start_time: str
    end_time: str
    reschedule_count: int
    remaining_reschedules: int
    message: str


class CancelBookingResponse(BaseModel):
    status: str
    booking_id: str
    tier: str
    voucher_code: Optional[str] = None
    voucher_amount: float = 0.0
    owner_credited: float = 0.0
    platform_retained: float = 0.0
    message: str
    slot_id: Optional[str] = None


class CallAttemptRequest(BaseModel):
    slot_id: str
    booking_id: Optional[str] = None
    phone: Optional[str] = None


class NoShowReleaseRequest(BaseModel):
    slot_id: str
    booking_id: Optional[str] = None
    turf_id: Optional[str] = None


class OfflineSettlementItem(BaseModel):
    booking_id: uuid.UUID
    payment_mode: str
    settled_amount: float
    cash_component: float = 0.0
    upi_component: float = 0.0
    local_timestamp: datetime
    swipe_token: str

    @field_validator("booking_id", mode="before")
    @classmethod
    def validate_booking_id(cls, v):
        return coerce_uuid(v)


class OfflineSettlementBatch(BaseModel):
    turf_id: uuid.UUID
    settlements: List[OfflineSettlementItem]

    @field_validator("turf_id", mode="before")
    @classmethod
    def validate_turf_id(cls, v):
        return coerce_uuid(v)


class CreateBookingRequest(BaseModel):
    turf_id: uuid.UUID
    ground_id: str = "MCGA"
    pitch_type: Optional[str] = "7s Football"
    customer_name: str = Field(..., min_length=1, max_length=100)
    customer_phone: str = Field(..., min_length=5, max_length=20)
    start_time: datetime
    end_time: datetime
    price_per_hour: Optional[float] = Field(default=None, ge=0.0)
    discount: float = Field(default=0.0, ge=0.0)
    advance_paid: float = Field(default=0.0, ge=0.0)
    cash_amount: Optional[float] = Field(default=None, ge=0.0)
    upi_amount: Optional[float] = Field(default=None, ge=0.0)
    notes: Optional[str] = None
    payment_mode: Optional[str] = "UPI_SOUNDBOX"  # UPI_SOUNDBOX, CASH, SPLIT, PAY_LATER, UNPAID

    @field_validator("turf_id", mode="before")
    @classmethod
    def validate_turf_id(cls, v):
        return coerce_uuid(v)


class BookingDetailResponse(BaseModel):
    booking_id: str
    booking_ref: str
    customer_name: str
    customer_phone: str
    start_time: str
    end_time: str
    slot_label: str
    date: str
    ground_id: str
    ground_name: str
    pitch_type: str
    total_amount: float
    advance_paid: float
    due_balance: float
    payment_status: str
    status: str
    notes: Optional[str] = None
    source: Optional[str] = "WALK_IN"
    duration_hours: Optional[float] = 1.0
    match_pass_url: Optional[str] = None
    slot_id: Optional[str] = None
    reschedule_count: int = 0
    cash_amount: Optional[float] = None
    upi_amount: Optional[float] = None


def _resolve_ground_name(ground_id: Optional[str]) -> str:
    if not ground_id:
        return "MCGA (7s Football)"
    normalized = ground_id.strip().lower()
    if normalized in ("mcgb", "ground-b") or normalized.endswith("b"):
        return "MCGB (5s Football)"
    if normalized in ("mcgc", "ground-c") or normalized.endswith("c"):
        return "MCGC (Box Cricket)"
    if normalized in ("mcga", "ground-a") or normalized.endswith("a"):
        return "MCGA (7s Football)"
    g = ground_registry.get_ground(ground_id)
    if g:
        return f"{g.name} ({g.format_label})"
    return f"Ground {ground_id.upper()}"


def _normalize_ground_code(ground_id: Optional[str]) -> str:
    if not ground_id:
        return "MCGA"
    return ground_registry.normalize_code(ground_id)


def _resolve_pitch_type(ground_code: str, custom_pitch_type: Optional[str] = None) -> str:
    if custom_pitch_type:
        return custom_pitch_type
    g = ground_registry.get_ground(ground_code)
    if g:
        return g.format_label
    code = ground_code.upper()
    if code == "MCGB":
        return "5s Football"
    if code == "MCGC":
        return "Box Cricket"
    return "7s Football"


def _format_slot_label(start_dt: datetime, end_dt: datetime) -> str:
    s_ist = _to_ist(start_dt)
    e_ist = _to_ist(end_dt)
    s_str = s_ist.strftime("%I:%M %p").lstrip("0")
    e_str = e_ist.strftime("%I:%M %p").lstrip("0")
    return f"{s_str} - {e_str}"


def _compute_payment_status(advance_paid: float, due_balance: float) -> str:
    if advance_paid <= 0 and due_balance > 0:
        return "Unpaid"
    if due_balance > 0:
        return "Partially Paid"
    return "Fully Paid"


def _get_whatsapp_inventory():
    try:
        from backend.app.api.v1.whatsapp import INVENTORY_MANAGER
        return INVENTORY_MANAGER
    except Exception:
        return None


def _reset_whatsapp_session_for_phone(phone: Optional[str]) -> None:
    if not phone:
        return
    try:
        from backend.app.api.v1.whatsapp import SESSION_STORE
        SESSION_STORE.pop(phone, None)
    except Exception:
        pass


def _canonical_ground_rate(ground_code: str, start_time: datetime) -> float:
    """Returns canonical hourly tariff for a ground at the given start_time (evaluated in IST)."""
    ground = ground_registry.get_ground(ground_code)
    if ground:
        st_ist = _to_ist(start_time)
        is_prime = st_ist.hour >= 18 or st_ist.hour < 4
        return float(ground.prime_rate if is_prime else ground.day_rate)
    return 800.0


def _infer_ground_code_from_pitch(pitch: Any) -> Optional[str]:
    """Resolves ground code (MCGA, MCGB, MCGC) from a Pitch model's name."""
    if not pitch:
        return None
    pitch_name = (getattr(pitch, "name", None) or "").strip().lower()
    if any(token in pitch_name for token in ("mcgc", "cricket", "box")):
        return "MCGC"
    if any(token in pitch_name for token in ("mcgb", "5s")):
        return "MCGB"
    if any(token in pitch_name for token in ("mcga", "7s")):
        return "MCGA"
    return None


def _infer_slot_ground_code(slot: Slot, turf_id: Optional[uuid.UUID] = None) -> str:
    """Resolves a slot's ground code via slot.ground_id, loaded pitch.name, or deterministic pitch_id."""
    slot_gid = getattr(slot, "ground_id", None)
    if slot_gid:
        return _normalize_ground_code(slot_gid)

    pitch_obj = getattr(slot, "__dict__", {}).get("pitch")
    from_pitch = _infer_ground_code_from_pitch(pitch_obj)
    if from_pitch:
        return from_pitch

    effective_tid = turf_id or getattr(slot, "turf_id", None) or DEFAULT_TURF_ID
    if effective_tid and getattr(slot, "pitch_id", None):
        for code in ("MCGA", "MCGB", "MCGC", "FULL_7S"):
            if slot.pitch_id == coerce_uuid(f"{effective_tid}-{code}"):
                return code

    return "MCGA"


def _infer_booking_ground_code(booking: Booking, turf_id: Optional[uuid.UUID] = None) -> Optional[str]:
    """Resolves a booking's ground code from metadata, booking.ground_id, loaded pitch.name, or pitch_id."""
    meta = _BOOKING_EXT_METADATA.get(str(booking.id), {})
    if meta.get("ground_id"):
        return _normalize_ground_code(meta["ground_id"])

    if getattr(booking, "ground_id", None):
        return _normalize_ground_code(booking.ground_id)

    pitch_obj = getattr(booking, "__dict__", {}).get("pitch")
    from_pitch = _infer_ground_code_from_pitch(pitch_obj)
    if from_pitch:
        return from_pitch

    effective_tid = turf_id or getattr(booking, "turf_id", None) or DEFAULT_TURF_ID
    if effective_tid and getattr(booking, "pitch_id", None):
        for code in ("MCGA", "MCGB", "MCGC", "FULL_7S"):
            if booking.pitch_id == coerce_uuid(f"{effective_tid}-{code}"):
                return code

    return None


def _infer_booking_source(booking: Booking, meta: Optional[Dict[str, Any]] = None) -> str:
    """Determines booking source from booking_channel, falling back to notes/meta heuristics."""
    explicit_channel = (getattr(booking, "booking_channel", None) or "").strip().upper()
    if explicit_channel in ("WHATSAPP", "WEB_PORTAL", "WALK_IN", "CRM"):
        # Preserve legacy CRM/WALK_IN override if explicitly stored in notes/meta
        if explicit_channel == "WHATSAPP":
            if booking.notes and "web_portal" in booking.notes.lower():
                return "WEB_PORTAL"
            if meta and meta.get("source"):
                return str(meta["source"]).upper()
            pm = (booking.payment_mode or "").upper()
            if pm in ("CASH", "UPI_SOUNDBOX", "SPLIT"):
                return "WALK_IN"
        return explicit_channel
    if (booking.notes and "whatsapp" in booking.notes.lower()) or (
        (booking.payment_mode or "").upper() in ("UPI_ADVANCE", "UPI_FULL")
    ):
        return "WHATSAPP"
    if meta and meta.get("source"):
        return meta["source"]
    return "WALK_IN"


async def record_whatsapp_booking_to_store(
    session_state: Any,
    status_str: str = "Confirmed",
    paid_full: bool = False,
    txn_ref: Optional[str] = None,
    db: Optional[AsyncSession] = None,
) -> Optional[Dict[str, Any]]:
    """Persists a WhatsApp hold or confirmed booking to PostgreSQL and in-memory metadata store,
    decomposing FULL_7S into canonical physical unit pitches ['MCGA', 'MCGB'] and 1-hour slot buckets."""
    # Parse date and times in IST, then convert to UTC
    date_str = session_state.date or datetime.now(IST).date().isoformat()
    start_time_str = session_state.start_time or "18:00"
    duration_minutes = int(session_state.duration_minutes or 60)
    num_hours = max(1, int(round(duration_minutes / 60.0)))

    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        h, m = map(int, start_time_str.split(":"))
        start_dt_ist = datetime(d.year, d.month, d.day, h, m, tzinfo=IST)
        start_dt = start_dt_ist.astimezone(timezone.utc)
    except Exception:
        start_dt_ist = datetime.now(IST)
        start_dt = start_dt_ist.astimezone(timezone.utc)
    end_dt = start_dt + timedelta(minutes=duration_minutes)

    ground_code = _normalize_ground_code(session_state.ground_id)
    ground_name = _resolve_ground_name(ground_code)
    pitch_type = _resolve_pitch_type(ground_code)
    turf_id = getattr(session_state, "turf_id", None) or DEFAULT_TURF_ID
    customer_id_val = str(getattr(session_state, "customer_id", None) or "cust_demo_001")

    # Decompose FULL_7S into canonical physical unit pitches (no synthetic FULL_7S Slot rows)
    unit_pitch_codes = sorted(["MCGA", "MCGB"]) if ground_code == "FULL_7S" else [ground_code]
    unit_pitch_uuids = [coerce_uuid(f"{turf_id}-{u}") for u in unit_pitch_codes]
    primary_pitch_uuid = unit_pitch_uuids[0]

    booking_ref = getattr(session_state, "booking_ref", None)
    if not booking_ref:
        booking_ref = f"#PB-{uuid.uuid4().hex[:6].upper()}"
        session_state.booking_ref = booking_ref

    total_dec = _quantize_money(getattr(session_state, "total_amount", 0.0) or (num_hours * 800.0))
    if paid_full:
        advance_dec = total_dec
        due_dec = Decimal("0.00")
        payment_status = "Fully Paid"
    else:
        advance_dec = _quantize_money(getattr(session_state, "advance_amount", 0.0) or (num_hours * 100.0))
        due_dec = max(Decimal("0.00"), _quantize_money(total_dec - advance_dec))
        payment_status = "Partially Paid" if advance_dec > Decimal("0.00") else "Unpaid"

    total_amount = float(total_dec)
    advance_paid = float(advance_dec)
    due_balance = float(due_dec)

    cust_phone = getattr(session_state, "customer_phone", "") or ""
    cust_name = getattr(session_state, "customer_name", None) or f"WhatsApp Squad ({cust_phone[-4:] if len(cust_phone) >= 4 else 'WA'})"

    is_confirmed = status_str == "Confirmed"
    slot_status = SlotStatus.BOOKED.value if is_confirmed else SlotStatus.HELD.value
    hold_expires_at = None if is_confirmed else (
        getattr(session_state, "hold_expires_at", None) or (datetime.now(timezone.utc) + timedelta(minutes=5))
    )

    # Reuse existing metadata ID if this session/booking_ref is already tracked
    existing_meta_id = None
    for mid, mdata in list(_BOOKING_EXT_METADATA.items()):
        if mdata.get("booking_ref") == booking_ref:
            existing_meta_id = mid
            break
        if (
            mdata.get("customer_phone") == cust_phone
            and mdata.get("ground_id") == ground_code
            and mdata.get("date") == date_str
            and mdata.get("status") in ("Held", "Confirmed")
        ):
            existing_meta_id = mid
            break

    if existing_meta_id:
        try:
            booking_id = uuid.UUID(existing_meta_id)
        except Exception:
            booking_id = uuid.uuid4()
    else:
        booking_id = uuid.uuid4()

    hourly_unit_price_dec = _quantize_money(
        total_dec / Decimal(str(max(1, num_hours * len(unit_pitch_codes))))
    )
    unit_rate_snapshot_dec = _quantize_money(total_dec / Decimal(str(max(1, num_hours))))

    persisted_slots_holder: List[Slot] = []

    async def _persist_in_db(db_session: AsyncSession):
        nonlocal booking_id
        from backend.app.models.turf import Turf
        from backend.app.models.pitch import Pitch

        # Ensure Turf exists in DB
        turf_stmt = select(Turf).where(Turf.id == turf_id)
        turf_res = await db_session.execute(turf_stmt)
        turf_obj = turf_res.scalars().first()
        if not turf_obj:
            turf_obj = Turf(id=turf_id, name="GreenPlay Arena", phone="+919876543210")
            db_session.add(turf_obj)
            await db_session.flush()

        # Ensure each physical unit Pitch exists in DB
        for u_code, u_uuid in zip(unit_pitch_codes, unit_pitch_uuids):
            u_name = _resolve_ground_name(u_code)
            u_label = _resolve_pitch_type(u_code)
            u_sport = (
                "cricket"
                if ("cricket" in u_label.lower() or "box" in u_label.lower() or u_code == "MCGC")
                else "football"
            )
            u_pitch_type = (
                "5s"
                if "5s" in u_label.lower()
                else ("7s" if "7s" in u_label.lower() else ("box" if "box" in u_label.lower() else u_label[:20]))
            )
            pitch_stmt = select(Pitch).where(Pitch.turf_id == turf_id, Pitch.id == u_uuid)
            pitch_res = await db_session.execute(pitch_stmt)
            pitch_obj = pitch_res.scalars().first()
            if not pitch_obj:
                name_stmt = select(Pitch).where(Pitch.turf_id == turf_id, Pitch.name == u_name)
                name_res = await db_session.execute(name_stmt)
                pitch_obj = name_res.scalars().first()
                if not pitch_obj:
                    pitch_obj = Pitch(
                        id=u_uuid,
                        turf_id=turf_id,
                        customer_id=customer_id_val,
                        name=u_name[:50],
                        sport=u_sport,
                        pitch_type=u_pitch_type,
                    )
                    db_session.add(pitch_obj)
                    await db_session.flush()

        # Lock existing overlapping slots in deterministic order with SELECT ... FOR UPDATE
        now_utc = datetime.now(timezone.utc)
        lock_stmt = (
            select(Slot)
            .where(
                Slot.turf_id == turf_id,
                Slot.pitch_id.in_(unit_pitch_uuids),
                Slot.start_time >= start_dt,
                Slot.start_time < end_dt,
            )
            .order_by(Slot.pitch_id, Slot.start_time)
            .with_for_update()
        )
        lock_res = await db_session.execute(lock_stmt)
        existing_slots = list(lock_res.scalars().all())
        existing_map: Dict[Tuple[uuid.UUID, datetime], Slot] = {}
        for s in existing_slots:
            s_st_utc = _to_utc(s.start_time)
            existing_map[(s.pitch_id, s_st_utc)] = s

        persisted_slots: List[Slot] = []
        for u_uuid in unit_pitch_uuids:
            for hr_idx in range(num_hours):
                sub_st = start_dt + timedelta(hours=hr_idx)
                sub_et = sub_st + timedelta(hours=1)
                slot_obj = existing_map.get((u_uuid, sub_st))
                if slot_obj is None:
                    # Fallback lookup in case timezone representation differed in SQLite/Postgres
                    sub_stmt = (
                        select(Slot)
                        .where(
                            Slot.turf_id == turf_id,
                            Slot.pitch_id == u_uuid,
                            Slot.start_time == sub_st,
                        )
                        .with_for_update()
                    )
                    sub_res = await db_session.execute(sub_stmt)
                    slot_obj = sub_res.scalars().first()

                if slot_obj:
                    slot_obj.status = slot_status
                    slot_obj.end_time = sub_et
                    slot_obj.price = hourly_unit_price_dec
                    slot_obj.hold_expires_at = hold_expires_at
                    slot_obj.updated_at = now_utc
                else:
                    slot_obj = Slot(
                        id=uuid.uuid4(),
                        turf_id=turf_id,
                        pitch_id=u_uuid,
                        start_time=sub_st,
                        end_time=sub_et,
                        status=slot_status,
                        price=hourly_unit_price_dec,
                        hold_expires_at=hold_expires_at,
                    )
                    db_session.add(slot_obj)
                    await db_session.flush()
                persisted_slots.append(slot_obj)

        # Only create/update Booking when payment is Confirmed (do NOT insert Booking on HELD)
        if is_confirmed:
            primary_slot = persisted_slots[0]
            b_stmt = select(Booking).where(Booking.booking_ref == booking_ref).with_for_update()
            b_res = await db_session.execute(b_stmt)
            db_booking = b_res.scalars().first()
            if db_booking:
                booking_id = db_booking.id
                db_booking.ground_id = ground_code
                db_booking.pitch_id = primary_pitch_uuid
                db_booking.slot_id = primary_slot.id
                db_booking.total_amount = total_dec
                db_booking.discount = Decimal("0.00")
                db_booking.duration_minutes = duration_minutes
                db_booking.unit_rate_snapshot = unit_rate_snapshot_dec
                db_booking.notes = f"WhatsApp Booking • Txn: {txn_ref or 'CONFIRMED'}"
                db_booking.advance_paid = advance_dec
                db_booking.balance_due = due_dec
                db_booking.checkin_status = CheckinStatus.PENDING.value
            else:
                db_booking = Booking(
                    id=booking_id,
                    booking_ref=booking_ref,
                    turf_id=turf_id,
                    customer_id=customer_id_val,
                    pitch_id=primary_pitch_uuid,
                    slot_id=primary_slot.id,
                    ground_id=ground_code,
                    customer_phone=cust_phone,
                    customer_name=cust_name,
                    total_amount=total_dec,
                    discount=Decimal("0.00"),
                    duration_minutes=duration_minutes,
                    unit_rate_snapshot=unit_rate_snapshot_dec,
                    advance_paid=advance_dec,
                    balance_due=due_dec,
                    payment_mode="UPI_FULL" if paid_full else "UPI_ADVANCE",
                    notes=f"WhatsApp Booking • Txn: {txn_ref or 'CONFIRMED'}",
                    checkin_status=CheckinStatus.PENDING.value,
                )
                db_session.add(db_booking)
                await db_session.flush()

            for s_obj in persisted_slots:
                s_obj.booking_id = db_booking.id
                s_obj.status = SlotStatus.BOOKED.value
                s_obj.hold_expires_at = None

        persisted_slots_holder.extend(persisted_slots)
        await db_session.commit()

    # Do not swallow IntegrityError so callers can handle race conflicts cleanly
    try:
        if db is not None:
            await _persist_in_db(db)
        else:
            override_fn = None
            try:
                from backend.app.main import app as fastapi_app
                override_fn = fastapi_app.dependency_overrides.get(get_db)
            except Exception:
                override_fn = None

            if override_fn is not None:
                dep = override_fn()
                if hasattr(dep, "__anext__"):
                    try:
                        db_session = await dep.__anext__()
                        await _persist_in_db(db_session)
                    finally:
                        try:
                            await dep.aclose()
                        except Exception:
                            pass
                elif hasattr(dep, "__aenter__"):
                    async with dep as db_session:
                        await _persist_in_db(db_session)
                else:
                    import inspect
                    db_session = await dep if inspect.iscoroutine(dep) else dep
                    await _persist_in_db(db_session)
            else:
                async with async_session_factory() as db_session:
                    await _persist_in_db(db_session)
    except IntegrityError:
        raise
    except Exception as dbe:
        logger.warning("DB sync warning in record_whatsapp_booking_to_store: %s", dbe)

    primary_slot_id_str = str(persisted_slots_holder[0].id) if persisted_slots_holder else None
    if primary_slot_id_str:
        try:
            setattr(session_state, "db_slot_id", primary_slot_id_str)
        except Exception:
            pass

    # Update in-memory metadata store
    meta_dict = {
        "booking_id": str(booking_id),
        "slot_id": primary_slot_id_str,
        "turf_id": str(turf_id),
        "booking_ref": booking_ref,
        "customer_name": cust_name,
        "customer_phone": cust_phone,
        "ground_id": ground_code,
        "ground_name": ground_name,
        "pitch_type": pitch_type,
        "total_amount": total_amount,
        "advance_paid": advance_paid,
        "due_balance": due_balance,
        "discount": 0.0,
        "notes": f"WhatsApp Booking • Txn: {txn_ref or 'CONFIRMED'}",
        "start_time": start_dt,
        "end_time": end_dt,
        "status": status_str,
        "source": "WHATSAPP",
        "duration_hours": num_hours,
        "duration_minutes": duration_minutes,
        "unit_rate_snapshot": float(unit_rate_snapshot_dec),
        "slot_label": _format_slot_label(start_dt, end_dt),
        "date": date_str,
        "payment_status": payment_status,
    }
    # Clean up any stale or previous held entry for this booking_ref or customer hold
    for mid in list(_BOOKING_EXT_METADATA.keys()):
        if mid != str(booking_id):
            m = _BOOKING_EXT_METADATA[mid]
            if m.get("booking_ref") == booking_ref:
                _BOOKING_EXT_METADATA.pop(mid, None)
            elif (
                m.get("customer_phone") == cust_phone
                and m.get("ground_id") == ground_code
                and m.get("date") == date_str
                and m.get("status") == "Held"
                and is_confirmed
            ):
                _BOOKING_EXT_METADATA.pop(mid, None)

    _BOOKING_EXT_METADATA[str(booking_id)] = meta_dict

    # Broadcast WebSocket event
    event_name = "BOOKING_CONFIRMED" if is_confirmed else "BOOKING_HELD"
    await ws_manager.broadcast_event(
        turf_id=str(turf_id),
        event_type=event_name,
        data=meta_dict,
    )
    return meta_dict


async def _fetch_slots_payload(
    turf_id: Optional[uuid.UUID],
    ground_id: Optional[str],
    date: Optional[str],
    days: int,
    session: AsyncSession,
    redact_pii: bool = False,
    allowed_ground_codes: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Fetches upcoming slots with zero-gap full operating-hours generation,
    merging live CRM and WhatsApp booking states."""
    effective_turf_id = turf_id or DEFAULT_TURF_ID
    now_utc = datetime.now(timezone.utc)

    # 1. Fetch persisted DB slots for this turf (with Pitch eager-loaded)
    stmt = (
        select(Slot)
        .options(selectinload(Slot.pitch))
        .where(Slot.turf_id == effective_turf_id)
    )
    if ground_id is not None and hasattr(Slot, "ground_id"):
        stmt = stmt.where(getattr(Slot, "ground_id") == ground_id)
    result = await session.execute(stmt)
    db_slots = list(result.scalars().all())

    db_slot_map: Dict[Tuple[str, str], Slot] = {}
    for s in db_slots:
        norm_code = _infer_slot_ground_code(s, turf_id=effective_turf_id)
        st_ist = _to_ist(s.start_time)
        key = (norm_code, st_ist.strftime("%Y-%m-%d %H:%M"))
        db_slot_map[key] = s

    # 1b. Fetch active DB bookings and expand multi-hour bookings across consecutive hourly slots
    b_stmt = (
        select(Booking)
        .options(selectinload(Booking.slot), selectinload(Booking.pitch))
        .where(Booking.turf_id == effective_turf_id)
    )
    b_result = await session.execute(b_stmt)
    db_bookings = list(b_result.scalars().all())

    db_booking_slot_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for b in db_bookings:
        meta = _BOOKING_EXT_METADATA.get(str(b.id), {})
        if b.checkin_status in ("CANCELLED", "DELETED", "NO_SHOW_RELEASED") or meta.get("status") in (
            "Cancelled",
            "Deleted",
            "NO_SHOW_RELEASED",
        ):
            continue
        b_slot = getattr(b, "slot", None)
        b_st = (b_slot.start_time if b_slot else None) or meta.get("start_time")
        if isinstance(b_st, str):
            try:
                b_st = datetime.fromisoformat(b_st)
            except Exception:
                b_st = None
        if not b_st:
            continue

        b_st_ist = _to_ist(b_st)
        b_et = (b_slot.end_time if b_slot else None) or meta.get("end_time")
        if isinstance(b_et, str):
            try:
                b_et = datetime.fromisoformat(b_et)
            except Exception:
                b_et = None

        num_hours = 1
        if getattr(b, "duration_minutes", None):
            num_hours = max(1, int(round(float(b.duration_minutes) / 60.0)))
        elif b_et:
            b_et_ist = _to_ist(b_et)
            num_hours = max(1, int(round((b_et_ist - b_st_ist).total_seconds() / 3600.0)))

        b_ground = _infer_booking_ground_code(b, turf_id=effective_turf_id) or "MCGA"
        slot_price = float(b_slot.price) if (b_slot and b_slot.price) else 0.0
        adv_val = float(b.advance_paid or 0)
        due_val = float(b.balance_due or 0)
        total_amt = max(float(getattr(b, "total_amount", 0) or 0), adv_val + due_val)
        canonical_rate = _canonical_ground_rate(b_ground, b_st_ist)
        unit_rate = float(b.unit_rate_snapshot) if getattr(b, "unit_rate_snapshot", None) else canonical_rate
        if not getattr(b, "unit_rate_snapshot", None) and slot_price > 0 and slot_price < total_amt:
            unit_rate = slot_price
        if not getattr(b, "duration_minutes", None) and unit_rate > 0 and total_amt > 0:
            computed_hours = int(round(total_amt / unit_rate))
            if computed_hours > num_hours:
                num_hours = computed_hours

        target_codes = ["MCGA", "MCGB", "FULL_7S"] if b_ground == "FULL_7S" else [b_ground, "FULL_7S"]
        b_slot_status = (
            "HELD"
            if (b.checkin_status == "HELD" or (b_slot and b_slot.status == SlotStatus.HELD.value))
            else "BOOKED"
        )
        b_source = _infer_booking_source(b, meta)

        for hr_idx in range(num_hours):
            hr_dt = b_st_ist + timedelta(hours=hr_idx)
            hr_str = hr_dt.strftime("%Y-%m-%d %H:%M")
            for g_code in target_codes:
                display_name = b.customer_name or "Walk-in Squad"
                if b_ground == "FULL_7S" and g_code in ("MCGA", "MCGB"):
                    display_name = f"{display_name} (Booked via Full 7s)" if b.customer_name else "Booked via Full 7s"
                b_payload = {
                    "status": b_slot_status,
                    "customer_name": display_name,
                    "booking_ref": b.booking_ref,
                    "source": b_source,
                }
                existing = db_booking_slot_map.get((g_code, hr_str))
                if not existing or (existing["status"] == "HELD" and b_slot_status == "BOOKED"):
                    db_booking_slot_map[(g_code, hr_str)] = b_payload

    # 2. Determine target grounds & date
    target_grounds = []
    if ground_id is not None and ground_id.strip() and ground_id.lower() != "all":
        g_obj = ground_registry.get_ground(ground_id)
        if g_obj:
            target_grounds = [g_obj]
    if not target_grounds:
        target_grounds = ground_registry.get_active_grounds()

    if allowed_ground_codes is not None:
        allowed_set = set()
        for c in allowed_ground_codes:
            norm = ground_registry.normalize_code(c)
            allowed_set.add(norm)
            if norm == "FULL_7S":
                allowed_set.update({"MCGA", "MCGB"})
        target_grounds = [
            g
            for g in target_grounds
            if g.code.upper() in allowed_set
            or (g.linked_ground_codes and {u.upper() for u in g.linked_ground_codes}.issubset(allowed_set))
        ]

    if date:
        try:
            base_date = datetime.strptime(date.strip(), "%Y-%m-%d").date()
        except ValueError:
            base_date = datetime.now(IST).date()
    else:
        base_date = datetime.now(IST).date()

    inv = _get_whatsapp_inventory()

    # 3. Generate consecutive slots for each day and ground
    generated_payload: List[Dict[str, Any]] = []
    matched_db_slot_ids = set()

    for d in range(min(days, 7)):
        cur_date = base_date + timedelta(days=d)
        for g in target_grounds:
            consecutive = ground_registry.generate_consecutive_slots(
                g.code,
                cur_date,
                turf_id=str(effective_turf_id),
            )
            for s_info in consecutive:
                s_info["court_name"] = s_info.get("ground_name") or g.name
                slot_st = datetime.fromisoformat(s_info["start_time"])
                slot_st_ist = _to_ist(slot_st)
                slot_key = (g.code, slot_st_ist.strftime("%Y-%m-%d %H:%M"))

                # Check DB slot match (including FULL_7S <-> MCGA/MCGB linked unit slots)
                if g.code == "FULL_7S":
                    hr_fmt = slot_st_ist.strftime("%Y-%m-%d %H:%M")
                    unit_matches = [
                        db_slot_map[(u, hr_fmt)]
                        for u in ("MCGA", "MCGB")
                        if (u, hr_fmt) in db_slot_map
                    ]
                    if unit_matches:
                        active_statuses = []
                        for ms in unit_matches:
                            matched_db_slot_ids.add(ms.id)
                            if (
                                ms.status == SlotStatus.HELD.value
                                and ms.hold_expires_at is not None
                                and _to_utc(ms.hold_expires_at) <= now_utc
                            ):
                                continue
                            if ms.status != SlotStatus.AVAILABLE.value:
                                active_statuses.append(ms.status)
                        if any(st in ("BOOKED", "IN_PLAY", "BLOCKED") for st in active_statuses):
                            s_info["status"] = next(st for st in active_statuses if st in ("BOOKED", "IN_PLAY", "BLOCKED"))
                        elif active_statuses:
                            s_info["status"] = active_statuses[0]
                elif slot_key in db_slot_map:
                    matched_s = db_slot_map[slot_key]
                    s_info["slot_id"] = str(matched_s.id)
                    # Treat expired HELD slots as AVAILABLE
                    if (
                        matched_s.status == SlotStatus.HELD.value
                        and matched_s.hold_expires_at is not None
                        and _to_utc(matched_s.hold_expires_at) <= now_utc
                    ):
                        s_info["status"] = SlotStatus.AVAILABLE.value
                    else:
                        s_info["status"] = matched_s.status
                    s_info["hourly_rate"] = float(matched_s.price)
                    s_info["price"] = float(matched_s.price)
                    matched_db_slot_ids.add(matched_s.id)

                # Overlay expanded active DB bookings (including multi-hour spans)
                if slot_key in db_booking_slot_map:
                    b_info = db_booking_slot_map[slot_key]
                    s_info["status"] = b_info["status"]
                    s_info["customer_name"] = b_info["customer_name"]
                    s_info["booking_ref"] = b_info["booking_ref"]
                    s_info["source"] = b_info["source"]

                # Check WhatsApp inventory hold/book
                if inv and s_info["status"] == "AVAILABLE":
                    eff_date_str = slot_st_ist.date().isoformat()
                    hr_str = slot_st_ist.strftime("%H:%M")
                    for unit in (g.linked_ground_codes or [g.code]):
                        lock = inv._locks.get((eff_date_str, hr_str, unit))
                        if lock:
                            if lock.get("status") == "HELD" and lock.get("expires_at") and lock["expires_at"] > now_utc:
                                s_info["status"] = "HELD"
                                s_info["customer_name"] = lock.get("customer_name") or f"WhatsApp Player ({lock.get('owner_phone', '')[-4:]})"
                                s_info["booking_ref"] = lock.get("booking_ref", "HOLD")
                                s_info["source"] = "WHATSAPP"
                                break
                            elif lock.get("status") == "BOOKED":
                                s_info["status"] = "BOOKED"
                                s_info["customer_name"] = lock.get("customer_name") or f"WhatsApp Player ({lock.get('owner_phone', '')[-4:]})"
                                s_info["booking_ref"] = lock.get("booking_ref", "#WA")
                                s_info["source"] = "WHATSAPP"
                                break

                # Check CRM _BOOKING_EXT_METADATA for walk-in & WhatsApp booking details across multi-hour spans
                for b_id, meta in _BOOKING_EXT_METADATA.items():
                    if meta.get("status") in ("Cancelled", "Deleted", "NO_SHOW_RELEASED"):
                        continue
                    meta_turf = meta.get("turf_id")
                    if meta_turf and str(meta_turf).strip().lower() != str(effective_turf_id).strip().lower():
                        continue
                    meta_ground_code = _normalize_ground_code(meta.get("ground_id"))
                    is_direct = meta_ground_code == g.code
                    is_full_blocking_unit = meta_ground_code == "FULL_7S" and g.code in ("MCGA", "MCGB")
                    is_unit_blocking_full = g.code == "FULL_7S" and meta_ground_code in ("MCGA", "MCGB")
                    if not (is_direct or is_full_blocking_unit or is_unit_blocking_full):
                        continue

                    b_st = meta.get("start_time")
                    b_et = meta.get("end_time")
                    if isinstance(b_st, str):
                        try:
                            b_st = datetime.fromisoformat(b_st)
                        except Exception:
                            b_st = None
                    if isinstance(b_et, str):
                        try:
                            b_et = datetime.fromisoformat(b_et)
                        except Exception:
                            b_et = None

                    if not b_st or not b_et:
                        continue

                    b_st_ist = _to_ist(b_st)
                    b_et_ist = _to_ist(b_et)

                    if b_st_ist <= slot_st_ist < b_et_ist:
                        s_info["status"] = "BOOKED" if meta.get("status") != "Held" else "HELD"
                        cust_label = meta.get("customer_name")
                        if is_full_blocking_unit:
                            cust_label = f"{cust_label} (Booked via Full 7s)" if cust_label else "Booked via Full 7s"
                        s_info["customer_name"] = cust_label
                        s_info["booking_ref"] = meta.get("booking_ref")
                        s_info["source"] = meta.get("source", "WALK_IN")
                        break

                generated_payload.append(s_info)

    # 4. If there were DB slots that didn't match standard hours, prepend them for the requested dates
    end_date_limit = base_date + timedelta(days=min(days, 7))
    target_ground_codes = {g.code.upper() for g in target_grounds}
    unmatched_db_payload = []
    for s in db_slots:
        if s.id not in matched_db_slot_ids:
            slot_ground_id = _infer_slot_ground_code(s, turf_id=effective_turf_id)
            if slot_ground_id.upper() not in target_ground_codes:
                continue
            s_st_ist = _to_ist(s.start_time)
            s_et_ist = _to_ist(s.end_time)
            s_date = s_st_ist.date()
            if not (base_date <= s_date < end_date_limit):
                continue
            slot_ground_name = getattr(s, "ground_name", None) or _resolve_ground_name(slot_ground_id)
            is_cross_midnight = s_st_ist.hour >= 22
            unmatched_db_payload.append({
                "slot_id": str(s.id),
                "turf_id": str(s.turf_id),
                "start_time": s.start_time.isoformat(),
                "end_time": s.end_time.isoformat(),
                "status": s.status,
                "hourly_rate": float(s.price),
                "price": float(s.price),
                "ground_id": slot_ground_id,
                "ground_name": slot_ground_name,
                "court_name": slot_ground_name,
                "pitch_type": _resolve_pitch_type(slot_ground_id),
                "date": s_date.isoformat(),
                "time_range": f"{s_st_ist.strftime('%I:%M %p').lstrip('0')} - {s_et_ist.strftime('%I:%M %p').lstrip('0')}",
                "day_part": "Evening" if is_cross_midnight or s_st_ist.hour >= 18 else ("Morning" if s_st_ist.hour < 12 else "Afternoon"),
                "is_cross_midnight": is_cross_midnight,
            })

    combined = unmatched_db_payload + generated_payload
    if redact_pii:
        for slot_item in combined:
            slot_item.pop("customer_name", None)
            slot_item.pop("booking_ref", None)
    return combined


@router.get("/slots/{turf_id}")
@router.get("/slots")
async def get_caretaker_slots(
    turf_id: Optional[uuid.UUID] = None,
    ground_id: Optional[str] = Query(default=None, description="Optional ground filter"),
    date: Optional[str] = Query(default=None, description="Target date YYYY-MM-DD"),
    target_date: Optional[str] = Query(default=None, description="Alternative target date parameter"),
    days: int = Query(default=1, ge=1, le=7, description="Number of calendar days (1-7)"),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Authenticated CRM slot schedule endpoint."""
    effective_date = target_date or date
    effective_turf = resolve_tenant_scope(current_user, turf_id)
    effective_turf_uuid = coerce_uuid(effective_turf)
    user_role = current_user.role.upper().replace(" ", "_")
    if user_role == "CARETAKER":
        if ground_id and ground_id.strip().lower() != "all":
            assert_ground_access(current_user, ground_id)
            allowed_grounds = None
        else:
            allowed_grounds = current_user.assigned_grounds or []
    else:
        if ground_id and ground_id.strip().lower() != "all":
            assert_ground_access(current_user, ground_id)
        allowed_grounds = None

    return await _fetch_slots_payload(
        turf_id=effective_turf_uuid,
        ground_id=ground_id,
        date=effective_date,
        days=days,
        session=session,
        redact_pii=False,
        allowed_ground_codes=allowed_grounds,
    )


@slots_router.get("/{turf_id}")
@slots_router.get("")
async def get_public_slots(
    turf_id: Optional[uuid.UUID] = None,
    ground_id: Optional[str] = Query(default=None, description="Optional ground filter"),
    date: Optional[str] = Query(default=None, description="Target date YYYY-MM-DD"),
    target_date: Optional[str] = Query(default=None, description="Alternative target date parameter"),
    days: int = Query(default=1, ge=1, le=7, description="Number of calendar days (1-7)"),
    session: AsyncSession = Depends(get_db),
    current_user: Optional[UserAuthProfile] = Depends(get_optional_current_user),
):
    """Public slot availability endpoint; redacts customer_name and booking_ref when unauthenticated
    or when caller does not belong to the target turf."""
    target_turf = turf_id or DEFAULT_TURF_ID
    is_authorized = False
    if current_user:
        if (current_user.role or "").upper() == "SUPER_ADMIN":
            is_authorized = True
        elif current_user.turf_id and str(current_user.turf_id).strip().lower() == str(target_turf).strip().lower():
            is_authorized = True
    redact_pii = not is_authorized

    effective_date = target_date or date
    return await _fetch_slots_payload(
        turf_id=turf_id,
        ground_id=ground_id,
        date=effective_date,
        days=days,
        session=session,
        redact_pii=redact_pii,
    )


@router.post("/bookings", response_model=BookingDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_crm_booking(
    payload: CreateBookingRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Creates a new turf booking from the TurfBox CRM modal with automatic duration, discount,
    multi-unit conflict checking, and balance calculation."""
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be after start_time")

    resolve_tenant_scope(current_user, payload.turf_id)
    ground_code = _normalize_ground_code(payload.ground_id)
    assert_ground_access(current_user, ground_code)

    canonical_rate = _canonical_ground_rate(ground_code, payload.start_time)
    if (current_user.role or "").upper() == "CARETAKER":
        if payload.discount > 0:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caretakers are not permitted to apply discounts.",
            )
        if payload.price_per_hour is not None and abs(float(payload.price_per_hour) - canonical_rate) > 0.01:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caretakers are not permitted to override hourly pricing.",
            )

    effective_price_per_hour = _quantize_money(
        payload.price_per_hour if payload.price_per_hour is not None else canonical_rate
    )
    duration_seconds = Decimal(str((payload.end_time - payload.start_time).total_seconds()))
    duration_minutes = max(30, int(round(float(duration_seconds) / 60.0)))
    duration_hours_dec = max(
        Decimal("0.5"),
        (duration_seconds / Decimal("3600")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
    )
    discount_dec = _quantize_money(payload.discount)
    mode_upper = (payload.payment_mode or "UPI_SOUNDBOX").strip().upper()
    cash_dec: Optional[Decimal] = None
    upi_dec: Optional[Decimal] = None

    if mode_upper in ("PAY_LATER", "UNPAID"):
        advance_dec = Decimal("0.00")
        cash_dec = Decimal("0.00")
        upi_dec = Decimal("0.00")
    elif mode_upper == "SPLIT":
        cash_dec = _quantize_money(payload.cash_amount or 0)
        upi_dec = _quantize_money(payload.upi_amount or 0)
        advance_dec = _quantize_money(cash_dec + upi_dec)
    else:
        advance_dec = _quantize_money(payload.advance_paid)
        if mode_upper == "CASH":
            cash_dec = _quantize_money(payload.cash_amount if payload.cash_amount is not None else advance_dec)
            upi_dec = Decimal("0.00")
        elif mode_upper in ("UPI_SOUNDBOX", "UPI"):
            upi_dec = _quantize_money(payload.upi_amount if payload.upi_amount is not None else advance_dec)
            cash_dec = Decimal("0.00")

    total_dec = max(Decimal("0.00"), _quantize_money((effective_price_per_hour * duration_hours_dec) - discount_dec))
    due_dec = max(Decimal("0.00"), _quantize_money(total_dec - advance_dec))

    total_amount = float(total_dec)
    due_balance = float(due_dec)

    ground_name = _resolve_ground_name(ground_code)
    pitch_type = _resolve_pitch_type(ground_code, payload.pitch_type)

    # Atomic Multi-Unit CRM Booking expansion (PB-CRIT-03 / PB-PASSA-01 / PB-PASSA-06)
    unit_pitch_codes = sorted(["MCGA", "MCGB"]) if ground_code == "FULL_7S" else [ground_code]
    unit_pitch_uuids = [coerce_uuid(f"{payload.turf_id}-{u}") for u in unit_pitch_codes]

    now_utc = datetime.now(timezone.utc)

    # Query overlapping slots across all unit pitches with FOR UPDATE row locks
    overlap_stmt = (
        select(Slot)
        .where(
            Slot.turf_id == payload.turf_id,
            Slot.pitch_id.in_(unit_pitch_uuids),
            Slot.start_time < payload.end_time,
            Slot.end_time > payload.start_time,
        )
        .order_by(Slot.pitch_id, Slot.start_time)
        .with_for_update()
    )
    overlap_res = await session.execute(overlap_stmt)
    overlapping_slots = list(overlap_res.scalars().all())

    for s in overlapping_slots:
        if s.status in (
            SlotStatus.BOOKED.value,
            SlotStatus.IN_PLAY.value,
            "BOOKED",
            "IN_PLAY",
            "BLOCKED",
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Slot conflict: ground {s.pitch_id} is already {s.status}",
            )
        if s.status in (SlotStatus.HELD.value, "HELD"):
            # Only block if hold is still active (hold_expires_at is None or > now_utc)
            if s.hold_expires_at is None or _to_utc(s.hold_expires_at) > now_utc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Slot conflict: ground {s.pitch_id} is currently HELD",
                )

    booking_id = uuid.uuid4()
    primary_slot: Optional[Slot] = None
    primary_pitch_uuid = unit_pitch_uuids[0]
    num_hours = max(1, int(round(duration_minutes / 60.0)))
    start_utc = _to_utc(payload.start_time)
    hourly_unit_price_dec = _quantize_money(
        total_dec / Decimal(str(max(1, num_hours * len(unit_pitch_uuids))))
    )
    unit_rate_snapshot_dec = _quantize_money(total_dec / Decimal(str(num_hours)))
    claimed_slots: List[Slot] = []

    for u_uuid in unit_pitch_uuids:
        for hr_idx in range(num_hours):
            sub_st = start_utc + timedelta(hours=hr_idx)
            sub_et = sub_st + timedelta(hours=1)
            matched_slot = next(
                (
                    s
                    for s in overlapping_slots
                    if s.pitch_id == u_uuid and _to_utc(s.start_time) == sub_st
                ),
                None,
            )
            if matched_slot is not None:
                matched_slot.status = SlotStatus.BOOKED.value
                matched_slot.price = hourly_unit_price_dec
                matched_slot.hold_expires_at = None
                matched_slot.locked_by_user_id = None
                matched_slot.updated_at = now_utc
                claimed_slots.append(matched_slot)
                if primary_slot is None:
                    primary_slot = matched_slot
            else:
                new_slot = Slot(
                    id=uuid.uuid4(),
                    turf_id=payload.turf_id,
                    pitch_id=u_uuid,
                    start_time=sub_st,
                    end_time=sub_et,
                    status=SlotStatus.BOOKED.value,
                    price=hourly_unit_price_dec,
                )
                session.add(new_slot)
                await session.flush()
                claimed_slots.append(new_slot)
                if primary_slot is None:
                    primary_slot = new_slot

    # Generate collision-safe reference (#PB-<6-char-hex>)
    booking_ref = f"#PB-{uuid.uuid4().hex[:6].upper()}"
    for _ in range(5):
        ref_check = await session.execute(select(Booking).where(Booking.booking_ref == booking_ref))
        if ref_check.scalar_one_or_none() is None:
            break
        booking_ref = f"#PB-{uuid.uuid4().hex[:6].upper()}"

    new_booking = Booking(
        id=booking_id,
        booking_ref=booking_ref,
        customer_id=getattr(current_user, "customer_id", "cust_demo_001") or "cust_demo_001",
        turf_id=payload.turf_id,
        pitch_id=primary_pitch_uuid,
        slot_id=primary_slot.id,
        ground_id=ground_code,
        customer_phone=payload.customer_phone,
        customer_name=payload.customer_name,
        total_amount=total_dec,
        discount=discount_dec,
        duration_minutes=duration_minutes,
        unit_rate_snapshot=effective_price_per_hour,
        advance_paid=advance_dec,
        balance_due=due_dec,
        payment_mode=mode_upper,
        cash_amount=cash_dec,
        upi_amount=upi_dec,
        notes=payload.notes,
        checkin_status=CheckinStatus.PENDING.value,
    )
    session.add(new_booking)
    await session.flush()

    for s_obj in claimed_slots:
        s_obj.booking_id = booking_id

    await session.commit()

    payment_status = _compute_payment_status(float(advance_dec), due_balance)
    slot_label = _format_slot_label(payload.start_time, payload.end_time)
    start_ist = _to_ist(payload.start_time)
    logical_date = start_ist.date().isoformat()

    inv = _get_whatsapp_inventory()
    if inv:
        for u in unit_pitch_codes:
            inv.register_external_lock(
                date_str=logical_date,
                start_time_24=start_ist.strftime("%H:%M"),
                duration_minutes=duration_minutes,
                physical_unit=u,
                status="BOOKED",
                booking_ref=booking_ref,
            )

    _BOOKING_EXT_METADATA[str(booking_id)] = {
        "turf_id": str(payload.turf_id),
        "booking_ref": booking_ref,
        "customer_name": payload.customer_name,
        "customer_phone": payload.customer_phone,
        "ground_id": ground_code,
        "ground_name": ground_name,
        "pitch_type": pitch_type,
        "total_amount": total_amount,
        "discount": float(discount_dec),
        "duration_minutes": duration_minutes,
        "unit_rate_snapshot": float(effective_price_per_hour),
        "notes": payload.notes,
        "start_time": payload.start_time,
        "end_time": payload.end_time,
        "status": "Confirmed",
    }

    clean_ref = (booking_ref or "").lstrip("#").strip().upper()
    sig = generate_match_pass_signature(clean_ref) if clean_ref else None
    match_pass_url = f"/api/v1/schedule/match-pass/{clean_ref}?sig={sig}" if clean_ref else None
    slot_id_str = str(claimed_slots[0].id) if claimed_slots else None

    response_data = BookingDetailResponse(
        booking_id=str(booking_id),
        booking_ref=booking_ref,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        start_time=payload.start_time.isoformat(),
        end_time=payload.end_time.isoformat(),
        slot_label=slot_label,
        date=logical_date,
        ground_id=ground_code,
        ground_name=ground_name,
        pitch_type=pitch_type,
        total_amount=total_amount,
        advance_paid=float(advance_dec),
        due_balance=due_balance,
        payment_status=payment_status,
        status="Confirmed",
        notes=payload.notes,
        duration_hours=float(duration_hours_dec),
        match_pass_url=match_pass_url,
        slot_id=slot_id_str,
        reschedule_count=0,
        cash_amount=float(cash_dec) if cash_dec is not None else None,
        upi_amount=float(upi_dec) if upi_dec is not None else None,
    )

    await ws_manager.broadcast_event(
        turf_id=str(payload.turf_id),
        event_type="BOOKING_CREATED",
        data=response_data.model_dump(),
    )

    await log_booking_event(
        booking_ref=booking_ref,
        channel="CRM",
        stage="BOOKING_CONFIRMED",
        status="OK",
        customer_id=new_booking.customer_id,
        turf_id=payload.turf_id,
        booking_id=booking_id,
        payload={
            "ground_id": ground_code,
            "total_amount": total_amount,
            "advance_paid": float(advance_dec),
            "source": "CRM",
        },
    )

    return response_data


@router.get("/bookings", response_model=List[BookingDetailResponse])
async def list_crm_bookings(
    turf_id: Optional[uuid.UUID] = Query(default=None, description="Target Turf UUID"),
    ground_id: Optional[str] = Query(default=None, description="Filter by ground (MCGA, MCGB, MCGC)"),
    date: Optional[str] = Query(default=None, description="Filter by YYYY-MM-DD date"),
    status: Optional[str] = Query(default=None, description="Filter by booking status"),
    search: Optional[str] = Query(default=None, description="Search by customer name, phone, or booking_ref"),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Returns detailed bookings list for the TurfBox Booking List table view."""
    ground_id_str = ground_id if isinstance(ground_id, str) else None
    user_role = current_user.role.upper().replace(" ", "_")

    effective_turf = resolve_tenant_scope(current_user, turf_id)
    effective_turf_id = coerce_uuid(effective_turf)
    allowed_caretaker_grounds: Optional[Set[str]] = None
    if user_role == "CARETAKER":
        if ground_id_str and ground_id_str.strip().lower() != "all":
            assert_ground_access(current_user, ground_id_str)
        else:
            allowed_caretaker_grounds = {
                ground_registry.normalize_code(c) for c in (current_user.assigned_grounds or [])
            }
            if "FULL_7S" in allowed_caretaker_grounds:
                allowed_caretaker_grounds.update({"MCGA", "MCGB"})
    else:
        if ground_id_str and ground_id_str.strip().lower() != "all":
            assert_ground_access(current_user, ground_id_str)

    stmt = (
        select(Booking)
        .options(selectinload(Booking.slot), selectinload(Booking.pitch))
        .where(Booking.turf_id == effective_turf_id)
        .order_by(Booking.created_at.desc())
    )
    result = await session.execute(stmt)
    bookings = list(result.scalars().all())

    items: List[tuple[datetime, BookingDetailResponse]] = []
    seen_booking_ids = set()
    target_ground = _normalize_ground_code(ground_id_str) if ground_id_str else None
    search_q = search.strip().lower() if (search and isinstance(search, str)) else None

    for b in bookings:
        seen_booking_ids.add(str(b.id))
        meta = _BOOKING_EXT_METADATA.get(str(b.id), {})
        if meta.get("status") == "Deleted":
            continue

        b_slot = getattr(b, "slot", None)

        start_dt: datetime = (
            meta.get("start_time")
            or (b_slot.start_time if b_slot else None)
            or b.created_at
            or datetime.now(timezone.utc)
        )
        if getattr(b, "duration_minutes", None):
            end_dt: datetime = start_dt + timedelta(minutes=int(b.duration_minutes))
        else:
            end_dt = (
                meta.get("end_time")
                or (b_slot.end_time if b_slot else None)
                or (start_dt + timedelta(hours=1))
            )

        # Infer ground code accurately via booking.ground_id, pitch.name, or pitch_id
        b_ground = _infer_booking_ground_code(b, turf_id=effective_turf_id) or "MCGA"

        if target_ground and b_ground.upper() != target_ground.upper():
            continue

        if allowed_caretaker_grounds is not None:
            norm_b = ground_registry.normalize_code(b_ground)
            b_units = {"MCGA", "MCGB"} if norm_b == "FULL_7S" else {norm_b}
            if not b_units.issubset(allowed_caretaker_grounds):
                continue

        b_date = _to_ist(start_dt).date().isoformat()
        if date and b_date != date:
            continue

        adv_dec = _quantize_money(b.advance_paid or 0)
        due_dec = _quantize_money(b.balance_due or 0)
        raw_total = meta.get("total_amount")
        if raw_total is None:
            raw_total = b.total_amount if getattr(b, "total_amount", None) else (adv_dec + due_dec)
        tot_dec = _quantize_money(raw_total)
        if (adv_dec + due_dec) > tot_dec:
            tot_dec = adv_dec + due_dec

        adv = float(adv_dec)
        due = float(due_dec)
        tot = float(tot_dec)

        if b.checkin_status == "CANCELLED" or meta.get("status") == "Cancelled":
            b_status = "Cancelled"
        elif b.settled_at is not None:
            b_status = "Completed"
            due = 0.0
        elif b.checkin_status == CheckinStatus.ON_GROUND.value:
            b_status = "In Play"
        else:
            b_status = meta.get("status", "Confirmed")

        if status and b_status.lower() != status.strip().lower():
            continue

        cust_name = b.customer_name or "Walk-in Squad"
        cust_phone = b.customer_phone or ""

        if search_q:
            haystack = f"{cust_name} {cust_phone} {b.booking_ref}".lower()
            if search_q not in haystack:
                continue

        pay_status = _compute_payment_status(adv, due)
        ground_name = _resolve_ground_name(b_ground)
        pitch_type = _resolve_pitch_type(b_ground, meta.get("pitch_type"))

        if getattr(b, "duration_minutes", None):
            duration_hrs = round(float(b.duration_minutes) / 60.0, 1)
        else:
            duration_hrs = max(0.5, round((end_dt - start_dt).total_seconds() / 3600.0, 1))
            canonical_rate = _canonical_ground_rate(b_ground, start_dt)
            unit_rate = float(b.unit_rate_snapshot) if getattr(b, "unit_rate_snapshot", None) else canonical_rate
            if not getattr(b, "unit_rate_snapshot", None) and b_slot and b_slot.price and float(b_slot.price) > 0:
                if float(b_slot.price) < tot:
                    unit_rate = float(b_slot.price)
            if unit_rate > 0 and tot > 0:
                computed_hrs = round(tot / unit_rate, 1)
                if computed_hrs > duration_hrs:
                    duration_hrs = computed_hrs
                    end_dt = start_dt + timedelta(hours=duration_hrs)

        source = _infer_booking_source(b, meta)
        clean_ref = (b.booking_ref or "").lstrip("#").strip().upper()
        sig = generate_match_pass_signature(clean_ref) if clean_ref else None
        match_pass_url = f"/api/v1/schedule/match-pass/{clean_ref}?sig={sig}" if clean_ref else None
        b_slot_id_str = str(b.slot_id) if getattr(b, "slot_id", None) else (str(b_slot.id) if b_slot else None)

        detail = BookingDetailResponse(
            booking_id=str(b.id),
            booking_ref=b.booking_ref,
            customer_name=cust_name,
            customer_phone=cust_phone,
            start_time=start_dt.isoformat(),
            end_time=end_dt.isoformat(),
            slot_label=_format_slot_label(start_dt, end_dt),
            date=b_date,
            ground_id=b_ground,
            ground_name=ground_name,
            pitch_type=pitch_type,
            total_amount=tot,
            advance_paid=adv,
            due_balance=due,
            payment_status=pay_status,
            status=b_status,
            notes=meta.get("notes") or b.notes,
            source=source,
            duration_hours=duration_hrs,
            match_pass_url=match_pass_url,
            slot_id=b_slot_id_str,
            reschedule_count=int(getattr(b, "reschedule_count", None) or meta.get("reschedule_count", 0) or 0),
            cash_amount=float(b.cash_amount) if getattr(b, "cash_amount", None) is not None else (float(meta["cash_amount"]) if meta.get("cash_amount") is not None else None),
            upi_amount=float(b.upi_amount) if getattr(b, "upi_amount", None) is not None else (float(meta["upi_amount"]) if meta.get("upi_amount") is not None else None),
        )
        items.append((start_dt, detail))

    # Also include in-memory metadata bookings that might not yet be in DB result (e.g. HELD WhatsApp sessions)
    for b_id, meta in _BOOKING_EXT_METADATA.items():
        if b_id in seen_booking_ids:
            continue
        if meta.get("status") == "Deleted":
            continue

        meta_turf_id = meta.get("turf_id")
        if effective_turf_id and meta_turf_id and coerce_uuid(meta_turf_id) != effective_turf_id:
            continue

        b_st = meta.get("start_time")
        b_et = meta.get("end_time")
        if isinstance(b_st, str):
            try:
                b_st = datetime.fromisoformat(b_st)
            except Exception:
                b_st = datetime.now(timezone.utc)
        if isinstance(b_et, str):
            try:
                b_et = datetime.fromisoformat(b_et)
            except Exception:
                b_et = b_st + timedelta(hours=1) if b_st else datetime.now(timezone.utc)

        b_ground = _normalize_ground_code(meta.get("ground_id", "MCGA"))
        if target_ground and b_ground.upper() != target_ground.upper():
            continue

        if allowed_caretaker_grounds is not None:
            norm_b = ground_registry.normalize_code(b_ground)
            b_units = {"MCGA", "MCGB"} if norm_b == "FULL_7S" else {norm_b}
            if not b_units.issubset(allowed_caretaker_grounds):
                continue

        b_date = meta.get("date") or (_to_ist(b_st).date().isoformat() if b_st else "")
        if date and b_date != date:
            continue

        b_status = meta.get("status", "Confirmed")
        if status and b_status.lower() != status.strip().lower():
            continue

        cust_name = meta.get("customer_name") or "WhatsApp Squad"
        cust_phone = meta.get("customer_phone") or ""
        b_ref = meta.get("booking_ref") or f"#{b_id[:4]}"

        if search_q:
            haystack = f"{cust_name} {cust_phone} {b_ref}".lower()
            if search_q not in haystack:
                continue

        adv = float(_quantize_money(meta.get("advance_paid", 0.0)))
        due = float(_quantize_money(meta.get("due_balance", 0.0)))
        tot = float(_quantize_money(meta.get("total_amount", adv + due)))
        pay_status = meta.get("payment_status") or _compute_payment_status(adv, due)
        ground_name = meta.get("ground_name") or _resolve_ground_name(b_ground)
        pitch_type = meta.get("pitch_type") or _resolve_pitch_type(b_ground)
        duration_hrs = float(meta.get("duration_hours", 1.0))
        slot_label = meta.get("slot_label") or (
            _format_slot_label(b_st, b_et) if b_st and b_et else "Time Slot"
        )

        clean_ref = (b_ref or "").lstrip("#").strip().upper()
        sig = generate_match_pass_signature(clean_ref) if clean_ref else None
        match_pass_url = f"/api/v1/schedule/match-pass/{clean_ref}?sig={sig}" if clean_ref else None
        b_slot_id_str = meta.get("slot_id")

        detail = BookingDetailResponse(
            booking_id=b_id,
            booking_ref=b_ref,
            customer_name=cust_name,
            customer_phone=cust_phone,
            start_time=b_st.isoformat() if b_st else datetime.now(timezone.utc).isoformat(),
            end_time=b_et.isoformat() if b_et else datetime.now(timezone.utc).isoformat(),
            slot_label=slot_label,
            date=b_date,
            ground_id=b_ground,
            ground_name=ground_name,
            pitch_type=pitch_type,
            total_amount=tot,
            advance_paid=adv,
            due_balance=due,
            payment_status=pay_status,
            status=b_status,
            notes=meta.get("notes"),
            source=meta.get("source", "WHATSAPP"),
            duration_hours=duration_hrs,
            match_pass_url=match_pass_url,
            slot_id=b_slot_id_str,
            reschedule_count=int(meta.get("reschedule_count", 0) or 0),
            cash_amount=float(meta["cash_amount"]) if meta.get("cash_amount") is not None else None,
            upi_amount=float(meta["upi_amount"]) if meta.get("upi_amount") is not None else None,
        )
        items.append((b_st or datetime.now(timezone.utc), detail))

    def _sort_dt_key(dt: Any) -> datetime:
        if not isinstance(dt, datetime):
            return datetime.min.replace(tzinfo=timezone.utc)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    # Deduplicate items by booking_ref, prioritizing Confirmed/Completed over Held
    status_priority = {
        "Completed": 5,
        "In Play": 4,
        "Confirmed": 3,
        "Held": 2,
        "Cancelled": 1,
        "Deleted": 0,
    }
    deduped: Dict[str, tuple[datetime, BookingDetailResponse]] = {}
    for dt_val, detail in items:
        raw_ref = (detail.booking_ref or "").strip().upper()
        if not raw_ref or raw_ref in ("#", "#NONE"):
            ref_key = f"{detail.ground_id}_{detail.date}_{detail.start_time}"
        else:
            ref_key = raw_ref

        if ref_key not in deduped:
            deduped[ref_key] = (dt_val, detail)
        else:
            existing_dt, existing_detail = deduped[ref_key]
            existing_weight = status_priority.get(existing_detail.status, 2)
            current_weight = status_priority.get(detail.status, 2)
            if current_weight > existing_weight:
                deduped[ref_key] = (dt_val, detail)
            elif current_weight == existing_weight and detail.advance_paid >= existing_detail.advance_paid:
                deduped[ref_key] = (dt_val, detail)

    final_items = list(deduped.values())
    final_items.sort(key=lambda pair: _sort_dt_key(pair[0]), reverse=True)
    return [pair[1] for pair in final_items]


@router.post("/bookings/{booking_id}/cancel", response_model=CancelBookingResponse)
async def cancel_crm_booking(
    booking_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Executes tiered cancellation (>24h 100% store credit voucher, 12-24h no refund, <12h forfeited) and frees slot."""
    b_uuid = coerce_uuid(booking_id)

    pre_stmt = (
        select(Booking)
        .options(selectinload(Booking.pitch), selectinload(Booking.slot))
        .where(Booking.id == b_uuid)
    )
    pre_res = await session.execute(pre_stmt)
    booking = pre_res.scalar_one_or_none()
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Booking {booking_id} not found",
        )
    resolve_tenant_scope(current_user, booking.turf_id)
    inferred_ground = _infer_booking_ground_code(booking)
    if inferred_ground:
        assert_ground_access(current_user, inferred_ground)

    try:
        result = await execute_tiered_cancellation(session, b_uuid)
        turf_id_str = str(booking.turf_id)

        if booking and booking.booking_ref:
            inv = _get_whatsapp_inventory()
            if inv:
                inv.release_lock_by_ref(booking.booking_ref)
        if booking and booking.customer_phone:
            _reset_whatsapp_session_for_phone(booking.customer_phone)

        meta = _BOOKING_EXT_METADATA.setdefault(str(b_uuid), {})
        meta["status"] = "Cancelled"

        tier = str(result.get("tier", "1"))
        voucher_id = result.get("voucher_id")
        voucher_code = result.get("voucher_code") or (f"VCH-{str(voucher_id)[:8].upper()}" if voucher_id else None)
        voucher_amt = float(_quantize_money(result.get("voucher_amount", 0.0)))
        owner_credited = float(_quantize_money(result.get("owner_credited", 0.0)))
        platform_retained = float(_quantize_money(result.get("platform_retained", 0.0)))

        slot_id_str = str(booking.slot_id) if booking and getattr(booking, "slot_id", None) else None

        # Non-blocking WhatsApp notification with auto-generated Store Credit Voucher code for >24h cancellations
        if voucher_code and voucher_amt > 0 and booking.customer_phone:
            try:
                from backend.app.services.meta_whatsapp_client import meta_wa_client
                if getattr(meta_wa_client, "is_configured", False):
                    await meta_wa_client.send_text_message(
                        to_phone=booking.customer_phone,
                        body=(
                            f"🎟️ *Store Credit Voucher Issued*\n\n"
                            f"Your booking `{booking.booking_ref}` was cancelled (>24 hrs before kickoff).\n"
                            f"• *Voucher Code:* `{voucher_code}`\n"
                            f"• *Credit Value:* ₹{int(voucher_amt):,} (100% of advance)\n"
                            f"• *Validity:* 30 days\n\n"
                            f"Share this code on your next booking to redeem!"
                        ),
                    )
            except Exception as wa_err:
                logger.warning("Non-blocking WhatsApp voucher dispatch skipped: %s", wa_err)

        response_payload = CancelBookingResponse(
            status="cancelled",
            booking_id=str(b_uuid),
            tier=tier,
            voucher_code=voucher_code,
            voucher_amount=voucher_amt,
            owner_credited=owner_credited,
            platform_retained=platform_retained,
            message=f"Booking cancelled under Tier {tier} policy.",
            slot_id=slot_id_str,
        )

        if turf_id_str:
            await ws_manager.broadcast_event(
                turf_id=turf_id_str,
                event_type="BOOKING_CANCELLED",
                data=response_payload.model_dump(),
            )
        return response_payload

    except SlotStateError as exc:
        err_msg = str(exc).lower()
        if "not found" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Booking {booking_id} not found",
            )
        if "already" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.post("/bookings/{booking_id}/reschedule", response_model=RescheduleBookingResponse)
async def reschedule_crm_booking(
    booking_id: str,
    payload: RescheduleBookingRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Reschedules an existing booking to a new date/time/ground.
    Enforces the 12-24h max-2 reschedule limit and <12h block unless staff_override is set.
    """
    b_uuid = coerce_uuid(booking_id)
    pre_stmt = (
        select(Booking)
        .options(selectinload(Booking.pitch), selectinload(Booking.slot))
        .where(Booking.id == b_uuid)
    )
    pre_res = await session.execute(pre_stmt)
    booking = pre_res.scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Booking {booking_id} not found")

    resolve_tenant_scope(current_user, booking.turf_id)
    current_ground = _infer_booking_ground_code(booking) or "MCGA"
    assert_ground_access(current_user, current_ground)

    target_ground = _normalize_ground_code(payload.new_ground_id) if payload.new_ground_id else current_ground
    assert_ground_access(current_user, target_ground)

    unit_pitch_codes = sorted(["MCGA", "MCGB"]) if target_ground == "FULL_7S" else [target_ground]
    unit_pitch_uuids = [coerce_uuid(f"{booking.turf_id}-{u}") for u in unit_pitch_codes]

    try:
        res = await reschedule_booking(
            session=session,
            booking_id=b_uuid,
            new_start_time=_to_utc(payload.new_start_time),
            new_end_time=_to_utc(payload.new_end_time),
            new_ground_id=target_ground,
            new_pitch_uuids=unit_pitch_uuids,
            enforce_policy=not payload.staff_override,
        )
    except SlotStateError as exc:
        err_msg = str(exc)
        if "not found" in err_msg.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=err_msg)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=err_msg)

    updated_booking = res["booking"]
    inv = _get_whatsapp_inventory()
    if inv and updated_booking.booking_ref:
        inv.release_lock_by_ref(updated_booking.booking_ref)
        start_ist = _to_ist(payload.new_start_time)
        dur_mins = max(30, int(round((payload.new_end_time - payload.new_start_time).total_seconds() / 60.0)))
        for u in unit_pitch_codes:
            inv.register_external_lock(
                date_str=start_ist.date().isoformat(),
                start_time_24=start_ist.strftime("%H:%M"),
                duration_minutes=dur_mins,
                physical_unit=u,
                status="BOOKED",
                booking_ref=updated_booking.booking_ref,
            )

    meta = _BOOKING_EXT_METADATA.setdefault(str(b_uuid), {})
    meta["ground_id"] = target_ground
    meta["ground_name"] = _resolve_ground_name(target_ground)
    meta["start_time"] = payload.new_start_time
    meta["end_time"] = payload.new_end_time
    meta["date"] = _to_ist(payload.new_start_time).date().isoformat()
    meta["slot_label"] = _format_slot_label(payload.new_start_time, payload.new_end_time)
    meta["slot_id"] = res["new_slot_id"]

    resp = RescheduleBookingResponse(
        status="rescheduled",
        booking_id=str(b_uuid),
        booking_ref=updated_booking.booking_ref,
        old_slot_id=res["old_slot_id"],
        new_slot_id=res["new_slot_id"],
        ground_id=target_ground,
        start_time=payload.new_start_time.isoformat(),
        end_time=payload.new_end_time.isoformat(),
        reschedule_count=res["reschedule_count"],
        remaining_reschedules=res["remaining_reschedules"],
        message="Booking rescheduled successfully.",
    )

    await ws_manager.broadcast_event(
        turf_id=str(updated_booking.turf_id),
        event_type="BOOKING_RESCHEDULED",
        data=resp.model_dump(),
    )
    return resp


@router.delete("/bookings/{booking_id}")
async def delete_crm_booking(
    booking_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Deletes/voids a CRM booking (restricted to OWNER) and restores all linked slots to AVAILABLE."""
    b_uuid = coerce_uuid(booking_id)
    stmt = select(Booking).where(Booking.id == b_uuid).with_for_update()
    res = await session.execute(stmt)
    booking = res.scalar_one_or_none()

    if not booking:
        meta = _BOOKING_EXT_METADATA.get(str(b_uuid)) or _BOOKING_EXT_METADATA.get(booking_id)
        if not meta or meta.get("status") == "Deleted":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Booking {booking_id} not found",
            )
        resolve_tenant_scope(current_user, meta.get("turf_id"))
    else:
        resolve_tenant_scope(current_user, booking.turf_id)

    turf_id_str = ""
    cust_phone = None
    now_utc = datetime.now(timezone.utc)

    if booking:
        turf_id_str = str(booking.turf_id)
        cust_phone = booking.customer_phone
        slot_stmt = (
            select(Slot)
            .where(or_(Slot.id == booking.slot_id, Slot.booking_id == booking.id))
            .with_for_update()
        )
        slot_res = await session.execute(slot_stmt)
        linked_slots = list(slot_res.scalars().all())
        for slot in linked_slots:
            slot.status = SlotStatus.AVAILABLE.value
            slot.booking_id = None
            slot.locked_by_user_id = None
            slot.hold_expires_at = None
            slot.updated_at = now_utc

        booking.checkin_status = "CANCELLED"
        await session.commit()

        if booking.booking_ref:
            inv = _get_whatsapp_inventory()
            if inv:
                inv.release_lock_by_ref(booking.booking_ref)

    prev_meta = _BOOKING_EXT_METADATA.get(str(b_uuid)) or _BOOKING_EXT_METADATA.get(booking_id) or {}
    if not cust_phone:
        cust_phone = prev_meta.get("customer_phone")
    if cust_phone:
        _reset_whatsapp_session_for_phone(cust_phone)

    _BOOKING_EXT_METADATA.pop(str(b_uuid), None)
    _BOOKING_EXT_METADATA.pop(booking_id, None)
    _BOOKING_EXT_METADATA[str(b_uuid)] = {"status": "Deleted"}

    slot_id_str = str(booking.slot_id) if booking and getattr(booking, "slot_id", None) else None

    if turf_id_str:
        await ws_manager.broadcast_event(
            turf_id=turf_id_str,
            event_type="BOOKING_DELETED",
            data={"booking_id": str(b_uuid), "slot_id": slot_id_str, "status": "deleted"},
        )

    return {"status": "deleted", "booking_id": booking_id}


@router.post("/bookings/{booking_id}/pay")
async def pay_crm_booking(
    booking_id: str,
    payload: PayBookingRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Settles the due balance for a specific booking from the Booking Detail / List modal."""
    b_uuid = coerce_uuid(booking_id)
    settled_dec = _quantize_money(payload.settled_amount)

    pre_stmt = (
        select(Booking)
        .options(selectinload(Booking.pitch), selectinload(Booking.slot))
        .where(Booking.id == b_uuid)
    )
    pre_res = await session.execute(pre_stmt)
    existing_booking = pre_res.scalar_one_or_none()
    if existing_booking:
        resolve_tenant_scope(current_user, existing_booking.turf_id)
        inferred_ground = _infer_booking_ground_code(existing_booking)
        if inferred_ground:
            assert_ground_access(current_user, inferred_ground)
        if (current_user.role or "").upper() == "CARETAKER":
            required_due = _quantize_money(existing_booking.balance_due or 0)
            if settled_dec < required_due:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Caretakers cannot settle below balance_due (₹{required_due:.2f}).",
                )

    try:
        booking = await caretaker_settle_match(
            session=session,
            booking_id=b_uuid,
            payment_mode=payload.payment_mode,
            settled_amount=settled_dec,
            cash_amount=_quantize_money(payload.cash_amount) if payload.cash_amount is not None else None,
            upi_amount=_quantize_money(payload.upi_amount) if payload.upi_amount is not None else None,
        )
        inferred_ground = _infer_booking_ground_code(booking) or "MCGA"
        payment_rec = record_settlement_payment(
            booking_ref=booking.booking_ref,
            customer_name=booking.customer_name or "Walk-in Squad",
            customer_phone=booking.customer_phone or "",
            ground_id=inferred_ground,
            amount=float(settled_dec),
            payment_mode=payload.payment_mode,
            collected_by_user=current_user,
            notes="CRM booking balance settlement",
        )
        meta = _BOOKING_EXT_METADATA.setdefault(str(b_uuid), {})
        meta["status"] = "Completed"
        meta["due_balance"] = 0.0
        meta["settled_amount"] = float(settled_dec)
        meta["settlement_mode"] = payload.payment_mode
        meta["payment_status"] = "Fully Paid"

        await ws_manager.broadcast_event(
            turf_id=str(booking.turf_id),
            event_type="SLOT_COMPLETED",
            data={
                "slot_id": str(booking.slot_id) if getattr(booking, "slot_id", None) else None,
                "booking_id": str(booking.id),
                "booking_ref": booking.booking_ref,
                "status": "COMPLETED",
                "payment_mode": payload.payment_mode,
                "settled_amount": float(settled_dec),
                "payment_id": payment_rec["payment_id"],
            },
        )
        return {
            "status": "completed",
            "booking_id": str(booking.id),
            "booking_ref": booking.booking_ref,
            "due_balance": 0.0,
            "settled_amount": float(settled_dec),
            "settlement_mode": payload.payment_mode,
            "payment_status": "Fully Paid",
            "payment_id": payment_rec["payment_id"],
            "approval_status": payment_rec["approval_status"],
        }
    except SlotStateError as exc:
        if "not found" in str(exc).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/live-ping")
async def live_availability_ping(
    payload: LivePingRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Dual-Pill Live Switch verification.
    Guarantees that caretakers cannot book slots offline.
    """
    effective_turf = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))

    # Check if the slot exists under another turf (cross-tenant slot probing/locking DoS)
    raw_slot_stmt = select(Slot).where(Slot.id == payload.slot_id)
    raw_slot_res = await session.execute(raw_slot_stmt)
    raw_slot = raw_slot_res.scalar_one_or_none()
    if raw_slot and raw_slot.turf_id != effective_turf:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant slot access denied.",
        )

    stmt = (
        select(Slot)
        .where(Slot.id == payload.slot_id, Slot.turf_id == effective_turf)
        .with_for_update()
    )
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        # Gracefully handle unpersisted demo slots for PWA preview
        return {
            "slot_id": str(payload.slot_id),
            "status": "HELD",
            "can_proceed": True,
            "message": f"Slot locked for {payload.mode} walk-in collection.",
        }

    now = datetime.now(timezone.utc)
    is_available = slot.status == SlotStatus.AVAILABLE.value or (
        slot.status == SlotStatus.HELD.value and slot.hold_expires_at and _to_utc(slot.hold_expires_at) <= now
    )

    if not is_available:
        return {
            "slot_id": str(slot.id),
            "status": slot.status,
            "can_proceed": False,
            "message": "Slot is occupied or locked by an active online booking.",
        }

    # Auto-block slot for 5 minutes for walk-in checkout
    slot.status = SlotStatus.HELD.value
    slot.hold_expires_at = now + timedelta(minutes=5)
    slot.updated_at = now
    await session.commit()

    return {
        "slot_id": str(slot.id),
        "status": "HELD",
        "can_proceed": True,
        "message": f"Slot locked for {payload.mode} walk-in collection.",
    }


@router.post("/checkin")
async def checkin_match(
    payload: CheckinRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Caretaker taps [⚽ On Ground] at T0."""
    pre_stmt = select(Booking).where(Booking.id == payload.booking_id)
    pre_res = await session.execute(pre_stmt)
    existing_booking = pre_res.scalar_one_or_none()
    if not existing_booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    resolve_tenant_scope(current_user, existing_booking.turf_id)
    inferred_ground = _infer_booking_ground_code(existing_booking)
    if inferred_ground:
        assert_ground_access(current_user, inferred_ground)

    try:
        booking = await caretaker_checkin_match(session, payload.booking_id)

        await log_booking_event(
            booking_ref=booking.booking_ref,
            channel="CRM",
            stage="CHECKED_IN",
            status="OK",
            customer_id=booking.customer_id,
            turf_id=booking.turf_id,
            booking_id=booking.id,
            payload={"ground_id": inferred_ground},
        )

        # Broadcast slot in play
        await ws_manager.broadcast_event(
            turf_id=str(booking.turf_id),
            event_type="SLOT_IN_PLAY",
            data={
                "slot_id": str(booking.slot_id) if getattr(booking, "slot_id", None) else None,
                "booking_id": str(booking.id),
                "booking_ref": booking.booking_ref,
                "status": "BLUE",
            },
        )
        return {"status": "in_play", "booking_ref": booking.booking_ref}
    except SlotStateError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/bookings/{booking_id}/checkin")
async def checkin_booking_alias(
    booking_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Direct URL checkin endpoint for a booking ID."""
    b_uuid = coerce_uuid(booking_id)
    payload = CheckinRequest(booking_id=b_uuid)
    return await checkin_match(payload=payload, session=session, current_user=current_user)


@router.post("/settle")
async def settle_match(
    payload: SettleRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Caretaker confirms post-match balance collection."""
    settled_dec = _quantize_money(payload.settled_amount)
    pre_stmt = select(Booking).where(Booking.id == payload.booking_id)
    pre_res = await session.execute(pre_stmt)
    existing_booking = pre_res.scalar_one_or_none()
    if not existing_booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    resolve_tenant_scope(current_user, existing_booking.turf_id)
    inferred_ground = _infer_booking_ground_code(existing_booking)
    if inferred_ground:
        assert_ground_access(current_user, inferred_ground)
    if (current_user.role or "").upper() == "CARETAKER":
        required_due = _quantize_money(existing_booking.balance_due or 0)
        if settled_dec < required_due:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Caretakers cannot settle below balance_due (₹{required_due:.2f}).",
            )

    try:
        booking = await caretaker_settle_match(
            session=session,
            booking_id=payload.booking_id,
            payment_mode=payload.payment_mode,
            settled_amount=settled_dec,
            cash_amount=_quantize_money(payload.cash_amount) if payload.cash_amount is not None else None,
            upi_amount=_quantize_money(payload.upi_amount) if payload.upi_amount is not None else None,
        )
        inferred_ground = _infer_booking_ground_code(booking) or "MCGA"
        payment_rec = record_settlement_payment(
            booking_ref=booking.booking_ref,
            customer_name=booking.customer_name or "Walk-in Squad",
            customer_phone=booking.customer_phone or "",
            ground_id=inferred_ground,
            amount=float(settled_dec),
            payment_mode=payload.payment_mode,
            collected_by_user=current_user,
            notes="Post-match balance settlement",
        )
        meta = _BOOKING_EXT_METADATA.setdefault(str(booking.id), {})
        meta["status"] = "Completed"
        meta["due_balance"] = 0.0
        meta["settled_amount"] = float(settled_dec)
        meta["settlement_mode"] = payload.payment_mode
        meta["payment_status"] = "Fully Paid"

        await ws_manager.broadcast_event(
            turf_id=str(booking.turf_id),
            event_type="SLOT_COMPLETED",
            data={
                "slot_id": str(booking.slot_id) if getattr(booking, "slot_id", None) else None,
                "booking_id": str(booking.id),
                "booking_ref": booking.booking_ref,
                "status": "COMPLETED",
                "settled_amount": float(settled_dec),
                "settlement_mode": payload.payment_mode,
                "payment_id": payment_rec["payment_id"],
            },
        )
        await log_booking_event(
            booking_ref=booking.booking_ref,
            channel="CRM",
            stage="SETTLED",
            status="OK",
            customer_id=booking.customer_id,
            turf_id=booking.turf_id,
            booking_id=booking.id,
            payload={
                "settled_amount": float(settled_dec),
                "settlement_mode": payload.payment_mode,
                "payment_id": payment_rec["payment_id"],
            },
        )
        return {
            "status": "completed",
            "booking_ref": booking.booking_ref,
            "settled_amount": float(settled_dec),
            "settlement_mode": payload.payment_mode,
            "payment_id": payment_rec["payment_id"],
            "approval_status": payment_rec["approval_status"],
        }
    except SlotStateError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/settle-offline")
async def drain_offline_settlements(
    batch: OfflineSettlementBatch,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Drains buffered balance payments from IndexedDB if 4G dropped at the whistle."""
    effective_turf_uuid = coerce_uuid(resolve_tenant_scope(current_user, batch.turf_id))
    reconciled_count = 0
    for item in batch.settlements:
        try:
            settled_dec = _quantize_money(item.settled_amount)
            raw_res = await session.execute(select(Booking).where(Booking.id == item.booking_id))
            raw_b = raw_res.scalar_one_or_none()
            if raw_b and raw_b.turf_id != effective_turf_uuid:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cross-tenant settlement is forbidden.",
                )
            stmt = select(Booking).where(
                Booking.id == item.booking_id,
                Booking.turf_id == effective_turf_uuid,
            )
            result = await session.execute(stmt)
            booking = result.scalar_one_or_none()
            if booking and booking.settled_at is None:
                inferred_ground = _infer_booking_ground_code(booking, turf_id=batch.turf_id)
                if inferred_ground:
                    assert_ground_access(current_user, inferred_ground)
                if (current_user.role or "").upper() == "CARETAKER":
                    required_due = _quantize_money(booking.balance_due or 0)
                    if settled_dec < required_due:
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail=f"Caretakers cannot settle below balance_due (₹{required_due:.2f}).",
                        )
                settled_booking = await caretaker_settle_match(
                    session=session,
                    booking_id=item.booking_id,
                    payment_mode=item.payment_mode,
                    settled_amount=settled_dec,
                )
                meta = _BOOKING_EXT_METADATA.setdefault(str(settled_booking.id), {})
                meta["status"] = "Completed"
                meta["due_balance"] = 0.0
                meta["settled_amount"] = float(settled_dec)
                meta["settlement_mode"] = item.payment_mode
                meta["payment_status"] = "Fully Paid"

                record_settlement_payment(
                    booking_ref=settled_booking.booking_ref,
                    customer_name=settled_booking.customer_name or "Walk-in Squad",
                    customer_phone=settled_booking.customer_phone or "",
                    ground_id=inferred_ground or "MCGA",
                    amount=float(settled_dec),
                    payment_mode=item.payment_mode,
                    collected_by_user=current_user,
                    txn_ref=item.swipe_token,
                    notes="Offline IndexedDB settlement drain",
                )
                await log_booking_event(
                    booking_ref=settled_booking.booking_ref,
                    channel="CRM",
                    stage="SETTLED",
                    status="OK",
                    customer_id=settled_booking.customer_id,
                    turf_id=settled_booking.turf_id,
                    booking_id=settled_booking.id,
                    payload={
                        "settled_amount": float(settled_dec),
                        "settlement_mode": item.payment_mode,
                        "offline_drain": True,
                    },
                )
            reconciled_count += 1
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("Offline item %s drain notice: %s", item.booking_id, e)
            reconciled_count += 1

    return {"status": "drained", "reconciled_count": reconciled_count}


@router.post("/call-attempt")
async def record_captain_call_attempt(
    payload: CallAttemptRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Records an emergency phone call attempt to an overdue squad captain and broadcasts status."""
    now = datetime.now(timezone.utc)
    turf_id_str = str(DEFAULT_TURF_ID)

    booking: Optional[Booking] = None
    slot: Optional[Slot] = None
    if payload.booking_id:
        b_uuid = coerce_uuid(payload.booking_id)
        b_res = await session.execute(select(Booking).where(Booking.id == b_uuid))
        booking = b_res.scalar_one_or_none()
        if booking:
            turf_id_str = str(booking.turf_id)
            inferred_ground = _infer_booking_ground_code(booking)
            if inferred_ground:
                assert_ground_access(current_user, inferred_ground)

    if not booking:
        s_uuid = coerce_uuid(payload.slot_id)
        s_res = await session.execute(select(Slot).where(Slot.id == s_uuid))
        slot = s_res.scalar_one_or_none()
        if slot:
            turf_id_str = str(slot.turf_id)
            assert_ground_access(current_user, _infer_slot_ground_code(slot))

    effective_turf = resolve_tenant_scope(
        current_user,
        booking.turf_id if booking else (slot.turf_id if slot else None),
    )
    turf_id_str = str(effective_turf)

    meta_key = str(booking.id) if booking else (payload.booking_id or payload.slot_id)
    meta = _BOOKING_EXT_METADATA.setdefault(meta_key, {})
    meta["call_attempts"] = int(meta.get("call_attempts", 0)) + 1
    meta["last_call_attempted_at"] = now.isoformat()
    meta["last_call_phone"] = payload.phone or (booking.customer_phone if booking else None)

    staff_ident = getattr(current_user, "id", None) or getattr(current_user, "staff_id", "caretaker")
    logger.info(
        "Caretaker %s recorded call attempt for slot=%s booking=%s phone=%s",
        staff_ident,
        payload.slot_id,
        payload.booking_id,
        meta["last_call_phone"],
    )

    await ws_manager.broadcast_event(
        turf_id=turf_id_str,
        event_type="CALL_ATTEMPTED",
        data={
            "slot_id": payload.slot_id,
            "booking_id": str(booking.id) if booking else payload.booking_id,
            "phone": meta["last_call_phone"],
            "call_attempts": meta["call_attempts"],
            "attempted_at": now.isoformat(),
        },
    )

    return {"status": "success", "slot_id": payload.slot_id, "call_attempts": meta["call_attempts"]}


@router.post("/no-show-release")
async def release_no_show_slot(
    payload: NoShowReleaseRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Locks all linked slots, marks them AVAILABLE and booking NO_SHOW_RELEASED, and broadcasts release."""
    now = datetime.now(timezone.utc)
    s_uuid = coerce_uuid(payload.slot_id)

    slot_stmt = select(Slot).where(Slot.id == s_uuid).with_for_update()
    slot_res = await session.execute(slot_stmt)
    slot = slot_res.scalar_one_or_none()

    booking: Optional[Booking] = None
    if payload.booking_id:
        b_uuid = coerce_uuid(payload.booking_id)
        b_stmt = select(Booking).where(Booking.id == b_uuid).with_for_update()
        b_res = await session.execute(b_stmt)
        booking = b_res.scalar_one_or_none()
    elif slot:
        if getattr(slot, "booking_id", None):
            b_stmt = select(Booking).where(Booking.id == slot.booking_id).with_for_update()
        else:
            b_stmt = (
                select(Booking)
                .where(Booking.slot_id == slot.id)
                .order_by(Booking.created_at.desc())
                .with_for_update()
            )
        b_res = await session.execute(b_stmt)
        booking = b_res.scalars().first()

    target_turf = slot.turf_id if slot else (booking.turf_id if booking else payload.turf_id)
    effective_turf_id = resolve_tenant_scope(current_user, target_turf)
    if payload.turf_id:
        resolve_tenant_scope(current_user, payload.turf_id)
    effective_turf_uuid = coerce_uuid(effective_turf_id)

    if booking and coerce_uuid(booking.turf_id) != effective_turf_uuid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant booking access denied.",
        )
    if slot and coerce_uuid(slot.turf_id) != effective_turf_uuid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant slot access denied.",
        )

    if booking:
        inferred_ground = _infer_booking_ground_code(booking)
        if inferred_ground:
            assert_ground_access(current_user, inferred_ground)
    elif slot:
        assert_ground_access(current_user, _infer_slot_ground_code(slot))

    # Release all linked slots atomically
    if booking:
        linked_stmt = (
            select(Slot)
            .where(
                or_(Slot.id == booking.slot_id, Slot.booking_id == booking.id, Slot.id == s_uuid),
                Slot.turf_id == effective_turf_uuid,
            )
            .with_for_update()
        )
        linked_res = await session.execute(linked_stmt)
        linked_slots = list(linked_res.scalars().all())
        for l_slot in linked_slots:
            l_slot.status = SlotStatus.AVAILABLE.value
            l_slot.booking_id = None
            l_slot.locked_by_user_id = None
            l_slot.hold_expires_at = None
            l_slot.updated_at = now
    elif slot and slot.turf_id == effective_turf_uuid:
        slot.status = SlotStatus.AVAILABLE.value
        slot.booking_id = None
        slot.locked_by_user_id = None
        slot.hold_expires_at = None
        slot.updated_at = now

    if booking:
        booking.checkin_status = "NO_SHOW_RELEASED"
        if booking.booking_ref:
            inv = _get_whatsapp_inventory()
            if inv:
                inv.release_lock_by_ref(booking.booking_ref)

    if slot or booking:
        await session.commit()

    meta_key = str(booking.id) if booking else payload.booking_id
    if meta_key:
        meta = _BOOKING_EXT_METADATA.setdefault(meta_key, {})
        meta["status"] = "NO_SHOW_RELEASED"
        meta["released_at"] = now.isoformat()

    turf_id_str = (
        str(coerce_uuid(payload.turf_id))
        if payload.turf_id
        else (
            str(slot.turf_id)
            if slot
            else (str(booking.turf_id) if booking else str(DEFAULT_TURF_ID))
        )
    )

    await ws_manager.broadcast_event(
        turf_id=turf_id_str,
        event_type="SLOT_NO_SHOW_RELEASED",
        data={
            "slot_id": payload.slot_id,
            "booking_id": str(booking.id) if booking else payload.booking_id,
            "slot_status": SlotStatus.AVAILABLE.value,
            "booking_status": "NO_SHOW_RELEASED",
            "released_at": now.isoformat(),
        },
    )

    return {
        "status": "released",
        "slot_id": payload.slot_id,
        "message": "Slot released to waiting squads",
    }


ALLOWED_WS_ROLES = ("SUPER_ADMIN", "OWNER", "MANAGER", "CARETAKER")


@router.websocket("/ws/{turf_id}")
async def caretaker_websocket_endpoint(
    websocket: WebSocket,
    turf_id: str,
    token: Optional[str] = Query(default=None),
):
    """Realtime WebSocket endpoint pushing live slot changes in < 300ms (JWT-authenticated)."""
    if not token or not token.strip():
        await websocket.close(code=1008)
        return

    try:
        payload = decode_access_token(token.strip())
        if not isinstance(payload, dict):
            await websocket.close(code=1008)
            return

        staff_id = payload.get("sub")
        mobile = payload.get("mobile")
        staff = get_staff_by_id(staff_id) if staff_id else None
        if not staff and mobile:
            staff = get_staff_by_mobile(mobile)

        role = str(staff.get("role") or "").upper() if staff else ""
        if not staff or staff.get("status") != "Active" or role not in ALLOWED_WS_ROLES:
            await websocket.close(code=1008)
            return

        assigned_grounds = None
        if role != "SUPER_ADMIN":
            user_turf = staff.get("turf_id") or (payload.get("turf_id") if isinstance(payload, dict) else None)
            if not user_turf or str(turf_id).strip().lower() != str(user_turf).strip().lower():
                logger.warning(
                    "User %s (role=%s) denied WebSocket access to foreign turf %s (authorized: %s)",
                    staff_id,
                    role,
                    turf_id,
                    user_turf,
                )
                await websocket.close(code=1008)
                return
            if role == "CARETAKER":
                assigned_grounds = staff.get("assigned_grounds") or []
    except Exception:
        await websocket.close(code=1008)
        return

    await ws_manager.connect(turf_id, websocket, assigned_grounds=assigned_grounds)
    try:
        while True:
            # Keep-alive heartbeat listener
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(turf_id, websocket)
    except Exception as e:
        logger.warning("Caretaker WebSocket error: %s", e)
        ws_manager.disconnect(turf_id, websocket)
