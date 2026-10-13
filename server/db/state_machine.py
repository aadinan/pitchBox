"""PitchBox Slot State Machine and Financial Invariant Transitions."""
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from sqlalchemy import select, update, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from server.db.models import (
    TurfSlot,
    Booking,
    TurfCreditVoucher,
    OwnerAutoOffsetLedger,
    TurfEscrowLedger,
)


class SlotStateError(Exception):
    """Base exception for slot state transition errors."""
    pass


class SlotUnavailableError(SlotStateError):
    """Raised when a requested slot is already held or booked."""
    pass


def generate_booking_ref(phone: str) -> str:
    """Generate a clean 6-character human-readable booking reference."""
    suffix = uuid.uuid4().hex[:4].upper()
    prefix = phone[-2:] if len(phone) >= 2 else "PB"
    return f"#{prefix}{suffix}"


async def atomic_hold_slot(
    session: AsyncSession,
    turf_id: uuid.UUID,
    court_id: uuid.UUID,
    start_time: datetime,
    user_id: str,
    duration_hours: int = 1,
) -> TurfSlot:
    """Atomically acquires a 5-minute (300s) hold on an available slot.
    Uses PostgreSQL SELECT ... FOR UPDATE SKIP LOCKED to prevent race conditions.
    """
    now = datetime.now(timezone.utc)
    
    # Query for the slot matching criteria
    stmt = (
        select(TurfSlot)
        .where(
            and_(
                TurfSlot.turf_id == turf_id,
                TurfSlot.court_id == court_id,
                TurfSlot.start_time == start_time,
                or_(
                    TurfSlot.status == "AVAILABLE",
                    and_(
                        TurfSlot.status == "HELD",
                        TurfSlot.hold_expires_at < now,
                    ),
                ),
            )
        )
        .with_for_update(skip_locked=True)
    )
    
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()
    
    if not slot:
        raise SlotUnavailableError("Requested slot is currently held or already booked.")
    
    # Update state to HELD with 5-minute atomic expiration
    hold_expiry = now + timedelta(minutes=5)
    slot.status = "HELD"
    slot.locked_by_user_id = user_id
    slot.hold_expires_at = hold_expiry
    slot.updated_at = now
    
    await session.commit()
    await session.refresh(slot)
    return slot


async def confirm_booking_payment(
    session: AsyncSession,
    slot_id: uuid.UUID,
    customer_phone: str,
    amount_paid: float,
    is_full_payment: bool = False,
    customer_name: Optional[str] = None,
    duration_hours: int = 1,
) -> Booking:
    """Confirms payment for a held slot and transitions it to BOOKED.
    Computes balance due and sets up auto-offset ledger if full upfront payment.
    """
    now = datetime.now(timezone.utc)
    
    stmt = select(TurfSlot).where(TurfSlot.slot_id == slot_id).with_for_update()
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()
    
    if not slot:
        raise SlotStateError(f"Slot {slot_id} not found.")
    
    # Calculate balance due
    total_fee = float(slot.hourly_rate) * duration_hours
    if is_full_payment:
        balance_due = 0.00
        payment_mode = "FULL_UPFRONT"
    else:
        balance_due = max(0.00, total_fee - amount_paid)
        payment_mode = "ONLINE_ADVANCE"
        
    booking_ref = generate_booking_ref(customer_phone)
    
    # Create Booking
    booking = Booking(
        booking_ref=booking_ref,
        turf_id=slot.turf_id,
        court_id=slot.court_id,
        slot_id=slot.slot_id,
        customer_phone=customer_phone,
        customer_name=customer_name,
        advance_paid=amount_paid,
        balance_due=balance_due,
        payment_mode=payment_mode,
        checkin_status="PENDING",
        created_at=now,
    )
    session.add(booking)
    await session.flush()
    
    # Record in Escrow Ledger
    platform_fee = 20.00 * duration_hours
    owner_share = 80.00 * duration_hours if not is_full_payment else (total_fee - platform_fee)
    
    escrow_entry = TurfEscrowLedger(
        turf_id=slot.turf_id,
        booking_id=booking.id,
        total_collected=amount_paid,
        platform_fee=platform_fee,
        turf_owner_share=owner_share,
        settlement_status="PENDING_KYC" if not is_full_payment else "SETTLED_DIRECT",
        created_at=now,
    )
    session.add(escrow_entry)
    
    # If customer paid full fee upfront directly to owner QR:
    # PitchBox logs ₹20 platform fee liability in OwnerAutoOffsetLedger
    if is_full_payment:
        offset_entry = OwnerAutoOffsetLedger(
            turf_id=slot.turf_id,
            booking_id=booking.id,
            platform_fee_due=platform_fee,
            offset_status="OUTSTANDING",
            created_at=now,
        )
        session.add(offset_entry)
        
    # Transition slot state
    slot.status = "BOOKED"
    slot.hold_expires_at = None
    slot.updated_at = now
    
    await session.commit()
    await session.refresh(booking)
    return booking


