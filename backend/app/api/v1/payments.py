"""PitchBox Payment & Ledger Reconciliation Endpoints.

Handles dynamic linear advance order generation, Razorpay/UPI webhook ingestion,
Golden Match Pass credit resolution, real-time WebSocket broadcasts (<300ms SLA),
Payment Approval Workflows (`payments.php`), Offline Counter Collections (`payment_add.php`),
and Master Daily Register (`daily_book.php`).
"""
import time
import json
import uuid
import base64
import logging
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Literal, List, Dict, Any, Union
from datetime import datetime, timezone, timedelta
try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")

from fastapi import APIRouter, Depends, HTTPException, Header, Query, Request, status
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import settings, DEFAULT_TURF_ID
from backend.app.core.security import verify_payment_signature
from backend.app.services.cashfree_service import (
    verify_cashfree_webhook_signature,
    get_cashfree_webhook_secret,
)
from backend.app.core.database import get_db
from backend.app.models.base import SlotStatus, PaymentStatus, PaymentMode
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.payment import Payment
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
try:
    from backend.app.models.turf import Turf
except ImportError:
    Turf = None  # type: ignore
try:
    from backend.app.models.customer import Customer
except ImportError:
    try:
        from backend.app.models.turf import Customer  # type: ignore
    except ImportError:
        Customer = None  # type: ignore
from backend.app.crud.booking import (
    confirm_booking,
    handle_late_webhook,
    SlotStateError,
    to_money,
    ZERO,
)
from backend.app.services.websocket_manager import ws_manager
from backend.app.services.event_logger import log_booking_event
from backend.app.services.upi_qr import build_upi_payload, generate_upi_qr_png
from backend.app.services.auth_service import (
    require_roles,
    assert_ground_access,
    resolve_tenant_scope,
    get_optional_current_user,
    UserAuthProfile,
)


def coerce_uuid(val: Any) -> uuid.UUID:
    """Coerces UUID instances or strings to uuid.UUID."""
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(str(val))
    except (ValueError, AttributeError):
        return uuid.uuid5(uuid.NAMESPACE_DNS, str(val))

logger = logging.getLogger(__name__)

# Protected Owner/Manager financial router (router-wide RBAC)
router = APIRouter(
    prefix="/payments",
    tags=["Payments"],
    dependencies=[Depends(require_roles("OWNER", "MANAGER"))],
)

# Public webhook router (authenticated exclusively via HMAC-SHA256 gateway signature)
public_router = APIRouter(prefix="/payments", tags=["Payments"])

# Staff router allowing Caretakers, Managers, and Owners to log counter collections & generate UPI QR orders
staff_router = APIRouter(
    prefix="/payments",
    tags=["Payments"],
    dependencies=[Depends(require_roles("OWNER", "MANAGER", "CARETAKER"))],
)

# ============================================================================
# CLEAN OPERATIONAL STORE FOR PAYMENTS & DAILY REGISTER RECONCILIATION
# ============================================================================
_PAYMENT_RECORDS_STORE: List[Dict[str, Any]] = []
_DAILY_REGISTER_OUTFLOWS: List[Dict[str, Any]] = []

_INVALID_TXN_REFS = {"", "none", "null", "placeholder", "test", "undefined", "n/a", "na"}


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


class OfflinePaymentCreateRequest(BaseModel):
    """Payload for `payment_add.php` offline counter / walk-in collection."""
    booking_ref: str = Field(..., min_length=2)
    customer_name: str = Field(..., min_length=2)
    customer_phone: str = Field(default="+919800000000")
    ground_id: Literal["MCGA", "MCGB", "MCGC", "FULL_7S"] = "MCGA"
    amount: float = Field(..., gt=0)
    payment_mode: Literal["CASH", "UPI_SOUNDBOX", "UPI_ADVANCE"] = "CASH"
    payment_category: Literal["ADVANCE", "BALANCE", "FULL", "WALK_IN"] = "BALANCE"
    collected_by: Optional[str] = Field(default=None)
    txn_ref: Optional[str] = None
    notes: Optional[str] = ""


