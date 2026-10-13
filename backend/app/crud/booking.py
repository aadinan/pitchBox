"""Booking and Slot Reservation CRUD with Atomic Row Locking.

Enforces zero race conditions via PostgreSQL SELECT ... FOR UPDATE SKIP LOCKED
and atomic conditional updates, with canonical hold expiration logic.
"""
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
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

    Args:
        session: Active SQLAlchemy AsyncSession.
        slot_id: Unique UUID of the slot to reserve.
        user_id: Identifier of the customer/user claiming the hold.
        hold_duration_minutes: Duration of the hold in minutes (default from settings).

    Returns:
        The updated Slot instance with status 'HELD'.

    Raises:
        SlotUnavailableError: If the slot is booked, active-held, or locked by another transaction.
    """
    now = datetime.now(timezone.utc)
    duration_mins = (
        hold_duration_minutes
        if hold_duration_minutes is not None
        else settings.HOLD_DURATION_MINUTES
    )
    hold_expiry = now + timedelta(minutes=duration_mins)

    # 1. Native PostgreSQL row locking: SELECT ... FOR UPDATE SKIP LOCKED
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

    # 2. Atomic conditional update to guarantee single-winner semantics across SQLite and PostgreSQL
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
    """Atomically acquires a temporary hold on a slot identified by (turf_id, pitch_id, start_time).

    Args:
        session: Active SQLAlchemy AsyncSession.
        turf_id: UUID of the facility.
        pitch_id: UUID of the pitch/court.
        start_time: Match kickoff timestamp.
        user_id: Identifier of the customer.
        hold_duration_minutes: Hold window in minutes.

    Returns:
        The updated Slot instance with status 'HELD'.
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
    """Atomically releases all slots whose hold window has expired without payment.

    Args:
        session: Active SQLAlchemy AsyncSession.
        turf_id: Optional facility UUID to scope release to a specific turf.

    Returns:
        The number of expired slots transitioned back to 'AVAILABLE'.
    """
    now = datetime.now(timezone.utc)
    conditions = [
        Slot.status == SlotStatus.HELD.value,
        Slot.hold_expires_at < now,
    ]
    if turf_id is not None:
        conditions.append(Slot.turf_id == turf_id)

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
    return result.rowcount


