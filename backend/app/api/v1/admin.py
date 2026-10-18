"""PitchBox Admin, Manager & Owner Operations API Endpoints.

Provides financial ledger aggregation, ₹2,999/month platform fee cap tracking,
caretaker shift handover variance auditing, bulk slot blocking, voucher search,
and 1-tap Flash-Fill discount broadcasts.
"""
import uuid
import logging
from typing import List, Optional, Literal
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.database import get_db
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.ledger import TurfBalance, EscrowLedger, OwnerAutoOffsetLedger
from backend.app.models.voucher import CreditVoucher
from backend.app.services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["Admin Operations"])

MONTHLY_PLATFORM_FEE_CAP = 2999.00


# ==========================================
# Pydantic Schemas
# ==========================================

class LedgerSummaryResponse(BaseModel):
    turf_id: uuid.UUID
    advances_count: int
    advances_total: float
    owner_net_share: float
    platform_fee_total: float
    monthly_platform_fee: float
    monthly_fee_cap: float = MONTHLY_PLATFORM_FEE_CAP
    is_cap_reached: bool
    fee_cap_progress: float
    soundbox_upi_total: float
    cash_total: float
    split_total: float
    auto_offset_balance: float
    today_total_revenue: float
    completed_matches_count: int


class ShiftCloseRequest(BaseModel):
    turf_id: uuid.UUID
    caretaker_name: str = Field(..., min_length=1, max_length=100)
    shift_start: datetime
    shift_end: datetime
    expected_cash: float = Field(..., ge=0.0)
    actual_cash_counted: float = Field(..., ge=0.0)
    notes: Optional[str] = None


class ShiftCloseResponse(BaseModel):
    handover_id: str
    turf_id: uuid.UUID
    caretaker_name: str
    shift_start: datetime
    shift_end: datetime
    expected_cash: float
    actual_cash_counted: float
    variance: float
    variance_status: Literal["BALANCED", "SHORTFALL", "SURPLUS"]
    shortfall_alert: bool
    closed_at: datetime
    notes: Optional[str] = None


class BulkBlockRequest(BaseModel):
    turf_id: uuid.UUID
    pitch_ids: Optional[List[uuid.UUID]] = None
    start_time: datetime
    end_time: datetime
    reason: str = Field(default="MAINTENANCE", description="MAINTENANCE, TOURNAMENT, or RAIN")


class BulkBlockResponse(BaseModel):
    turf_id: uuid.UUID
    blocked_count: int
    reason: str
    slot_ids: List[str]


class VoucherItemResponse(BaseModel):
    voucher_id: str
    turf_id: str
    customer_phone: str
    amount: float
    status: str
    expires_at: str
    created_at: Optional[str] = None
    redeemed_at: Optional[str] = None


class FlashFillRequest(BaseModel):
    turf_id: uuid.UUID
    slot_id: uuid.UUID
    discount_rate: float = Field(..., gt=0.0, description="Discounted hourly price, e.g. 600.0")


class FlashFillResponse(BaseModel):
    status: str
    slot_id: str
    turf_id: str
    previous_price: float
    discount_rate: float
    broadcast_sent: bool


# ==========================================
# Endpoints
# ==========================================

