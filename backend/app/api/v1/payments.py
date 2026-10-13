"""PitchBox Payment & Ledger Reconciliation Endpoints.

Handles dynamic linear advance order generation, Razorpay/UPI webhook ingestion,
Golden Match Pass credit resolution, and real-time WebSocket broadcasts (<300ms SLA).
"""
import uuid
import logging
from typing import Optional
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.security import verify_payment_signature
from backend.app.core.database import get_db
from backend.app.models.slot import Slot
from backend.app.crud.booking import (
    confirm_booking,
    handle_late_webhook,
    SlotStateError,
)
from backend.app.services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/payments", tags=["Payments"])


class CreateOrderRequest(BaseModel):
    """Request payload for initiating payment order."""
    slot_id: uuid.UUID
    turf_id: uuid.UUID
    customer_phone: str
    duration_hours: int = Field(default=1, ge=1, le=4)
    is_full_payment: bool = Field(default=False)


class CreateOrderResponse(BaseModel):
    """Payment order confirmation payload."""
    order_id: str
    slot_id: uuid.UUID
    amount_rupees: float
    upi_intent_string: str
    hold_expires_at: datetime


@router.post("/create-order", response_model=CreateOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    payload: CreateOrderRequest,
    session: AsyncSession = Depends(get_db),
):
    """Generates dynamic UPI linear advance or full upfront payment order."""
    stmt = select(Slot).where(Slot.id == payload.slot_id)
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")

    if slot.status not in ("HELD", "AVAILABLE"):
        raise HTTPException(status_code=409, detail=f"Slot is not available (current status: {slot.status})")

    if payload.is_full_payment:
        amount_rupees = float(slot.price) * payload.duration_hours
    else:
        amount_rupees = 100.0 * payload.duration_hours

    now = datetime.now(timezone.utc)
    order_id = f"ORD_{str(slot.id)[:8]}_{int(now.timestamp())}"
    upi_intent = (
        f"upi://pay?pa=pitchbox.venue@icici&pn=PitchBox+Turf&am={amount_rupees:.2f}"
        f"&tr={order_id}&cu=INR"
    )

    hold_expiry = slot.hold_expires_at or (now + timedelta(minutes=settings.HOLD_DURATION_MINUTES))

    return CreateOrderResponse(
        order_id=order_id,
        slot_id=slot.id,
        amount_rupees=amount_rupees,
        upi_intent_string=upi_intent,
        hold_expires_at=hold_expiry,
    )


@router.post("/webhook")
async def payment_gateway_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(None, alias="X-Razorpay-Signature"),
    session: AsyncSession = Depends(get_db),
):
    """Payment Gateway Webhook Callback.
    Reconciles advance realization, commits booking, and pushes <300ms WebSocket updates.
    """
    raw_body = await request.body()

    # Validate HMAC signature in production
    if settings.ENVIRONMENT == "production":
        secret = settings.PAYMENT_GATEWAY_WEBHOOK_SECRET or settings.PAYMENT_WEBHOOK_SECRET
        if not verify_payment_signature(raw_body, x_razorpay_signature, secret):
            logger.warning("Invalid payment gateway signature received.")
            raise HTTPException(status_code=403, detail="Invalid signature")

    try:
        data = await request.json()
        payload = data.get("payload", {}).get("payment", {}).get("entity", {})

        notes = payload.get("notes", {})
        slot_id_str = notes.get("slot_id")
        customer_phone = payload.get("contact", "")
        amount_paise = payload.get("amount", 10000)
        amount_paid = float(amount_paise) / 100.0
        is_full = str(notes.get("is_full_payment", "false")).lower() == "true"
        turf_id_str = notes.get("turf_id")

        if not slot_id_str:
            return {"status": "ignored", "reason": "No slot_id in notes"}

        slot_id = uuid.UUID(slot_id_str)
        turf_id = uuid.UUID(turf_id_str) if turf_id_str else None

        # Check slot status
        stmt = select(Slot).where(Slot.id == slot_id)
        result = await session.execute(stmt)
        slot = result.scalar_one_or_none()

        if not slot:
            raise HTTPException(status_code=404, detail="Slot not found")

        # Golden Match Pass Recovery: If hold expired and slot is occupied
        if slot.status not in ("HELD", "AVAILABLE"):
            logger.info("Slot %s already occupied. Issuing Golden Match Pass credit.", slot_id)
            voucher = await handle_late_webhook(
                session=session,
                turf_id=slot.turf_id,
                customer_phone=customer_phone,
                advance_amount=amount_paid,
            )
            return {
                "status": "resolved_as_credit",
                "voucher_id": str(voucher.id),
                "amount": float(voucher.amount),
            }

        # Normal Flow: Confirm Booking
        booking = await confirm_booking(
            session=session,
            slot_id=slot.id,
            customer_phone=customer_phone,
            advance_paid=amount_paid,
            is_full_payment=is_full,
        )

        # Emit Real-time WebSocket Broadcast (<300ms) to Caretaker PWA
        await ws_manager.broadcast_event(
            turf_id=str(slot.turf_id),
            event_type="SLOT_BOOKED",
            data={
                "slot_id": str(slot.id),
                "booking_ref": booking.booking_ref,
                "customer_phone": booking.customer_phone,
                "balance_due": float(booking.balance_due),
                "status": "GREEN",
            },
        )

        return {
            "status": "confirmed",
            "booking_ref": booking.booking_ref,
            "balance_due": float(booking.balance_due),
        }

    except SlotStateError as e:
        logger.error("State transition error during payment confirmation: %s", e)
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.error("Unhandled error processing payment webhook: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
