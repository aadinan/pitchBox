"""Tests for Consumer Web Portal Public REST API (`public_portal.py`)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.models.base import BookingChannel, SlotStatus, VoucherStatus
from backend.app.models.booking import Booking
from backend.app.models.ledger import TurfEscrowLedger
from backend.app.models.pitch import Pitch
from backend.app.models.portal_lock import PortalSlotLock
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf
from backend.app.models.voucher import CreditVoucher
from backend.app.services import cashfree_service as cf_module


@pytest_asyncio.fixture
async def portal_venue(db_session: AsyncSession):
    turf = Turf(
        id=uuid.uuid4(),
        customer_id="cust_portal_001",
        name="GreenField Arena",
        slug="greenfield-arena",
        city="Kasaragod",
        area="Paivalike",
        phone="+919876543210",
        hourly_rate_standard=800.00,
        hourly_rate_prime=1200.00,
        advance_per_hour=150.00,
        is_public=True,
        is_demo=True,
    )
    db_session.add(turf)
    await db_session.flush()

    pitch_5s = Pitch(
        id=uuid.uuid4(),
        customer_id="cust_portal_001",
        turf_id=turf.id,
        name="Pitch A (5s)",
        sport="football",
        pitch_type="5s",
    )
    pitch_box = Pitch(
        id=uuid.uuid4(),
        customer_id="cust_portal_001",
        turf_id=turf.id,
        name="Box Cricket Arena",
        sport="cricket",
        pitch_type="box",
    )
    db_session.add_all([pitch_5s, pitch_box])

    voucher = CreditVoucher(
        id=uuid.uuid4(),
        turf_id=turf.id,
        customer_phone="+919876543210",
        code="CREDIT90",
        amount=100.00,
        status=VoucherStatus.ACTIVE.value,
        expires_at=datetime.now(timezone.utc) + timedelta(days=90),
    )
    db_session.add(voucher)
    await db_session.commit()
    return {"turf": turf, "pitch_5s": pitch_5s, "pitch_box": pitch_box, "voucher": voucher}


def test_cors_allows_boxmypitch_origin():
    assert "https://boxmypitch.in" in settings.CORS_ORIGINS


@pytest.mark.asyncio
async def test_list_venues_filters_by_city_and_sport(client, portal_venue):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    res = await client.get(f"/api/v1/venues?city=Kasaragod&sport=Box%20Cricket&date={tomorrow}")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    v = body["venues"][0]
    assert v["slug"] == "greenfield-arena"
    assert v["city"] == "Kasaragod"
    assert v["area"] == "Paivalike"
    assert v["starting_rate"] == 800.0
    assert v["advance_per_hour"] == 150.0
    assert "Box Cricket" in v["active_sports"]
    assert "5v5" in v["active_sports"]

    miss = await client.get("/api/v1/venues?city=UnknownCity")
    assert miss.status_code == 200
    assert miss.json()["total"] == 0


@pytest.mark.asyncio
async def test_venue_slots_grid_and_peak_flag(client, portal_venue):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    res = await client.get(f"/api/v1/venues/greenfield-arena/slots?date={tomorrow}")
    assert res.status_code == 200
    body = res.json()
    assert body["venue"]["slug"] == "greenfield-arena"
    assert len(body["pitches"]) == 2
    assert len(body["slots"]) == 20

    slot_morning = next(s for s in body["slots"] if s["start_time"] == "08:00")
    assert slot_morning["status"] == "AVAILABLE"
    assert slot_morning["is_peak"] is False
    assert slot_morning["price"] == 800.0

    slot_peak = next(s for s in body["slots"] if s["start_time"] == "19:00")
    assert slot_peak["status"] == "AVAILABLE"
    assert slot_peak["is_peak"] is True
    assert slot_peak["price"] == 1200.0


@pytest.mark.asyncio
async def test_slot_lock_and_immediate_release(client, db_session, portal_venue, monkeypatch):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    pitch_id = str(portal_venue["pitch_5s"].id)

    monkeypatch.setattr(
        cf_module.cashfree_service,
        "create_order",
        AsyncMock(
            return_value={
                "cf_order_id": 123456,
                "order_id": "CF_TEST_LOCK_1",
                "payment_session_id": "session_test_123",
                "payment_link": "https://payments-test.cashfree.com/links/CF_TEST_LOCK_1",
                "order_status": "ACTIVE",
                "environment": "SANDBOX",
                "is_mock": False,
            }
        ),
    )

    lock_res = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["18:00", "19:00"],
            "customer_name": "Rahul Nair",
            "customer_phone": "9876543210",
            "payment_mode": "ADVANCE",
        },
    )
    assert lock_res.status_code == 201
    lock_body = lock_res.json()
    lock_id = lock_body["lock_id"]
    assert lock_body["hours"] == 2
    assert lock_body["payable_amount"] == 300.0  # ₹150/hr × 2 hrs
    assert lock_body["balance_due"] == 2100.0  # ₹2400 - ₹300
    assert lock_body["platform_fee"] == 40.0  # universal ₹20/hr × 2 hrs
    assert lock_body["cashfree_order_id"] == "CF_TEST_LOCK_1"
    assert lock_body["payment_session_id"] == "session_test_123"

    # Concurrent attempt on overlapping slot returns 409 Conflict
    conflict = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["19:00"],
            "customer_name": "Other Captain",
            "customer_phone": "9988776655",
            "payment_mode": "ADVANCE",
        },
    )
    assert conflict.status_code == 409

    # Slots appear LOCKED in live matrix
    grid = await client.get(
        f"/api/v1/venues/greenfield-arena/slots?court_id={pitch_id}&date={tomorrow}"
    )
    assert grid.status_code == 200
    s18 = next(s for s in grid.json()["slots"] if s["start_time"] == "18:00")
    assert s18["status"] == "LOCKED"

    # Immediate release via DELETE frees slots right away
    del_res = await client.delete(f"/api/v1/slots/lock/{lock_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "released"
    assert del_res.json()["released_slots"] == 2

    # Idempotent repeat DELETE
    del_again = await client.delete(f"/api/v1/slots/lock/{lock_id}")
    assert del_again.status_code == 200
    assert del_again.json()["status"] == "already_released"

    grid_after = await client.get(
        f"/api/v1/venues/greenfield-arena/slots?court_id={pitch_id}&date={tomorrow}"
    )
    s18_after = next(s for s in grid_after.json()["slots"] if s["start_time"] == "18:00")
    assert s18_after["status"] == "AVAILABLE"


@pytest.mark.asyncio
async def test_lock_expiry_rejects_verification_and_releases_slot(
    client, db_session, portal_venue, monkeypatch
):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    pitch_id = str(portal_venue["pitch_5s"].id)

    monkeypatch.setattr(
        cf_module.cashfree_service,
        "create_order",
        AsyncMock(
            return_value={
                "cf_order_id": 222,
                "order_id": "CF_TEST_EXPIRE",
                "payment_session_id": "session_exp",
                "payment_link": "https://payments-test.cashfree.com/links/CF_TEST_EXPIRE",
                "order_status": "ACTIVE",
                "environment": "SANDBOX",
            }
        ),
    )

    lock_res = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["20:00"],
            "customer_name": "Arun Das",
            "customer_phone": "9876543210",
            "payment_mode": "ADVANCE",
        },
    )
    assert lock_res.status_code == 201
    lock_id = lock_res.json()["lock_id"]

    # Force expiry in DB
    lock_row = await db_session.get(PortalSlotLock, lock_id)
    lock_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    await db_session.commit()

    verify_res = await client.post(
        "/api/v1/bookings/verify",
        json={"lock_id": lock_id, "cashfree_order_id": "CF_TEST_EXPIRE"},
    )
    assert verify_res.status_code == 409
    assert "expired" in verify_res.json()["detail"].lower()

    # Slot is back to AVAILABLE
    slots_res = await db_session.execute(select(Slot).where(Slot.pitch_id == uuid.UUID(pitch_id)))
    slot_obj = slots_res.scalars().first()
    assert slot_obj.status == SlotStatus.AVAILABLE.value


@pytest.mark.asyncio
async def test_verify_booking_with_voucher_and_platform_fee(
    client, db_session, portal_venue, monkeypatch
):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    pitch = portal_venue["pitch_box"]

    # Preview 90-day voucher first
    prev_res = await client.post(
        "/api/v1/slots/coupon-preview",
        json={
            "court_id": str(pitch.id),
            "date": tomorrow,
            "start_times": ["21:00"],
            "payment_mode": "ADVANCE",
            "coupon_code": "CREDIT90",
            "customer_phone": "9876543210",
        },
    )
    assert prev_res.status_code == 200
    assert prev_res.json()["discount_amount"] == 100.0
    assert prev_res.json()["payable_amount"] == 50.0  # ₹150 adv - ₹100 credit

    monkeypatch.setattr(
        cf_module.cashfree_service,
        "create_order",
        AsyncMock(
            return_value={
                "cf_order_id": 333,
                "order_id": "CF_TEST_VERIFY",
                "payment_session_id": "session_verify",
                "payment_link": "https://payments-test.cashfree.com/links/CF_TEST_VERIFY",
                "order_status": "ACTIVE",
                "environment": "SANDBOX",
            }
        ),
    )
    monkeypatch.setattr(
        cf_module.cashfree_service,
        "get_order",
        AsyncMock(
            return_value={
                "cf_order_id": 998877,
                "order_id": "CF_TEST_VERIFY",
                "order_status": "PAID",
            }
        ),
    )

    lock_res = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": str(pitch.id),
            "date": tomorrow,
            "start_times": ["21:00"],
            "customer_name": "Karthik M",
            "customer_phone": "9876543210",
            "payment_mode": "ADVANCE",
            "coupon_code": "CREDIT90",
        },
    )
    assert lock_res.status_code == 201
    lock_id = lock_res.json()["lock_id"]

    verify_res = await client.post(
        "/api/v1/bookings/verify",
        json={"lock_id": lock_id, "cashfree_order_id": "CF_TEST_VERIFY"},
    )
    assert verify_res.status_code == 200
    mp = verify_res.json()
    assert mp["booking_channel"] == BookingChannel.WEB_PORTAL.value
    assert mp["booking_ref"].startswith("#PB-")
    assert mp["payment"]["paid_online"] == 50.0
    assert mp["payment"]["discount"] == 100.0
    assert mp["payment"]["balance_due"] == 1050.0  # 1200 - 100 - 50
    assert mp["payment"]["platform_fee"] == 20.0
    assert mp["qr_data_url"].startswith("data:image/png;base64,")
    assert "wa.me/?text=" in mp["whatsapp_share_url"]

    # Booking persisted with WEB_PORTAL channel and ₹20/hr platform fee in escrow ledger
    b_res = await db_session.execute(select(Booking).where(Booking.booking_ref == mp["booking_ref"]))
    booking = b_res.scalar_one()
    assert booking.booking_channel == "WEB_PORTAL"

    e_res = await db_session.execute(select(TurfEscrowLedger).where(TurfEscrowLedger.booking_id == booking.id))
    escrow = e_res.scalar_one()
    assert escrow.platform_fee == Decimal("20.00")

    # Cannot DELETE a confirmed lock
    del_confirmed = await client.delete(f"/api/v1/slots/lock/{lock_id}")
    assert del_confirmed.status_code == 409

    # Idempotent repeat verify returns same pass
    verify_again = await client.post("/api/v1/bookings/verify", json={"lock_id": lock_id})
    assert verify_again.status_code == 200
    assert verify_again.json()["booking_ref"] == mp["booking_ref"]

    # GET /api/v1/bookings/:ref returns Match Pass
    clean_ref = mp["booking_ref"].lstrip("#")
    get_res = await client.get(f"/api/v1/bookings/{clean_ref}")
    assert get_res.status_code == 200
    assert get_res.json()["booking_ref"] == mp["booking_ref"]


@pytest.mark.asyncio
async def test_payment_captured_webhook_idempotent_confirmation(
    client, db_session, portal_venue, monkeypatch
):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    pitch_id = str(portal_venue["pitch_5s"].id)

    monkeypatch.setattr(
        cf_module.cashfree_service,
        "create_order",
        AsyncMock(
            return_value={
                "cf_order_id": 444,
                "order_id": "CF_WH_ORDER_1",
                "payment_session_id": "session_wh",
                "payment_link": "https://payments-test.cashfree.com/links/CF_WH_ORDER_1",
                "order_status": "ACTIVE",
                "environment": "SANDBOX",
            }
        ),
    )

    lock_res = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["17:00"],
            "customer_name": "Nihal K",
            "customer_phone": "9876543210",
            "payment_mode": "FULL",
        },
    )
    assert lock_res.status_code == 201
    lock_id = lock_res.json()["lock_id"]

    # Simulate browser closed after UPI payment; webhook confirms booking
    wh_payload = {
        "event": "payment.captured",
        "data": {
            "order": {
                "order_id": "CF_WH_ORDER_1",
                "order_amount": 800.00,
                "order_status": "PAID",
                "order_tags": {"lock_id": lock_id, "booking_channel": "WEB_PORTAL"},
            },
            "payment": {
                "cf_payment_id": "CF_PAY_90001",
                "payment_status": "SUCCESS",
                "payment_amount": 800.00,
            },
        },
    }
    wh_res = await client.post("/api/v1/webhooks/payment", json=wh_payload)
    assert wh_res.status_code == 200
    assert wh_res.json()["status"] == "confirmed"
    assert wh_res.json()["booking_channel"] == "WEB_PORTAL"

    # Duplicate webhook delivery is strictly idempotent
    wh_dup = await client.post("/api/v1/webhooks/payment", json=wh_payload)
    assert wh_dup.status_code == 200
    assert wh_dup.json()["status"] == "already_processed"


@pytest.mark.asyncio
async def test_verify_rejects_mismatched_order_id_and_underpayment(
    client, portal_venue, monkeypatch
):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    pitch_id = str(portal_venue["pitch_5s"].id)

    monkeypatch.setattr(
        cf_module.cashfree_service,
        "create_order",
        AsyncMock(
            return_value={
                "cf_order_id": 555,
                "order_id": "CF_FULL_ORDER_555",
                "payment_session_id": "session_555",
                "payment_link": "https://payments-test.cashfree.com/links/CF_FULL_ORDER_555",
                "order_status": "ACTIVE",
                "environment": "SANDBOX",
            }
        ),
    )

    lock_res = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["18:00"],
            "customer_name": "Safe Player",
            "customer_phone": "9876543210",
            "payment_mode": "FULL",
        },
    )
    assert lock_res.status_code == 201
    lock_id = lock_res.json()["lock_id"]

    # 1) Reject spoofed/mismatched cashfree_order_id
    mismatch_res = await client.post(
        "/api/v1/bookings/verify",
        json={"lock_id": lock_id, "cashfree_order_id": "CF_OTHER_CHEAP_ORDER"},
    )
    assert mismatch_res.status_code == 400
    assert "does not match" in mismatch_res.json()["detail"].lower()

    # 2) Reject underpaid Cashfree order amount
    monkeypatch.setattr(
        cf_module.cashfree_service,
        "get_order",
        AsyncMock(
            return_value={
                "cf_order_id": 555,
                "order_id": "CF_FULL_ORDER_555",
                "order_status": "PAID",
                "order_currency": "INR",
                "order_amount": 100.00,
            }
        ),
    )
    underpay_res = await client.post(
        "/api/v1/bookings/verify",
        json={"lock_id": lock_id, "cashfree_order_id": "CF_FULL_ORDER_555"},
    )
    assert underpay_res.status_code == 400
    assert "less than required" in underpay_res.json()["detail"].lower()

    # 3) Reject non-INR currency
    monkeypatch.setattr(
        cf_module.cashfree_service,
        "get_order",
        AsyncMock(
            return_value={
                "cf_order_id": 555,
                "order_id": "CF_FULL_ORDER_555",
                "order_status": "PAID",
                "order_currency": "USD",
                "order_amount": 1200.00,
            }
        ),
    )
    curr_res = await client.post(
        "/api/v1/bookings/verify",
        json={"lock_id": lock_id, "cashfree_order_id": "CF_FULL_ORDER_555"},
    )
    assert curr_res.status_code == 400
    assert "currency" in curr_res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_webhook_rejects_underpayment_and_non_inr(
    client, portal_venue, monkeypatch
):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    pitch_id = str(portal_venue["pitch_5s"].id)

    monkeypatch.setattr(
        cf_module.cashfree_service,
        "create_order",
        AsyncMock(
            return_value={
                "cf_order_id": 666,
                "order_id": "CF_WH_SEC_666",
                "payment_session_id": "session_666",
                "payment_link": "https://payments-test.cashfree.com/links/CF_WH_SEC_666",
                "order_status": "ACTIVE",
                "environment": "SANDBOX",
            }
        ),
    )

    lock_res = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["19:00"],
            "customer_name": "Webhook Test",
            "customer_phone": "9876543210",
            "payment_mode": "FULL",
        },
    )
    assert lock_res.status_code == 201
    lock_id = lock_res.json()["lock_id"]

    # Underpayment webhook rejected
    under_wh = await client.post(
        "/api/v1/webhooks/payment",
        json={
            "event": "payment.captured",
            "data": {
                "order": {
                    "order_id": "CF_WH_SEC_666",
                    "order_amount": 1.00,
                    "order_currency": "INR",
                    "order_status": "PAID",
                    "order_tags": {"lock_id": lock_id},
                },
                "payment": {
                    "cf_payment_id": "CF_PAY_UNDER_1",
                    "payment_status": "SUCCESS",
                    "payment_amount": 1.00,
                    "payment_currency": "INR",
                },
            },
        },
    )
    assert under_wh.status_code == 400
    assert "underpayment" in under_wh.json()["detail"].lower()

    # Non-INR currency rejected
    usd_wh = await client.post(
        "/api/v1/webhooks/payment",
        json={
            "event": "payment.captured",
            "data": {
                "order": {
                    "order_id": "CF_WH_SEC_666",
                    "order_amount": 1200.00,
                    "order_currency": "USD",
                    "order_status": "PAID",
                    "order_tags": {"lock_id": lock_id},
                },
                "payment": {
                    "cf_payment_id": "CF_PAY_USD_1",
                    "payment_status": "SUCCESS",
                    "payment_amount": 1200.00,
                    "payment_currency": "USD",
                },
            },
        },
    )
    assert usd_wh.status_code == 400
    assert "currency" in usd_wh.json()["detail"].lower()


@pytest.mark.asyncio
async def test_voucher_cannot_be_double_locked_across_concurrent_holds(
    client, portal_venue, monkeypatch
):
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    pitch_id = str(portal_venue["pitch_5s"].id)
    captured_return_urls = []

    async def _fake_create_order(**kwargs):
        captured_return_urls.append(kwargs.get("return_url", ""))
        return {
            "cf_order_id": 777,
            "order_id": kwargs["order_id"],
            "payment_session_id": f"sess_{kwargs['order_id']}",
            "payment_link": f"https://payments-test.cashfree.com/links/{kwargs['order_id']}",
            "order_status": "ACTIVE",
            "environment": "SANDBOX",
        }

    monkeypatch.setattr(cf_module.cashfree_service, "create_order", _fake_create_order)

    # First lock reserves CREDIT90
    r1 = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["16:00"],
            "customer_name": "First Player",
            "customer_phone": "9876543210",
            "payment_mode": "ADVANCE",
            "coupon_code": "CREDIT90",
        },
    )
    assert r1.status_code == 201
    lock_id_1 = r1.json()["lock_id"]
    assert captured_return_urls[0].startswith("https://boxmypitch.in/bookings/")

    # Second lock on a different hour with the SAME voucher is rejected with 409
    r2 = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["17:00"],
            "customer_name": "Second Player",
            "customer_phone": "9876543210",
            "payment_mode": "ADVANCE",
            "coupon_code": "CREDIT90",
        },
    )
    assert r2.status_code == 409
    assert "active checkout hold" in r2.json()["detail"].lower()

    # Releasing first lock frees the voucher for reuse
    rel = await client.delete(f"/api/v1/slots/lock/{lock_id_1}")
    assert rel.status_code == 200

    r3 = await client.post(
        "/api/v1/slots/lock",
        json={
            "court_id": pitch_id,
            "date": tomorrow,
            "start_times": ["17:00"],
            "customer_name": "Second Player",
            "customer_phone": "9876543210",
            "payment_mode": "ADVANCE",
            "coupon_code": "CREDIT90",
        },
    )
    assert r3.status_code == 201


@pytest.mark.asyncio
async def test_webhook_x_signature_enforces_timestamp_replay_protection(
    client, monkeypatch
):
    import hashlib
    import hmac
    import time

    from backend.app.core.config import Settings

    assert Settings.model_fields["CASHFREE_API_VERSION"].default == "2026-01-01"
    assert settings.PORTAL_BASE_URL == "https://boxmypitch.in"

    raw = json.dumps({"event": "payment.captured", "data": {}}).encode("utf-8")
    secret = settings.PAYMENT_GATEWAY_WEBHOOK_SECRET or settings.PAYMENT_WEBHOOK_SECRET
    sig = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()

    # Stale timestamp (> 300s drift) rejected even in test mode when supplied
    stale_ts = str(int(time.time()) - 900)
    res_stale = await client.post(
        "/api/v1/webhooks/payment",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Signature": sig,
            "x-webhook-timestamp": stale_ts,
        },
    )
    assert res_stale.status_code == 401
    assert "expired" in res_stale.json()["detail"].lower()

    # Outside test mode, missing timestamp on X-Signature path is rejected
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    res_missing_ts = await client.post(
        "/api/v1/webhooks/payment",
        content=raw,
        headers={"Content-Type": "application/json", "X-Signature": sig},
    )
    assert res_missing_ts.status_code == 401
    assert "timestamp" in res_missing_ts.json()["detail"].lower()