@router.get("/ledger-summary", response_model=LedgerSummaryResponse)
async def get_ledger_summary(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    session: AsyncSession = Depends(get_db),
):
    """Computes daily and monthly financial metrics, UPI vs Cash splits, and ₹2,999 fee cap status."""
    # 1. Fetch Escrow Ledger entries for this turf
    escrow_stmt = select(EscrowLedger).where(EscrowLedger.turf_id == turf_id)
    escrow_res = await session.execute(escrow_stmt)
    escrow_rows = escrow_res.scalars().all()

    advances_count = len(escrow_rows)
    advances_total = sum(float(r.total_collected or 0.0) for r in escrow_rows)
    owner_net_share = sum(float(r.turf_owner_share or 0.0) for r in escrow_rows)
    raw_platform_fee = sum(float(r.platform_fee or 0.0) for r in escrow_rows)

    # 2. Fetch TurfBalance if available
    bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id)
    bal_res = await session.execute(bal_stmt)
    turf_bal = bal_res.scalar_one_or_none()

    if turf_bal and float(getattr(turf_bal, "platform_revenue", 0.0) or 0.0) > raw_platform_fee:
        raw_platform_fee = float(turf_bal.platform_revenue)

    monthly_platform_fee = min(raw_platform_fee, MONTHLY_PLATFORM_FEE_CAP)
    is_cap_reached = raw_platform_fee >= MONTHLY_PLATFORM_FEE_CAP
    fee_cap_progress = round(min((raw_platform_fee / MONTHLY_PLATFORM_FEE_CAP) * 100.0, 100.0), 2)

    # 3. Fetch Auto-Offset Liability Balance
    offset_stmt = select(OwnerAutoOffsetLedger).where(
        OwnerAutoOffsetLedger.turf_id == turf_id,
        OwnerAutoOffsetLedger.offset_status == "OUTSTANDING",
    )
    offset_res = await session.execute(offset_stmt)
    offset_rows = offset_res.scalars().all()
    auto_offset_balance = sum(float(r.platform_fee_due or 0.0) for r in offset_rows)

    if turf_bal and float(turf_bal.platform_dues or 0.0) > auto_offset_balance:
        auto_offset_balance = float(turf_bal.platform_dues)

    # 4. Fetch Bookings for Settlement Breakdown (UPI Soundbox vs Cash vs Split)
    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    soundbox_upi_total = 0.0
    cash_total = 0.0
    split_total = 0.0
    completed_matches_count = 0

    for b in bookings:
        mode = getattr(b, "payment_mode", None) or getattr(b, "settlement_mode", None)
        settled_amt = float(getattr(b, "settled_amount", None) or getattr(b, "balance_due", 0.0) or 0.0)
        if getattr(b, "settled_at", None) is not None or mode:
            completed_matches_count += 1
            if mode == "UPI_SOUNDBOX":
                soundbox_upi_total += settled_amt
            elif mode == "CASH":
                cash_total += settled_amt
            elif mode == "SPLIT":
                split_total += settled_amt

    today_total_revenue = advances_total + soundbox_upi_total + cash_total + split_total

    return LedgerSummaryResponse(
        turf_id=turf_id,
        advances_count=advances_count,
        advances_total=round(advances_total, 2),
        owner_net_share=round(owner_net_share, 2),
        platform_fee_total=round(raw_platform_fee, 2),
        monthly_platform_fee=round(monthly_platform_fee, 2),
        monthly_fee_cap=MONTHLY_PLATFORM_FEE_CAP,
        is_cap_reached=is_cap_reached,
        fee_cap_progress=fee_cap_progress,
        soundbox_upi_total=round(soundbox_upi_total, 2),
        cash_total=round(cash_total, 2),
        split_total=round(split_total, 2),
        auto_offset_balance=round(auto_offset_balance, 2),
        today_total_revenue=round(today_total_revenue, 2),
        completed_matches_count=completed_matches_count,
    )


@router.post("/shift-close", response_model=ShiftCloseResponse, status_code=status.HTTP_201_CREATED)
async def close_caretaker_shift(
    payload: ShiftCloseRequest,
):
    """Audits caretaker cash drawer handover and flags any cash shortfall immediately."""
    variance = round(payload.actual_cash_counted - payload.expected_cash, 2)
    if variance == 0:
        variance_status: Literal["BALANCED", "SHORTFALL", "SURPLUS"] = "BALANCED"
    elif variance < 0:
        variance_status = "SHORTFALL"
    else:
        variance_status = "SURPLUS"

    shortfall_alert = variance < 0
    now = datetime.now(timezone.utc)
    handover_id = f"SHF_{uuid.uuid4().hex[:8].upper()}"

    if shortfall_alert:
        logger.warning(
            "Cash shortfall detected for turf %s by %s: variance ₹%.2f",
            payload.turf_id,
            payload.caretaker_name,
            variance,
        )

    await ws_manager.broadcast_event(
        turf_id=str(payload.turf_id),
        event_type="SHIFT_CLOSED",
        data={
            "handover_id": handover_id,
            "caretaker_name": payload.caretaker_name,
            "variance": variance,
            "variance_status": variance_status,
            "shortfall_alert": shortfall_alert,
        },
    )

    return ShiftCloseResponse(
        handover_id=handover_id,
        turf_id=payload.turf_id,
        caretaker_name=payload.caretaker_name,
        shift_start=payload.shift_start,
        shift_end=payload.shift_end,
        expected_cash=payload.expected_cash,
        actual_cash_counted=payload.actual_cash_counted,
        variance=variance,
        variance_status=variance_status,
        shortfall_alert=shortfall_alert,
        closed_at=now,
        notes=payload.notes,
    )