def record_settlement_payment(
    booking_ref: str,
    customer_name: str,
    customer_phone: str,
    ground_id: str,
    amount: Union[Decimal, float],
    payment_mode: str,
    collected_by_user: UserAuthProfile,
    txn_ref: Optional[str] = None,
    notes: str = "Match balance settlement",
    turf_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    """Records a PENDING_APPROVAL payment entry attributed to the authenticated staff member."""
    now = datetime.now(IST)
    amt_dec = to_money(amount)
    record: Dict[str, Any] = {
        "payment_id": f"PAY-{900 + len(_PAYMENT_RECORDS_STORE) + 1}",
        "turf_id": str(turf_id or DEFAULT_TURF_ID),
        "booking_ref": (booking_ref or "").strip().upper(),
        "customer_name": (customer_name or "Walk-in Squad").strip(),
        "customer_phone": (customer_phone or "").strip(),
        "ground_id": (ground_id or "MCGA").strip().upper(),
        "amount": float(amt_dec),
        "payment_mode": payment_mode,
        "payment_category": "BALANCE",
        "collected_by": collected_by_user.name,
        "recorded_by_id": collected_by_user.id,
        "approval_status": "PENDING_APPROVAL",
        "txn_ref": txn_ref or f"STL-{int(now.timestamp())}-{uuid.uuid4().hex[:4].upper()}",
        "notes": notes,
        "date": now.strftime("%Y-%m-%d"),
        "created_at": now.isoformat(),
    }
    _PAYMENT_RECORDS_STORE.insert(0, record)
    return record


class PaymentApprovalUpdateRequest(BaseModel):
    """Payload for `payments.php` 1-click approval / rejection."""
    approval_status: Literal["APPROVED", "REJECTED", "PENDING_APPROVAL"]
    reviewer_note: Optional[str] = None


@staff_router.post("/order", response_model=CreateOrderResponse, status_code=status.HTTP_200_OK)
@staff_router.post("/create-order", response_model=CreateOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    payload: CreateOrderRequest,
    session: AsyncSession = Depends(get_db),
    current_user: Optional[UserAuthProfile] = Depends(get_optional_current_user),
):
    """Generates dynamic UPI linear advance or full upfront payment order and places an atomic hold."""
    stmt = select(Slot).where(Slot.id == payload.slot_id).with_for_update()
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")

    if current_user is not None:
        resolve_tenant_scope(current_user, payload.turf_id or slot.turf_id)

    if slot.status not in (SlotStatus.HELD.value, SlotStatus.AVAILABLE.value):
        raise HTTPException(status_code=409, detail=f"Slot is not available (current status: {slot.status})")

    now = datetime.now(timezone.utc)
    if slot.status == SlotStatus.AVAILABLE.value:
        slot.status = SlotStatus.HELD.value
        slot.hold_expires_at = now + timedelta(minutes=settings.HOLD_DURATION_MINUTES)
        slot.updated_at = now
        await session.commit()
        await session.refresh(slot)

    hours = payload.hours if payload.hours > 1 else (payload.duration_hours or 1)
    is_full = payload.payment_type == "full" or (payload.is_full_payment is True)

    if is_full:
        amount_dec = to_money(to_money(slot.price) * Decimal(str(hours)))
    else:
        amount_dec = to_money(Decimal("100.00") * Decimal(str(hours)))

    amount_float = float(amount_dec)
    order_id = f"ORD_{str(slot.id)[:8]}_{int(now.timestamp())}"

    upi_payload = build_upi_payload(
        slot_id=str(slot.id),
        hours=hours,
        vpa=settings.UPI_VPA,
        payee_name=settings.UPI_PAYEE_NAME,
        advance_per_hour=100 if not is_full else int(to_money(slot.price)),
    )
    qr_bytes = await run_in_threadpool(generate_upi_qr_png, upi_payload)
    b64_qr = base64.b64encode(qr_bytes).decode("ascii")

    hold_expiry = slot.hold_expires_at or (now + timedelta(minutes=settings.HOLD_DURATION_MINUTES))
    upi_intent = (
        f"upi://pay?pa={upi_payload.vpa}&pn={upi_payload.payee_name}&am={amount_dec:.2f}"
        f"&tr={upi_payload.txn_ref}&tn={upi_payload.note}"
    )

    return CreateOrderResponse(
        order_id=order_id,
        amount=amount_float,
        upi_qr_png_b64=b64_qr,
        txn_ref=upi_payload.txn_ref,
        expires_at=hold_expiry,
        slot_id=slot.id,
        amount_rupees=amount_float,
        upi_intent_string=upi_intent,
        hold_expires_at=hold_expiry,
    )


def _is_whatsapp_session_hold_expired(sess: Any, booking_engine: Any, now_utc: datetime) -> bool:
    """Checks if a WhatsApp session hold has expired based on session timer or venue inventory locks."""
    hold_exp = getattr(sess, "hold_expires_at", None)
    if hold_exp is not None and hold_exp <= now_utc:
        return True
    held_ids = set(getattr(sess, "held_slot_ids", None) or [])
    if held_ids:
        inv = (
            booking_engine._get_inventory(getattr(sess, "turf_id", None))
            if hasattr(booking_engine, "_get_inventory")
            else booking_engine.inventory
        )
        held_locks = [
            v for v in inv._locks.values()
            if v.get("lock_id") in held_ids
            and v.get("status") == "HELD"
            and (not v.get("expires_at") or v["expires_at"] > now_utc)
        ]
        if not held_locks:
            return True
    return False


@public_router.post("/webhook")
async def payment_gateway_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(None, alias="X-Razorpay-Signature"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
    session: AsyncSession = Depends(get_db),
):
    """Payment Gateway Webhook Callback.
    Reconciles advance realization with idempotency, commits booking, and pushes <300ms WebSocket updates.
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

    if (settings.ENVIRONMENT or "").strip().lower() != "test":
        if not signature:
            logger.warning("Missing payment gateway signature header.")
            raise HTTPException(status_code=403, detail="Missing signature")
        if not verify_payment_signature(raw_body, signature, secret):
            logger.warning("Invalid payment gateway signature received.")
            raise HTTPException(status_code=403, detail="Invalid signature")
    elif signature:
        if not verify_payment_signature(raw_body, signature, secret):
            logger.warning("Invalid payment gateway signature received.")
            raise HTTPException(status_code=403, detail="Invalid signature")

    try:
        data = await request.json()
        if "payload" in data and "payment" in data["payload"]:
            payload = data.get("payload", {}).get("payment", {}).get("entity", {})
            notes = payload.get("notes", {})
            slot_id_str = notes.get("slot_id")
            customer_phone = payload.get("contact", "+919876543210")
            amount_paise = payload.get("amount", 10000)
            amount_paid = to_money(Decimal(str(amount_paise)) / Decimal("100.00"))
            is_full = str(notes.get("is_full_payment", "false")).lower() == "true" or notes.get("payment_type") == "full"
            raw_txn_ref = payload.get("id")
        else:
            slot_id_str = str(data.get("slot_id", ""))
            customer_phone = data.get("customer_phone", data.get("contact", "+919876543210"))
            payment_type = data.get("payment_type", "advance")
            is_full = payment_type == "full" or data.get("is_full_payment", False)
            amount_paid = to_money(data.get("amount", Decimal("100.00")))
            raw_txn_ref = data.get("txn_ref") or data.get("transaction_id")

        txn_ref = str(raw_txn_ref).strip() if raw_txn_ref is not None else ""
        if not txn_ref or txn_ref.lower() in _INVALID_TXN_REFS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing or invalid transaction reference",
            )

        # 1. Idempotency Guard: Check if payment with txn_ref already exists
        existing_payment_stmt = select(Payment).where(Payment.transaction_id == txn_ref)
        existing_payment_res = await session.execute(existing_payment_stmt)
        existing_payment = existing_payment_res.scalar_one_or_none()
        if existing_payment is not None:
            return {
                "status": "already_processed",
                "txn_ref": txn_ref,
                "message": "Transaction already processed",
            }

        now_utc = datetime.now(timezone.utc)

        # Check if this txn_ref belongs to an active WhatsApp session awaiting settlement
        matching_wa_phone = None
        matching_wa_sess = None
        try:
            from backend.app.api.v1.whatsapp import BOOKING_ENGINE
            for phone, sess in list(BOOKING_ENGINE.sessions.items()):
                if getattr(sess, "pending_txn_ref", None) == txn_ref:
                    matching_wa_phone = getattr(sess, "customer_phone", None) or phone
                    matching_wa_sess = sess
                    break
        except Exception as e:
            logger.warning("Error checking WhatsApp session for payment webhook: %s", e)

        if matching_wa_sess is not None and matching_wa_phone is not None:
            paid_full_flag = is_full or getattr(matching_wa_sess, "pending_paid_full", False)
            req_amt = to_money(
                matching_wa_sess.total_amount if paid_full_flag else matching_wa_sess.advance_amount
            )
            if amount_paid < req_amt:
                logger.warning(
                    "Underpaid WhatsApp payment webhook: %s < %s for txn %s",
                    amount_paid, req_amt, txn_ref,
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Underpayment: paid {amount_paid}, required {req_amt}",
                )

            # Check if WhatsApp session hold has expired
            if _is_whatsapp_session_hold_expired(matching_wa_sess, BOOKING_ENGINE, now_utc):
                turf_id_val = getattr(matching_wa_sess, "turf_id", None) or DEFAULT_TURF_ID
                voucher = await handle_late_webhook(
                    session=session,
                    turf_id=turf_id_val,
                    customer_phone=matching_wa_phone,
                    advance_amount=amount_paid,
                    validity_days=90,
                    transaction_id=txn_ref,
                )
                return {
                    "status": "voucher_issued",
                    "voucher_id": str(voucher.id),
                    "amount": float(to_money(voucher.amount)),
                    "expires_at": voucher.expires_at.isoformat(),
                    "txn_ref": txn_ref,
                }

            # If no slot_id_str is present, settle atomically in DB before dispatching WhatsApp pass
            if not slot_id_str:
                turf_id_val = getattr(matching_wa_sess, "turf_id", None) or DEFAULT_TURF_ID
                hours_dec = Decimal(str(max(1, getattr(matching_wa_sess, "duration_hours", 1) or 1)))
                platform_fee = to_money(Decimal("20.00") * hours_dec)
                owner_share = (
                    max(ZERO, to_money(amount_paid - platform_fee))
                    if paid_full_flag
                    else to_money(Decimal("80.00") * hours_dec)
                )

                new_pmt = Payment(
                    id=uuid.uuid4(),
                    booking_id=None,
                    amount=amount_paid,
                    payment_mode=PaymentMode.UPI_ADVANCE.value,
                    status=PaymentStatus.COMPLETED.value,
                    transaction_id=txn_ref,
                )
                session.add(new_pmt)

                escrow_entry = TurfEscrowLedger(
                    turf_id=turf_id_val,
                    booking_id=None,
                    total_collected=amount_paid,
                    turf_owner_share=owner_share,
                    platform_fee=platform_fee,
                    settlement_status="PENDING_KYC",
                )
                session.add(escrow_entry)

                tb_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id_val).with_for_update()
                tb_res = await session.execute(tb_stmt)
                tb = tb_res.scalar_one_or_none()
                if tb:
                    tb.balance = to_money((tb.balance or ZERO) + owner_share)
                    tb.platform_revenue = to_money((tb.platform_revenue or ZERO) + platform_fee)
                else:
                    tb = TurfBalance(
                        turf_id=turf_id_val,
                        balance=owner_share,
                        platform_revenue=platform_fee,
                        platform_dues=ZERO,
                    )
                    session.add(tb)

                await session.commit()

                base_url = settings.BASE_URL.rstrip("/")
                await BOOKING_ENGINE.confirm_payment_and_dispatch_pass(
                    sender=matching_wa_phone,
                    txn_ref=txn_ref,
                    paid_full=paid_full_flag,
                    base_url=base_url,
                    turf_id=turf_id_val,
                    persist_db=False,
                )
                return {
                    "status": "confirmed",
                    "channel": "WHATSAPP",
                    "booking_ref": matching_wa_sess.booking_ref,
                    "txn_ref": txn_ref,
                }

        if not slot_id_str:
            return {"status": "ignored", "reason": "No slot_id in notes"}

        slot_id = uuid.UUID(slot_id_str)

        # 2. Lock slot row atomically
        stmt = select(Slot).where(Slot.id == slot_id).with_for_update()
        result = await session.execute(stmt)
        slot = result.scalar_one_or_none()

        if not slot:
            raise HTTPException(status_code=404, detail="Slot not found")

        # Validate amount_paid against required advance or full slot price
        slot_duration_hrs = Decimal("1")
        if slot.start_time and slot.end_time and slot.end_time > slot.start_time:
            diff_hrs = Decimal(str((slot.end_time - slot.start_time).total_seconds() / 3600.0))
            if diff_hrs >= Decimal("1"):
                slot_duration_hrs = diff_hrs.quantize(Decimal("1"), rounding=ROUND_HALF_UP)

        required_amount = to_money(slot.price) if is_full else to_money(Decimal("100.00") * slot_duration_hrs)
        if amount_paid < required_amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Underpayment: paid {amount_paid}, required {required_amount}",
            )

        # Golden Match Pass Recovery: If hold expired or slot is already occupied
        is_late = False
        if slot.status in ("BOOKED", "IN_PLAY", "CANCELLED_CREDITED", "CANCELLED_PARTIAL", "FORFEITED"):
            is_late = True
        elif slot.status == "HELD" and slot.hold_expires_at and slot.hold_expires_at <= now_utc:
            is_late = True

        if is_late:
            logger.info("Slot %s already occupied/expired. Issuing Golden Match Pass credit.", slot_id)
            voucher = await handle_late_webhook(
                session=session,
                turf_id=slot.turf_id,
                customer_phone=customer_phone,
                advance_amount=amount_paid,
                validity_days=90,
                transaction_id=txn_ref,
            )
            return {
                "status": "voucher_issued",
                "voucher_id": str(voucher.id),
                "amount": float(to_money(voucher.amount)),
                "expires_at": voucher.expires_at.isoformat(),
                "txn_ref": txn_ref,
            }

        # 3. Normal Flow: Confirm Booking (handles both HELD and AVAILABLE slots)
        booking = await confirm_booking(
            session=session,
            slot_id=slot.id,
            customer_phone=customer_phone,
            advance_paid=amount_paid,
            is_full_payment=is_full,
            transaction_id=txn_ref,
        )

        if matching_wa_sess is not None and matching_wa_phone is not None:
            try:
                from backend.app.api.v1.whatsapp import BOOKING_ENGINE
                matching_wa_sess.booking_ref = booking.booking_ref
                base_url = settings.BASE_URL.rstrip("/")
                await BOOKING_ENGINE.confirm_payment_and_dispatch_pass(
                    sender=matching_wa_phone,
                    txn_ref=txn_ref,
                    paid_full=is_full or getattr(matching_wa_sess, "pending_paid_full", False),
                    base_url=base_url,
                    persist_db=False,
                )
            except Exception as wa_err:
                logger.warning("Failed to dispatch WhatsApp pass after slot confirmation: %s", wa_err)

        # Emit Real-time WebSocket Broadcast (<300ms) to Caretaker PWA
        await ws_manager.broadcast_event(
            turf_id=str(slot.turf_id),
            event_type="SLOT_BOOKED",
            data={
                "slot_id": str(slot.id),
                "booking_ref": booking.booking_ref,
                "customer_phone": booking.customer_phone,
                "balance_due": float(to_money(booking.balance_due)),
                "status": "GREEN",
            },
        )

        return {
            "status": "confirmed",
            "booking_ref": booking.booking_ref,
            "balance_due": float(to_money(booking.balance_due)),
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


def _parse_optional_uuid(val: Any) -> Optional[uuid.UUID]:
    """Parses a UUID value cleanly, returning None if absent or malformed."""
    if not val:
        return None
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(str(val).strip())
    except (ValueError, AttributeError, TypeError):
        return None


def _parse_optional_bool(val: Any) -> Optional[bool]:
    """Parses a boolean or boolean-like string from link_notes, returning None if unset."""
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    text = str(val).strip().lower()
    if text in ("true", "1", "yes"):
        return True
    if text in ("false", "0", "no"):
        return False
    return None


def _extract_cashfree_link_notes(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Extracts link_notes (or order_tags fallback) from a Cashfree webhook payload."""
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    order_data = data.get("order") if isinstance(data.get("order"), dict) else {}
    order_tags = order_data.get("order_tags") if isinstance(order_data.get("order_tags"), dict) else {}
    notes = data.get("link_notes") or payload.get("link_notes") or order_tags or {}
    return notes if isinstance(notes, dict) else {}


async def _resolve_webhook_is_demo(
    link_notes: Dict[str, Any],
    session: AsyncSession,
) -> Optional[bool]:
    """Resolves authoritative is_demo for Cashfree HMAC verification.

    Checks DB Turf.is_demo via link_notes.turf_id first, then slot_id, then
    booking_id (authoritative), falling back to link_notes.is_demo only if
    no DB Turf row can be resolved.
    """
    turf_uuid = _parse_optional_uuid(link_notes.get("turf_id"))
    if turf_uuid is not None and Turf is not None:
        try:
            t_res = await session.execute(select(Turf).where(Turf.id == turf_uuid))
            turf = t_res.scalar_one_or_none()
            if turf is not None:
                return bool(getattr(turf, "is_demo", False))
        except Exception as e:
            logger.warning("Failed to lookup Turf.is_demo for turf_id=%s: %s", turf_uuid, e)

    slot_uuid = _parse_optional_uuid(link_notes.get("slot_id"))
    if slot_uuid is not None and Turf is not None:
        try:
            s_res = await session.execute(select(Slot.turf_id).where(Slot.id == slot_uuid))
            resolved_turf_id = s_res.scalar_one_or_none()
            if resolved_turf_id is not None:
                t_res = await session.execute(select(Turf).where(Turf.id == resolved_turf_id))
                turf = t_res.scalar_one_or_none()
                if turf is not None:
                    return bool(getattr(turf, "is_demo", False))
        except Exception as e:
            logger.warning("Failed to lookup Turf.is_demo for slot_id=%s: %s", slot_uuid, e)

    booking_ref_raw = str(link_notes.get("booking_id") or "").strip()
    if booking_ref_raw and Turf is not None:
        try:
            clean_ref = booking_ref_raw.lstrip("#")
            b_res = await session.execute(
                select(Booking.turf_id).where(
                    Booking.booking_ref.in_([booking_ref_raw, clean_ref, f"#{clean_ref}"])
                )
            )
            resolved_turf_id = b_res.scalar_one_or_none()
            if resolved_turf_id is not None:
                t_res = await session.execute(select(Turf).where(Turf.id == resolved_turf_id))
                turf = t_res.scalar_one_or_none()
                if turf is not None:
                    return bool(getattr(turf, "is_demo", False))
        except Exception as e:
            logger.warning("Failed to lookup Turf.is_demo for booking_id=%s: %s", booking_ref_raw, e)

    return _parse_optional_bool(link_notes.get("is_demo"))


@public_router.post("/webhook/cashfree")
async def cashfree_webhook(
    request: Request,
    x_webhook_signature: Optional[str] = Header(None, alias="x-webhook-signature"),
    x_webhook_timestamp: Optional[str] = Header(None, alias="x-webhook-timestamp"),
    session: AsyncSession = Depends(get_db),
):
    """Cashfree Webhook Handler (POST /api/v1/payments/webhook/cashfree).

    Peeks link_notes.turf_id (DB Turf.is_demo) or link_notes.is_demo before signature
    verification to select the matching Sandbox or Live webhook secret.
    Verifies raw-body HMAC-SHA256 signature + timestamp drift (<=300s).
    Processes PAYMENT_LINK_EVENT (PAID / EXPIRED / CANCELLED).
    Idempotent on Payment.transaction_id == txn_ref.
    Transitions Slot HELD -> BOOKED on PAID, or issues late voucher.
    Releases HELD slots on EXPIRED / CANCELLED.
    """
    t_wh = time.perf_counter()
    raw_body = await request.body()
    signature = x_webhook_signature or request.headers.get("x-webhook-signature", "")
    timestamp = x_webhook_timestamp or request.headers.get("x-webhook-timestamp", "")
    is_test = (settings.ENVIRONMENT or "").strip().lower() == "test"
    test_bypass = request.headers.get("x-test-bypass-signature", "").lower() == "true"

    # Peek link_notes before signature verification to determine Sandbox vs Live secret
    peeked_payload: Dict[str, Any] = {}
    try:
        parsed_peek = json.loads(raw_body.decode("utf-8"))
        if isinstance(parsed_peek, dict):
            peeked_payload = parsed_peek
    except Exception:
        peeked_payload = {}

    peek_notes = _extract_cashfree_link_notes(peeked_payload)
    resolved_is_demo = await _resolve_webhook_is_demo(peek_notes, session)
    peek_data = peeked_payload.get("data") if isinstance(peeked_payload.get("data"), dict) else peeked_payload
    peek_ref = str(
        peek_notes.get("booking_id")
        or (peek_data.get("link_id") if isinstance(peek_data, dict) else None)
        or "CASHFREE_WEBHOOK"
    )
    peek_turf_id = peek_notes.get("turf_id")
    peek_cust_id = peek_notes.get("customer_id")

    async def _log_wh_fail(err_code: str, detail_msg: str):
        await log_booking_event(
            booking_ref=peek_ref,
            channel="WHATSAPP",
            stage="WEBHOOK_FAILED",
            status="FAILED",
            customer_id=peek_cust_id,
            turf_id=peek_turf_id,
            is_demo=resolved_is_demo,
            error_code=err_code,
            latency_ms=int((time.perf_counter() - t_wh) * 1000),
            payload={"reason": detail_msg},
        )

    logger.info(
        "Cashfree webhook hit | type=%r | has_ts=%s | has_sig=%s | is_demo=%s",
        peeked_payload.get("type"),
        bool(timestamp),
        bool(signature),
        resolved_is_demo,
    )

    if not (is_test and test_bypass):
        if not timestamp:
            await _log_wh_fail("WEBHOOK_MISSING_TIMESTAMP", "Missing webhook timestamp header")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing webhook timestamp header (x-webhook-timestamp)",
            )
        try:
            ts_int = int(timestamp)
            if ts_int > 10**11:
                ts_int //= 1000
            if abs(time.time() - ts_int) > 300:
                await _log_wh_fail("WEBHOOK_STALE_TIMESTAMP", "Stale webhook timestamp (> 300s drift)")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Stale webhook timestamp (> 300s drift)",
                )
        except ValueError:
            await _log_wh_fail("WEBHOOK_INVALID_TIMESTAMP", "Invalid webhook timestamp format")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook timestamp format",
            )

        if not signature:
            await _log_wh_fail("WEBHOOK_MISSING_SIGNATURE", "Missing webhook signature header")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing webhook signature header (x-webhook-signature)",
            )

        secret = get_cashfree_webhook_secret(is_demo=resolved_is_demo)
        if not secret:
            logger.error(
                "Cashfree secret key not configured in settings (is_demo=%s).",
                resolved_is_demo,
            )
            await _log_wh_fail("WEBHOOK_UNCONFIGURED_SECRET", "Unconfigured Cashfree secret")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Cashfree signature (unconfigured secret)",
            )

        if not verify_cashfree_webhook_signature(
            raw_body=raw_body,
            signature=signature,
            timestamp=timestamp,
            secret_key=secret,
        ):
            logger.warning("Invalid Cashfree webhook signature (is_demo=%s).", resolved_is_demo)
            await _log_wh_fail("WEBHOOK_INVALID_SIGNATURE", "Invalid Cashfree signature")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Cashfree signature",
            )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        await _log_wh_fail("WEBHOOK_INVALID_JSON", "Invalid JSON payload")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")

    return await _process_cashfree_event(
        payload=payload,
        session=session,
        is_demo=resolved_is_demo,
        bypass_env_check=(is_test and test_bypass),
    )