async def handle_late_webhook(
    session: AsyncSession,
    turf_id: uuid.UUID,
    customer_phone: str,
    advance_amount: float = 100.00,
    duration_hours: int = 1,
) -> TurfCreditVoucher:
    """Issues a 'Golden Match Pass' (30-day net advance store credit voucher)
    when a payment arrives after the 5-minute hold expired and the slot was taken.
    PitchBox retains ₹20 platform fee; net ₹80/hr is credited as voucher.
    """
    now = datetime.now(timezone.utc)
    net_voucher_amount = max(0.00, advance_amount - (20.00 * duration_hours))
    
    voucher = TurfCreditVoucher(
        turf_id=turf_id,
        customer_phone=customer_phone,
        amount=net_voucher_amount,
        status="ACTIVE",
        expires_at=now + timedelta(days=30),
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
        select(Booking, TurfSlot)
        .join(TurfSlot, Booking.slot_id == TurfSlot.slot_id)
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
        voucher = TurfCreditVoucher(
            turf_id=slot.turf_id,
            customer_phone=booking.customer_phone,
            amount=net_advance,
            status="ACTIVE",
            expires_at=current_time + timedelta(days=30),
            created_at=current_time,
        )
        session.add(voucher)
        slot.status = "AVAILABLE"
        slot.locked_by_user_id = None
        slot.hold_expires_at = None
        booking.checkin_status = "CANCELLED"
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
        voucher = TurfCreditVoucher(
            turf_id=slot.turf_id,
            customer_phone=booking.customer_phone,
            amount=half_net,
            status="ACTIVE",
            expires_at=current_time + timedelta(days=30),
            created_at=current_time,
        )
        session.add(voucher)
        slot.status = "AVAILABLE"
        slot.locked_by_user_id = None
        slot.hold_expires_at = None
        booking.checkin_status = "CANCELLED"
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
        slot.status = "AVAILABLE"
        slot.locked_by_user_id = None
        slot.hold_expires_at = None
        booking.checkin_status = "FORFEITED"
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
        select(Booking, TurfSlot)
        .join(TurfSlot, Booking.slot_id == TurfSlot.slot_id)
        .where(Booking.id == booking_id)
        .with_for_update()
    )
    result = await session.execute(stmt)
    row = result.first()
    if not row:
        raise SlotStateError(f"Booking {booking_id} not found.")
        
    booking, slot = row
    slot.status = "IN_PLAY"
    booking.checkin_status = "ON_GROUND"
    booking.checkin_at = now
    slot.updated_at = now
    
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
        select(Booking, TurfSlot)
        .join(TurfSlot, Booking.slot_id == TurfSlot.slot_id)
        .where(Booking.id == booking_id)
        .with_for_update()
    )
    result = await session.execute(stmt)
    row = result.first()
    if not row:
        raise SlotStateError(f"Booking {booking_id} not found.")
        
    booking, slot = row
    slot.status = "COMPLETED"
    booking.settled_at = now
    booking.payment_mode = payment_mode
    slot.updated_at = now
    
    await session.commit()
    await session.refresh(booking)
    return booking
