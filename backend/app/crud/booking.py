"""Booking and Slot Reservation CRUD with Atomic Row Locking.

Enforces zero race conditions via PostgreSQL SELECT ... FOR UPDATE SKIP LOCKED
and atomic conditional updates, with canonical hold expiration logic and
exact Decimal currency arithmetic.
"""
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, List, Dict, Any, Union
from sqlalchemy import select, update, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.config import settings
from backend.app.models.base import (
    SlotStatus,
    PaymentStatus,
    PaymentMode,
    CheckinStatus,
)
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.payment import Payment
from backend.app.models.voucher import CreditVoucher
from backend.app.models.ledger import (
    TurfEscrowLedger,
    AutoOffsetLedger,
    TurfBalance,
)
from backend.app.models.pitch import Pitch

TWOPLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def to_money(value: Union[Decimal, float, int, str, None]) -> Decimal:
    """Quantizes any numeric input to 2 decimal places using ROUND_HALF_UP."""
    if value is None:
        return ZERO
    if isinstance(value, Decimal):
        return value.quantize(TWOPLACES, rounding=ROUND_HALF_UP)
    return Decimal(str(value)).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


class SlotStateError(Exception):
    """Base exception for slot state transition failures."""
    pass


class SlotUnavailableError(SlotStateError):
    """Raised when a requested slot is currently held or already booked."""
    pass


class InvalidHoldError(SlotStateError):
    """Raised when an operation is attempted on an invalid or expired hold."""
    pass


def generate_booking_ref(phone: str) -> str:
    """Generate a clean 6-character human-readable booking reference.

    Example: #92A4F1
    """
    clean_phone = "".join(filter(str.isdigit, phone))
    prefix = clean_phone[-2:] if len(clean_phone) >= 2 else "PB"
    suffix = uuid.uuid4().hex[:4].upper()
    return f"#{prefix}{suffix}"