async def release_hold(
    session: AsyncSession,
    slot_id: uuid.UUID,
    user_id: Optional[str] = None,
) -> Slot:
    """Explicitly releases a user hold back to AVAILABLE (e.g. user taps Cancel in WhatsApp).

    Args:
        session: Active SQLAlchemy AsyncSession.
        slot_id: UUID of the held slot.
        user_id: Optional user identifier to ensure ownership of hold.

    Returns:
        The updated Slot instance.

    Raises:
        SlotUnavailableError: If slot is not found or not in HELD status.
    """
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
    advance_paid: float = 100.00,
    customer_name: Optional[str] = None,
    payment_mode: str = PaymentMode.UPI_ADVANCE.value,
    is_full_payment: bool = False,
    transaction_id: Optional[str] = None,
) -> Booking:
    """Transitions a held slot to BOOKED upon confirmed payment, creates Booking and Ledger records.

    Enforces the canonical anti-leakage financial invariants:
    - Linear advance token: ₹100/hr online advance.
    - Full fee: ₹20 platform fee logged into owner_auto_offset_ledger.
    - Pre-KYC escrow: records total collected, ₹20 platform fee, ₹80 owner share.

    Args:
        session: Active SQLAlchemy AsyncSession.
        slot_id: UUID of the slot to book.
        customer_phone: Customer mobile number.
        advance_paid: Amount of advance collected online (defaults to ₹100.00).
        customer_name: Optional customer name.
        payment_mode: Settlement channel (UPI_ADVANCE, UPI_FULL, etc.).
        is_full_payment: If True, full ground fee paid upfront.
        transaction_id: Unique payment gateway or UPI transaction reference.

    Returns:
        The newly persisted Booking record.

    Raises:
        InvalidHoldError: If slot is expired or not held.
    """
    now = datetime.now(timezone.utc)

    # Lock slot for update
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

    total_price = float(slot.price)
    if is_full_payment:
        actual_advance = total_price
        balance_due = 0.00
    else:
        actual_advance = advance_paid
        balance_due = max(0.00, total_price - actual_advance)

    # 1. Update Slot to BOOKED
    slot.status = SlotStatus.BOOKED.value
    slot.hold_expires_at = None
    slot.updated_at = now

    # 2. Create Booking
    booking = Booking(
        booking_ref=generate_booking_ref(customer_phone),
        turf_id=slot.turf_id,
        pitch_id=slot.pitch_id,
        slot_id=slot.id,
        customer_phone=customer_phone,
        customer_name=customer_name,
        advance_paid=actual_advance,
        balance_due=balance_due,
        payment_mode=payment_mode,
        checkin_status=CheckinStatus.PENDING.value,
        created_at=now,
        updated_at=now,
    )
    session.add(booking)
    await session.flush()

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
    elif actual_advance >= 100.0 and not is_full_payment:
        hours = max(1, int(round(actual_advance / 100.0)))

    platform_fee = (settings.PLATFORM_FEE_PAISE / 100.0) * hours  # ₹20.00 * hours
    owner_share = max(0.00, actual_advance - platform_fee)

    if is_full_payment:
        # Full payment direct to owner QR -> accrue ₹20 fee liability
        offset_record = AutoOffsetLedger(
            turf_id=slot.turf_id,
            booking_id=booking.id,
            platform_fee_due=platform_fee,
            offset_status="OUTSTANDING",
            created_at=now,
        )
        session.add(offset_record)

    # Record Pre-KYC Escrow Ledger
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

    # Update or Create TurfBalance
    bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == slot.turf_id).with_for_update()
    bal_result = await session.execute(bal_stmt)
    turf_bal = bal_result.scalar_one_or_none()
    if turf_bal:
        if is_full_payment:
            turf_bal.platform_dues = float(turf_bal.platform_dues) + platform_fee
        else:
            turf_bal.balance = float(turf_bal.balance) + owner_share
            turf_bal.platform_revenue = float(getattr(turf_bal, "platform_revenue", 0.0) or 0.0) + platform_fee
        turf_bal.updated_at = now
    else:
        turf_bal = TurfBalance(
            turf_id=slot.turf_id,
            balance=0.00 if is_full_payment else owner_share,
            platform_dues=platform_fee if is_full_payment else 0.00,
            platform_revenue=0.00 if is_full_payment else platform_fee,
            total_withdrawn=0.00,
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
    advance_amount: float = 100.00,
    duration_hours: int = 1,
    validity_days: int = 90,
) -> CreditVoucher:
    """Issues a 'Golden Match Pass' store credit voucher
    when a payment arrives after the hold expired and the slot was taken.
    PitchBox retains ₹20 platform fee; net ₹80/hr is credited as voucher.
    """
    now = datetime.now(timezone.utc)
    net_voucher_amount = max(0.00, advance_amount - (20.00 * duration_hours))

    voucher = CreditVoucher(
        turf_id=turf_id,
        customer_phone=customer_phone,
        amount=net_voucher_amount,
        status="ACTIVE",
        expires_at=now + timedelta(days=validity_days),
        created_at=now,
    )
    session.add(voucher)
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
    - 12 - 24 hours: 50% net credit (₹40/hr) as 30-day voucher; ₹40 to owner balance. Slot freed.
    - < 12 hours: 0% refund. Advance forfeited to owner. Slot freed + Flash Fill flag.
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
    hours_to_kickoff = (slot.start_time - current_time).total_seconds() / 3600.0
    advance_paid = float(booking.advance_paid)

    # Calculate duration
    duration_hours = max(1, int((slot.end_time - slot.start_time).total_seconds() / 3600.0))
    net_advance = max(0.00, advance_paid - (20.00 * duration_hours))

    # Tier 1: > 24 Hours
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
        slot.status = SlotStatus.AVAILABLE.value
        slot.locked_by_user_id = None
        slot.hold_expires_at = None
        slot.updated_at = current_time
        booking.checkin_status = "CANCELLED"
        booking.updated_at = current_time
        await session.commit()
        return {
            "tier": 1,
            "status": "VOUCHER_ISSUED",
            "voucher_amount": net_advance,
            "voucher_days": 30,
            "platform_retained": 20.00 * duration_hours,
        }

    # Tier 2: 12 - 24 Hours
    elif 12.0 <= hours_to_kickoff <= 24.0:
        half_net = round(net_advance * 0.5, 2)
        voucher = CreditVoucher(
            turf_id=slot.turf_id,
            customer_phone=booking.customer_phone,
            amount=half_net,
            status="ACTIVE",
            expires_at=current_time + timedelta(days=30),
            created_at=current_time,
        )
        session.add(voucher)
        slot.status = SlotStatus.AVAILABLE.value
        slot.locked_by_user_id = None
        slot.hold_expires_at = None
        slot.updated_at = current_time
        booking.checkin_status = "CANCELLED"
        booking.updated_at = current_time

        # Credit owner share in TurfBalance
        bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == slot.turf_id).with_for_update()
        bal_result = await session.execute(bal_stmt)
        turf_bal = bal_result.scalar_one_or_none()
        if turf_bal:
            turf_bal.balance = float(turf_bal.balance) + half_net
            turf_bal.updated_at = current_time

        await session.commit()
        return {
            "tier": 2,
            "status": "PARTIAL_VOUCHER_ISSUED",
            "voucher_amount": half_net,
            "owner_credited": half_net,
            "platform_retained": 20.00 * duration_hours,
        }

    # Tier 3: < 12 Hours
    else:
        slot.status = SlotStatus.AVAILABLE.value
        slot.locked_by_user_id = None
        slot.hold_expires_at = None
        slot.updated_at = current_time
        booking.checkin_status = "FORFEITED"
        booking.updated_at = current_time

        # Forfeit net advance to owner
        bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == slot.turf_id).with_for_update()
        bal_result = await session.execute(bal_stmt)
        turf_bal = bal_result.scalar_one_or_none()
        if turf_bal:
            turf_bal.balance = float(turf_bal.balance) + net_advance
            turf_bal.updated_at = current_time

        await session.commit()
        return {
            "tier": 3,
            "status": "FORFEITED_TO_OWNER",
            "voucher_amount": 0.00,
            "owner_credited": net_advance,
            "platform_retained": 20.00 * duration_hours,
            "flash_fill_eligible": True,
        }


async def caretaker_checkin_match(
    session: AsyncSession,
    booking_id: uuid.UUID,
) -> Booking:
    """Caretaker taps [⚽ On Ground] at T0, transitioning slot to IN_PLAY."""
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
    slot.status = SlotStatus.IN_PLAY.value
    booking.checkin_status = CheckinStatus.ON_GROUND.value
    booking.checkin_at = now
    slot.updated_at = now
    booking.updated_at = now

    await session.commit()
    await session.refresh(booking)
    return booking


async def caretaker_settle_match(
    session: AsyncSession,
    booking_id: uuid.UUID,
    payment_mode: str,  # UPI_SOUNDBOX or CASH
    settled_amount: float,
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
    slot.status = SlotStatus.COMPLETED.value
    booking.settled_at = now
    booking.payment_mode = payment_mode
    slot.updated_at = now
    booking.updated_at = now

    await session.commit()
    await session.refresh(booking)
    return booking

