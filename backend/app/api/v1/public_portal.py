"""Consumer Web Portal Public REST API (`/api/v1`).

Provides zero-login discovery, live IST hourly slot matrix, 5-minute atomic slot
locks with Cashfree checkout order creation, immediate hold release, payment
verification, Match Pass retrieval, and idempotent `payment.captured` webhook
recovery for `WEB_PORTAL` bookings.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional
from urllib.parse import quote

try:
    from zoneinfo import ZoneInfo

    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")

import qrcode
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import mask_phone_number, verify_payment_signature
from backend.app.crud.booking import ZERO, handle_late_webhook, to_money
from backend.app.models.base import (
    BookingChannel,
    CheckinStatus,
    PaymentMode,
    PaymentStatus,
    SlotStatus,
    VoucherStatus,
)
from backend.app.models.booking import Booking
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
from backend.app.models.payment import Payment
from backend.app.models.pitch import Pitch
from backend.app.models.portal_lock import PortalSlotLock
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf
from backend.app.models.voucher import CreditVoucher
from backend.app.services.cashfree_service import (
    cashfree_service,
    get_cashfree_webhook_secret,
    verify_cashfree_webhook_signature,
)
from backend.app.services.event_logger import log_booking_event
from backend.app.services.tenant_config import get_configured_advance_per_hour_sync
from backend.app.services.websocket_manager import ws_manager

logger = logging.getLogger("pitchbox.public_portal")

router = APIRouter(tags=["Consumer Web Portal"])

PORTAL_HOLD_MINUTES = 5
PORTAL_HOLD_SECONDS = 300
PLATFORM_FEE_PER_HOUR = Decimal("20.00")
PRIME_START_HOUR = 18
PRIME_END_HOUR_EXCLUSIVE = 4
DEFAULT_OPEN_HOUR = 6
DEFAULT_CLOSE_HOUR = 2  # Next-day 02:00 IST (20 hourly slots: 06:00..01:00)

_PHONE_RE = re.compile(r"^[6-9]\d{9}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "turf").strip().lower()).strip("-")
    return slug or "turf"


def _effective_slug(turf: Turf) -> str:
    raw = getattr(turf, "slug", None)
    if raw and str(raw).strip():
        return str(raw).strip().lower()
    return _slugify(turf.name)


def _normalize_indian_phone(raw: str) -> str:
    digits = "".join(ch for ch in str(raw or "") if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not _PHONE_RE.match(digits):
        raise ValueError("Enter a valid 10-digit Indian mobile number (e.g., 9876543210).")
    return digits


def _to_utc_slot_window(date_str: str, start_time_str: str) -> tuple[datetime, datetime, bool]:
    """Converts IST date + 'HH:MM' slot start into UTC (start_utc, end_utc, is_peak).

    Hours 00:00–03:59 belong to the overnight tail of the selected sports day.
    """
    if not _DATE_RE.match(date_str or ""):
        raise HTTPException(status_code=422, detail="date must use YYYY-MM-DD format.")
    if not _TIME_RE.match(start_time_str or ""):
        raise HTTPException(status_code=422, detail=f"Invalid time slot '{start_time_str}'. Use HH:MM.")

    d = date.fromisoformat(date_str)
    hh, mm = map(int, start_time_str.split(":"))
    slot_date = d + timedelta(days=1) if hh < PRIME_END_HOUR_EXCLUSIVE else d
    start_ist = datetime(slot_date.year, slot_date.month, slot_date.day, hh, mm, tzinfo=IST)
    end_ist = start_ist + timedelta(hours=1)
    is_peak = hh >= PRIME_START_HOUR or hh < PRIME_END_HOUR_EXCLUSIVE
    return start_ist.astimezone(timezone.utc), end_ist.astimezone(timezone.utc), is_peak


def _format_12h(dt_ist: datetime) -> str:
    return dt_ist.strftime("%I:%M %p").lstrip("0")


def _day_part_for_hour(hour: int) -> str:
    if 4 <= hour < 12:
        return "Morning"
    if 12 <= hour < 16:
        return "Afternoon"
    if 16 <= hour < 22:
        return "Evening"
    return "Late Night"


def _operating_hours_sequence() -> List[int]:
    """06:00 through 01:00 next morning (20 consecutive IST hourly slots)."""
    return list(range(DEFAULT_OPEN_HOUR, 24)) + list(range(0, DEFAULT_CLOSE_HOUR))


def _sport_matches(query_sport: str, pitches: List[Pitch]) -> bool:
    needle = query_sport.strip().lower()
    if not needle or needle == "all":
        return True
    alias_map = {
        "5v5": ("5s", "5v5", "5-a-side"),
        "7v7": ("7s", "7v7", "7-a-side", "9s"),
        "box cricket": ("box", "cricket", "box cricket"),
        "cricket": ("cricket", "box"),
        "football": ("football", "soccer", "5s", "7s", "11s"),
    }
    terms = alias_map.get(needle, (needle,))
    for p in pitches:
        haystack = f"{p.sport or ''} {p.pitch_type or ''} {p.name or ''}".lower()
        if any(t in haystack for t in terms):
            return True
    return False


def _active_sports_from_pitches(pitches: List[Pitch]) -> List[str]:
    sports: List[str] = []
    seen = set()
    for p in pitches:
        pt = (p.pitch_type or "").strip().lower()
        sp = (p.sport or "").strip().lower()
        candidates: List[str] = []
        if "5" in pt:
            candidates.append("5v5")
        if "7" in pt or "9" in pt:
            candidates.append("7v7")
        if "11" in pt:
            candidates.append("11v11")
        if "box" in pt or "cricket" in sp:
            candidates.append("Box Cricket")
        if not candidates and sp:
            candidates.append(sp.title())
        for c in candidates:
            if c not in seen:
                seen.add(c)
                sports.append(c)
    return sports or ["5v5", "7v7", "Box Cricket"]


def _maps_url_for_turf(turf: Turf) -> str:
    explicit = getattr(turf, "maps_url", None)
    if explicit and str(explicit).strip():
        return str(explicit).strip()
    parts = [turf.name, getattr(turf, "area", None), getattr(turf, "city", None), "India"]
    query = ", ".join(p.strip() for p in parts if p and p.strip())
    return f"https://www.google.com/maps/search/?api=1&query={quote(query)}"


def _generate_portal_booking_ref() -> str:
    return f"#PB-{uuid.uuid4().hex[:6].upper()}"


def _generate_qr_data_url(payload_text: str) -> str:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(payload_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#111827", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _calc_slot_tariff(turf: Turf, is_peak: bool) -> Decimal:
    std = to_money(turf.hourly_rate_standard if turf.hourly_rate_standard is not None else 800)
    prm = to_money(turf.hourly_rate_prime if turf.hourly_rate_prime is not None else max(std, Decimal("1200.00")))
    return prm if is_peak else std


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def _resolve_venue(session: AsyncSession, venue_id_or_slug: str) -> Turf:
    raw = (venue_id_or_slug or "").strip()
    if not raw:
        raise HTTPException(status_code=404, detail="Venue not found.")

    turf: Optional[Turf] = None
    try:
        tid = uuid.UUID(raw)
        turf = await session.get(Turf, tid)
    except ValueError:
        pass

    if turf is None:
        res = await session.execute(select(Turf))
        all_turfs = res.scalars().all()
        target = raw.lower()
        for t in all_turfs:
            if _effective_slug(t) == target or _slugify(t.name) == target:
                turf = t
                break

    if turf is None or not getattr(turf, "is_public", True):
        raise HTTPException(
            status_code=404,
            detail=f"No active public turf found for '{venue_id_or_slug}'.",
        )
    return turf


async def _validate_voucher(
    session: AsyncSession,
    turf_id: uuid.UUID,
    coupon_code: Optional[str],
    customer_phone: Optional[str] = None,
    lock_row: bool = False,
) -> tuple[Optional[CreditVoucher], Decimal, Optional[str]]:
    """Validates a store credit voucher/coupon code against turf, status, expiry, and active locks."""
    raw = (coupon_code or "").strip().upper()
    if not raw:
        return None, ZERO, None

    now_utc = datetime.now(timezone.utc)
    stmt = select(CreditVoucher).where(
        CreditVoucher.turf_id == turf_id,
        CreditVoucher.status == VoucherStatus.ACTIVE.value,
    )
    if lock_row:
        stmt = stmt.with_for_update()
    res = await session.execute(stmt)
    candidates = res.scalars().all()

    matched: Optional[CreditVoucher] = None
    for v in candidates:
        v_code = (getattr(v, "code", None) or "").strip().upper()
        if v_code == raw or str(v.id)[:8].upper() == raw:
            matched = v
            break

    if matched is None:
        raise HTTPException(
            status_code=422,
            detail=f"Coupon or credit voucher '{raw}' is invalid or already redeemed for this venue.",
        )

    exp = _ensure_utc(matched.expires_at)
    if exp is not None and exp <= now_utc:
        matched.status = VoucherStatus.EXPIRED.value
        await session.commit()
        raise HTTPException(
            status_code=422,
            detail=f"Voucher '{raw}' has expired. Store credit vouchers are valid for 90 days from issue.",
        )

    if customer_phone:
        try:
            norm_req = _normalize_indian_phone(customer_phone)
            v_digits = "".join(ch for ch in str(matched.customer_phone or "") if ch.isdigit())
            if v_digits and len(v_digits) >= 10 and v_digits[-10:] != norm_req:
                raise HTTPException(
                    status_code=422,
                    detail=f"Voucher '{raw}' is linked to a different mobile number.",
                )
        except ValueError:
            pass

    active_lock_res = await session.execute(
        select(PortalSlotLock.id).where(
            PortalSlotLock.voucher_id == matched.id,
            PortalSlotLock.status == "LOCKED",
            PortalSlotLock.expires_at > now_utc,
        )
    )
    if active_lock_res.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Voucher '{raw}' is currently applied to another active checkout hold. Complete or release that hold first.",
        )

    return matched, to_money(matched.amount), raw


async def _build_match_pass_payload(
    session: AsyncSession,
    booking: Booking,
    turf: Optional[Turf] = None,
    pitch: Optional[Pitch] = None,
    lock: Optional[PortalSlotLock] = None,
) -> Dict[str, Any]:
    if turf is None:
        turf = await session.get(Turf, booking.turf_id)
    if pitch is None:
        pitch = await session.get(Pitch, booking.pitch_id)

    slot = await session.get(Slot, booking.slot_id) if booking.slot_id else None
    start_utc = _ensure_utc(slot.start_time) if slot else _ensure_utc(booking.created_at)
    start_ist = start_utc.astimezone(IST) if start_utc else datetime.now(IST)
    duration_mins = int(booking.duration_minutes or 60)
    end_ist = start_ist + timedelta(minutes=duration_mins)
    hours = max(1, int(round(duration_mins / 60.0)))

    total_amount = float(to_money(booking.total_amount))
    discount = float(to_money(booking.discount))
    paid_online = float(to_money(booking.advance_paid))
    balance_due = float(to_money(booking.balance_due))
    platform_fee = float(to_money(PLATFORM_FEE_PER_HOUR * Decimal(str(hours))))

    clean_ref = (booking.booking_ref or "").strip()
    if not clean_ref.startswith("#"):
        clean_ref = f"#{clean_ref}"

    qr_payload = json.dumps(
        {
            "ref": clean_ref,
            "venue": turf.name if turf else "BoxMyPitch Turf",
            "date": start_ist.strftime("%Y-%m-%d"),
            "start": start_ist.strftime("%H:%M"),
            "hours": hours,
            "paid": paid_online,
            "due": balance_due,
        },
        separators=(",", ":"),
    )
    qr_data_url = _generate_qr_data_url(qr_payload)

    venue_name = turf.name if turf else "BoxMyPitch Turf"
    maps_url = _maps_url_for_turf(turf) if turf else "https://www.google.com/maps"
    date_display = start_ist.strftime("%a, %d %b %Y")
    time_range_display = f"{_format_12h(start_ist)} – {_format_12h(end_ist)} IST"

    share_text = (
        f"Match Confirmed at {venue_name}!\n"
        f"Pass: {clean_ref}\n"
        f"Pitch: {pitch.name if pitch else 'Main Pitch'}\n"
        f"When: {date_display} | {time_range_display}\n"
        f"Paid Online: ₹{paid_online:,.0f} | Balance at Turf: ₹{balance_due:,.0f}\n"
        f"Directions: {maps_url}"
    )

    return {
        "booking_id": str(booking.id),
        "booking_ref": clean_ref,
        "booking_channel": booking.booking_channel,
        "status": "CONFIRMED",
        "checkin_status": booking.checkin_status,
        "venue": {
            "id": str(turf.id) if turf else str(booking.turf_id),
            "slug": _effective_slug(turf) if turf else "",
            "name": venue_name,
            "city": getattr(turf, "city", None) or "Kerala",
            "area": getattr(turf, "area", None) or "",
            "phone": turf.phone if turf else "",
            "maps_url": maps_url,
            "thumbnail_url": getattr(turf, "thumbnail_url", None),
        },
        "pitch": {
            "id": str(pitch.id) if pitch else str(booking.pitch_id),
            "name": pitch.name if pitch else "Main Pitch",
            "sport": pitch.sport if pitch else "football",
            "pitch_type": pitch.pitch_type if pitch else "7s",
        },
        "player": {
            "name": booking.customer_name or "Player",
            "phone_masked": mask_phone_number(booking.customer_phone),
        },
        "schedule": {
            "date": start_ist.strftime("%Y-%m-%d"),
            "date_display": date_display,
            "start_time": start_ist.strftime("%H:%M"),
            "end_time": end_ist.strftime("%H:%M"),
            "time_range_ist": time_range_display,
            "hours": hours,
            "duration_minutes": duration_mins,
        },
        "payment": {
            "mode": booking.payment_mode or "UPI_ADVANCE",
            "total_tariff": total_amount,
            "discount": discount,
            "paid_online": paid_online,
            "balance_due": balance_due,
            "platform_fee": platform_fee,
            "platform_fee_note": "Includes ₹20/hr + GST BoxMyPitch platform fee",
            "txn_ref": (lock.txn_ref if lock and lock.txn_ref else None),
            "coupon_code": (lock.coupon_code if lock and lock.coupon_code else None),
        },
        "qr_data_url": qr_data_url,
        "whatsapp_share_url": f"https://wa.me/?text={quote(share_text)}",
        "confirmed_at": (booking.created_at or datetime.now(timezone.utc)).isoformat(),
    }


async def _release_lock_slots(
    session: AsyncSession,
    lock: PortalSlotLock,
    new_status: str = "RELEASED",
) -> int:
    now_utc = datetime.now(timezone.utc)
    try:
        slot_ids = [uuid.UUID(sid) for sid in json.loads(lock.slot_ids_json or "[]")]
    except Exception:
        slot_ids = []

    released_count = 0
    if slot_ids:
        res = await session.execute(
            update(Slot)
            .where(
                Slot.id.in_(slot_ids),
                Slot.status == SlotStatus.HELD.value,
                Slot.locked_by_user_id == lock.id,
            )
            .values(
                status=SlotStatus.AVAILABLE.value,
                locked_by_user_id=None,
                hold_expires_at=None,
                updated_at=now_utc,
            )
        )
        released_count = int(res.rowcount or 0)

    lock.status = new_status
    lock.updated_at = now_utc
    await session.commit()

    await ws_manager.broadcast_event(
        turf_id=str(lock.turf_id),
        event_type="SLOT_AVAILABLE",
        data={
            "lock_id": lock.id,
            "slot_ids": [str(s) for s in slot_ids],
            "status": "AVAILABLE",
            "reason": new_status,
        },
    )
    return released_count


async def _finalize_portal_lock_to_booking(
    session: AsyncSession,
    lock: PortalSlotLock,
    txn_ref: str,
    amount_paid: Decimal,
    now_utc: Optional[datetime] = None,
) -> tuple[Booking, Dict[str, Any]]:
    """Atomically converts a valid PortalSlotLock into a confirmed WEB_PORTAL Booking."""
    now = now_utc or datetime.now(timezone.utc)
    turf = await session.get(Turf, lock.turf_id)
    pitch = await session.get(Pitch, lock.pitch_id)

    slot_ids = [uuid.UUID(sid) for sid in json.loads(lock.slot_ids_json or "[]")]
    if not slot_ids:
        raise HTTPException(status_code=409, detail="Lock contains no slot references.")

    slots_res = await session.execute(
        select(Slot)
        .where(Slot.id.in_(slot_ids))
        .order_by(Slot.start_time.asc())
        .with_for_update()
    )
    slots = list(slots_res.scalars().all())
    if not slots:
        raise HTTPException(status_code=409, detail="Locked slots no longer exist.")

    primary_slot = slots[0]
    for s in slots:
        s.status = SlotStatus.BOOKED.value
        s.hold_expires_at = None
        s.updated_at = now

    is_full = lock.payment_mode.upper() == "FULL"
    paid_dec = to_money(amount_paid)
    discount_dec = to_money(lock.discount_amount)
    total_dec = to_money(lock.total_tariff)
    balance_dec = max(ZERO, to_money(total_dec - discount_dec - paid_dec))
    hours = max(1, int(lock.hours or len(slots)))
    platform_fee = to_money(PLATFORM_FEE_PER_HOUR * Decimal(str(hours)))
    owner_share = max(ZERO, to_money(paid_dec - platform_fee))

    booking_ref = lock.booking_ref or _generate_portal_booking_ref()
    payment_mode_db = PaymentMode.UPI_FULL.value if is_full else PaymentMode.UPI_ADVANCE.value

    booking = Booking(
        id=uuid.uuid4(),
        customer_id=lock.customer_id or "cust_demo_001",
        booking_ref=booking_ref,
        turf_id=lock.turf_id,
        pitch_id=lock.pitch_id,
        slot_id=primary_slot.id,
        ground_id=pitch.name[:30] if pitch and pitch.name else None,
        customer_phone=f"+91{lock.customer_phone}" if len(lock.customer_phone) == 10 else lock.customer_phone,
        customer_name=lock.customer_name,
        duration_minutes=hours * 60,
        unit_rate_snapshot=to_money(total_dec / Decimal(str(hours))),
        total_amount=total_dec,
        discount=discount_dec,
        advance_paid=paid_dec,
        balance_due=balance_dec,
        payment_mode=payment_mode_db,
        booking_channel=BookingChannel.WEB_PORTAL.value,
        notes=f"WEB_PORTAL booking | lock_id={lock.id}"
        + (f" | coupon={lock.coupon_code}" if lock.coupon_code else ""),
        checkin_status=CheckinStatus.PENDING.value,
        created_at=now,
        updated_at=now,
    )
    session.add(booking)
    await session.flush()

    for s in slots:
        s.booking_id = booking.id

    # Mark voucher redeemed if applied (serialized via row lock to prevent double-spend)
    if lock.voucher_id:
        v_res = await session.execute(
            select(CreditVoucher)
            .where(CreditVoucher.id == lock.voucher_id)
            .with_for_update()
        )
        voucher = v_res.scalar_one_or_none()
        if voucher is None or (
            voucher.status != VoucherStatus.ACTIVE.value
            and voucher.redeemed_booking_id != booking.id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Applied store credit voucher has already been redeemed by another booking.",
            )
        if voucher.status == VoucherStatus.ACTIVE.value:
            voucher.status = VoucherStatus.REDEEMED.value
            voucher.redeemed_booking_id = booking.id
            voucher.redeemed_at = now

    # Create Payment record (guard uniqueness on transaction_id)
    effective_txn = (txn_ref or f"CF_{lock.id}").strip()
    existing_pmt = await session.execute(
        select(Payment).where(Payment.transaction_id == effective_txn)
    )
    if existing_pmt.scalar_one_or_none() is None:
        session.add(
            Payment(
                id=uuid.uuid4(),
                customer_id=lock.customer_id or "cust_demo_001",
                turf_id=lock.turf_id,
                booking_id=booking.id,
                amount=paid_dec,
                payment_mode="CASHFREE_UPI" if paid_dec > ZERO else PaymentMode.VOUCHER.value,
                transaction_id=effective_txn,
                status=PaymentStatus.COMPLETED.value,
                created_at=now,
                updated_at=now,
            )
        )

    # Escrow & Turf Balance (universal ₹20/hr platform fee)
    session.add(
        TurfEscrowLedger(
            id=uuid.uuid4(),
            customer_id=lock.customer_id or "cust_demo_001",
            turf_id=lock.turf_id,
            booking_id=booking.id,
            total_collected=paid_dec,
            turf_owner_share=owner_share,
            platform_fee=platform_fee,
            settlement_status="PENDING_KYC",
            created_at=now,
        )
    )

    tb_res = await session.execute(
        select(TurfBalance).where(TurfBalance.turf_id == lock.turf_id).with_for_update()
    )
    tb = tb_res.scalar_one_or_none()
    if tb:
        tb.balance = to_money((tb.balance or ZERO) + owner_share)
        tb.platform_revenue = to_money((tb.platform_revenue or ZERO) + platform_fee)
        tb.updated_at = now
    else:
        session.add(
            TurfBalance(
                id=uuid.uuid4(),
                customer_id=lock.customer_id or "cust_demo_001",
                turf_id=lock.turf_id,
                balance=owner_share,
                platform_revenue=platform_fee,
                platform_dues=ZERO,
                created_at=now,
                updated_at=now,
            )
        )

    lock.status = "CONFIRMED"
    lock.booking_id = booking.id
    lock.booking_ref = booking_ref
    lock.txn_ref = effective_txn
    lock.updated_at = now

    await session.commit()
    await session.refresh(booking)

    await ws_manager.broadcast_event(
        turf_id=str(lock.turf_id),
        event_type="SLOT_BOOKED",
        data={
            "slot_id": str(primary_slot.id),
            "slot_ids": [str(s.id) for s in slots],
            "booking_ref": booking_ref,
            "channel": BookingChannel.WEB_PORTAL.value,
            "customer_name": lock.customer_name,
            "balance_due": float(balance_dec),
            "status": "GREEN",
        },
    )

    await log_booking_event(
        booking_ref=booking_ref,
        channel=BookingChannel.WEB_PORTAL.value,
        stage="BOOKING_CONFIRMED",
        status="OK",
        customer_id=lock.customer_id,
        turf_id=lock.turf_id,
        is_demo=bool(getattr(turf, "is_demo", False)) if turf else False,
        booking_id=booking.id,
        payload={
            "lock_id": lock.id,
            "txn_ref": effective_txn,
            "paid_online": float(paid_dec),
            "platform_fee": float(platform_fee),
            "payment_mode": lock.payment_mode,
        },
    )

    pass_payload = await _build_match_pass_payload(
        session=session,
        booking=booking,
        turf=turf,
        pitch=pitch,
        lock=lock,
    )
    return booking, pass_payload


# ---------------------------------------------------------------------------
# Request / Response Schemas
# ---------------------------------------------------------------------------


class CouponPreviewRequest(BaseModel):
    court_id: str
    date: str
    start_times: List[str] = Field(..., min_length=1, max_length=6)
    payment_mode: Literal["ADVANCE", "FULL"] = "ADVANCE"
    coupon_code: str = Field(..., min_length=2, max_length=64)
    customer_phone: Optional[str] = None


class SlotLockRequest(BaseModel):
    court_id: str
    date: str
    start_times: List[str] = Field(..., min_length=1, max_length=6)
    customer_name: str = Field(..., min_length=2, max_length=100)
    customer_phone: str = Field(..., min_length=10, max_length=16)
    payment_mode: Literal["ADVANCE", "FULL"] = "ADVANCE"
    coupon_code: Optional[str] = Field(default=None, max_length=64)

    @field_validator("customer_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = " ".join((v or "").strip().split())
        if len(cleaned) < 2:
            raise ValueError("Enter player name (at least 2 characters).")
        return cleaned

    @field_validator("customer_phone")
    @classmethod
    def clean_phone(cls, v: str) -> str:
        return _normalize_indian_phone(v)

    @field_validator("start_times")
    @classmethod
    def clean_times(cls, v: List[str]) -> List[str]:
        unique = sorted({t.strip() for t in v if t and t.strip()})
        if not unique:
            raise ValueError("Select at least one time slot.")
        for t in unique:
            if not _TIME_RE.match(t):
                raise ValueError(f"Invalid slot time '{t}'. Expected HH:MM.")
        return unique


class VerifyBookingRequest(BaseModel):
    lock_id: str
    cashfree_order_id: Optional[str] = None
    payment_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/venues")
async def list_public_venues(
    city: Optional[str] = Query(None, description="Filter by city or area substring"),
    sport: Optional[str] = Query(None, description="Filter by sport chip (5v5, 7v7, Box Cricket)"),
    date_str: Optional[str] = Query(None, alias="date", description="Target IST date (YYYY-MM-DD)"),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Lists active public turfs with starting hourly tariff, sports, and advance_per_hour."""
    if date_str and not _DATE_RE.match(date_str):
        raise HTTPException(status_code=422, detail="date must use YYYY-MM-DD format.")

    turfs_res = await session.execute(select(Turf).order_by(Turf.name.asc()))
    turfs = [t for t in turfs_res.scalars().all() if getattr(t, "is_public", True)]

    pitches_res = await session.execute(select(Pitch))
    pitches_by_turf: Dict[uuid.UUID, List[Pitch]] = {}
    for p in pitches_res.scalars().all():
        pitches_by_turf.setdefault(p.turf_id, []).append(p)

    city_needle = (city or "").strip().lower()
    items: List[Dict[str, Any]] = []
    for t in turfs:
        t_city = (getattr(t, "city", None) or "").strip()
        t_area = (getattr(t, "area", None) or "").strip()
        if city_needle:
            searchable = f"{t_city} {t_area} {t.name}".lower()
            if city_needle not in searchable:
                continue

        t_pitches = pitches_by_turf.get(t.id, [])
        if sport and not _sport_matches(sport, t_pitches):
            continue

        adv_per_hr = float(get_configured_advance_per_hour_sync(turf=t))
        starting_rate = float(to_money(t.hourly_rate_standard if t.hourly_rate_standard is not None else 800))
        prime_rate = float(to_money(t.hourly_rate_prime if t.hourly_rate_prime is not None else max(starting_rate, 1200)))

        items.append(
            {
                "id": str(t.id),
                "slug": _effective_slug(t),
                "name": t.name,
                "city": t_city or "Kerala",
                "area": t_area or "Sports District",
                "thumbnail_url": getattr(t, "thumbnail_url", None),
                "maps_url": _maps_url_for_turf(t),
                "starting_rate": starting_rate,
                "prime_rate": prime_rate,
                "advance_per_hour": adv_per_hr,
                "active_sports": _active_sports_from_pitches(t_pitches),
                "pitch_count": len(t_pitches),
                "phone": t.phone,
            }
        )

    return {"venues": items, "total": len(items), "date": date_str or datetime.now(IST).date().isoformat()}