async def reserve_slot_atomic(
    session: AsyncSession,
    slot_id: uuid.UUID,
    user_id: str,
    hold_duration_minutes: Optional[int] = None,
) -> Slot:
    """Atomically acquires a temporary hold on an available slot.

    Uses PostgreSQL SELECT ... FOR UPDATE SKIP LOCKED to prevent deadlocks and race
    conditions under high concurrency. If the slot is currently HELD but its
    hold_expires_at timestamp has elapsed, the expired hold is atomically reclaimed.
    """
    now = datetime.now(timezone.utc)
    duration_mins = (
        hold_duration_minutes
        if hold_duration_minutes is not None
        else settings.HOLD_DURATION_MINUTES
    )
    hold_expiry = now + timedelta(minutes=duration_mins)

    select_stmt = (
        select(Slot)
        .where(
            Slot.id == slot_id,
            or_(
                Slot.status == SlotStatus.AVAILABLE.value,
                and_(
                    Slot.status == SlotStatus.HELD.value,
                    Slot.hold_expires_at < now,
                ),
            ),
        )
        .with_for_update(skip_locked=True)
    )

    result = await session.execute(select_stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        raise SlotUnavailableError("Requested slot is currently unavailable or held by another customer.")

    update_stmt = (
        update(Slot)
        .where(
            Slot.id == slot.id,
            or_(
                Slot.status == SlotStatus.AVAILABLE.value,
                and_(
                    Slot.status == SlotStatus.HELD.value,
                    Slot.hold_expires_at < now,
                ),
            ),
        )
        .values(
            status=SlotStatus.HELD.value,
            locked_by_user_id=user_id,
            hold_expires_at=hold_expiry,
            updated_at=now,
        )
    )

    update_result = await session.execute(update_stmt)
    if update_result.rowcount == 0:
        raise SlotUnavailableError("Slot was claimed by another transaction during atomic update.")

    slot.status = SlotStatus.HELD.value
    slot.locked_by_user_id = user_id
    slot.hold_expires_at = hold_expiry
    slot.updated_at = now

    await session.commit()
    return slot


async def reserve_slot_by_time_atomic(
    session: AsyncSession,
    turf_id: uuid.UUID,
    pitch_id: uuid.UUID,
    start_time: datetime,
    user_id: str,
    hold_duration_minutes: Optional[int] = None,
) -> Slot:
    """Atomically acquires a temporary hold on a slot identified by (turf_id, pitch_id, start_time)."""
    now = datetime.now(timezone.utc)
    duration_mins = (
        hold_duration_minutes
        if hold_duration_minutes is not None
        else settings.HOLD_DURATION_MINUTES
    )
    hold_expiry = now + timedelta(minutes=duration_mins)

    select_stmt = (
        select(Slot)
        .where(
            Slot.turf_id == turf_id,
            Slot.pitch_id == pitch_id,
            Slot.start_time == start_time,
            or_(
                Slot.status == SlotStatus.AVAILABLE.value,
                and_(
                    Slot.status == SlotStatus.HELD.value,
                    Slot.hold_expires_at < now,
                ),
            ),
        )
        .with_for_update(skip_locked=True)
    )

    result = await session.execute(select_stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        raise SlotUnavailableError("Slot at requested start_time is unavailable or currently held.")

    update_stmt = (
        update(Slot)
        .where(
            Slot.id == slot.id,
            or_(
                Slot.status == SlotStatus.AVAILABLE.value,
                and_(
                    Slot.status == SlotStatus.HELD.value,
                    Slot.hold_expires_at < now,
                ),
            ),
        )
        .values(
            status=SlotStatus.HELD.value,
            locked_by_user_id=user_id,
            hold_expires_at=hold_expiry,
            updated_at=now,
        )
    )

    update_result = await session.execute(update_stmt)
    if update_result.rowcount == 0:
        raise SlotUnavailableError("Slot was claimed by another transaction.")

    slot.status = SlotStatus.HELD.value
    slot.locked_by_user_id = user_id
    slot.hold_expires_at = hold_expiry
    slot.updated_at = now

    await session.commit()
    return slot


async def release_expired_holds(
    session: AsyncSession,
    turf_id: Optional[uuid.UUID] = None,
) -> int:
    """Atomically releases all slots whose hold window has expired without payment."""
    now = datetime.now(timezone.utc)
    conditions = [
        Slot.status == SlotStatus.HELD.value,
        Slot.hold_expires_at < now,
    ]
    if turf_id is not None:
        conditions.append(Slot.turf_id == turf_id)

    expired_rows = (
        await session.execute(
            select(Slot.id, Slot.turf_id, Slot.booking_id).where(and_(*conditions))
        )
    ).all()

    stmt = (
        update(Slot)
        .where(and_(*conditions))
        .values(
            status=SlotStatus.AVAILABLE.value,
            locked_by_user_id=None,
            hold_expires_at=None,
            updated_at=now,
        )
    )

    result = await session.execute(stmt)
    await session.commit()

    if expired_rows:
        from backend.app.services.event_logger import log_booking_event

        for s_id, s_turf_id, s_booking_id in expired_rows:
            await log_booking_event(
                booking_ref=f"SLOT-{str(s_id)[:8].upper()}",
                channel="CRM",
                stage="HOLD_EXPIRED",
                status="EXPIRED",
                turf_id=s_turf_id,
                booking_id=s_booking_id,
                error_code="HOLD_EXPIRED",
                payload={"slot_id": str(s_id)},
            )

    return result.rowcount


async def release_hold(
    session: AsyncSession,
    slot_id: uuid.UUID,
    user_id: Optional[str] = None,
) -> Slot:
    """Explicitly releases a user hold back to AVAILABLE."""
    now = datetime.now(timezone.utc)
    conditions = [
        Slot.id == slot_id,
        Slot.status == SlotStatus.HELD.value,
    ]
    if user_id is not None:
        conditions.append(Slot.locked_by_user_id == user_id)

    stmt = (
        update(Slot)
        .where(and_(*conditions))
        .values(
            status=SlotStatus.AVAILABLE.value,
            locked_by_user_id=None,
            hold_expires_at=None,
            updated_at=now,
        )
    )

    result = await session.execute(stmt)
    if result.rowcount == 0:
        raise SlotUnavailableError("Slot is not currently held or user is not authorized to release it.")

    await session.commit()
    refreshed = await session.get(Slot, slot_id)
    return refreshed


async def confirm_booking(
    session: AsyncSession,
    slot_id: uuid.UUID,
    customer_phone: str,
    advance_paid: Union[Decimal, float] = Decimal("100.00"),
    customer_name: Optional[str] = None,
    payment_mode: str = PaymentMode.UPI_ADVANCE.value,
    is_full_payment: bool = False,
    transaction_id: Optional[str] = None,
    booking_channel: str = "WHATSAPP",
) -> Booking:
    """Transitions a held slot to BOOKED upon confirmed payment, creates Booking and Ledger records.

    Enforces the canonical anti-leakage financial invariants with Decimal math:
    - Linear advance token: ₹100/hr online advance.
    - Full fee: ₹20 platform fee logged into owner_auto_offset_ledger.
    - Pre-KYC escrow: records total collected, ₹20 platform fee, ₹80 owner share.
    - Stores duration_minutes and unit_rate_snapshot on Booking and links unit slots.
    """
    now = datetime.now(timezone.utc)

    slot_stmt = select(Slot).where(Slot.id == slot_id).with_for_update()
    slot_result = await session.execute(slot_stmt)
    slot = slot_result.scalar_one_or_none()

    if not slot:
        raise SlotUnavailableError("Slot not found.")

    if slot.status == SlotStatus.BOOKED.value:
        raise SlotUnavailableError("Slot is already booked.")

    if slot.status == SlotStatus.HELD.value:
        if slot.hold_expires_at and slot.hold_expires_at < now:
            raise InvalidHoldError("Hold has expired before payment confirmation.")
    elif slot.status != SlotStatus.AVAILABLE.value:
        raise SlotUnavailableError(f"Cannot book slot in status {slot.status}.")

    total_price = to_money(slot.price)
    advance_dec = to_money(advance_paid)

    if is_full_payment:
        actual_advance = total_price
        balance_due = ZERO
    else:
        actual_advance = advance_dec
        balance_due = max(ZERO, to_money(total_price - actual_advance))

    duration_minutes = 60
    if slot.start_time and slot.end_time:
        diff_mins = (slot.end_time - slot.start_time).total_seconds() / 60.0
        if diff_mins > 0:
            duration_minutes = max(1, int(round(diff_mins)))

    # 1. Update Slot to BOOKED
    slot.status = SlotStatus.BOOKED.value
    slot.hold_expires_at = None
    slot.updated_at = now

    # 2. Create Booking with duration_minutes and unit_rate_snapshot
    booking = Booking(
        booking_ref=generate_booking_ref(customer_phone),
        turf_id=slot.turf_id,
        pitch_id=slot.pitch_id,
        slot_id=slot.id,
        customer_phone=customer_phone,
        customer_name=customer_name,
        advance_paid=actual_advance,
        balance_due=balance_due,
        duration_minutes=duration_minutes,
        unit_rate_snapshot=total_price,
        payment_mode=payment_mode,
        booking_channel=booking_channel,
        checkin_status=CheckinStatus.PENDING.value,
        created_at=now,
        updated_at=now,
    )
    session.add(booking)
    await session.flush()

    # Link primary slot to booking
    slot.booking_id = booking.id

    # Link any coupled/composite unit slots for the same turf and overlapping time window
    pitch = await session.get(Pitch, slot.pitch_id)
    linked_pitch_ids: List[uuid.UUID] = []
    if pitch:
        if hasattr(Pitch, "parent_pitch_id"):
            parent_col = getattr(Pitch, "parent_pitch_id")
            if getattr(pitch, "parent_pitch_id", None):
                linked_pitch_ids.append(getattr(pitch, "parent_pitch_id"))
            child_stmt = select(Pitch.id).where(parent_col == pitch.id)
            child_res = await session.execute(child_stmt)
            linked_pitch_ids.extend(child_res.scalars().all())
        elif (
            getattr(pitch, "pitch_type", None) in ("7s", "9s", "11s")
            or "full" in (getattr(pitch, "name", "") or "").lower()
        ):
            child_stmt = select(Pitch.id).where(
                Pitch.turf_id == pitch.turf_id,
                Pitch.id != pitch.id,
            )
            child_res = await session.execute(child_stmt)
            linked_pitch_ids.extend(child_res.scalars().all())

    linked_conditions = [
        Slot.booking_id == booking.id,
    ]
    if slot.locked_by_user_id and slot.start_time and slot.end_time:
        linked_conditions.append(
            and_(
                Slot.turf_id == slot.turf_id,
                Slot.locked_by_user_id == slot.locked_by_user_id,
                Slot.start_time >= slot.start_time,
                Slot.end_time <= slot.end_time,
                Slot.status.in_([SlotStatus.HELD.value, SlotStatus.AVAILABLE.value]),
            )
        )
    if linked_pitch_ids and slot.start_time and slot.end_time:
        linked_conditions.append(
            and_(
                Slot.turf_id == slot.turf_id,
                Slot.pitch_id.in_(linked_pitch_ids),
                Slot.start_time < slot.end_time,
                Slot.end_time > slot.start_time,
                Slot.status.in_([SlotStatus.HELD.value, SlotStatus.AVAILABLE.value]),
            )
        )

    linked_slots_stmt = (
        select(Slot)
        .where(
            Slot.id != slot.id,
            or_(*linked_conditions),
        )
        .with_for_update()
    )
    linked_slots_res = await session.execute(linked_slots_stmt)
    for l_slot in linked_slots_res.scalars().all():
        l_slot.booking_id = booking.id
        l_slot.status = SlotStatus.BOOKED.value
        l_slot.hold_expires_at = None
        l_slot.updated_at = now

    # 3. Create Payment Transaction Record
    payment = Payment(
        booking_id=booking.id,
        amount=actual_advance,
        payment_mode=payment_mode,
        transaction_id=transaction_id or f"TXN_{uuid.uuid4().hex[:12].upper()}",
        status=PaymentStatus.COMPLETED.value,
        created_at=now,
        updated_at=now,
    )
    session.add(payment)

    # 4. Financial Ledger Invariants
    hours = 1
    if slot.start_time and slot.end_time:
        diff_hours = (slot.end_time - slot.start_time).total_seconds() / 3600.0
        if diff_hours > 0:
            hours = max(1, int(round(diff_hours)))
    elif actual_advance >= Decimal("100.00") and not is_full_payment:
        hours = max(1, int((actual_advance / Decimal("100.00")).to_integral_value(rounding=ROUND_HALF_UP)))

    fee_per_hour = to_money(Decimal(str(settings.PLATFORM_FEE_PAISE)) / Decimal("100.00"))
    platform_fee = to_money(fee_per_hour * Decimal(str(hours)))
    owner_share = max(ZERO, to_money(actual_advance - platform_fee))

    if is_full_payment:
        offset_record = AutoOffsetLedger(
            turf_id=slot.turf_id,
            booking_id=booking.id,
            platform_fee_due=platform_fee,
            offset_status="OUTSTANDING",
            created_at=now,
        )
        session.add(offset_record)

    escrow_entry = TurfEscrowLedger(
        turf_id=slot.turf_id,
        booking_id=booking.id,
        total_collected=actual_advance,
        platform_fee=platform_fee,
        turf_owner_share=owner_share,
        settlement_status="PENDING_KYC",
        created_at=now,
    )
    session.add(escrow_entry)

    bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == slot.turf_id).with_for_update()
    bal_result = await session.execute(bal_stmt)
    turf_bal = bal_result.scalar_one_or_none()
    if turf_bal:
        if is_full_payment:
            turf_bal.platform_dues = to_money(to_money(turf_bal.platform_dues) + platform_fee)
        else:
            turf_bal.balance = to_money(to_money(turf_bal.balance) + owner_share)
            current_rev = to_money(getattr(turf_bal, "platform_revenue", ZERO) or ZERO)
            turf_bal.platform_revenue = to_money(current_rev + platform_fee)
        turf_bal.updated_at = now
    else:
        turf_bal = TurfBalance(
            turf_id=slot.turf_id,
            balance=ZERO if is_full_payment else owner_share,
            platform_dues=platform_fee if is_full_payment else ZERO,
            platform_revenue=ZERO if is_full_payment else platform_fee,
            total_withdrawn=ZERO,
            created_at=now,
            updated_at=now,
        )
        session.add(turf_bal)

    await session.commit()
    await session.refresh(booking)
    return booking


async def handle_late_webhook(
    session: AsyncSession,
    turf_id: uuid.UUID,
    customer_phone: str,
    advance_amount: Union[Decimal, float] = Decimal("100.00"),
    duration_hours: int = 1,
    validity_days: int = 90,
    transaction_id: Optional[str] = None,
) -> CreditVoucher:
    """Issues a 'Golden Match Pass' store credit voucher
    when a payment arrives after the hold expired and the slot was taken.
    PitchBox retains ₹20 platform fee; net ₹80/hr is credited as voucher.
    """
    now = datetime.now(timezone.utc)
    adv_dec = to_money(advance_amount)
    platform_cut = to_money(Decimal("20.00") * Decimal(str(duration_hours)))
    net_voucher_amount = max(ZERO, to_money(adv_dec - platform_cut))

    voucher = CreditVoucher(
        turf_id=turf_id,
        customer_phone=customer_phone,
        amount=net_voucher_amount,
        status="ACTIVE",
        expires_at=now + timedelta(days=validity_days),
        created_at=now,
    )
    session.add(voucher)

    if transaction_id:
        existing_pay = await session.execute(
            select(Payment).where(Payment.transaction_id == transaction_id)
        )
        if not existing_pay.scalar_one_or_none():
            payment = Payment(
                booking_id=None,
                amount=adv_dec,
                payment_mode=PaymentMode.UPI_ADVANCE.value,
                transaction_id=transaction_id,
                status=PaymentStatus.COMPLETED.value,
                created_at=now,
                updated_at=now,
            )
            session.add(payment)

    await session.commit()
    await session.refresh(voucher)
    return voucher


async def execute_tiered_cancellation(
    session: AsyncSession,
    booking_id: uuid.UUID,
    current_time: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Applies the canonical 3-tier cancellation & reschedule policy:
    - > 24 hours: 100% refund as a Store Credit Voucher / Coupon Code (30-day validity). Slot freed.
    - 12 - 24 hours: No refund. Player may reschedule/modify up to 2 times (reschedule_count < 2).
      If explicitly cancelled, advance is retained by owner and slot is freed.
    - < 12 hours: No refund and no reschedule under any condition. Advance forfeited to owner.
      Slot freed + Flash Fill flag.
    Also reverses any associated TurfEscrowLedger rows and frees all linked unit slots.
    """
    if not current_time:
        current_time = datetime.now(timezone.utc)

    stmt = (
        select(Booking, Slot)
        .join(Slot, Booking.slot_id == Slot.id)
        .where(Booking.id == booking_id)
        .with_for_update()
    )
    result = await session.execute(stmt)
    row = result.first()

    if not row:
        raise SlotStateError(f"Booking {booking_id} not found.")

    booking, slot = row

    if booking.checkin_status in ("CANCELLED", "FORFEITED", "COMPLETED", "NO_SHOW"):
        raise SlotStateError(f"Booking {booking_id} is already {booking.checkin_status}.")

    # Lock and free all linked slots associated with this booking
    linked_slots_stmt = (
        select(Slot)
        .where(
            or_(
                Slot.id == booking.slot_id,
                Slot.booking_id == booking.id,
            )
        )
        .with_for_update()
    )
    linked_slots_res = await session.execute(linked_slots_stmt)
    all_booking_slots = linked_slots_res.scalars().all()
    for s in all_booking_slots:
        s.status = SlotStatus.AVAILABLE.value
        s.locked_by_user_id = None
        s.hold_expires_at = None
        s.booking_id = None
        s.updated_at = current_time

    # Mark any TurfEscrowLedger rows for this booking as REVERSED_CANCELLED
    escrow_stmt = (
        select(TurfEscrowLedger)
        .where(TurfEscrowLedger.booking_id == booking.id)
        .with_for_update()
    )
    escrow_res = await session.execute(escrow_stmt)
    for escrow_row in escrow_res.scalars().all():
        escrow_row.settlement_status = "REVERSED_CANCELLED"
        escrow_row.settled_at = current_time

    slot_start = slot.start_time
    if slot_start.tzinfo is None:
        slot_start = slot_start.replace(tzinfo=timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)

    hours_to_kickoff = (slot_start - current_time).total_seconds() / 3600.0
    advance_paid = to_money(booking.advance_paid)

    duration_hours = max(1, int((slot.end_time - slot.start_time).total_seconds() / 3600.0))
    platform_retained = to_money(Decimal("20.00") * Decimal(str(duration_hours)))
    net_advance = max(ZERO, to_money(advance_paid - platform_retained))

    bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == slot.turf_id).with_for_update()
    bal_result = await session.execute(bal_stmt)
    turf_bal = bal_result.scalar_one_or_none()

    # Tier 1: > 24 Hours — 100% refund as Store Credit Voucher / Coupon Code
    if hours_to_kickoff > 24.0:
        clean_ref = (booking.booking_ref or "PB").lstrip("#").replace("-", "").upper()[:6]
        voucher_code = f"BMP-{clean_ref}-{uuid.uuid4().hex[:4].upper()}"
        voucher = CreditVoucher(
            turf_id=slot.turf_id,
            customer_phone=booking.customer_phone,
            code=voucher_code,
            amount=advance_paid,
            status="ACTIVE",
            expires_at=current_time + timedelta(days=30),
            created_at=current_time,
        )
        session.add(voucher)
        await session.flush()
        booking.checkin_status = "CANCELLED"
        booking.updated_at = current_time

        if turf_bal and to_money(turf_bal.balance) >= net_advance:
            turf_bal.balance = to_money(to_money(turf_bal.balance) - net_advance)
            turf_bal.updated_at = current_time

        await session.commit()
        return {
            "tier": 1,
            "status": "VOUCHER_ISSUED",
            "voucher_id": str(voucher.id),
            "voucher_code": voucher_code,
            "voucher_amount": float(advance_paid),
            "voucher_days": 30,
            "owner_credited": 0.0,
            "platform_retained": 0.0,
            "refund_eligible": True,
        }

    # Tier 2: 12 - 24 Hours — No refund (reschedule allowed up to 2 times prior to cancellation)
    elif 12.0 <= hours_to_kickoff <= 24.0:
        booking.checkin_status = "CANCELLED"
        booking.updated_at = current_time

        if turf_bal:
            current_bal = to_money(turf_bal.balance)
            if current_bal < net_advance:
                turf_bal.balance = to_money(current_bal + net_advance)
            turf_bal.updated_at = current_time

        reschedule_count = int(getattr(booking, "reschedule_count", 0) or 0)
        await session.commit()
        return {
            "tier": 2,
            "status": "NO_REFUND_RESCHEDULE_ONLY",
            "voucher_id": None,
            "voucher_code": None,
            "voucher_amount": float(ZERO),
            "owner_credited": float(net_advance),
            "platform_retained": float(platform_retained),
            "refund_eligible": False,
            "reschedule_allowed": reschedule_count < 2,
            "remaining_reschedules": max(0, 2 - reschedule_count),
        }

    # Tier 3: < 12 Hours — No refund and no reschedule (100% forfeited to owner)
    else:
        booking.checkin_status = "FORFEITED"
        booking.updated_at = current_time

        if turf_bal:
            current_bal = to_money(turf_bal.balance)
            if current_bal < net_advance:
                turf_bal.balance = to_money(current_bal + net_advance)
            turf_bal.updated_at = current_time

        await session.commit()
        return {
            "tier": 3,
            "status": "FORFEITED_TO_OWNER",
            "voucher_id": None,
            "voucher_code": None,
            "voucher_amount": float(ZERO),
            "owner_credited": float(net_advance),
            "platform_retained": float(platform_retained),
            "refund_eligible": False,
            "reschedule_allowed": False,
            "flash_fill_eligible": True,
        }


async def reschedule_booking(
    session: AsyncSession,
    booking_id: uuid.UUID,
    new_start_time: datetime,
    new_end_time: datetime,
    new_ground_id: Optional[str] = None,
    new_pitch_uuids: Optional[List[uuid.UUID]] = None,
    current_time: Optional[datetime] = None,
    enforce_policy: bool = True,
) -> Dict[str, Any]:
    """Atomically reschedules a booking to a new date/time/pitch window.

    Policy when enforce_policy=True:
    - < 12 hours before kickoff: blocked (no refund, no reschedule).
    - 12 - 24 hours (and overall): maximum of 2 reschedules (`reschedule_count < 2`).
    """
    now = current_time or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    stmt = (
        select(Booking, Slot)
        .join(Slot, Booking.slot_id == Slot.id)
        .where(Booking.id == booking_id)
        .with_for_update()
    )
    result = await session.execute(stmt)
    row = result.first()
    if not row:
        raise SlotStateError(f"Booking {booking_id} not found.")

    booking, current_slot = row
    if booking.checkin_status in ("CANCELLED", "FORFEITED", "NO_SHOW"):
        raise SlotStateError(f"Booking {booking_id} is {booking.checkin_status} and cannot be rescheduled.")

    slot_start = current_slot.start_time
    if slot_start.tzinfo is None:
        slot_start = slot_start.replace(tzinfo=timezone.utc)

    hours_to_kickoff = (slot_start - now).total_seconds() / 3600.0
    current_count = int(getattr(booking, "reschedule_count", 0) or 0)

    if enforce_policy:
        if hours_to_kickoff < 12.0:
            raise SlotStateError(
                "No refund and no reschedule allowed within 12 hours of kickoff."
            )
        if current_count >= 2:
            raise SlotStateError(
                "Maximum reschedule limit (2) reached for this booking."
            )

    target_start = new_start_time if new_start_time.tzinfo else new_start_time.replace(tzinfo=timezone.utc)
    target_end = new_end_time if new_end_time.tzinfo else new_end_time.replace(tzinfo=timezone.utc)
    if target_end <= target_start:
        raise SlotStateError("new_end_time must be after new_start_time.")

    target_pitch_uuids = new_pitch_uuids or [booking.pitch_id or current_slot.pitch_id]
    target_ground = new_ground_id or booking.ground_id

    # Lock old linked slots
    old_slots_stmt = (
        select(Slot)
        .where(or_(Slot.id == booking.slot_id, Slot.booking_id == booking.id))
        .with_for_update()
    )
    old_slots_res = await session.execute(old_slots_stmt)
    old_slots = list(old_slots_res.scalars().all())
    old_slot_ids = {s.id for s in old_slots}

    # Check target overlap excluding this booking's own slots
    overlap_stmt = (
        select(Slot)
        .where(
            Slot.turf_id == booking.turf_id,
            Slot.pitch_id.in_(target_pitch_uuids),
            Slot.start_time < target_end,
            Slot.end_time > target_start,
        )
        .order_by(Slot.pitch_id, Slot.start_time)
        .with_for_update()
    )
    overlap_res = await session.execute(overlap_stmt)
    overlapping_slots = list(overlap_res.scalars().all())

    for s in overlapping_slots:
        if s.id in old_slot_ids:
            continue
        if s.status in (SlotStatus.BOOKED.value, SlotStatus.IN_PLAY.value, "BOOKED", "IN_PLAY", "BLOCKED"):
            raise SlotStateError(f"Target slot is already {s.status}.")
        if s.status in (SlotStatus.HELD.value, "HELD"):
            exp = s.hold_expires_at
            if exp is None or (exp.replace(tzinfo=timezone.utc) if exp.tzinfo is None else exp) > now:
                raise SlotStateError("Target slot is currently HELD by another player.")

    # Release old slots
    target_status = SlotStatus.COMPLETED.value if booking.settled_at is not None else SlotStatus.BOOKED.value
    for s in old_slots:
        s.status = SlotStatus.AVAILABLE.value
        s.booking_id = None
        s.locked_by_user_id = None
        s.hold_expires_at = None
        s.updated_at = now

    duration_minutes = max(30, int(round((target_end - target_start).total_seconds() / 60.0)))
    num_hours = max(1, int(round(duration_minutes / 60.0)))
    unit_price = current_slot.price or Decimal("800.00")

    primary_new_slot: Optional[Slot] = None
    claimed_slots: List[Slot] = []
    for u_uuid in target_pitch_uuids:
        for hr_idx in range(num_hours):
            sub_st = target_start + timedelta(hours=hr_idx)
            sub_et = sub_st + timedelta(hours=1)
            matched = next(
                (
                    s
                    for s in overlapping_slots
                    if s.pitch_id == u_uuid
                    and (s.start_time.replace(tzinfo=timezone.utc) if s.start_time.tzinfo is None else s.start_time) == sub_st
                ),
                None,
            )
            if matched is not None:
                matched.status = target_status
                matched.booking_id = booking.id
                matched.locked_by_user_id = None
                matched.hold_expires_at = None
                matched.updated_at = now
                claimed_slots.append(matched)
                if primary_new_slot is None:
                    primary_new_slot = matched
            else:
                new_slot = Slot(
                    id=uuid.uuid4(),
                    turf_id=booking.turf_id,
                    pitch_id=u_uuid,
                    start_time=sub_st,
                    end_time=sub_et,
                    status=target_status,
                    price=unit_price,
                    booking_id=booking.id,
                )
                session.add(new_slot)
                await session.flush()
                claimed_slots.append(new_slot)
                if primary_new_slot is None:
                    primary_new_slot = new_slot

    old_slot_id_str = str(booking.slot_id)
    booking.slot_id = primary_new_slot.id
    booking.pitch_id = target_pitch_uuids[0]
    if target_ground:
        booking.ground_id = target_ground
    booking.duration_minutes = duration_minutes
    booking.reschedule_count = current_count + 1
    booking.updated_at = now

    await session.commit()
    await session.refresh(booking)

    return {
        "booking": booking,
        "old_slot_id": old_slot_id_str,
        "new_slot_id": str(primary_new_slot.id),
        "reschedule_count": int(booking.reschedule_count),
        "remaining_reschedules": max(0, 2 - int(booking.reschedule_count)),
        "start_time": target_start,
        "end_time": target_end,
    }


async def caretaker_checkin_match(
    session: AsyncSession,
    booking_id: uuid.UUID,
) -> Booking:
    """Caretaker taps [⚽ On Ground] at T0, transitioning all linked slots to IN_PLAY."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(Booking, Slot)
        .join(Slot, Booking.slot_id == Slot.id)
        .where(Booking.id == booking_id)
        .with_for_update()
    )
    result = await session.execute(stmt)
    row = result.first()
    if not row:
        raise SlotStateError(f"Booking {booking_id} not found.")

    booking, slot = row

    linked_slots_stmt = (
        select(Slot)
        .where(
            or_(
                Slot.id == booking.slot_id,
                Slot.booking_id == booking.id,
            )
        )
        .with_for_update()
    )
    linked_slots_res = await session.execute(linked_slots_stmt)
    for s in linked_slots_res.scalars().all():
        s.status = SlotStatus.IN_PLAY.value
        s.updated_at = now

    booking.checkin_status = CheckinStatus.ON_GROUND.value
    booking.checkin_at = now
    booking.updated_at = now

    await session.commit()
    await session.refresh(booking)
    return booking


async def caretaker_settle_match(
    session: AsyncSession,
    booking_id: uuid.UUID,
    payment_mode: str,  # UPI_SOUNDBOX, CASH, or SPLIT
    settled_amount: Union[Decimal, float],
    cash_amount: Optional[Union[Decimal, float]] = None,
    upi_amount: Optional[Union[Decimal, float]] = None,
) -> Booking:
    """Caretaker confirms post-match balance settlement (including Split Cash + UPI)."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(Booking, Slot)
        .join(Slot, Booking.slot_id == Slot.id)
        .where(Booking.id == booking_id)
        .with_for_update()
    )
    result = await session.execute(stmt)
    row = result.first()
    if not row:
        raise SlotStateError(f"Booking {booking_id} not found.")

    booking, slot = row

    if booking.settled_at is not None:
        raise SlotStateError(f"Booking {booking_id} is already settled.")

    settled_dec = to_money(settled_amount)

    linked_slots_stmt = (
        select(Slot)
        .where(
            or_(
                Slot.id == booking.slot_id,
                Slot.booking_id == booking.id,
            )
        )
        .with_for_update()
    )
    linked_slots_res = await session.execute(linked_slots_stmt)
    for s in linked_slots_res.scalars().all():
        s.status = SlotStatus.COMPLETED.value
        s.updated_at = now

    booking.settled_at = now
    booking.payment_mode = payment_mode
    booking.settlement_mode = payment_mode
    booking.settled_amount = settled_dec
    booking.balance_due = ZERO
    if cash_amount is not None:
        existing_cash = to_money(getattr(booking, "cash_amount", None))
        booking.cash_amount = to_money(existing_cash + to_money(cash_amount))
    elif (payment_mode or "").upper() == "CASH":
        existing_cash = to_money(getattr(booking, "cash_amount", None))
        booking.cash_amount = to_money(existing_cash + settled_dec)
    if upi_amount is not None:
        existing_upi = to_money(getattr(booking, "upi_amount", None))
        booking.upi_amount = to_money(existing_upi + to_money(upi_amount))
    elif (payment_mode or "").upper() in ("UPI_SOUNDBOX", "UPI"):
        existing_upi = to_money(getattr(booking, "upi_amount", None))
        booking.upi_amount = to_money(existing_upi + settled_dec)
    booking.updated_at = now

    await session.commit()
    await session.refresh(booking)
    return booking