async def _process_cashfree_event(
    payload: dict,
    session: AsyncSession,
    is_demo: Optional[bool] = None,
    bypass_env_check: bool = False,
) -> dict:
    """Core processor for Cashfree webhook events and on-demand status syncs."""
    t_ev = time.perf_counter()
    data = payload.get("data", payload)
    event_type = str(payload.get("type") or "").upper()
    if event_type == "PAYMENT_CHARGES_WEBHOOK":
        return {"status": "ignored_event", "event_type": event_type}
    link_status = str(data.get("link_status") or payload.get("link_status") or "").upper()
    payment_data = data.get("payment") or {}
    order_data = data.get("order") or {}
    payment_status = str(payment_data.get("payment_status") or order_data.get("order_status") or "").upper()

    # If Cashfree delivered a PAYMENT_SUCCESS_WEBHOOK or standard order event without link_status
    if not link_status:
        if event_type == "PAYMENT_SUCCESS_WEBHOOK" or payment_status in ("SUCCESS", "PAID"):
            link_status = "PAID"
        elif event_type in ("PAYMENT_FAILED_WEBHOOK", "PAYMENT_USER_DROPPED_WEBHOOK") or payment_status in ("FAILED", "USER_DROPPED"):
            link_status = "CANCELLED"

    link_id = (
        data.get("link_id")
        or payload.get("link_id")
        or (order_data.get("order_tags") if isinstance(order_data.get("order_tags"), dict) else {}).get("link_id")
        or order_data.get("order_id")
        or ""
    )
    raw_txn = (
        order_data.get("transaction_id")
        or payment_data.get("cf_payment_id")
        or data.get("cf_link_id")
        or link_id
    )
    txn_ref = str(raw_txn).strip() if raw_txn is not None else ""

    # Extract customer_phone early so we can log it and use it as session-lookup fallback
    _raw_cust_phone = (
        (data.get("customer_details") or {}).get("customer_phone")
        or (order_data.get("customer_details") or {}).get("customer_phone")
        or (payload.get("customer_details") or {}).get("customer_phone")
        or ""
    )

    amount_val = data.get("link_amount_paid") or data.get("link_amount") or order_data.get("order_amount") or 0.0
    amount_paid = to_money(Decimal(str(amount_val)))

    link_notes = _extract_cashfree_link_notes(payload)
    booking_id_note = link_notes.get("booking_id")
    slot_id_note = link_notes.get("slot_id")
    turf_id_note_uuid = _parse_optional_uuid(link_notes.get("turf_id"))
    customer_id_note = str(link_notes.get("customer_id") or "").strip() or None
    payment_type_note = str(link_notes.get("payment_type", "ADVANCE")).upper()
    is_full_payment = (payment_type_note == "FULL")
    try:
        hours = max(1, int(link_notes.get("hours", "1")))
    except Exception:
        hours = 1

    # ---- Structured INFO log so we can trace every Cashfree webhook hit in Uvicorn ----
    logger.info(
        "Cashfree webhook received | link_id=%r | link_status=%r | customer_phone=%r | txn_ref=%r | turf_id=%r | customer_id=%r",
        link_id, link_status, _raw_cust_phone, txn_ref, turf_id_note_uuid, customer_id_note,
    )

    # For PAID events, require a valid transaction reference
    if link_status == "PAID" and not txn_ref:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing transaction reference in PAID webhook",
        )

    # Idempotency check: deduplicate on Payment.transaction_id == txn_ref
    if txn_ref:
        existing_pmt_stmt = select(Payment).where(Payment.transaction_id == txn_ref)
        existing_pmt_res = await session.execute(existing_pmt_stmt)
        if existing_pmt_res.scalar_one_or_none() is not None:
            logger.info("Cashfree webhook already processed | txn_ref=%r", txn_ref)
            return {"status": "already_processed", "txn_ref": txn_ref}

    # Find matching WhatsApp session awaiting settlement.
    # Priority: (1) cashfree_link_id / pending_txn_ref exact match on link_id,
    #           (2) booking_ref match on link_notes.booking_id,
    #           (3) fallback match by customer_phone from Cashfree payload.
    matching_session = None
    matching_phone = None
    try:
        from backend.app.api.v1.whatsapp import BOOKING_ENGINE
        _norm_phone = _raw_cust_phone.strip()
        if _norm_phone and not _norm_phone.startswith("+"):
            _norm_phone = f"+91{_norm_phone}" if len(_norm_phone) == 10 else f"+{_norm_phone}"

        for phone, sess in list(BOOKING_ENGINE.sessions.items()):
            if (
                getattr(sess, "cashfree_link_id", None) == link_id
                or getattr(sess, "pending_txn_ref", None) == link_id
                or (booking_id_note and getattr(sess, "booking_ref", None) == booking_id_note)
            ):
                matching_session = sess
                matching_phone = getattr(sess, "customer_phone", None) or phone
                logger.info(
                    "Cashfree webhook: session matched by link_id/booking_ref | phone=%r | link_id=%r",
                    matching_phone, link_id,
                )
                break

        # Phase-2 fallback: match by customer_phone when link_id lookup found nothing
        _raw_digits = "".join(filter(str.isdigit, _raw_cust_phone))
        _raw_last10 = _raw_digits[-10:] if len(_raw_digits) >= 10 else _raw_digits
        if not matching_session and _norm_phone and not slot_id_note:
            for phone, sess in list(BOOKING_ENGINE.sessions.items()):
                if turf_id_note_uuid is not None and getattr(sess, "turf_id", None) != turf_id_note_uuid:
                    continue
                sess_link = getattr(sess, "cashfree_link_id", None)
                if sess_link and link_id and sess_link != link_id:
                    continue
                sess_bref = getattr(sess, "booking_ref", None)
                if sess_bref and booking_id_note and sess_bref.lstrip("#") != booking_id_note.lstrip("#"):
                    continue
                if getattr(sess, "current_step", None) != "PREVIEW_HELD" and not sess_link:
                    continue
                sess_cust_phone = getattr(sess, "customer_phone", None) or phone
                sess_digits = "".join(filter(str.isdigit, str(sess_cust_phone)))
                phone_digits = "".join(filter(str.isdigit, str(phone)))
                if (
                    sess_cust_phone in (_norm_phone, _raw_cust_phone)
                    or phone in (_norm_phone, _raw_cust_phone)
                    or (_raw_last10 and (sess_digits.endswith(_raw_last10) or phone_digits.endswith(_raw_last10)))
                ):
                    matching_session = sess
                    matching_phone = sess_cust_phone
                    logger.info(
                        "Cashfree webhook: session matched by customer_phone fallback | phone=%r",
                        matching_phone,
                    )
                    break
    except Exception as e:
        logger.warning("Error matching WhatsApp session: %s", e)

    cust_phone = (
        matching_phone
        or (_raw_cust_phone if _raw_cust_phone else None)
        or "+919876543210"
    )
    # Normalise cust_phone to E.164 if bare 10-digit
    if cust_phone and not cust_phone.startswith("+") and len(cust_phone) == 10:
        cust_phone = f"+91{cust_phone}"
    cust_name = (
        (matching_session.customer_name if matching_session else None)
        or (data.get("customer_details") or {}).get("customer_name")
        or "Squad Captain"
    )

    # Resolve Slot if slot_id_note or booking_id_note provided
    slot = None
    if slot_id_note:
        try:
            s_uuid = uuid.UUID(str(slot_id_note))
            slot_stmt = select(Slot).where(Slot.id == s_uuid).with_for_update()
            slot_res = await session.execute(slot_stmt)
            slot = slot_res.scalar_one_or_none()
        except Exception:
            pass

    if not slot and booking_id_note:
        try:
            b_stmt = select(Booking).where(Booking.booking_ref == booking_id_note)
            b_res = await session.execute(b_stmt)
            db_b = b_res.scalar_one_or_none()
            if db_b and db_b.slot_id:
                slot_stmt = select(Slot).where(Slot.id == db_b.slot_id).with_for_update()
                slot_res = await session.execute(slot_stmt)
                slot = slot_res.scalar_one_or_none()
        except Exception:
            pass

    # Resolve authoritative Turf, Customer, is_demo, and Easy Split settlement_status
    resolved_turf_id = (
        (slot.turf_id if slot else None)
        or turf_id_note_uuid
        or (getattr(matching_session, "turf_id", None) if matching_session else None)
        or DEFAULT_TURF_ID
    )
    turf_id_val = coerce_uuid(resolved_turf_id)

    turf_obj = None
    if Turf is not None:
        try:
            t_res = await session.execute(select(Turf).where(Turf.id == turf_id_val))
            turf_obj = t_res.scalar_one_or_none()
        except Exception as e:
            logger.warning("Error loading Turf %s in Cashfree webhook: %s", turf_id_val, e)

    if turf_obj is not None:
        effective_is_demo = bool(getattr(turf_obj, "is_demo", False))
    elif is_demo is not None:
        effective_is_demo = is_demo
    else:
        effective_is_demo = bool(_parse_optional_bool(link_notes.get("is_demo")))

    if not bypass_env_check and is_demo is not None and is_demo != effective_is_demo:
        logger.warning(
            "Cashfree webhook environment mismatch: verified_is_demo=%s vs authoritative_is_demo=%s (turf_id=%s)",
            is_demo,
            effective_is_demo,
            turf_id_val,
        )
        await log_booking_event(
            booking_ref=str(booking_id_note or link_id or txn_ref or "CASHFREE_WEBHOOK"),
            channel="WHATSAPP",
            stage="WEBHOOK_FAILED",
            status="FAILED",
            customer_id=customer_id_note,
            turf_id=turf_id_val,
            is_demo=effective_is_demo,
            error_code="WEBHOOK_ENV_MISMATCH",
            latency_ms=int((time.perf_counter() - t_ev) * 1000),
            payload={"verified_is_demo": is_demo, "authoritative_is_demo": effective_is_demo},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cashfree webhook environment mismatch",
        )

    def _build_venue_whatsapp_client():
        from backend.app.services.whatsapp_client import WhatsAppClient
        from backend.app.core.security import decrypt_waba_token

        wa_token = ""
        wa_phone_id = ""
        if turf_obj is not None:
            enc_tok = getattr(turf_obj, "waba_access_token_enc", None)
            if enc_tok:
                try:
                    wa_token = decrypt_waba_token(enc_tok) or ""
                except Exception as dec_err:
                    logger.warning(
                        "Failed to decrypt WABA token for turf %s: %s",
                        getattr(turf_obj, "id", None),
                        dec_err,
                    )
            wa_phone_id = getattr(turf_obj, "whatsapp_phone_number_id", None) or ""
        if not wa_token:
            wa_token = (
                getattr(settings, "META_WHATSAPP_TOKEN", "")
                or getattr(settings, "WHATSAPP_ACCESS_TOKEN", "")
            )
        if not wa_phone_id:
            wa_phone_id = getattr(settings, "META_PHONE_ID", "")
        return WhatsAppClient(token=wa_token, phone_number_id=wa_phone_id)

    customer_id_val: Optional[str] = (
        customer_id_note
        or (str(getattr(turf_obj, "customer_id", "") or "").strip() if turf_obj is not None else None)
        or (str(getattr(matching_session, "customer_id", "") or "").strip() if matching_session is not None else None)
        or None
    )

    customer_obj = None
    if Customer is not None and customer_id_val:
        try:
            c_res = await session.execute(select(Customer).where(Customer.id == customer_id_val))
            customer_obj = c_res.scalar_one_or_none()
        except Exception as e:
            logger.warning("Error loading Customer %s in Cashfree webhook: %s", customer_id_val, e)

    vendor_id_val = (
        (getattr(customer_obj, "cashfree_vendor_id", None) or "").strip()
        if customer_obj is not None
        else ""
    )
    settlement_status = (
        "EASY_SPLIT_SCHEDULED"
        if (vendor_id_val and not effective_is_demo)
        else "PENDING_KYC"
    )

    now_utc = datetime.now(timezone.utc)
    ev_corr_ref = str(
        (getattr(matching_session, "booking_ref", None) if matching_session else None)
        or booking_id_note
        or link_id
        or txn_ref
        or "CASHFREE_WEBHOOK"
    )
    await log_booking_event(
        booking_ref=ev_corr_ref,
        channel="WHATSAPP",
        stage="WEBHOOK_RECEIVED",
        status="OK",
        customer_id=customer_id_val,
        turf_id=turf_id_val,
        is_demo=effective_is_demo,
        latency_ms=int((time.perf_counter() - t_ev) * 1000),
        payload={"link_id": link_id, "link_status": link_status, "txn_ref": txn_ref},
    )

    # Branch 1: Link is PAID
    if link_status == "PAID":
        # Validate required payment amount before confirming
        if matching_session is not None:
            paid_full_flag = is_full_payment or getattr(matching_session, "pending_paid_full", False)
            req_amt = to_money(
                matching_session.total_amount if paid_full_flag else matching_session.advance_amount
            )
            if req_amt > ZERO and amount_paid < req_amt:
                await log_booking_event(
                    booking_ref=ev_corr_ref,
                    channel="WHATSAPP",
                    stage="WEBHOOK_FAILED",
                    status="FAILED",
                    customer_id=customer_id_val,
                    turf_id=turf_id_val,
                    is_demo=effective_is_demo,
                    error_code="UNDERPAYMENT",
                    latency_ms=int((time.perf_counter() - t_ev) * 1000),
                    payload={"amount_paid": float(amount_paid), "required": float(req_amt)},
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Underpayment: paid {amount_paid}, required {req_amt}",
                )
        elif slot is not None:
            req_amt = to_money(slot.price) if is_full_payment else to_money(Decimal("100.00") * Decimal(str(hours)))
            if amount_paid < req_amt:
                await log_booking_event(
                    booking_ref=ev_corr_ref,
                    channel="WHATSAPP",
                    stage="WEBHOOK_FAILED",
                    status="FAILED",
                    customer_id=customer_id_val,
                    turf_id=turf_id_val,
                    is_demo=effective_is_demo,
                    error_code="UNDERPAYMENT",
                    latency_ms=int((time.perf_counter() - t_ev) * 1000),
                    payload={"amount_paid": float(amount_paid), "required": float(req_amt)},
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Underpayment: paid {amount_paid}, required {req_amt}",
                )

        is_late = False
        if slot:
            if slot.status in ("BOOKED", "IN_PLAY", "CANCELLED_CREDITED", "CANCELLED_PARTIAL", "FORFEITED"):
                is_late = True
            elif slot.status == "HELD" and slot.hold_expires_at and slot.hold_expires_at <= now_utc:
                is_late = True

        if not is_late and matching_session:
            from backend.app.api.v1.whatsapp import BOOKING_ENGINE, FunnelStep
            if (
                getattr(matching_session, "current_step", None) == FunnelStep.PAID.value
                and getattr(matching_session, "cashfree_link_id", None) == link_id
            ):
                logger.info("Cashfree webhook: session already PAID for link_id=%r", link_id)
                return {"status": "already_processed", "txn_ref": txn_ref}
            if _is_whatsapp_session_hold_expired(matching_session, BOOKING_ENGINE, now_utc):
                is_late = True

        # If already confirmed by poller or earlier webhook for the same booking_ref, skip late voucher
        if is_late and booking_id_note:
            clean_bref = booking_id_note.lstrip("#")
            dup_b_res = await session.execute(
                select(Booking).where(
                    Booking.booking_ref.in_([booking_id_note, clean_bref, f"#{clean_bref}"]),
                    Booking.checkin_status != "CANCELLED",
                )
            )
            if dup_b_res.scalars().first() is not None:
                logger.info("Cashfree webhook: booking_ref=%r already exists; skipping late voucher", booking_id_note)
                return {"status": "already_processed", "txn_ref": txn_ref}

        # Late Webhook Handler: Issue Credit Voucher & avoid double-booking
        if is_late:
            voucher = await handle_late_webhook(
                session=session,
                turf_id=turf_id_val,
                customer_phone=cust_phone,
                advance_amount=amount_paid,
                validity_days=30,
                transaction_id=txn_ref,
            )
            v_code = getattr(voucher, "code", None) or str(voucher.id)[:8].upper()
            if matching_phone:
                try:
                    wa_client = _build_venue_whatsapp_client()
                    msg = (
                        f"⚠️ *Payment Received After Hold Expiry*\n\n"
                        f"Your payment of ₹{amount_paid} was received, but the slot was released because the 5-minute hold expired.\n\n"
                        f"🎟️ We've issued a 30-Day Match Credit Voucher: *{v_code}* (₹{voucher.amount}).\n"
                        f"Use this code for your next booking!"
                    )
                    await wa_client.send_text_message(matching_phone, msg)
                except Exception as e:
                    logger.warning("Error dispatching late voucher notice: %s", e)

            await log_booking_event(
                booking_ref=ev_corr_ref,
                channel="WHATSAPP",
                stage="HOLD_EXPIRED",
                status="EXPIRED",
                customer_id=customer_id_val,
                turf_id=turf_id_val,
                is_demo=effective_is_demo,
                error_code="HOLD_EXPIRED",
                latency_ms=int((time.perf_counter() - t_ev) * 1000),
                payload={"voucher_code": v_code, "txn_ref": txn_ref, "late_payment": True},
            )

            return {
                "status": "voucher_issued",
                "voucher_id": str(voucher.id),
                "voucher_code": v_code,
                "amount": float(to_money(voucher.amount)),
                "txn_ref": txn_ref,
            }

        # Active Hold: Confirm booking, lock slot, update ledger, dispatch pass
        booking_ref = ""
        bal_due = 0.0
        confirmed_booking_id = None
        db_already_persisted = False

        # Check if an earlier webhook/poll already confirmed this booking_ref for this turf
        if booking_id_note:
            clean_bref_check = booking_id_note.lstrip("#")
            existing_b_res = await session.execute(
                select(Booking).where(
                    Booking.turf_id == turf_id_val,
                    Booking.booking_ref.in_([booking_id_note, clean_bref_check, f"#{clean_bref_check}"]),
                    Booking.checkin_status != "CANCELLED",
                )
            )
            if existing_b_res.scalars().first() is not None:
                logger.info("Cashfree webhook: booking_ref=%r already confirmed; returning already_processed", booking_id_note)
                return {"status": "already_processed", "booking_ref": booking_id_note, "txn_ref": txn_ref}

        if matching_session is not None:
            from backend.app.api.v1.caretaker import record_whatsapp_booking_to_store

            effective_full = is_full_payment or getattr(matching_session, "pending_paid_full", False)
            wa_meta = await record_whatsapp_booking_to_store(
                matching_session,
                status_str="Confirmed",
                paid_full=effective_full,
                txn_ref=txn_ref,
                db=session,
            )
            db_already_persisted = True
            booking_ref = (
                (wa_meta.get("booking_ref") if isinstance(wa_meta, dict) else None)
                or matching_session.booking_ref
                or booking_id_note
                or f"#PB-{txn_ref[:6]}"
            )
            bal_due = float(
                wa_meta.get("due_balance", 0.0) if isinstance(wa_meta, dict) else 0.0
            )
            if isinstance(wa_meta, dict) and wa_meta.get("booking_id"):
                try:
                    confirmed_booking_id = uuid.UUID(str(wa_meta["booking_id"]))
                except Exception:
                    confirmed_booking_id = None

            new_pmt = Payment(
                id=uuid.uuid4(),
                customer_id=customer_id_val or "cust_demo_001",
                turf_id=turf_id_val,
                booking_id=confirmed_booking_id,
                amount=amount_paid,
                payment_mode="CASHFREE_UPI",
                status=PaymentStatus.COMPLETED.value,
                transaction_id=txn_ref,
            )
            session.add(new_pmt)

            hours_dec = Decimal(str(hours))
            platform_fee = to_money(Decimal("20.00") * hours_dec)
            if effective_full:
                owner_share = max(ZERO, to_money(amount_paid - platform_fee))
            else:
                owner_share = to_money(Decimal("80.00") * hours_dec)

            escrow_kwargs: Dict[str, Any] = {
                "turf_id": turf_id_val,
                "booking_id": confirmed_booking_id,
                "total_collected": amount_paid,
                "turf_owner_share": owner_share,
                "platform_fee": platform_fee,
                "settlement_status": settlement_status,
            }
            if hasattr(TurfEscrowLedger, "customer_id") and customer_id_val is not None:
                escrow_kwargs["customer_id"] = customer_id_val
            session.add(TurfEscrowLedger(**escrow_kwargs))

            tb_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id_val).with_for_update()
            tb_res = await session.execute(tb_stmt)
            tb = tb_res.scalar_one_or_none()
            if tb:
                tb.balance = to_money((tb.balance or Decimal("0.00")) + owner_share)
                tb.platform_revenue = to_money((tb.platform_revenue or Decimal("0.00")) + platform_fee)
                if hasattr(tb, "customer_id") and customer_id_val is not None and not getattr(tb, "customer_id", None):
                    tb.customer_id = customer_id_val
            else:
                tb_kwargs: Dict[str, Any] = {
                    "turf_id": turf_id_val,
                    "balance": owner_share,
                    "platform_revenue": platform_fee,
                    "platform_dues": ZERO,
                }
                if hasattr(TurfBalance, "customer_id") and customer_id_val is not None:
                    tb_kwargs["customer_id"] = customer_id_val
                session.add(TurfBalance(**tb_kwargs))
            await session.commit()
        elif slot:
            booking = await confirm_booking(
                session=session,
                slot_id=slot.id,
                customer_phone=cust_phone,
                customer_name=cust_name,
                advance_paid=amount_paid,
                payment_mode="CASHFREE_UPI",
                is_full_payment=is_full_payment,
                transaction_id=txn_ref,
            )
            booking_ref = booking.booking_ref
            confirmed_booking_id = booking.id
            bal_due = float(to_money(booking.balance_due))

            # Reconcile Phase 1B customer_id and Easy Split settlement_status on ledger & balance
            ledger_updated = False
            el_stmt = select(TurfEscrowLedger).where(TurfEscrowLedger.booking_id == booking.id)
            el_res = await session.execute(el_stmt)
            el_row = el_res.scalar_one_or_none()
            if el_row is not None:
                if hasattr(el_row, "customer_id") and customer_id_val is not None:
                    el_row.customer_id = customer_id_val
                    ledger_updated = True
                if el_row.settlement_status != settlement_status:
                    el_row.settlement_status = settlement_status
                    ledger_updated = True

            if customer_id_val is not None and hasattr(TurfBalance, "customer_id"):
                tb_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id_val).with_for_update()
                tb_res = await session.execute(tb_stmt)
                tb_row = tb_res.scalar_one_or_none()
                if tb_row is not None and not getattr(tb_row, "customer_id", None):
                    tb_row.customer_id = customer_id_val
                    ledger_updated = True

            if ledger_updated:
                await session.commit()
        else:
            booking_ref = booking_id_note or f"#PB-{txn_ref[:6]}"
            new_pmt = Payment(
                id=uuid.uuid4(),
                customer_id=customer_id_val or "cust_demo_001",
                turf_id=turf_id_val,
                booking_id=None,
                amount=amount_paid,
                payment_mode="CASHFREE_UPI",
                status=PaymentStatus.COMPLETED.value,
                transaction_id=txn_ref,
            )
            session.add(new_pmt)

            # Credit TurfBalance & EscrowLedger with customer_id and settlement_status
            hours_dec = Decimal(str(hours))
            platform_fee = to_money(Decimal("20.00") * hours_dec)
            if is_full_payment:
                owner_share = max(ZERO, to_money(amount_paid - platform_fee))
            else:
                owner_share = to_money(Decimal("80.00") * hours_dec)

            escrow_kwargs: Dict[str, Any] = {
                "turf_id": turf_id_val,
                "booking_id": None,
                "total_collected": amount_paid,
                "turf_owner_share": owner_share,
                "platform_fee": platform_fee,
                "settlement_status": settlement_status,
            }
            if hasattr(TurfEscrowLedger, "customer_id") and customer_id_val is not None:
                escrow_kwargs["customer_id"] = customer_id_val
            escrow_entry = TurfEscrowLedger(**escrow_kwargs)
            session.add(escrow_entry)

            tb_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id_val).with_for_update()
            tb_res = await session.execute(tb_stmt)
            tb = tb_res.scalar_one_or_none()
            if tb:
                tb.balance = to_money((tb.balance or Decimal("0.00")) + owner_share)
                tb.platform_revenue = to_money((tb.platform_revenue or Decimal("0.00")) + platform_fee)
                if hasattr(tb, "customer_id") and customer_id_val is not None and not getattr(tb, "customer_id", None):
                    tb.customer_id = customer_id_val
            else:
                tb_kwargs: Dict[str, Any] = {
                    "turf_id": turf_id_val,
                    "balance": owner_share,
                    "platform_revenue": platform_fee,
                    "platform_dues": ZERO,
                }
                if hasattr(TurfBalance, "customer_id") and customer_id_val is not None:
                    tb_kwargs["customer_id"] = customer_id_val
                tb = TurfBalance(**tb_kwargs)
                session.add(tb)
            await session.commit()

        await log_booking_event(
            booking_ref=booking_ref or ev_corr_ref,
            channel="WHATSAPP",
            stage="BOOKING_CONFIRMED",
            status="OK",
            customer_id=customer_id_val,
            turf_id=turf_id_val,
            is_demo=effective_is_demo,
            booking_id=confirmed_booking_id,
            latency_ms=int((time.perf_counter() - t_ev) * 1000),
            payload={
                "txn_ref": txn_ref,
                "amount_paid": float(amount_paid),
                "settlement_status": settlement_status,
            },
        )

        # ---- WhatsApp: Confirm session hold + dispatch Match Pass text & Light-Theme PNG ----
        base_url = settings.BASE_URL.rstrip("/")
        if matching_phone and matching_session:
            logger.info(
                "Cashfree PAID: dispatching Match Pass via BOOKING_ENGINE | phone=%r | booking_ref=%r | txn_ref=%r",
                matching_phone, booking_ref, txn_ref,
            )
            await BOOKING_ENGINE.confirm_payment_and_dispatch_pass(
                sender=matching_phone,
                txn_ref=txn_ref,
                paid_full=is_full_payment or getattr(matching_session, "pending_paid_full", False),
                client=_build_venue_whatsapp_client(),
                base_url=base_url,
                turf_id=turf_id_val,
                persist_db=False if (slot is not None or db_already_persisted) else True,
            )
        else:
            # Fallback path: session was not found in memory (server restarted between hold & payment,
            # or customer used direct payment link). Send the Match Pass directly via WhatsAppClient.
            if cust_phone and cust_phone != "+919876543210":
                logger.info(
                    "Cashfree PAID: no session found, dispatching Match Pass directly | phone=%r | booking_ref=%r | txn_ref=%r",
                    cust_phone, booking_ref, txn_ref,
                )
                t_fb = time.perf_counter()
                fb_ok = True
                fb_err: Optional[str] = None
                try:
                    from backend.app.core.security import generate_match_pass_signature
                    wa_client = _build_venue_whatsapp_client()
                    # 1) Match Pass confirmation text
                    bal_text = f"Balance due at venue: *₹{bal_due:,.0f}*" if bal_due > 0 else "✅ *Fully Paid!*"
                    ticket_msg = (
                        f"🎟️ *Match Pass Confirmed!*\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"📋 *Booking Ref:* #{booking_ref}\n"
                        f"💰 *Paid Online:* ₹{float(amount_paid):,.0f} ({'Full' if is_full_payment else 'Advance'})\n"
                        f"{bal_text}\n"
                        f"🔖 *Txn Ref:* `{txn_ref}`\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"Show this to the caretaker at kickoff!"
                    )
                    await wa_client.send_text_message(cust_phone, ticket_msg)
                    # 2) Light-Theme Match Pass PNG via hosted signed URL
                    clean_bref = booking_ref.replace("#", "")
                    if clean_bref and base_url:
                        sig = generate_match_pass_signature(clean_bref)
                        pass_img_url = f"{base_url}/api/v1/schedule/match-pass/{clean_bref}?sig={sig}&ts={int(time.time())}"
                        try:
                            await wa_client.send_image_message(
                                cust_phone,
                                image_url=pass_img_url,
                                caption=f"🎟️ *Official Match Pass #{clean_bref}* — Show this pass at kickoff!",
                            )
                        except Exception as img_err:
                            logger.warning("Failed to send match-pass PNG (fallback path): %s", img_err)
                            fb_ok = False
                            fb_err = "META_SEND_FAIL"
                except Exception as wa_err:
                    logger.warning("Error dispatching Match Pass via fallback WhatsApp path: %s", wa_err)
                    fb_ok = False
                    fb_err = "META_SEND_FAIL"
                await log_booking_event(
                    booking_ref=booking_ref or ev_corr_ref,
                    channel="WHATSAPP",
                    stage="MATCH_PASS_DISPATCHED",
                    status="OK" if fb_ok else "FAILED",
                    customer_id=customer_id_val,
                    turf_id=turf_id_val,
                    is_demo=effective_is_demo,
                    booking_id=confirmed_booking_id,
                    error_code=fb_err,
                    latency_ms=int((time.perf_counter() - t_fb) * 1000),
                    payload={"txn_ref": txn_ref, "fallback": True},
                )

        # Real-time WebSocket Broadcast (<300ms)
        await ws_manager.broadcast_event(
            turf_id=str(turf_id_val),
            event_type="SLOT_BOOKED",
            data={
                "slot_id": str(slot.id) if slot else link_id,
                "booking_ref": booking_ref,
                "customer_phone": cust_phone,
                "balance_due": bal_due,
                "status": "GREEN",
            },
        )

        return {
            "status": "confirmed",
            "booking_ref": booking_ref,
            "txn_ref": txn_ref,
            "balance_due": bal_due,
            "settlement_status": settlement_status,
            "is_demo": effective_is_demo,
        }

    # Branch 2: Link is EXPIRED or CANCELLED
    elif link_status in ("EXPIRED", "CANCELLED"):
        if slot and slot.status == SlotStatus.AVAILABLE.value and not matching_phone:
            return {"status": "already_available", "link_id": link_id}

        if slot and slot.status == SlotStatus.HELD.value:
            slot.status = SlotStatus.AVAILABLE.value
            slot.hold_expires_at = None
            slot.updated_at = now_utc
            await session.commit()

        if matching_phone:
            try:
                BOOKING_ENGINE._get_inventory(turf_id_val).release_customer_holds(matching_phone)
                BOOKING_ENGINE.reset_session(matching_phone, preserve_ground=False, turf_id=turf_id_val)
                wa_client = _build_venue_whatsapp_client()
                msg = (
                    "ℹ️ *Hold Expired / Cancelled*\n\n"
                    "Your temporary slot hold has expired and has been made available to other players.\n"
                    "Reply *'hi'* anytime to view live availability and re-book!"
                )
                await wa_client.send_text_message(matching_phone, msg)
            except Exception as e:
                logger.warning("Error dispatching hold release notice: %s", e)

        slot_id_str = str(slot.id) if slot else link_id

        await ws_manager.broadcast_event(
            turf_id=str(turf_id_val),
            event_type="SLOT_AVAILABLE",
            data={
                "slot_id": slot_id_str,
                "status": "AVAILABLE",
            },
        )
        await log_booking_event(
            booking_ref=ev_corr_ref,
            channel="WHATSAPP",
            stage="HOLD_EXPIRED",
            status="EXPIRED",
            customer_id=customer_id_val,
            turf_id=turf_id_val,
            is_demo=effective_is_demo,
            error_code="HOLD_EXPIRED",
            latency_ms=int((time.perf_counter() - t_ev) * 1000),
            payload={"link_status": link_status, "link_id": link_id, "slot_id": slot_id_str},
        )

        return {
            "status": "released",
            "link_status": link_status,
            "link_id": link_id,
        }

    return {"status": "unhandled_event", "link_status": link_status}


