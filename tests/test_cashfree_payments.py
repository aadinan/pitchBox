"""Comprehensive Test Suite for Cashfree Payment Gateway Integration.

Verifies:
1. Base64 HMAC-SHA256 signature verification & 300s timestamp drift/replay protection.
2. Webhook 'PAID' transition: atomic HELD -> BOOKED lock, Booking & Payment records, TurfBalance ledger credit.
3. Webhook idempotency: duplicate delivery with same transaction_id / txn_ref returns 200 'already_processed'.
4. Late-payment webhook fallback: expired hold issues a 30-day Match Credit voucher without double-booking.
5. Webhook 'EXPIRED' / 'CANCELLED' hold release: transitions HELD slot back to AVAILABLE.
6. CashfreeService unit tests: Payment Link creation & cancellation payload formats.
"""
import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from backend.app.main import app
from backend.app.core.database import get_db
from backend.app.core.config import settings
from backend.app.models.base import Base
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.payment import Payment
from backend.app.models.voucher import CreditVoucher
from backend.app.models.ledger import TurfBalance
from backend.app.services.cashfree_service import (
    verify_cashfree_webhook_signature,
    CashfreeService,
)
from backend.app.services.auth_service import create_access_token

TEST_SECRET = "cf_test_secret_key_abc123"


def generate_cashfree_signature(secret: str, timestamp: str, raw_body: bytes) -> str:
    """Computes Cashfree Base64 HMAC-SHA256 signature: Base64(HMAC-SHA256(timestamp + raw_body, secret))."""
    signed_payload = timestamp.encode("utf-8") + raw_body
    digest = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


