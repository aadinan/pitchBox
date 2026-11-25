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
    """Applies the canonical 3-tier cancellation policy:
    - > 24 hours: Full net advance (₹80/hr) as 30-day voucher. Slot freed.
    - 12 - 24 hours: 50% net credit (₹40/hr) as 30-day voucher; ₹40 retained by owner. Slot freed.
    - < 12 hours: 0% refund. Advance forfeited to owner. Slot freed + Flash Fill flag.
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

    hours_to_kickoff = (slot.start_time - current_time).total_seconds() / 3600.0
    advance_paid = to_money(booking.advance_paid)

    duration_hours = max(1, int((slot.end_time - slot.start_time).total_seconds() / 3600.0))
    platform_retained = to_money(Decimal("20.00") * Decimal(str(duration_hours)))
    net_advance = max(ZERO, to_money(advance_paid - platform_retained))

    bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == slot.turf_id).with_for_update()
    bal_result = await session.execute(bal_stmt)
    turf_bal = bal_result.scalar_one_or_none()

    # Note: confirm_booking already credited `net_advance` (₹80/hr) to `turf_bal.balance`.
    # When issuing a customer voucher, we deduct the voucher portion from the owner's previously
    # credited escrow balance (or leave the owner's retained portion intact) so we never double-credit.

    # Tier 1: > 24 Hours (Full net advance goes to voucher; owner gets 0 from this cancelled booking)
    if hours_to_kickoff > 24.0:
        voucher = CreditVoucher(
            turf_id=slot.turf_id,
            customer_phone=booking.customer_phone,
            amount=net_advance,
            status="ACTIVE",
            expires_at=current_time + timedelta(days=30),
            created_at=current_time,
        )
        session.add(voucher)
        booking.checkin_status = "CANCELLED"
        booking.updated_at = current_time

        if turf_bal and to_money(turf_bal.balance) >= net_advance:
            turf_bal.balance = to_money(to_money(turf_bal.balance) - net_advance)
            turf_bal.updated_at = current_time

        await session.commit()
        return {
            "tier": 1,
            "status": "VOUCHER_ISSUED",
            "voucher_amount": float(net_advance),
            "voucher_days": 30,
            "platform_retained": float(platform_retained),
        }

    # Tier 2: 12 - 24 Hours (50% voucher to player, 50% retained by owner)
    elif 12.0 <= hours_to_kickoff <= 24.0:
        half_net = to_money(net_advance * Decimal("0.50"))
        owner_credited = to_money(net_advance - half_net)
        voucher = CreditVoucher(
            turf_id=slot.turf_id,
            customer_phone=booking.customer_phone,
            amount=half_net,
            status="ACTIVE",
            expires_at=current_time + timedelta(days=30),
            created_at=current_time,
        )
        session.add(voucher)
        booking.checkin_status = "CANCELLED"
        booking.updated_at = current_time

        if turf_bal:
            current_bal = to_money(turf_bal.balance)
            if current_bal >= net_advance:
                # confirm_booking already added full net_advance; deduct the half converted to voucher
                turf_bal.balance = to_money(current_bal - half_net)
            else:
                turf_bal.balance = to_money(current_bal + owner_credited)
            turf_bal.updated_at = current_time

        await session.commit()
        return {
            "tier": 2,
            "status": "PARTIAL_VOUCHER_ISSUED",
            "voucher_amount": float(half_net),
            "owner_credited": float(owner_credited),
            "platform_retained": float(platform_retained),
        }

    # Tier 3: < 12 Hours (100% of net advance forfeited to owner)
    else:
        booking.checkin_status = "FORFEITED"
        booking.updated_at = current_time

        if turf_bal:
            current_bal = to_money(turf_bal.balance)
            # Only credit if confirm_booking hadn't already credited net_advance
            if current_bal < net_advance:
                turf_bal.balance = to_money(current_bal + net_advance)
            turf_bal.updated_at = current_time

        await session.commit()
        return {
            "tier": 3,
            "status": "FORFEITED_TO_OWNER",
            "voucher_amount": float(ZERO),
            "owner_credited": float(net_advance),
            "platform_retained": float(platform_retained),
            "flash_fill_eligible": True,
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
    payment_mode: str,  # UPI_SOUNDBOX or CASH
    settled_amount: Union[Decimal, float],
) -> Booking:
    """Caretaker confirms post-match balance settlement."""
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
    booking.updated_at = now

    await session.commit()
    await session.refresh(booking)
    return booking
