"""PitchBox Payment & Ledger Reconciliation Endpoints.

Handles dynamic linear advance order generation, Razorpay/UPI webhook ingestion,
Golden Match Pass credit resolution, and real-time WebSocket broadcasts (<300ms SLA).
"""
import uuid
import base64
import logging
from typing import Optional, Literal
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.security import verify_payment_signature
from backend.app.core.database import get_db
from backend.app.models.slot import Slot
from backend.app.models.ledger import TurfBalance
from backend.app.crud.booking import (
    confirm_booking,
    handle_late_webhook,
    SlotStateError,
)
from backend.app.services.websocket_manager import ws_manager
from backend.app.services.upi_qr import build_upi_payload, generate_upi_qr_png

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/payments", tags=["Payments"])


class CreateOrderRequest(BaseModel):
    """Request payload for initiating payment order."""
    slot_id: uuid.UUID
    payment_type: Optional[Literal["advance", "full"]] = "advance"
    hours: int = 1
    # Backward compatibility with existing create-order tests
    turf_id: Optional[uuid.UUID] = None
    customer_phone: Optional[str] = None
    duration_hours: Optional[int] = Field(default=None, ge=1, le=4)
    is_full_payment: Optional[bool] = None


class CreateOrderResponse(BaseModel):
    """Payment order confirmation payload."""
    order_id: str
    amount: float
    upi_qr_png_b64: str
    txn_ref: str
    expires_at: datetime
    # Backward compatibility with existing test assertions
    slot_id: Optional[uuid.UUID] = None
    amount_rupees: Optional[float] = None
    upi_intent_string: Optional[str] = None
    hold_expires_at: Optional[datetime] = None


@router.post("/order", response_model=CreateOrderResponse, status_code=status.HTTP_200_OK)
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

    hours = payload.hours if payload.hours > 1 else (payload.duration_hours or 1)
    is_full = payload.payment_type == "full" or (payload.is_full_payment is True)

    if is_full:
        amount = float(slot.price) * hours
    else:
        amount = 100.0 * hours

    now = datetime.now(timezone.utc)
    order_id = f"ORD_{str(slot.id)[:8]}_{int(now.timestamp())}"

    # Build UPI QR Payload & in-memory PNG
    upi_payload = build_upi_payload(
        slot_id=str(slot.id),
        hours=hours,
        vpa=settings.UPI_VPA,
        payee_name=settings.UPI_PAYEE_NAME,
        advance_per_hour=100 if not is_full else int(slot.price),
    )
    qr_bytes = generate_upi_qr_png(upi_payload)
    b64_qr = base64.b64encode(qr_bytes).decode("ascii")

    hold_expiry = slot.hold_expires_at or (now + timedelta(minutes=settings.HOLD_DURATION_MINUTES))
    upi_intent = (
        f"upi://pay?pa={upi_payload.vpa}&pn={upi_payload.payee_name}&am={amount:.2f}"
        f"&tr={upi_payload.txn_ref}&tn={upi_payload.note}"
    )

    return CreateOrderResponse(
        order_id=order_id,
        amount=amount,
        upi_qr_png_b64=b64_qr,
        txn_ref=upi_payload.txn_ref,
        expires_at=hold_expiry,
        slot_id=slot.id,
        amount_rupees=amount,
        upi_intent_string=upi_intent,
        hold_expires_at=hold_expiry,
    )