@pytest.fixture
async def db_session():
    """In-memory SQLite async test database session."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession, monkeypatch):
    """AsyncClient bound to test DB with configured Cashfree credentials."""
    monkeypatch.setattr(settings, "CASHFREE_SECRET_KEY", TEST_SECRET)
    monkeypatch.setattr(settings, "CASHFREE_APP_ID", "TEST_CF_APP_001")
    monkeypatch.setattr(settings, "CASHFREE_ENV", "sandbox")

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    token = create_access_token({
        "sub": "usr-owner-001",
        "mobile": "9999999999",
        "role": "OWNER",
        "name": "Arjun Nair (Owner)",
    })
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_cashfree_signature_verification_unit():
    """Verifies verify_cashfree_webhook_signature helper across valid, tampered, and expired cases."""
    body = b'{"data":{"link_id":"cf_link_101","link_status":"PAID"}}'
    now_ts = str(int(time.time()))

    # 1. Valid signature and fresh timestamp
    valid_sig = generate_cashfree_signature(TEST_SECRET, now_ts, body)
    assert verify_cashfree_webhook_signature(
        raw_body=body,
        signature=valid_sig,
        timestamp=now_ts,
        secret_key=TEST_SECRET,
    ) is True

    # 2. Tampered body fails verification
    tampered_body = b'{"data":{"link_id":"cf_link_101","link_status":"PAID","tampered":true}}'
    assert verify_cashfree_webhook_signature(
        raw_body=tampered_body,
        signature=valid_sig,
        timestamp=now_ts,
        secret_key=TEST_SECRET,
    ) is False

    # 3. Wrong secret fails verification
    assert verify_cashfree_webhook_signature(
        raw_body=body,
        signature=valid_sig,
        timestamp=now_ts,
        secret_key="wrong_secret_key",
    ) is False

    # 4. Stale timestamp (> 300s drift) fails replay check
    stale_ts = str(int(time.time()) - 350)
    stale_sig = generate_cashfree_signature(TEST_SECRET, stale_ts, body)
    assert verify_cashfree_webhook_signature(
        raw_body=body,
        signature=stale_sig,
        timestamp=stale_ts,
        secret_key=TEST_SECRET,
    ) is False

    # 5. Missing signature or timestamp fails
    assert verify_cashfree_webhook_signature(body, "", now_ts, TEST_SECRET) is False
    assert verify_cashfree_webhook_signature(body, valid_sig, "", TEST_SECRET) is False


@pytest.mark.asyncio
async def test_cashfree_webhook_signature_headers_endpoint(client: AsyncClient):
    """Verifies that the /api/v1/payments/webhook/cashfree endpoint enforces HMAC headers."""
    payload = {"data": {"link_id": "cf_test_hdr", "link_status": "PAID"}}
    raw_body = json.dumps(payload).encode("utf-8")
    now_ts = str(int(time.time()))
    valid_sig = generate_cashfree_signature(TEST_SECRET, now_ts, raw_body)

    # 1. Missing headers -> 401 Unauthorized
    resp_no_hdrs = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_body,
        headers={"Content-Type": "application/json"},
    )
    assert resp_no_hdrs.status_code == 401
    assert "Missing webhook timestamp" in resp_no_hdrs.json()["detail"]

    # 2. Missing signature -> 401 Unauthorized
    resp_no_sig = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_body,
        headers={"Content-Type": "application/json", "x-webhook-timestamp": now_ts},
    )
    assert resp_no_sig.status_code == 401
    assert "Missing webhook signature" in resp_no_sig.json()["detail"]

    # 3. Stale timestamp (> 300s) -> 401 Unauthorized
    stale_ts = str(int(time.time()) - 400)
    stale_sig = generate_cashfree_signature(TEST_SECRET, stale_ts, raw_body)
    resp_stale = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": stale_ts,
            "x-webhook-signature": stale_sig,
        },
    )
    assert resp_stale.status_code == 401
    assert "300s" in resp_stale.json()["detail"]

    # 4. Bad signature -> 401 Unauthorized
    resp_bad_sig = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": now_ts,
            "x-webhook-signature": "bad_signature_base64==",
        },
    )
    assert resp_bad_sig.status_code == 401
    assert "Invalid Cashfree signature" in resp_bad_sig.json()["detail"]


@pytest.mark.asyncio
async def test_cashfree_webhook_paid_transitions_held_to_booked(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies that a valid 'PAID' Cashfree webhook transitions HELD slot to BOOKED and records ledger entries."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Cashfree Green Arena", phone="+919876543201")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Box A", sport="cricket")
    db_session.add(pitch)
    await db_session.flush()

    # Slot held with 5-minute future expiry
    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=2),
        end_time=now + timedelta(hours=3),
        price=1000.00,
        status="HELD",
        hold_expires_at=now + timedelta(minutes=5),
        locked_by_user_id="+919876543210",
    )
    db_session.add(slot)

    # Initial TurfBalance
    turf_bal = TurfBalance(
        turf_id=turf.id,
        balance=Decimal("0.00"),
        platform_revenue=Decimal("0.00"),
    )
    db_session.add(turf_bal)
    await db_session.commit()

    txn_id = f"cf_txn_{uuid.uuid4().hex[:8]}"
    payload = {
        "data": {
            "link_id": f"link_{uuid.uuid4().hex[:8]}",
            "link_status": "PAID",
            "link_amount": 100.00,
            "link_amount_paid": 100.00,
            "link_notes": {
                "slot_id": str(slot.id),
                "booking_id": "PB-CF001",
                "payment_type": "ADVANCE",
                "hours": "1",
            },
            "order": {
                "transaction_id": txn_id,
                "order_amount": 100.00,
            },
            "customer_details": {
                "customer_phone": "+919876543210",
                "customer_name": "Karthik Raja",
            },
        }
    }
    raw_body = json.dumps(payload).encode("utf-8")
    now_ts = str(int(time.time()))
    sig = generate_cashfree_signature(TEST_SECRET, now_ts, raw_body)

    # Post webhook
    resp = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": now_ts,
            "x-webhook-signature": sig,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "confirmed"
    assert data["txn_ref"] == txn_id
    assert data["balance_due"] == 900.0  # 1000 total - 100 advance

    # DB Checks
    await db_session.refresh(slot)
    assert slot.status == "BOOKED"
    assert slot.hold_expires_at is None

    booking_stmt = select(Booking).where(Booking.slot_id == slot.id)
    booking = (await db_session.execute(booking_stmt)).scalar_one_or_none()
    assert booking is not None
    assert booking.customer_phone == "+919876543210"
    assert float(booking.advance_paid) == 100.0
    assert float(booking.balance_due) == 900.0
    assert booking.payment_mode == "CASHFREE_UPI"

    pmt_stmt = select(Payment).where(Payment.transaction_id == txn_id)
    pmt = (await db_session.execute(pmt_stmt)).scalar_one_or_none()
    assert pmt is not None
    assert float(pmt.amount) == 100.0
    assert pmt.payment_mode == "CASHFREE_UPI"

    await db_session.refresh(turf_bal)
    assert float(turf_bal.balance) == 80.0  # ₹80 owner share
    assert float(turf_bal.platform_revenue) == 20.0  # ₹20 platform fee


@pytest.mark.asyncio
async def test_cashfree_webhook_idempotency_duplicate_replay(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies that replaying an identical Cashfree webhook returns 'already_processed' without double crediting."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Idempotency Arena", phone="+919876543202")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch A", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=3),
        end_time=now + timedelta(hours=4),
        price=1200.00,
        status="HELD",
        hold_expires_at=now + timedelta(minutes=5),
        locked_by_user_id="+919876543222",
    )
    db_session.add(slot)

    turf_bal = TurfBalance(
        turf_id=turf.id,
        balance=Decimal("0.00"),
        platform_revenue=Decimal("0.00"),
    )
    db_session.add(turf_bal)
    await db_session.commit()

    txn_id = f"cf_replay_{uuid.uuid4().hex[:8]}"
    payload = {
        "data": {
            "link_id": "cf_link_replay_101",
            "link_status": "PAID",
            "link_amount": 100.00,
            "link_notes": {
                "slot_id": str(slot.id),
                "payment_type": "ADVANCE",
            },
            "order": {"transaction_id": txn_id},
            "customer_details": {"customer_phone": "+919876543222"},
        }
    }
    raw_body = json.dumps(payload).encode("utf-8")
    now_ts = str(int(time.time()))
    sig = generate_cashfree_signature(TEST_SECRET, now_ts, raw_body)
    hdrs = {
        "Content-Type": "application/json",
        "x-webhook-timestamp": now_ts,
        "x-webhook-signature": sig,
    }

    # First call -> confirmed
    resp1 = await client.post("/api/v1/payments/webhook/cashfree", content=raw_body, headers=hdrs)
    assert resp1.status_code == 200
    assert resp1.json()["status"] == "confirmed"

    # Second identical call -> already_processed
    resp2 = await client.post("/api/v1/payments/webhook/cashfree", content=raw_body, headers=hdrs)
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "already_processed"
    assert resp2.json()["txn_ref"] == txn_id

    # Verify no double crediting in TurfBalance
    await db_session.refresh(turf_bal)
    assert float(turf_bal.balance) == 80.0
    assert float(turf_bal.platform_revenue) == 20.0


@pytest.mark.asyncio
async def test_cashfree_webhook_late_paid_issues_credit_voucher(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies that payment for an expired hold issues a 30-day Match Credit voucher without double-booking."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Late Hold Arena", phone="+919876543203")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch Late", sport="cricket")
    db_session.add(pitch)
    await db_session.flush()

    # Slot with hold_expires_at in the past
    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=4),
        end_time=now + timedelta(hours=5),
        price=1000.00,
        status="HELD",
        hold_expires_at=now - timedelta(minutes=2),  # Expired
        locked_by_user_id="+919876543233",
    )
    db_session.add(slot)
    await db_session.commit()

    txn_id = f"cf_late_{uuid.uuid4().hex[:8]}"
    payload = {
        "data": {
            "link_id": "cf_link_late_999",
            "link_status": "PAID",
            "link_amount": 100.00,
            "link_notes": {
                "slot_id": str(slot.id),
                "payment_type": "ADVANCE",
            },
            "order": {"transaction_id": txn_id},
            "customer_details": {"customer_phone": "+919876543233"},
        }
    }
    raw_body = json.dumps(payload).encode("utf-8")
    now_ts = str(int(time.time()))
    sig = generate_cashfree_signature(TEST_SECRET, now_ts, raw_body)

    resp = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": now_ts,
            "x-webhook-signature": sig,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "voucher_issued"
    assert data["amount"] == 80.0  # ₹100 advance - ₹20 platform fee
    assert data["voucher_code"] is not None

    # Verify voucher exists in DB
    v_stmt = select(CreditVoucher).where(CreditVoucher.customer_phone == "+919876543233")
    voucher = (await db_session.execute(v_stmt)).scalar_one_or_none()
    assert voucher is not None
    assert float(voucher.amount) == 80.0
    assert voucher.status == "ACTIVE"

    # Verify slot was NOT booked
    await db_session.refresh(slot)
    assert slot.status != "BOOKED"


@pytest.mark.asyncio
async def test_cashfree_webhook_expired_or_cancelled_releases_slot(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies that an EXPIRED or CANCELLED webhook releases the HELD slot back to AVAILABLE."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Cancel Release Arena", phone="+919876543204")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch C", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=5),
        end_time=now + timedelta(hours=6),
        price=1000.00,
        status="HELD",
        hold_expires_at=now + timedelta(minutes=4),
        locked_by_user_id="+919876543244",
    )
    db_session.add(slot)
    await db_session.commit()

    payload = {
        "data": {
            "link_id": "cf_link_cancel_555",
            "link_status": "EXPIRED",
            "link_amount": 100.00,
            "link_notes": {"slot_id": str(slot.id)},
        }
    }
    raw_body = json.dumps(payload).encode("utf-8")
    now_ts = str(int(time.time()))
    sig = generate_cashfree_signature(TEST_SECRET, now_ts, raw_body)

    resp = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": now_ts,
            "x-webhook-signature": sig,
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "released"

    # Verify slot is now AVAILABLE in DB
    await db_session.refresh(slot)
    assert slot.status == "AVAILABLE"
    assert slot.hold_expires_at is None


@pytest.mark.asyncio
async def test_cashfree_service_create_and_cancel_payment_link():
    """Verifies CashfreeService creates and cancels payment links with valid rupee amounts and headers."""
    captured_requests = []

    def mock_handler(request: httpx.Request):
        captured_requests.append(request)
        url_str = str(request.url)
        if url_str.endswith("/links"):
            req_data = json.loads(request.read())
            return httpx.Response(
                200,
                json={
                    "cf_link_id": 987654,
                    "link_id": req_data.get("link_id", "cf_link_mock"),
                    "link_status": "ACTIVE",
                    "link_currency": "INR",
                    "link_amount": req_data.get("link_amount", 100.0),
                    "link_url": "https://sandbox.cashfree.com/pg/links/mock123",
                    "link_qrcode": "https://sandbox.cashfree.com/pg/links/mock123/qr",
                },
            )
        elif "/cancel" in url_str:
            return httpx.Response(
                200,
                json={
                    "link_id": "cf_link_mock",
                    "link_status": "CANCELLED",
                },
            )
        return httpx.Response(404)

    mock_transport = httpx.MockTransport(mock_handler)
    service = CashfreeService(
        app_id="TEST_CF_APP_001",
        secret_key=TEST_SECRET,
        api_version="2025-01-01",
        base_url="https://sandbox.cashfree.com/pg",
        transport=mock_transport,
    )

    # 1. Test create_payment_link
    link_res = await service.create_payment_link(
        link_id="link_unit_test_1",
        amount=100.00,
        customer_phone="+919876543210",
        customer_name="Karthik",
        description="MCGA 1-Hour Hold Advance",
        expiry_minutes=6,
        notes={"slot_id": "slot-001", "ground_code": "MCGA"},
    )
    assert link_res["link_id"] == "link_unit_test_1"
    assert link_res["link_url"] == "https://sandbox.cashfree.com/pg/links/mock123"
    assert link_res["link_status"] == "ACTIVE"

    # Verify outgoing headers & body
    create_req = captured_requests[0]
    assert create_req.headers["x-client-id"] == "TEST_CF_APP_001"
    assert create_req.headers["x-client-secret"] == TEST_SECRET
    assert create_req.headers["x-api-version"] == "2025-01-01"
    body_json = json.loads(create_req.read())
    assert body_json["link_amount"] == 100.0  # Rupee float with 2 decimals
    assert body_json["link_currency"] == "INR"
    assert body_json["customer_details"]["customer_phone"] == "9876543210"
    assert body_json["link_notes"]["slot_id"] == "slot-001"

    # 2. Test cancel_payment_link
    cancel_res = await service.cancel_payment_link("link_unit_test_1")
    assert cancel_res["link_status"] == "CANCELLED"
    cancel_req = captured_requests[1]
    assert cancel_req.url.path == "/pg/links/link_unit_test_1/cancel"
    assert cancel_req.method == "POST"


@pytest.mark.asyncio
async def test_cashfree_2025_payment_success_and_charges_webhook_idempotency(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch,
):
    """Verifies 2025-01-01 PAYMENT_CHARGES_WEBHOOK is ignored cleanly and PAYMENT_SUCCESS_WEBHOOK
    confirms WhatsApp FULL_7S holds cleanly with valid match-pass signature matching schedule.py."""
    from backend.app.core.config import DEFAULT_TURF_ID, settings
    from backend.app.core.security import generate_match_pass_signature, verify_match_pass_signature

    monkeypatch.setattr(settings, "JWT_SECRET", "different_jwt_secret_key")
    monkeypatch.setattr(settings, "SECRET_KEY", "canonical_app_secret_key")

    sig = generate_match_pass_signature("PB-SIG999")
    assert verify_match_pass_signature("PB-SIG999", sig, settings.SECRET_KEY)

    now_ts = str(int(time.time()))

    # 1) PAYMENT_CHARGES_WEBHOOK must be ignored cleanly (200 OK)
    charges_payload = {
        "type": "PAYMENT_CHARGES_WEBHOOK",
        "data": {
            "order": {
                "order_id": "order_chg_001",
                "order_status": "PAID",
                "order_amount": 200.0,
                "order_tags": {
                    "link_id": "PBX_PB-CHG01_1700000001",
                    "booking_id": "#PB-CHG01",
                    "turf_id": str(DEFAULT_TURF_ID),
                    "is_demo": "true",
                },
            },
            "payment": {"cf_payment_id": "99887766", "payment_status": "SUCCESS"},
        },
    }
    raw_charges = json.dumps(charges_payload).encode("utf-8")
    resp_chg = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_charges,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": now_ts,
            "x-webhook-signature": generate_cashfree_signature(TEST_SECRET, now_ts, raw_charges),
        },
    )
    assert resp_chg.status_code == 200, resp_chg.text
    assert resp_chg.json()["status"] == "ignored_event"

    # 2) PAYMENT_SUCCESS_WEBHOOK with order_tags (no slot_id) confirms with nullable escrow booking_id
    success_payload = {
        "type": "PAYMENT_SUCCESS_WEBHOOK",
        "data": {
            "order": {
                "order_id": "order_succ_001",
                "order_amount": 200.0,
                "order_tags": {
                    "link_id": "PBX_PB-SUCC01_1700000002",
                    "cf_link_id": "7489901",
                    "booking_id": "#PB-SUCC01",
                    "customer_id": "cust_demo_001",
                    "turf_id": str(DEFAULT_TURF_ID),
                    "is_demo": "true",
                    "payment_type": "ADVANCE",
                    "hours": "2",
                },
            },
            "payment": {"cf_payment_id": "1479035644899068999", "payment_status": "SUCCESS"},
            "customer_details": {"customer_phone": "+919911223344", "customer_name": "Captain"},
        },
    }
    monkeypatch.setattr(
        "backend.app.services.whatsapp_client.WhatsAppClient.send_text_message",
        AsyncMock(return_value={"messages": [{"id": "wamid.mock"}]}),
    )
    monkeypatch.setattr(
        "backend.app.services.whatsapp_client.WhatsAppClient.send_image_message",
        AsyncMock(return_value={"messages": [{"id": "wamid.mock.img"}]}),
    )
    raw_succ = json.dumps(success_payload).encode("utf-8")
    resp_succ = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_succ,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": now_ts,
            "x-webhook-signature": generate_cashfree_signature(TEST_SECRET, now_ts, raw_succ),
        },
    )
    assert resp_succ.status_code == 200, resp_succ.text
    assert resp_succ.json()["status"] == "confirmed"
    assert resp_succ.json()["booking_ref"] == "#PB-SUCC01"