@router.get("/venues/{venue_id_or_slug}/slots")
async def get_venue_slots(
    venue_id_or_slug: str,
    court_id: Optional[str] = Query(None, description="Pitch UUID"),
    target_date: Optional[str] = Query(None, alias="date", description="IST date YYYY-MM-DD"),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Returns live IST hourly grid for a venue's selected pitch and date."""
    turf = await _resolve_venue(session, venue_id_or_slug)

    p_res = await session.execute(
        select(Pitch).where(Pitch.turf_id == turf.id).order_by(Pitch.name.asc())
    )
    pitches = list(p_res.scalars().all())
    if not pitches:
        raise HTTPException(status_code=404, detail="No active pitches configured for this venue.")

    selected_pitch: Optional[Pitch] = None
    if court_id:
        try:
            cid = uuid.UUID(court_id)
            selected_pitch = next((p for p in pitches if p.id == cid), None)
        except ValueError:
            selected_pitch = next((p for p in pitches if p.name.lower() == court_id.lower()), None)
        if selected_pitch is None:
            raise HTTPException(status_code=404, detail="Requested pitch not found at this venue.")
    else:
        selected_pitch = pitches[0]

    now_utc = datetime.now(timezone.utc)
    now_ist = now_utc.astimezone(IST)
    date_str = (target_date or now_ist.date().isoformat()).strip()
    if not _DATE_RE.match(date_str):
        raise HTTPException(status_code=422, detail="date must use YYYY-MM-DD format.")
    d = date.fromisoformat(date_str)

    # Query DB slots covering 00:00 IST on d through 04:00 IST on d+1
    window_start_utc = datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=IST).astimezone(timezone.utc)
    window_end_utc = (datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=IST) + timedelta(days=1, hours=4)).astimezone(timezone.utc)

    s_res = await session.execute(
        select(Slot).where(
            Slot.turf_id == turf.id,
            Slot.pitch_id == selected_pitch.id,
            Slot.start_time >= window_start_utc,
            Slot.start_time < window_end_utc,
        )
    )
    db_slots = list(s_res.scalars().all())

    # Index DB slots by IST hour key "YYYY-MM-DD-HH:00"
    slot_by_key: Dict[str, Slot] = {}
    for s in db_slots:
        st_ist = _ensure_utc(s.start_time).astimezone(IST)
        key = f"{st_ist.date().isoformat()}-{st_ist.hour:02d}:00"
        slot_by_key[key] = s

    adv_per_hr = float(get_configured_advance_per_hour_sync(turf=turf))
    base_rate = float(to_money(turf.hourly_rate_standard if turf.hourly_rate_standard is not None else 800))
    prime_rate = float(to_money(turf.hourly_rate_prime if turf.hourly_rate_prime is not None else max(base_rate, 1200)))

    grid_slots: List[Dict[str, Any]] = []
    for hour in _operating_hours_sequence():
        slot_date = d + timedelta(days=1) if hour < PRIME_END_HOUR_EXCLUSIVE else d
        start_ist = datetime(slot_date.year, slot_date.month, slot_date.day, hour, 0, tzinfo=IST)
        end_ist = start_ist + timedelta(hours=1)
        is_peak = hour >= PRIME_START_HOUR or hour < PRIME_END_HOUR_EXCLUSIVE
        is_past = start_ist <= now_ist
        hhmm = f"{hour:02d}:00"
        key = f"{slot_date.isoformat()}-{hhmm}"
        db_slot = slot_by_key.get(key)

        slot_status: Literal["AVAILABLE", "LOCKED", "BOOKED"] = "AVAILABLE"
        hold_expires_iso: Optional[str] = None
        tariff = float(_calc_slot_tariff(turf, is_peak))
        slot_id_str = f"virtual-{selected_pitch.id}-{date_str}-{hour:02d}00"

        if db_slot is not None:
            slot_id_str = str(db_slot.id)
            if db_slot.price is not None:
                tariff = float(to_money(db_slot.price))
            raw_status = (db_slot.status or "AVAILABLE").upper()
            hold_exp = _ensure_utc(db_slot.hold_expires_at)
            if raw_status == SlotStatus.HELD.value:
                if hold_exp is not None and hold_exp > now_utc:
                    slot_status = "LOCKED"
                    hold_expires_iso = hold_exp.isoformat()
                else:
                    slot_status = "AVAILABLE"
            elif raw_status in (
                SlotStatus.BOOKED.value,
                SlotStatus.IN_PLAY.value,
                SlotStatus.COMPLETED.value,
                SlotStatus.LATE_OVERDUE.value,
            ):
                slot_status = "BOOKED"
            else:
                slot_status = "AVAILABLE"

        grid_slots.append(
            {
                "slot_id": slot_id_str,
                "start_time": hhmm,
                "end_time": f"{(hour + 1) % 24:02d}:00",
                "label": f"{_format_12h(start_ist)} – {_format_12h(end_ist)}",
                "start_iso": start_ist.isoformat(),
                "end_iso": end_ist.isoformat(),
                "day_part": _day_part_for_hour(hour),
                "status": slot_status,
                "price": tariff,
                "is_peak": is_peak,
                "is_cross_midnight": hour < PRIME_END_HOUR_EXCLUSIVE,
                "is_past": is_past,
                "hold_expires_at": hold_expires_iso,
            }
        )

    return {
        "venue": {
            "id": str(turf.id),
            "slug": _effective_slug(turf),
            "name": turf.name,
            "city": getattr(turf, "city", None) or "Kerala",
            "area": getattr(turf, "area", None) or "Sports District",
            "thumbnail_url": getattr(turf, "thumbnail_url", None),
            "maps_url": _maps_url_for_turf(turf),
            "advance_per_hour": adv_per_hr,
            "hourly_rate_standard": base_rate,
            "hourly_rate_prime": prime_rate,
            "phone": turf.phone,
            "rules_markdown": turf.rules_markdown,
        },
        "date": date_str,
        "server_time_ist": now_ist.isoformat(),
        "selected_court_id": str(selected_pitch.id),
        "pitches": [
            {
                "id": str(p.id),
                "name": p.name,
                "sport": p.sport,
                "pitch_type": p.pitch_type,
                "base_rate": base_rate,
                "prime_rate": prime_rate,
            }
            for p in pitches
        ],
        "slots": grid_slots,
    }