@router.post("/webhook")
async def payment_gateway_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(None, alias="X-Razorpay-Signature"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
    session: AsyncSession = Depends(get_db),
):
    """Payment Gateway Webhook Callback.
    Reconciles advance realization, commits booking, and pushes <300ms WebSocket updates.
    """
    raw_body = await request.body()
    signature = (
        x_razorpay_signature
        or x_signature
        or x_hub_signature_256
        or request.headers.get("x-signature")
        or request.headers.get("x-razorpay-signature")
    )
    secret = settings.PAYMENT_GATEWAY_WEBHOOK_SECRET or settings.PAYMENT_WEBHOOK_SECRET

    # Validate HMAC signature if provided or in production environment
    if signature:
        if not verify_payment_signature(raw_body, signature, secret):
            logger.warning("Invalid payment gateway signature received.")
            raise HTTPException(status_code=403, detail="Invalid signature")
    elif settings.ENVIRONMENT == "production":
        logger.warning("Missing signature header in production environment.")
        raise HTTPException(status_code=403, detail="Missing signature")

    try:
        data = await request.json()
        if "payload" in data and "payment" in data["payload"]:
            payload = data.get("payload", {}).get("payment", {}).get("entity", {})
            notes = payload.get("notes", {})
            slot_id_str = notes.get("slot_id")
            customer_phone = payload.get("contact", "+919876543210")
            amount_paise = payload.get("amount", 10000)
            amount_paid = float(amount_paise) / 100.0
            is_full = str(notes.get("is_full_payment", "false")).lower() == "true" or notes.get("payment_type") == "full"
            txn_ref = payload.get("id") or f"TXN_{uuid.uuid4().hex[:12].upper()}"
        else:
            slot_id_str = str(data.get("slot_id", ""))
            customer_phone = data.get("customer_phone", data.get("contact", "+919876543210"))
            payment_type = data.get("payment_type", "advance")
            is_full = payment_type == "full" or data.get("is_full_payment", False)
            amount_paid = float(data.get("amount", 100.0))
            txn_ref = data.get("txn_ref") or data.get("transaction_id") or f"TXN_{uuid.uuid4().hex[:12].upper()}"

        if not slot_id_str:
            return {"status": "ignored", "reason": "No slot_id in notes"}

        slot_id = uuid.UUID(slot_id_str)

        # Check slot status
        stmt = select(Slot).where(Slot.id == slot_id)
        result = await session.execute(stmt)
        slot = result.scalar_one_or_none()

        if not slot:
            raise HTTPException(status_code=404, detail="Slot not found")

        now = datetime.now(timezone.utc)
        # Golden Match Pass Recovery: If hold expired and slot is occupied or released
        is_late = False
        if slot.status in ("BOOKED", "IN_PLAY", "CANCELLED_CREDITED", "CANCELLED_PARTIAL", "FORFEITED"):
            is_late = True
        elif slot.status == "AVAILABLE":
            is_late = True
        elif slot.status == "HELD" and slot.hold_expires_at and slot.hold_expires_at < now:
            is_late = True

        if is_late:
            logger.info("Slot %s already occupied/expired. Issuing Golden Match Pass credit.", slot_id)
            voucher = await handle_late_webhook(
                session=session,
                turf_id=slot.turf_id,
                customer_phone=customer_phone,
                advance_amount=amount_paid,
                validity_days=90,
            )
            return {
                "status": "voucher_issued",
                "voucher_id": str(voucher.id),
                "amount": float(voucher.amount),
                "expires_at": voucher.expires_at.isoformat(),
            }

        # Normal Flow: Confirm Booking
        booking = await confirm_booking(
            session=session,
            slot_id=slot.id,
            customer_phone=customer_phone,
            advance_paid=amount_paid,
            is_full_payment=is_full,
            transaction_id=txn_ref,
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
            "txn_ref": txn_ref,
        }

    except SlotStateError as e:
        logger.error("State transition error during payment confirmation: %s", e)
        raise HTTPException(status_code=409, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unhandled error processing payment webhook: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/turf/{turf_id}/balance")
async def get_turf_balance(
    turf_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
):
    """Owner balance and platform revenue check."""
    stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id)
    res = await session.execute(stmt)
    turf_bal = res.scalar_one_or_none()
    if not turf_bal:
        return {
            "turf_id": str(turf_id),
            "balance": 0.0,
            "platform_revenue": 0.0,
            "platform_dues": 0.0,
            "last_settlement_timestamp": None,
        }
    return {
        "turf_id": str(turf_id),
        "balance": float(turf_bal.balance),
        "platform_revenue": float(getattr(turf_bal, "platform_revenue", 0.0) or 0.0),
        "platform_dues": float(turf_bal.platform_dues),
        "last_settlement_timestamp": turf_bal.last_payout_at.isoformat() if turf_bal.last_payout_at else None,
    }