@router.post("/bulk-block", response_model=BulkBlockResponse)
async def bulk_block_slots(
    payload: BulkBlockRequest,
    session: AsyncSession = Depends(get_db),
):
    """Blocks multiple available slots across a date/time window for maintenance, rain, or tournaments."""
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be after start_time")

    stmt = select(Slot).where(
        Slot.turf_id == payload.turf_id,
        Slot.start_time >= payload.start_time,
        Slot.end_time <= payload.end_time,
    )
    if payload.pitch_ids:
        stmt = stmt.where(Slot.pitch_id.in_(payload.pitch_ids))

    result = await session.execute(stmt)
    slots = result.scalars().all()

    blocked_ids: List[str] = []
    now = datetime.now(timezone.utc)
    for slot in slots:
        if slot.status in ("AVAILABLE", "HELD"):
            slot.status = "BLOCKED"
            slot.updated_at = now
            blocked_ids.append(str(slot.id))

    await session.commit()

    await ws_manager.broadcast_event(
        turf_id=str(payload.turf_id),
        event_type="SLOTS_BULK_BLOCKED",
        data={
            "blocked_count": len(blocked_ids),
            "slot_ids": blocked_ids,
            "reason": payload.reason,
        },
    )

    return BulkBlockResponse(
        turf_id=payload.turf_id,
        blocked_count=len(blocked_ids),
        reason=payload.reason,
        slot_ids=blocked_ids,
    )


@router.get("/vouchers", response_model=List[VoucherItemResponse])
async def list_turf_vouchers(
    turf_id: uuid.UUID = Query(..., description="Turf UUID"),
    phone: Optional[str] = Query(None, description="Optional customer phone filter"),
    session: AsyncSession = Depends(get_db),
):
    """Queries single-venue store credit vouchers (90-day Golden Match Passes & 30-day Tier-1 credits)."""
    stmt = select(CreditVoucher).where(CreditVoucher.turf_id == turf_id)
    if phone:
        clean_phone = phone.strip()
        stmt = stmt.where(CreditVoucher.customer_phone.contains(clean_phone))

    stmt = stmt.order_by(CreditVoucher.created_at.desc())
    result = await session.execute(stmt)
    vouchers = result.scalars().all()

    return [
        VoucherItemResponse(
            voucher_id=str(v.id),
            turf_id=str(v.turf_id),
            customer_phone=v.customer_phone,
            amount=float(v.amount),
            status=v.status,
            expires_at=v.expires_at.isoformat() if v.expires_at else "",
            created_at=v.created_at.isoformat() if getattr(v, "created_at", None) else None,
            redeemed_at=v.redeemed_at.isoformat() if getattr(v, "redeemed_at", None) else None,
        )
        for v in vouchers
    ]


@router.post("/flash-fill", response_model=FlashFillResponse)
async def trigger_flash_fill(
    payload: FlashFillRequest,
    session: AsyncSession = Depends(get_db),
):
    """Applies a dead-hour or last-minute discount rate to an open/forfeited slot and broadcasts alert."""
    stmt = select(Slot).where(Slot.id == payload.slot_id, Slot.turf_id == payload.turf_id)
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found for given turf")

    previous_price = float(slot.price)
    slot.price = Decimal(str(payload.discount_rate))
    if slot.status == "FORFEITED":
        slot.status = "AVAILABLE"
    slot.updated_at = datetime.now(timezone.utc)
    await session.commit()

    await ws_manager.broadcast_event(
        turf_id=str(payload.turf_id),
        event_type="FLASH_FILL_ACTIVE",
        data={
            "slot_id": str(slot.id),
            "previous_price": previous_price,
            "discount_rate": payload.discount_rate,
            "status": slot.status,
        },
    )

    return FlashFillResponse(
        status="flash_fill_broadcasted",
        slot_id=str(slot.id),
        turf_id=str(payload.turf_id),
        previous_price=previous_price,
        discount_rate=payload.discount_rate,
        broadcast_sent=True,
    )