@router.post("/slots/coupon-preview")
async def preview_coupon(
    payload: CouponPreviewRequest,
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Previews coupon / 90-day store credit voucher discount before locking a slot."""
    try:
        pitch_uuid = uuid.UUID(payload.court_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid court_id UUID.")

    pitch = await session.get(Pitch, pitch_uuid)
    if not pitch:
        raise HTTPException(status_code=404, detail="Pitch not found.")
    turf = await session.get(Turf, pitch.turf_id)
    if not turf:
        raise HTTPException(status_code=404, detail="Venue not found.")

    total_tariff = ZERO
    for st in sorted(set(payload.start_times)):
        _, _, is_peak = _to_utc_slot_window(payload.date, st)
        total_tariff += _calc_slot_tariff(turf, is_peak)

    hours = max(1, len(set(payload.start_times)))
    adv_per_hr = to_money(get_configured_advance_per_hour_sync(turf=turf))
    base_payable = total_tariff if payload.payment_mode == "FULL" else min(total_tariff, to_money(adv_per_hr * Decimal(str(hours))))

    voucher, raw_discount, normalized_code = await _validate_voucher(
        session=session,
        turf_id=turf.id,
        coupon_code=payload.coupon_code,
        customer_phone=payload.customer_phone,
    )
    applied_discount = min(raw_discount, base_payable)
    payable_amount = max(ZERO, to_money(base_payable - applied_discount))
    balance_due = max(ZERO, to_money(total_tariff - applied_discount - payable_amount))

    return {
        "valid": True,
        "code": normalized_code,
        "voucher_amount": float(raw_discount),
        "discount_amount": float(applied_discount),
        "payable_amount": float(payable_amount),
        "balance_due": float(balance_due),
        "expires_at": _ensure_utc(voucher.expires_at).isoformat() if voucher else None,
        "message": f"Voucher {normalized_code} applied — ₹{float(applied_discount):,.0f} off online payment.",
    }


@router.post("/slots/lock", status_code=status.HTTP_201_CREATED)
async def lock_portal_slots(
    payload: SlotLockRequest,
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Atomically locks 1+ hourly IST slots for 5 minutes and initializes a Cashfree order/session."""
    try:
        pitch_uuid = uuid.UUID(payload.court_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid court_id UUID.")

    pitch = await session.get(Pitch, pitch_uuid)
    if not pitch:
        raise HTTPException(status_code=404, detail="Selected pitch not found.")
    turf = await session.get(Turf, pitch.turf_id)
    if not turf or not getattr(turf, "is_public", True):
        raise HTTPException(status_code=404, detail="Selected venue is not available for online booking.")

    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(seconds=PORTAL_HOLD_SECONDS)
    lock_id = f"LOCK-{uuid.uuid4().hex[:12].upper()}"

    # Validate optional voucher BEFORE acquiring slot locks
    voucher: Optional[CreditVoucher] = None
    voucher_amount = ZERO
    normalized_code: Optional[str] = None
    if payload.coupon_code and payload.coupon_code.strip():
        voucher, voucher_amount, normalized_code = await _validate_voucher(
            session=session,
            turf_id=turf.id,
            coupon_code=payload.coupon_code,
            customer_phone=payload.customer_phone,
            lock_row=True,
        )

    # Atomically claim or create every requested hourly Slot row
    locked_slots: List[Slot] = []
    total_tariff = ZERO
    try:
        for st in payload.start_times:
            start_utc, end_utc, is_peak = _to_utc_slot_window(payload.date, st)
            tariff = _calc_slot_tariff(turf, is_peak)

            existing_res = await session.execute(
                select(Slot)
                .where(
                    Slot.turf_id == turf.id,
                    Slot.pitch_id == pitch.id,
                    Slot.start_time == start_utc,
                )
                .with_for_update(skip_locked=True)
            )
            slot = existing_res.scalar_one_or_none()

            if slot is None:
                # Re-check without skip_locked to distinguish missing vs contended row
                plain_res = await session.execute(
                    select(Slot).where(
                        Slot.turf_id == turf.id,
                        Slot.pitch_id == pitch.id,
                        Slot.start_time == start_utc,
                    )
                )
                existing_plain = plain_res.scalar_one_or_none()
                if existing_plain is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Slot at {st} IST is currently locked by another player. Please pick another time.",
                    )

                slot = Slot(
                    id=uuid.uuid4(),
                    turf_id=turf.id,
                    pitch_id=pitch.id,
                    start_time=start_utc,
                    end_time=end_utc,
                    status=SlotStatus.HELD.value,
                    locked_by_user_id=lock_id,
                    hold_expires_at=expires_at,
                    price=tariff,
                    created_at=now_utc,
                    updated_at=now_utc,
                )
                session.add(slot)
                await session.flush()
            else:
                slot_exp = _ensure_utc(slot.hold_expires_at)
                is_expired_hold = slot.status == SlotStatus.HELD.value and (slot_exp is None or slot_exp <= now_utc)
                if slot.status != SlotStatus.AVAILABLE.value and not is_expired_hold:
                    reason = "already booked" if slot.status == SlotStatus.BOOKED.value else "temporarily locked"
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Slot at {st} IST is {reason}. Please choose a different time slot.",
                    )
                tariff = to_money(slot.price) if slot.price is not None else tariff
                slot.status = SlotStatus.HELD.value
                slot.locked_by_user_id = lock_id
                slot.hold_expires_at = expires_at
                slot.updated_at = now_utc

            total_tariff += to_money(tariff)
            locked_slots.append(slot)

        hours = len(locked_slots)
        adv_per_hr = to_money(get_configured_advance_per_hour_sync(turf=turf))
        platform_fee = to_money(PLATFORM_FEE_PER_HOUR * Decimal(str(hours)))
        base_payable = (
            total_tariff
            if payload.payment_mode == "FULL"
            else min(total_tariff, to_money(adv_per_hr * Decimal(str(hours))))
        )
        applied_discount = min(voucher_amount, base_payable) if voucher else ZERO
        payable_amount = max(ZERO, to_money(base_payable - applied_discount))
        balance_due = max(ZERO, to_money(total_tariff - applied_discount - payable_amount))

        cf_order_id = f"CF_PB_{uuid.uuid4().hex[:12].upper()}"
        payment_session_id: Optional[str] = None
        payment_link: Optional[str] = None
        cf_env = "sandbox" if bool(getattr(turf, "is_demo", False)) or (settings.CASHFREE_ENV or "sandbox").lower() != "production" else "production"

        if payable_amount > ZERO:
            return_url = (
                f"{settings.PORTAL_BASE_URL.rstrip('/')}/bookings/{lock_id}"
                f"?order_id={{order_id}}&lock_id={lock_id}"
            )
            cf_order = await cashfree_service.create_order(
                order_id=cf_order_id,
                order_amount=payable_amount,
                customer_id=f"portal_{payload.customer_phone}",
                customer_phone=payload.customer_phone,
                customer_name=payload.customer_name,
                return_url=return_url,
                notify_url=f"{settings.BASE_URL.rstrip('/')}/api/v1/webhooks/payment",
                expiry_minutes=PORTAL_HOLD_MINUTES,
                order_note=f"{turf.name} — {payload.date} ({', '.join(payload.start_times)})",
                order_tags={
                    "lock_id": lock_id,
                    "booking_channel": BookingChannel.WEB_PORTAL.value,
                    "turf_id": str(turf.id),
                    "payment_mode": payload.payment_mode,
                    "hours": str(hours),
                },
                is_demo=bool(getattr(turf, "is_demo", False)),
            )
            cf_order_id = cf_order.get("order_id") or cf_order_id
            payment_session_id = cf_order.get("payment_session_id")
            payment_link = cf_order.get("payment_link")
            cf_env = (cf_order.get("environment") or cf_env).lower()

        lock_row = PortalSlotLock(
            id=lock_id,
            turf_id=turf.id,
            pitch_id=pitch.id,
            customer_id=turf.customer_id or "cust_demo_001",
            date=payload.date,
            start_times_json=json.dumps(payload.start_times),
            slot_ids_json=json.dumps([str(s.id) for s in locked_slots]),
            hours=hours,
            customer_name=payload.customer_name,
            customer_phone=payload.customer_phone,
            payment_mode=payload.payment_mode,
            total_tariff=total_tariff,
            advance_per_hour=adv_per_hr,
            platform_fee=platform_fee,
            discount_amount=applied_discount,
            payable_amount=payable_amount,
            balance_due=balance_due,
            coupon_code=normalized_code,
            voucher_id=voucher.id if voucher else None,
            cashfree_order_id=cf_order_id if payable_amount > ZERO else None,
            payment_session_id=payment_session_id,
            payment_link=payment_link,
            cashfree_env="sandbox" if "sandbox" in cf_env else "production",
            status="LOCKED",
            expires_at=expires_at,
            created_at=now_utc,
            updated_at=now_utc,
        )
        session.add(lock_row)
        await session.commit()
    except HTTPException:
        await session.rollback()
        raise
    except Exception:
        await session.rollback()
        logger.exception("Failed to lock portal slots for court_id=%s", payload.court_id)
        raise HTTPException(
            status_code=500,
            detail="Unable to lock the requested slots right now. No money was deducted.",
        )

    await ws_manager.broadcast_event(
        turf_id=str(turf.id),
        event_type="SLOT_HELD",
        data={
            "lock_id": lock_id,
            "slot_ids": [str(s.id) for s in locked_slots],
            "channel": BookingChannel.WEB_PORTAL.value,
            "hold_expires_at": expires_at.isoformat(),
            "status": "HELD",
        },
    )

    return {
        "lock_id": lock_id,
        "status": "LOCKED",
        "expires_at": expires_at.isoformat(),
        "hold_seconds": PORTAL_HOLD_SECONDS,
        "court_id": str(pitch.id),
        "pitch_name": pitch.name,
        "venue_id": str(turf.id),
        "venue_slug": _effective_slug(turf),
        "venue_name": turf.name,
        "date": payload.date,
        "start_times": payload.start_times,
        "hours": hours,
        "payment_mode": payload.payment_mode,
        "total_tariff": float(total_tariff),
        "advance_per_hour": float(adv_per_hr),
        "platform_fee": float(platform_fee),
        "discount_amount": float(applied_discount),
        "applied_voucher_code": normalized_code,
        "payable_amount": float(payable_amount),
        "balance_due": float(balance_due),
        "cashfree_order_id": lock_row.cashfree_order_id,
        "payment_session_id": payment_session_id,
        "payment_link": payment_link,
        "cashfree_env": lock_row.cashfree_env,
    }