@router.get("/turf/{turf_id}/balance")
async def get_turf_balance(
    turf_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Owner balance and platform revenue check."""
    effective_turf = resolve_tenant_scope(current_user, turf_id)
    target_turf_uuid = coerce_uuid(effective_turf)
    stmt = select(TurfBalance).where(TurfBalance.turf_id == target_turf_uuid)
    res = await session.execute(stmt)
    turf_bal = res.scalar_one_or_none()
    if not turf_bal:
        return {
            "turf_id": str(target_turf_uuid),
            "balance": 0.0,
            "platform_revenue": 0.0,
            "platform_dues": 0.0,
            "last_settlement_timestamp": None,
        }
    return {
        "turf_id": str(target_turf_uuid),
        "balance": float(to_money(turf_bal.balance)),
        "platform_revenue": float(to_money(getattr(turf_bal, "platform_revenue", ZERO) or ZERO)),
        "platform_dues": float(to_money(turf_bal.platform_dues)),
        "last_settlement_timestamp": turf_bal.last_payout_at.isoformat() if turf_bal.last_payout_at else None,
    }


# ============================================================================
# BATCH A ENDPOINTS: PAYMENTS VIEW, OFFLINE PAYMENT & MASTER DAILY REGISTER
# ============================================================================

async def _fetch_combined_payment_records(session: AsyncSession) -> List[Dict[str, Any]]:
    """Queries DB Payment rows outer-joined with Booking and merges them with _PAYMENT_RECORDS_STORE."""
    combined: List[Dict[str, Any]] = list(_PAYMENT_RECORDS_STORE)
    seen_ids = {r.get("payment_id") for r in combined if r.get("payment_id")}
    seen_txn_refs = {r.get("txn_ref") for r in combined if r.get("txn_ref")}

    try:
        stmt = select(Payment, Booking).outerjoin(Booking, Payment.booking_id == Booking.id)
        if hasattr(Payment, "created_at"):
            stmt = stmt.order_by(Payment.created_at.desc())
        result = await session.execute(stmt)
        rows = result.all()

        for pmt, booking in rows:
            pmt_id = str(pmt.id)
            txn_ref = getattr(pmt, "transaction_id", None) or f"DB-{pmt_id[:8].upper()}"
            if pmt_id in seen_ids or (txn_ref and txn_ref in seen_txn_refs):
                continue

            raw_status = getattr(pmt, "status", None)
            status_str = (
                raw_status.value if hasattr(raw_status, "value") else str(raw_status or "")
            ).upper()
            if status_str in ("SUCCESS", "COMPLETED", "CAPTURED", "APPROVED", "SETTLED"):
                approval_status = "APPROVED"
            elif status_str in ("FAILED", "REJECTED", "REFUNDED", "CANCELLED"):
                approval_status = "REJECTED"
            else:
                approval_status = "PENDING_APPROVAL"

            raw_mode = getattr(pmt, "payment_mode", None) or getattr(pmt, "mode", None)
            if raw_mode is not None:
                payment_mode = raw_mode.value if hasattr(raw_mode, "value") else str(raw_mode)
            else:
                gateway_str = str(getattr(pmt, "gateway", "") or "").upper()
                payment_mode = (
                    "UPI_ADVANCE"
                    if (not gateway_str or "UPI" in gateway_str or "RAZORPAY" in gateway_str)
                    else gateway_str
                )

            raw_cat = getattr(pmt, "payment_type", None) or "ADVANCE"
            payment_category = raw_cat.value if hasattr(raw_cat, "value") else str(raw_cat)

            created_dt = getattr(pmt, "created_at", None) or datetime.now(IST)
            if isinstance(created_dt, datetime):
                if created_dt.tzinfo is not None:
                    created_ist = created_dt.astimezone(IST)
                else:
                    created_ist = created_dt.replace(tzinfo=timezone.utc).astimezone(IST)
                created_iso = created_ist.isoformat()
                date_str = created_ist.strftime("%Y-%m-%d")
            else:
                created_iso = str(created_dt)
                date_str = created_iso[:10]

            booking_ref = (
                getattr(booking, "booking_ref", None)
                or (f"BK-{str(pmt.booking_id)[:8].upper()}" if getattr(pmt, "booking_id", None) else "ONLINE")
            )
            customer_name = getattr(booking, "customer_name", None) or "Online Customer"
            customer_phone = getattr(booking, "customer_phone", None) or ""
            ground_id = (getattr(booking, "ground_id", None) or "MCGA").strip().upper()
            rec_turf_id = str(getattr(booking, "turf_id", None) or DEFAULT_TURF_ID)
            gateway_label = getattr(pmt, "gateway", None) or "Online Gateway"

            combined.append({
                "payment_id": pmt_id,
                "turf_id": rec_turf_id,
                "booking_ref": str(booking_ref).strip().upper(),
                "customer_name": str(customer_name).strip(),
                "customer_phone": str(customer_phone).strip(),
                "ground_id": ground_id,
                "amount": float(to_money(getattr(pmt, "amount", ZERO) or ZERO)),
                "payment_mode": payment_mode,
                "payment_category": payment_category,
                "collected_by": getattr(pmt, "collected_by", None) or str(gateway_label),
                "recorded_by_id": getattr(pmt, "recorded_by_id", None),
                "approval_status": approval_status,
                "txn_ref": txn_ref,
                "notes": getattr(pmt, "notes", None) or f"Gateway: {gateway_label}",
                "date": date_str,
                "created_at": created_iso,
            })
            seen_ids.add(pmt_id)
            seen_txn_refs.add(txn_ref)
    except Exception as exc:
        logger.warning("Failed to query DB payments for reconciliation: %s", exc)

    combined.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return combined


@router.get("/records")
@router.get("/ledger")
async def list_payment_records(
    ground_id: Optional[str] = Query(default=None),
    approval_status: Optional[str] = Query(default=None),
    payment_mode: Optional[str] = Query(default=None),
    turf_id: Optional[uuid.UUID] = Query(default=None),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Returns payment records for `payments.php` along with revenue cross-check metrics."""
    effective_turf = resolve_tenant_scope(current_user, turf_id)
    raw_records = await _fetch_combined_payment_records(session)
    all_records = [
        r for r in raw_records
        if str(r.get("turf_id", DEFAULT_TURF_ID)).lower() == str(effective_turf).lower()
    ]
    records = list(all_records)
    if ground_id and ground_id != "ALL":
        records = [r for r in records if r["ground_id"] == ground_id]
    if approval_status and approval_status != "ALL":
        records = [r for r in records if r["approval_status"] == approval_status]
    if payment_mode and payment_mode != "ALL":
        records = [r for r in records if r["payment_mode"] == payment_mode]

    approved_total = sum(
        (to_money(r["amount"]) for r in all_records if r["approval_status"] == "APPROVED"),
        ZERO,
    )
    pending_total = sum(
        (to_money(r["amount"]) for r in all_records if r["approval_status"] == "PENDING_APPROVAL"),
        ZERO,
    )
    expected_slot_revenue = to_money(approved_total + pending_total)
    variance = to_money(expected_slot_revenue - approved_total)

    return {
        "records": records,
        "summary": {
            "expected_slot_revenue": float(expected_slot_revenue),
            "approved_collections": float(approved_total),
            "pending_approval_amount": float(pending_total),
            "variance": float(variance),
        },
    }


@staff_router.post("/offline", status_code=status.HTTP_201_CREATED)
async def create_offline_payment(
    payload: OfflinePaymentCreateRequest,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Logs a counter/walk-in payment (`payment_add.php`) and places it in the approval queue."""
    assert_ground_access(current_user, payload.ground_id)
    now = datetime.now(IST)
    amt_dec = to_money(payload.amount)
    new_record: Dict[str, Any] = {
        "payment_id": f"PAY-{900 + len(_PAYMENT_RECORDS_STORE) + 1}",
        "turf_id": str(DEFAULT_TURF_ID),
        "booking_ref": payload.booking_ref.strip().upper(),
        "customer_name": payload.customer_name.strip(),
        "customer_phone": payload.customer_phone.strip(),
        "ground_id": payload.ground_id,
        "amount": float(amt_dec),
        "payment_mode": payload.payment_mode,
        "payment_category": payload.payment_category,
        "collected_by": current_user.name,
        "recorded_by_id": current_user.id,
        "approval_status": "PENDING_APPROVAL",
        "txn_ref": payload.txn_ref or f"OFF-{int(now.timestamp())}",
        "notes": payload.notes or "Logged at counter",
        "date": now.strftime("%Y-%m-%d"),
        "created_at": now.isoformat(),
    }
    _PAYMENT_RECORDS_STORE.insert(0, new_record)
    return {"status": "created", "record": new_record}


@router.patch("/records/{payment_id}/approval")
async def update_payment_approval(
    payment_id: str,
    payload: PaymentApprovalUpdateRequest,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """1-click Approve or Reject action for `payments.php` with maker-checker self-approval guard."""
    user_role = current_user.role.upper().replace(" ", "_")
    for record in _PAYMENT_RECORDS_STORE:
        if record["payment_id"] == payment_id:
            if (
                user_role == "MANAGER"
                and record.get("recorded_by_id")
                and record.get("recorded_by_id") == current_user.id
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Maker-checker violation: Managers cannot self-approve payment records they created.",
                )
            record["approval_status"] = payload.approval_status
            if payload.reviewer_note:
                record["notes"] = f"{record.get('notes', '')} | {payload.reviewer_note}".strip(" |")
            return {"status": "updated", "record": record}
    raise HTTPException(status_code=404, detail=f"Payment record {payment_id} not found")


@router.post("/approve-all")
@router.post("/payments/approve-all")
async def approve_all_payments(
    payload: Optional[dict] = None,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Bulk approves all PENDING_APPROVAL records while enforcing maker-checker self-approval rules."""
    user_role = current_user.role.upper().replace(" ", "_")
    reviewer_note = (
        payload.get("notes") or payload.get("reviewer_note")
        if isinstance(payload, dict)
        else None
    )

    approved_ids: List[str] = []
    skipped_ids: List[str] = []

    for record in _PAYMENT_RECORDS_STORE:
        if record.get("approval_status") != "PENDING_APPROVAL":
            continue
        if (
            user_role == "MANAGER"
            and record.get("recorded_by_id")
            and record.get("recorded_by_id") == current_user.id
        ):
            skipped_ids.append(record["payment_id"])
            continue

        record["approval_status"] = "APPROVED"
        if reviewer_note:
            record["notes"] = f"{record.get('notes', '')} | {reviewer_note}".strip(" |")
        approved_ids.append(record["payment_id"])

    return {
        "status": "completed",
        "approved_count": len(approved_ids),
        "skipped_count": len(skipped_ids),
        "approved_ids": approved_ids,
        "skipped_ids": skipped_ids,
    }


@router.post("/{payment_id}/approve")
@router.post("/payments/{payment_id}/approve")
async def approve_payment_alias(
    payment_id: str,
    payload: Optional[dict] = None,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Direct URL approve endpoint for payments."""
    req = PaymentApprovalUpdateRequest(
        approval_status="APPROVED",
        reviewer_note=payload.get("notes") if payload else "Approved by manager",
    )
    return await update_payment_approval(payment_id=payment_id, payload=req, current_user=current_user)


@router.post("/{payment_id}/reject")
@router.post("/payments/{payment_id}/reject")
async def reject_payment_alias(
    payment_id: str,
    payload: Optional[dict] = None,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Direct URL reject endpoint for payments."""
    req = PaymentApprovalUpdateRequest(
        approval_status="REJECTED",
        reviewer_note=payload.get("notes") if payload else "Rejected by manager",
    )
    return await update_payment_approval(payment_id=payment_id, payload=req, current_user=current_user)


@router.get("/daily-register")
async def get_master_daily_register(
    register_date: Optional[str] = Query(default=None),
    ground_id: Optional[str] = Query(default="ALL"),
    turf_id: Optional[uuid.UUID] = Query(default=None),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Returns the Master Daily Cash Book (`daily_book.php`) with Opening, Credits, Debits, and Closing balance."""
    effective_turf = resolve_tenant_scope(current_user, turf_id)
    target_date = register_date or datetime.now(IST).date().isoformat()
    opening_balance = to_money(Decimal("0.00"))
    all_records = await _fetch_combined_payment_records(session)

    credits_list: List[Dict[str, Any]] = []
    for rec in all_records:
        if str(rec.get("turf_id", DEFAULT_TURF_ID)).lower() != str(effective_turf).lower():
            continue
        if ground_id and ground_id != "ALL" and rec["ground_id"] != ground_id:
            continue
        if rec.get("date") != target_date:
            continue
        if rec.get("approval_status") != "APPROVED":
            continue
        amt_dec = to_money(rec["amount"])
        credits_list.append({
            "entry_id": rec["payment_id"],
            "ground_id": rec["ground_id"],
            "entry_type": "CREDIT",
            "category": f"{rec['payment_category']} ({rec['booking_ref']})",
            "description": f"{rec['customer_name']} - {rec['notes']}",
            "payment_mode": rec["payment_mode"],
            "staff_name": rec["collected_by"],
            "amount": float(amt_dec),
            "approval_status": rec["approval_status"],
            "date": rec["date"],
            "timestamp": rec["created_at"][11:16] if "T" in rec["created_at"] else "10:00",
        })

    debits_list: List[Dict[str, Any]] = []
    seen_debit_ids = set()

    for out in _DAILY_REGISTER_OUTFLOWS:
        if str(out.get("turf_id", DEFAULT_TURF_ID)).lower() != str(effective_turf).lower():
            continue
        if ground_id and ground_id != "ALL" and out.get("ground_id") != ground_id:
            continue
        if out.get("date") and out.get("date") != target_date:
            continue
        if out.get("approval_status", "APPROVED") != "APPROVED":
            continue
        entry_id = out.get("entry_id") or out.get("id")
        if entry_id:
            seen_debit_ids.add(entry_id)
        debits_list.append(out)

    # Pull APPROVED CASH expenses and APPROVED cash handovers from finance store
    try:
        from backend.app.api.v1.admin import _read_expenses, _read_handovers
        eff_turf_id = coerce_uuid(effective_turf)

        for exp in _read_expenses(eff_turf_id):
            exp_id = exp.get("expense_id") or exp.get("id")
            if exp_id in seen_debit_ids:
                continue
            if str(exp.get("turf_id", DEFAULT_TURF_ID)).lower() != str(effective_turf).lower():
                continue
            exp_ground = exp.get("ground_id", "MCGA")
            if ground_id and ground_id != "ALL" and exp_ground != ground_id:
                continue
            exp_date = exp.get("expense_date") or exp.get("date")
            if exp_date != target_date:
                continue
            if exp.get("approval_status") != "APPROVED":
                continue
            if str(exp.get("payment_mode", "CASH")).upper() != "CASH":
                continue
            amt_dec = to_money(exp.get("amount", 0))
            created_at_str = str(exp.get("created_at", ""))
            debits_list.append({
                "entry_id": exp_id,
                "ground_id": exp_ground,
                "entry_type": "DEBIT",
                "category": f"EXPENSE ({exp.get('category', 'General')})",
                "description": exp.get("description") or exp.get("title") or "Operational Expense",
                "payment_mode": "CASH",
                "staff_name": exp.get("recorded_by") or exp.get("paid_by") or "Staff",
                "amount": float(amt_dec),
                "approval_status": "APPROVED",
                "date": exp_date,
                "timestamp": created_at_str[11:16] if "T" in created_at_str else "12:00",
            })
            if exp_id:
                seen_debit_ids.add(exp_id)

        for ho in _read_handovers(eff_turf_id):
            ho_id = ho.get("handover_id") or ho.get("id")
            if ho_id in seen_debit_ids:
                continue
            if str(ho.get("turf_id", DEFAULT_TURF_ID)).lower() != str(effective_turf).lower():
                continue
            ho_ground = ho.get("ground_id", "MCGA")
            if ground_id and ground_id != "ALL" and ho_ground != ground_id:
                continue
            created_at_str = str(ho.get("created_at") or ho.get("timestamp") or "")
            ho_date = ho.get("date") or created_at_str[:10]
            if ho_date != target_date:
                continue
            ho_status = str(ho.get("approval_status") or ho.get("status") or "").upper()
            if ho_status != "APPROVED":
                continue
            amt_dec = to_money(ho.get("amount", 0))
            debits_list.append({
                "entry_id": ho_id,
                "ground_id": ho_ground,
                "entry_type": "DEBIT",
                "category": "CASH_HANDOVER",
                "description": f"Handover to {ho.get('to_recipient', 'Manager')} ({ho.get('notes', '')})".strip(),
                "payment_mode": "CASH",
                "staff_name": ho.get("from_staff") or ho.get("handed_over_by") or "Caretaker",
                "amount": float(amt_dec),
                "approval_status": "APPROVED",
                "date": ho_date,
                "timestamp": created_at_str[11:16] if "T" in created_at_str else "18:00",
            })
            if ho_id:
                seen_debit_ids.add(ho_id)
    except Exception as exc:
        logger.warning("Failed to merge expenses/handovers into daily register: %s", exc)

    total_credits = sum((to_money(c["amount"]) for c in credits_list), ZERO)
    total_debits = sum((to_money(d["amount"]) for d in debits_list), ZERO)
    closing_balance = to_money(opening_balance + total_credits - total_debits)

    return {
        "date": target_date,
        "ground_id": ground_id or "ALL",
        "opening_balance": float(opening_balance),
        "total_credits": float(total_credits),
        "total_debits": float(total_debits),
        "closing_balance": float(closing_balance),
        "entries": credits_list + debits_list,
    }
