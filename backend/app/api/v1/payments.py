"""PitchBox Payment & Ledger Reconciliation Endpoints.

Handles dynamic linear advance order generation, Razorpay/UPI webhook ingestion,
Golden Match Pass credit resolution, real-time WebSocket broadcasts (<300ms SLA),
Payment Approval Workflows (`payments.php`), Offline Counter Collections (`payment_add.php`),
and Master Daily Register (`daily_book.php`).
"""
import uuid
import base64
import logging
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Literal, List, Dict, Any, Union
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Header, Query, Request, status
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.security import verify_payment_signature
from backend.app.core.database import get_db
from backend.app.models.base import SlotStatus, PaymentStatus, PaymentMode
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.payment import Payment
from backend.app.models.ledger import TurfBalance
from backend.app.crud.booking import (
    confirm_booking,
    handle_late_webhook,
    SlotStateError,
    to_money,
    ZERO,
)
from backend.app.services.websocket_manager import ws_manager
from backend.app.services.upi_qr import build_upi_payload, generate_upi_qr_png
from backend.app.services.auth_service import (
    require_roles,
    assert_ground_access,
    UserAuthProfile,
)

logger = logging.getLogger(__name__)

# Protected Owner/Manager financial router (router-wide RBAC)
router = APIRouter(
    prefix="/payments",
    tags=["Payments"],
    dependencies=[Depends(require_roles("OWNER", "MANAGER"))],
)

# Public webhook router (authenticated exclusively via HMAC-SHA256 gateway signature)
public_router = APIRouter(prefix="/payments", tags=["Payments"])

# Staff router allowing Caretakers, Managers, and Owners to log counter collections
staff_router = APIRouter(
    prefix="/payments",
    tags=["Payments"],
    dependencies=[Depends(require_roles("OWNER", "MANAGER", "CARETAKER"))],
)

# ============================================================================
# CLEAN OPERATIONAL STORE FOR PAYMENTS & DAILY REGISTER RECONCILIATION
# ============================================================================
_TODAY_STR = datetime.now(timezone.utc).strftime("%Y-%m-%d")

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
) -> Dict[str, Any]:
    """Records a PENDING_APPROVAL payment entry attributed to the authenticated staff member."""
    now = datetime.now(timezone.utc)
    amt_dec = to_money(amount)
    record: Dict[str, Any] = {
        "payment_id": f"PAY-{900 + len(_PAYMENT_RECORDS_STORE) + 1}",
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


@router.post("/order", response_model=CreateOrderResponse, status_code=status.HTTP_200_OK)
@router.post("/create-order", response_model=CreateOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    payload: CreateOrderRequest,
    session: AsyncSession = Depends(get_db),
):
    """Generates dynamic UPI linear advance or full upfront payment order and places an atomic hold."""
    stmt = select(Slot).where(Slot.id == payload.slot_id).with_for_update()
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")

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

        # Check if this txn_ref belongs to an active WhatsApp session awaiting settlement
        try:
            from backend.app.api.v1.whatsapp import BOOKING_ENGINE
            for phone, sess in list(BOOKING_ENGINE.sessions.items()):
                if getattr(sess, "pending_txn_ref", None) == txn_ref:
                    # Validate payment amount is sufficient
                    req_amt = sess.total_amount if (is_full or getattr(sess, "pending_paid_full", False)) else sess.advance_amount
                    if float(amount_paid) < float(req_amt) - 0.01:
                        logger.warning("Underpaid WhatsApp payment webhook: %s < %s for txn %s", amount_paid, req_amt, txn_ref)
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Underpayment: paid {amount_paid}, required {req_amt}",
                        )
                    base_url = settings.BASE_URL.rstrip("/")
                    await BOOKING_ENGINE.confirm_payment_and_dispatch_pass(
                        sender=phone,
                        txn_ref=txn_ref,
                        paid_full=is_full or getattr(sess, "pending_paid_full", False),
                        base_url=base_url,
                    )
                    new_pmt = Payment(
                        id=uuid.uuid4(),
                        booking_id=None,
                        amount=amount_paid,
                        payment_type="ADVANCE" if not (is_full or getattr(sess, "pending_paid_full", False)) else "FULL",
                        status="SUCCESS",
                        gateway="UPI_WEBHOOK",
                        transaction_id=txn_ref,
                    )
                    session.add(new_pmt)
                    await session.commit()
                    return {
                        "status": "confirmed",
                        "channel": "WHATSAPP",
                        "booking_ref": sess.booking_ref,
                        "txn_ref": txn_ref,
                    }
        except Exception as e:
            logger.warning("Error checking WhatsApp session for payment webhook: %s", e)

        if not slot_id_str:
            return {"status": "ignored", "reason": "No slot_id in notes"}

        slot_id = uuid.UUID(slot_id_str)

        # 2. Lock slot row atomically
        stmt = select(Slot).where(Slot.id == slot_id).with_for_update()
        result = await session.execute(stmt)
        slot = result.scalar_one_or_none()

        if not slot:
            raise HTTPException(status_code=404, detail="Slot not found")

        now = datetime.now(timezone.utc)
        # Golden Match Pass Recovery: If hold expired or slot is already occupied
        is_late = False
        if slot.status in ("BOOKED", "IN_PLAY", "CANCELLED_CREDITED", "CANCELLED_PARTIAL", "FORFEITED"):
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

            created_dt = getattr(pmt, "created_at", None) or datetime.now(timezone.utc)
            if isinstance(created_dt, datetime):
                created_iso = created_dt.isoformat()
                date_str = created_dt.strftime("%Y-%m-%d")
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
            gateway_label = getattr(pmt, "gateway", None) or "Online Gateway"

            combined.append({
                "payment_id": pmt_id,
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
    session: AsyncSession = Depends(get_db),
):
    """Returns payment records for `payments.php` along with revenue cross-check metrics."""
    all_records = await _fetch_combined_payment_records(session)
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
    now = datetime.now(timezone.utc)
    amt_dec = to_money(payload.amount)
    new_record: Dict[str, Any] = {
        "payment_id": f"PAY-{900 + len(_PAYMENT_RECORDS_STORE) + 1}",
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
    session: AsyncSession = Depends(get_db),
):
    """Returns the Master Daily Cash Book (`daily_book.php`) with Opening, Credits, Debits, and Closing balance."""
    target_date = register_date or _TODAY_STR
    opening_balance = to_money(Decimal("0.00"))
    all_records = await _fetch_combined_payment_records(session)

    credits_list: List[Dict[str, Any]] = []
    for rec in all_records:
        if ground_id and ground_id != "ALL" and rec["ground_id"] != ground_id:
            continue
        if rec["approval_status"] == "REJECTED":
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
    for out in _DAILY_REGISTER_OUTFLOWS:
        if ground_id and ground_id != "ALL" and out["ground_id"] != ground_id:
            continue
        debits_list.append(out)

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