@router.get("/slots/lock/{lock_id}")
async def get_portal_lock(
    lock_id: str,
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Reads status and remaining TTL for an existing portal slot lock."""
    lock = await session.get(PortalSlotLock, lock_id)
    if not lock:
        raise HTTPException(status_code=404, detail="Slot hold not found.")

    now_utc = datetime.now(timezone.utc)
    exp = _ensure_utc(lock.expires_at)
    remaining = max(0, int((exp - now_utc).total_seconds())) if exp else 0
    effective_status = lock.status
    if lock.status == "LOCKED" and remaining == 0:
        effective_status = "EXPIRED"

    return {
        "lock_id": lock.id,
        "status": effective_status,
        "expires_at": exp.isoformat() if exp else None,
        "remaining_seconds": remaining,
        "payable_amount": float(to_money(lock.payable_amount)),
        "balance_due": float(to_money(lock.balance_due)),
        "cashfree_order_id": lock.cashfree_order_id,
        "booking_ref": lock.booking_ref,
        "booking_id": str(lock.booking_id) if lock.booking_id else None,
    }


@router.delete("/slots/lock/{lock_id}")
async def release_portal_lock(
    lock_id: str,
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Immediately releases an unpaid hold when a player clicks Back or cancels checkout."""
    lock = await session.get(PortalSlotLock, lock_id)
    if not lock:
        return {"status": "not_found", "lock_id": lock_id, "released_slots": 0}

    if lock.status == "CONFIRMED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This hold is already confirmed as a paid booking and cannot be released via checkout cancel.",
        )

    if lock.status in ("RELEASED", "EXPIRED"):
        return {
            "status": "already_released",
            "lock_id": lock.id,
            "released_slots": 0,
        }

    released_count = await _release_lock_slots(session, lock, new_status="RELEASED")
    return {
        "status": "released",
        "lock_id": lock.id,
        "released_slots": released_count,
        "message": "Slot hold released. No money was deducted.",
    }


@router.post("/bookings/verify")
async def verify_portal_booking(
    payload: VerifyBookingRequest,
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Verifies Cashfree payment status server-side and converts a valid lock into a Match Pass."""
    lock = await session.get(PortalSlotLock, payload.lock_id)
    if not lock:
        raise HTTPException(status_code=404, detail="Slot hold not found. Please select your slot again.")

    # Idempotent return if webhook or earlier verify already confirmed
    if lock.status == "CONFIRMED" and lock.booking_id:
        booking = await session.get(Booking, lock.booking_id)
        if booking:
            return await _build_match_pass_payload(session=session, booking=booking, lock=lock)

    if lock.status == "RELEASED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This slot hold was released. If money was deducted, contact support with your UPI reference.",
        )

    now_utc = datetime.now(timezone.utc)
    exp = _ensure_utc(lock.expires_at)
    if lock.status == "EXPIRED" or (exp is not None and exp <= now_utc):
        await _release_lock_slots(session, lock, new_status="EXPIRED")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your 5-minute slot hold expired before payment was verified. If UPI deducted money, a 90-day Store Credit Voucher is automatically issued.",
        )

    payable_dec = to_money(lock.payable_amount)
    verified_txn_ref = payload.payment_id or lock.cashfree_order_id or f"VOUCHER_{lock.id}"

    if payable_dec > ZERO:
        order_id = (lock.cashfree_order_id or "").strip()
        if not order_id:
            raise HTTPException(status_code=400, detail="Missing Cashfree order_id for payment verification.")
        if payload.cashfree_order_id and payload.cashfree_order_id.strip() != order_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provided cashfree_order_id does not match this slot hold.",
            )

        turf = await session.get(Turf, lock.turf_id)
        cf_order = await cashfree_service.get_order(
            order_id=order_id,
            is_demo=bool(getattr(turf, "is_demo", False)) if turf else None,
        )
        cf_status = str(cf_order.get("order_status") or cf_order.get("payment_status") or "UNKNOWN").upper()
        if cf_status not in ("PAID", "SUCCESS", "CAPTURED"):
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Payment not completed yet (status: {cf_status}). Complete UPI payment or retry checkout.",
            )
        cf_currency = str(cf_order.get("order_currency") or "INR").upper()
        if cf_currency != "INR":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported payment currency: {cf_currency}.",
            )
        raw_cf_amt = cf_order.get("order_amount")
        is_test = (settings.ENVIRONMENT or "").strip().lower() == "test"
        if raw_cf_amt is None and not is_test:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cashfree order response is missing order_amount.",
            )
        if raw_cf_amt is not None:
            verified_amount = to_money(Decimal(str(raw_cf_amt)))
            if verified_amount < payable_dec:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Verified payment amount ({verified_amount}) is less than required payable amount ({payable_dec}).",
                )
        else:
            verified_amount = payable_dec
        verified_txn_ref = str(
            cf_order.get("cf_order_id")
            or cf_order.get("transaction_id")
            or payload.payment_id
            or order_id
        )
    else:
        verified_amount = payable_dec

    _, match_pass = await _finalize_portal_lock_to_booking(
        session=session,
        lock=lock,
        txn_ref=verified_txn_ref,
        amount_paid=verified_amount,
        now_utc=now_utc,
    )
    return match_pass


@router.get("/bookings/{booking_id_or_ref}")
async def get_portal_booking(
    booking_id_or_ref: str,
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Fetches a confirmed Match Pass payload by booking UUID, #PB-XXXXXX ref, or lock_id."""
    raw = (booking_id_or_ref or "").strip()
    if not raw:
        raise HTTPException(status_code=404, detail="Booking not found.")

    booking: Optional[Booking] = None
    lock: Optional[PortalSlotLock] = None

    try:
        bid = uuid.UUID(raw)
        booking = await session.get(Booking, bid)
    except ValueError:
        pass

    if booking is None:
        clean = raw.lstrip("#").upper()
        res = await session.execute(
            select(Booking).where(Booking.booking_ref.in_([raw, clean, f"#{clean}"]))
        )
        booking = res.scalars().first()

    if booking is None:
        lock = await session.get(PortalSlotLock, raw)
        if lock and lock.booking_id:
            booking = await session.get(Booking, lock.booking_id)

    if booking is None:
        raise HTTPException(status_code=404, detail=f"Match Pass '{booking_id_or_ref}' not found.")

    if lock is None:
        l_res = await session.execute(
            select(PortalSlotLock).where(PortalSlotLock.booking_id == booking.id)
        )
        lock = l_res.scalars().first()

    return await _build_match_pass_payload(session=session, booking=booking, lock=lock)


@router.post("/webhooks/payment")
async def portal_payment_webhook(
    request: Request,
    x_webhook_signature: Optional[str] = Header(None, alias="x-webhook-signature"),
    x_webhook_timestamp: Optional[str] = Header(None, alias="x-webhook-timestamp"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Idempotent `payment.captured` webhook handler for WEB_PORTAL locks.

    Ensures a booking is still confirmed if the player completes UPI payment and
    closes the browser before `/api/v1/bookings/verify` fires.
    """
    raw_body = await request.body()
    is_test = (settings.ENVIRONMENT or "").strip().lower() == "test"

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.")

    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    order_data = data.get("order") if isinstance(data.get("order"), dict) else {}
    payment_data = data.get("payment") if isinstance(data.get("payment"), dict) else {}
    tags = order_data.get("order_tags") or data.get("notes") or payload.get("notes") or {}
    if not isinstance(tags, dict):
        tags = {}

    lock_id = str(tags.get("lock_id") or data.get("lock_id") or payload.get("lock_id") or "").strip()
    order_id = str(order_data.get("order_id") or data.get("order_id") or payload.get("order_id") or "").strip()

    # Locate matching PortalSlotLock first so we know authoritative Turf.is_demo
    lock: Optional[PortalSlotLock] = None
    if lock_id:
        lock = await session.get(PortalSlotLock, lock_id)
    if lock is None and order_id:
        l_res = await session.execute(
            select(PortalSlotLock).where(PortalSlotLock.cashfree_order_id == order_id)
        )
        lock = l_res.scalars().first()

    turf: Optional[Turf] = await session.get(Turf, lock.turf_id) if lock else None
    is_demo = bool(getattr(turf, "is_demo", False)) if turf else None

    def _check_ts_drift(ts_raw: Optional[str]) -> bool:
        if not ts_raw:
            return False
        try:
            ts_int = int(ts_raw)
            if ts_int > 10**11:
                ts_int //= 1000
            return abs(int(time.time()) - ts_int) <= 300
        except (ValueError, TypeError):
            return False

    # Signature + replay-window verification (strict outside test env; verified if header supplied in test)
    if not is_test:
        if x_webhook_signature and x_webhook_timestamp:
            cf_secret = get_cashfree_webhook_secret(is_demo=is_demo)
            if not cf_secret:
                raise HTTPException(status_code=401, detail="Cashfree webhook secret is not configured.")
            if not verify_cashfree_webhook_signature(raw_body, x_webhook_signature, x_webhook_timestamp, cf_secret):
                raise HTTPException(status_code=401, detail="Invalid Cashfree webhook signature.")
        elif x_signature:
            if not _check_ts_drift(x_webhook_timestamp):
                raise HTTPException(status_code=401, detail="Missing or expired webhook timestamp header.")
            pay_secret = settings.PAYMENT_GATEWAY_WEBHOOK_SECRET or settings.PAYMENT_WEBHOOK_SECRET
            if not verify_payment_signature(raw_body, x_signature, pay_secret):
                raise HTTPException(status_code=401, detail="Invalid payment webhook signature.")
        else:
            raise HTTPException(status_code=401, detail="Missing webhook signature header.")
    elif x_webhook_signature and x_webhook_timestamp:
        cf_secret = get_cashfree_webhook_secret(is_demo=is_demo)
        if not cf_secret or not verify_cashfree_webhook_signature(raw_body, x_webhook_signature, x_webhook_timestamp, cf_secret):
            raise HTTPException(status_code=401, detail="Invalid Cashfree webhook signature.")
    elif x_signature:
        if x_webhook_timestamp and not _check_ts_drift(x_webhook_timestamp):
            raise HTTPException(status_code=401, detail="Expired webhook timestamp header.")
        pay_secret = settings.PAYMENT_GATEWAY_WEBHOOK_SECRET or settings.PAYMENT_WEBHOOK_SECRET
        if not verify_payment_signature(raw_body, x_signature, pay_secret):
            raise HTTPException(status_code=401, detail="Invalid payment webhook signature.")

    event_name = str(payload.get("event") or payload.get("type") or "").strip().lower()
    pay_status = str(payment_data.get("payment_status") or order_data.get("order_status") or payload.get("status") or "").strip().upper()
    is_captured = (
        event_name in ("payment.captured", "payment_success_webhook", "order.paid")
        or pay_status in ("SUCCESS", "PAID", "CAPTURED")
    )

    if not is_captured:
        if lock and lock.status == "LOCKED" and event_name in ("payment.failed", "payment_failed_webhook", "payment_user_dropped_webhook"):
            await _release_lock_slots(session, lock, new_status="RELEASED")
            return {"status": "released", "lock_id": lock.id}
        return {"status": "ignored", "event": event_name}

    txn_ref = str(
        payment_data.get("cf_payment_id")
        or payment_data.get("id")
        or data.get("transaction_id")
        or payload.get("transaction_id")
        or order_id
        or f"WH_{lock_id}"
    ).strip()

    if not txn_ref:
        raise HTTPException(status_code=400, detail="Missing transaction reference.")

    # Idempotency guard 1: existing Payment row
    pmt_res = await session.execute(select(Payment).where(Payment.transaction_id == txn_ref))
    if pmt_res.scalar_one_or_none() is not None:
        return {"status": "already_processed", "txn_ref": txn_ref}

    if lock is None:
        return {"status": "ignored", "reason": "No matching WEB_PORTAL lock found", "txn_ref": txn_ref}

    # Idempotency guard 2: lock already confirmed
    if lock.status == "CONFIRMED":
        return {
            "status": "already_processed",
            "lock_id": lock.id,
            "booking_ref": lock.booking_ref,
            "txn_ref": txn_ref,
        }

    raw_amount = (
        payment_data.get("payment_amount")
        or order_data.get("order_amount")
        or data.get("amount")
        or payload.get("amount")
    )
    if raw_amount is None:
        if not is_test:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Webhook payload is missing payment amount.",
            )
        raw_amount = lock.payable_amount

    currency = str(
        payment_data.get("payment_currency")
        or order_data.get("order_currency")
        or data.get("currency")
        or "INR"
    ).upper()
    if currency != "INR":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported payment currency: {currency}.",
        )

    amount_paid = to_money(Decimal(str(raw_amount)))
    required_amount = to_money(lock.payable_amount)
    if amount_paid < required_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Underpayment: received {amount_paid}, required {required_amount}.",
        )

    # Authoritative server-side re-verification against Cashfree outside test mode
    if lock.cashfree_order_id and not is_test:
        cf_order = await cashfree_service.get_order(lock.cashfree_order_id, is_demo=is_demo)
        cf_status = str(cf_order.get("order_status") or "").upper()
        if cf_status != "PAID":
            return {"status": "pending_verification", "lock_id": lock.id, "txn_ref": txn_ref}
        cf_currency = str(cf_order.get("order_currency") or "INR").upper()
        if cf_currency != "INR":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported Cashfree order currency: {cf_currency}.",
            )
        raw_cf_amt = cf_order.get("order_amount")
        if raw_cf_amt is None or to_money(Decimal(str(raw_cf_amt))) < required_amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Authoritative Cashfree order amount is less than required payable amount.",
            )
        amount_paid = to_money(Decimal(str(raw_cf_amt)))

    now_utc = datetime.now(timezone.utc)
    exp = _ensure_utc(lock.expires_at)
    is_expired = lock.status in ("EXPIRED", "RELEASED") or (exp is not None and exp <= now_utc)

    # Check whether any target slot was taken by another booking
    slot_ids = [uuid.UUID(sid) for sid in json.loads(lock.slot_ids_json or "[]")]
    slot_taken = False
    if slot_ids and not is_expired:
        s_res = await session.execute(select(Slot).where(Slot.id.in_(slot_ids)))
        for s in s_res.scalars().all():
            if s.status == SlotStatus.BOOKED.value:
                slot_taken = True
                break
            if s.status == SlotStatus.HELD.value and s.locked_by_user_id not in (None, lock.id):
                slot_taken = True
                break

    if is_expired or slot_taken:
        voucher = await handle_late_webhook(
            session=session,
            turf_id=lock.turf_id,
            customer_phone=f"+91{lock.customer_phone}" if len(lock.customer_phone) == 10 else lock.customer_phone,
            advance_amount=amount_paid,
            validity_days=90,
            transaction_id=txn_ref,
        )
        lock.status = "EXPIRED"
        lock.txn_ref = txn_ref
        lock.updated_at = now_utc
        await session.commit()
        return {
            "status": "voucher_issued",
            "lock_id": lock.id,
            "voucher_code": getattr(voucher, "code", None) or str(voucher.id)[:8].upper(),
            "amount": float(to_money(voucher.amount)),
            "txn_ref": txn_ref,
        }

    booking, _ = await _finalize_portal_lock_to_booking(
        session=session,
        lock=lock,
        txn_ref=txn_ref,
        amount_paid=amount_paid,
        now_utc=now_utc,
    )
    return {
        "status": "confirmed",
        "booking_channel": BookingChannel.WEB_PORTAL.value,
        "booking_id": str(booking.id),
        "booking_ref": booking.booking_ref,
        "lock_id": lock.id,
        "txn_ref": txn_ref,
    }
