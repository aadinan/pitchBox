"""Booking Events Observability, Rollback Isolation, Funnel Analytics & HQ RBAC Tests."""
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.config import DEFAULT_TURF_ID, settings
from backend.app.core.database import get_db
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.booking_event import BookingEvent
from backend.app.models.customer import Customer
from backend.app.models.turf import Turf
from backend.app.services.auth_service import create_access_token
from backend.app.services.event_logger import (
    log_booking_event,
    normalize_booking_ref,
    sanitize_event_payload,
)


def _make_auth_headers(
    role: str, user_id: str = "usr-test", mobile: str = "9000000000"
) -> dict[str, str]:
    token = create_access_token(
        {
            "sub": user_id,
            "mobile": mobile,
            "role": role,
            "name": f"Test {role}",
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_log_booking_event_survives_caller_transaction_rollback(tmp_path):
    """Rollback isolation: FAILED events commit independently even when caller rolls back."""
    db_file = tmp_path / "rollback_isolation.db"
    file_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    file_session_factory = async_sessionmaker(
        bind=file_engine, expire_on_commit=False, class_=AsyncSession
    )

    async with file_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    prev_override = app.dependency_overrides.get(get_db)

    async def _override_file_db():
        async with file_session_factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_file_db
    try:
        async with file_session_factory() as caller_session:
            # Start an uncommitted change on caller session (no flush() so SQLite file lock isn't held)
            uncommitted_cust = Customer(
                id="cust_rollback_check",
                name="Should Rollback",
                subscription_status="TRIAL",
                is_demo=False,
                is_active=True,
            )
            caller_session.add(uncommitted_cust)

            ev_id = await log_booking_event(
                booking_ref="#PB-RB0001",
                channel="WHATSAPP",
                stage="WEBHOOK_FAILED",
                status="FAILED",
                customer_id="cust_rollback_check",
                turf_id=DEFAULT_TURF_ID,
                is_demo=False,
                error_code="WEBHOOK_INVALID_SIGNATURE",
                latency_ms=14,
                payload={"reason": "bad hmac", "x_webhook_signature": "deadbeef"},
            )
            assert ev_id is not None

            # Caller transaction rolls back
            await caller_session.rollback()

        async with file_session_factory() as verify_session:
            # Uncommitted customer must NOT exist
            cust_res = await verify_session.execute(
                select(Customer).where(Customer.id == "cust_rollback_check")
            )
            assert cust_res.scalar_one_or_none() is None

            # BookingEvent MUST still exist
            ev_res = await verify_session.execute(
                select(BookingEvent).where(BookingEvent.booking_ref == "PB-RB0001")
            )
            ev = ev_res.scalar_one_or_none()
            assert ev is not None
            assert ev.stage == "WEBHOOK_FAILED"
            assert ev.status == "FAILED"
            assert ev.error_code == "WEBHOOK_INVALID_SIGNATURE"
            assert ev.latency_ms == 14
            assert ev.payload_json == {"reason": "bad hmac"}
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_db] = prev_override
        else:
            app.dependency_overrides.pop(get_db, None)
        await file_engine.dispose()


def test_sanitize_event_payload_strips_secrets_and_caps_size():
    """Secret stripping removes token/secret/password/signature recursively and caps ~1KB."""
    raw = {
        "waba_token": "EAAG_SECRET_TOKEN",
        "client_secret": "cf_secret_123",
        "owner_password": "hunter2",
        "x_webhook_signature": "sig_abc",
        "safe_amount": 100.0,
        "nested": {
            "access_token": "tok_nested",
            "hmac_signature": "sig_nested",
            "ground_id": "MCGA",
        },
    }
    cleaned = sanitize_event_payload(raw)
    assert cleaned == {
        "safe_amount": 100.0,
        "nested": {"ground_id": "MCGA"},
    }

    oversized = {f"key_{i}": "X" * 200 for i in range(15)}
    capped = sanitize_event_payload(oversized)
    assert capped is not None
    assert capped.get("_truncated") is True
    assert len(json.dumps(capped).encode("utf-8")) <= 1024
    assert normalize_booking_ref(" #pb-42afb4 ") == "PB-42AFB4"


@pytest.mark.asyncio
async def test_webhook_failure_logs_booking_event_on_invalid_signature(
    client: AsyncClient, db_session, monkeypatch
):
    """Invalid Cashfree webhook signature logs WEBHOOK_FAILED even though HTTP 401 is returned."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "CASHFREE_SANDBOX_SECRET_KEY", "cf_sb_secret_xyz")

    body = json.dumps(
        {
            "type": "PAYMENT_LINK_EVENT",
            "data": {
                "link_id": "LINK_FAIL_01",
                "link_status": "PAID",
                "link_notes": {
                    "booking_id": "#PB-FAIL99",
                    "turf_id": str(DEFAULT_TURF_ID),
                    "is_demo": "true",
                },
            },
        }
    ).encode("utf-8")

    import time

    ts = str(int(time.time()))
    resp = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=body,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": "invalid_signature_value",
        },
    )
    assert resp.status_code == 401

    ev_res = await db_session.execute(
        select(BookingEvent).where(BookingEvent.booking_ref == "PB-FAIL99")
    )
    ev = ev_res.scalar_one_or_none()
    assert ev is not None
    assert ev.stage == "WEBHOOK_FAILED"
    assert ev.status == "FAILED"
    assert ev.error_code == "WEBHOOK_INVALID_SIGNATURE"


@pytest.mark.asyncio
async def test_hq_events_rbac_trace_funnel_and_demo_filtering(
    client: AsyncClient, db_session
):
    """Verifies SUPER_ADMIN RBAC, #PB- trace normalization, funnel rates, and is_demo filtering."""
    live_turf_id = uuid.uuid4()
    demo_turf_id = uuid.uuid4()

    db_session.add_all(
        [
            Customer(
                id="cust_live_obs",
                name="Live Obs Co",
                subscription_status="ACTIVE",
                is_demo=False,
                is_active=True,
            ),
            Customer(
                id="cust_demo_obs",
                name="Demo Obs Co",
                subscription_status="TRIAL",
                is_demo=True,
                is_active=True,
            ),
            Turf(
                id=live_turf_id,
                customer_id="cust_live_obs",
                name="Apex Live Turf",
                phone="+919800000011",
                is_demo=False,
            ),
            Turf(
                id=demo_turf_id,
                customer_id="cust_demo_obs",
                name="Sandbox Demo Turf",
                phone="+919800000022",
                is_demo=True,
            ),
        ]
    )
    await db_session.commit()

    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            # Live booking 1: full lifecycle
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE01",
                channel="WHATSAPP",
                stage="SLOT_HELD",
                status="OK",
                latency_ms=15,
                created_at=now - timedelta(minutes=20),
            ),
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE01",
                channel="WHATSAPP",
                stage="PAYMENT_LINK_CREATED",
                status="OK",
                latency_ms=120,
                created_at=now - timedelta(minutes=19),
            ),
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE01",
                channel="WHATSAPP",
                stage="BOOKING_CONFIRMED",
                status="OK",
                latency_ms=42,
                created_at=now - timedelta(minutes=18),
            ),
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE01",
                channel="CRM",
                stage="CHECKED_IN",
                status="OK",
                created_at=now - timedelta(minutes=10),
            ),
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE01",
                channel="CRM",
                stage="SETTLED",
                status="OK",
                created_at=now - timedelta(minutes=5),
            ),
            # Live booking 2: expired + failed link
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE02",
                channel="WHATSAPP",
                stage="SLOT_HELD",
                status="OK",
                created_at=now - timedelta(minutes=15),
            ),
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE02",
                channel="WHATSAPP",
                stage="PAYMENT_LINK_CREATED",
                status="FAILED",
                error_code="CASHFREE_403",
                latency_ms=210,
                created_at=now - timedelta(minutes=14),
            ),
            BookingEvent(
                customer_id="cust_live_obs",
                turf_id=live_turf_id,
                is_demo=False,
                booking_ref="PB-LIVE02",
                channel="WHATSAPP",
                stage="HOLD_EXPIRED",
                status="EXPIRED",
                error_code="HOLD_EXPIRED",
                created_at=now - timedelta(minutes=9),
            ),
            # Demo booking: should be excluded unless include_demo=true
            BookingEvent(
                customer_id="cust_demo_obs",
                turf_id=demo_turf_id,
                is_demo=True,
                booking_ref="PB-DEMO01",
                channel="WHATSAPP",
                stage="SLOT_HELD",
                status="OK",
                created_at=now - timedelta(minutes=8),
            ),
            BookingEvent(
                customer_id="cust_demo_obs",
                turf_id=demo_turf_id,
                is_demo=True,
                booking_ref="PB-DEMO01",
                channel="WHATSAPP",
                stage="WEBHOOK_FAILED",
                status="FAILED",
                error_code="DEMO_FAIL",
                created_at=now - timedelta(minutes=7),
            ),
        ]
    )
    await db_session.commit()

    # 1) RBAC: non-SUPER_ADMIN roles must be rejected with 403
    for role, uid in (
        ("OWNER", "usr-owner-001"),
        ("MANAGER", "usr-manager-002"),
        ("CARETAKER", "usr-caretaker-003"),
    ):
        h = _make_auth_headers(role, uid)
        r_trace = await client.get("/api/v1/hq/events/trace/PB-LIVE01", headers=h)
        r_funnel = await client.get("/api/v1/hq/events/funnel", headers=h)
        r_err = await client.get("/api/v1/hq/events/errors", headers=h)
        assert r_trace.status_code == 403
        assert r_funnel.status_code == 403
        assert r_err.status_code == 403

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as unauth_client:
        assert (await unauth_client.get("/api/v1/hq/events/funnel")).status_code == 401

    sa_headers = _make_auth_headers("SUPER_ADMIN", "usr-superadmin-000")

    # 2) Trace endpoint normalizes #PB-LIVE01 and returns ordered timeline
    trace_resp = await client.get(
        "/api/v1/hq/events/trace/%23pb-live01", headers=sa_headers
    )
    assert trace_resp.status_code == 200, trace_resp.text
    trace_data = trace_resp.json()
    assert trace_data["booking_ref"] == "PB-LIVE01"
    assert [e["stage"] for e in trace_data["events"]] == [
        "SLOT_HELD",
        "PAYMENT_LINK_CREATED",
        "BOOKING_CONFIRMED",
        "CHECKED_IN",
        "SETTLED",
    ]

    # 3) Funnel endpoint excludes demo by default
    funnel_live = await client.get("/api/v1/hq/events/funnel", headers=sa_headers)
    assert funnel_live.status_code == 200, funnel_live.text
    f_live_data = funnel_live.json()
    assert f_live_data["include_demo"] is False
    assert f_live_data["totals"]["slot_held"] == 2
    assert f_live_data["totals"]["booking_confirmed"] == 1
    assert f_live_data["totals"]["hold_to_paid_pct"] == 50.0
    assert f_live_data["totals"]["hold_dropoff_pct"] == 50.0
    assert all(not v["is_demo"] for v in f_live_data["venues"])

    # With include_demo=true, demo turf appears
    funnel_all = await client.get(
        "/api/v1/hq/events/funnel?include_demo=true", headers=sa_headers
    )
    assert funnel_all.status_code == 200
    f_all_data = funnel_all.json()
    assert f_all_data["totals"]["slot_held"] == 3
    assert any(v["is_demo"] for v in f_all_data["venues"])

    # 4) Error feed respects include_demo
    err_live = await client.get("/api/v1/hq/events/errors", headers=sa_headers)
    assert err_live.status_code == 200
    err_live_data = err_live.json()
    assert err_live_data["total_count"] == 1
    assert err_live_data["errors"][0]["error_code"] == "CASHFREE_403"

    err_all = await client.get(
        "/api/v1/hq/events/errors?include_demo=true", headers=sa_headers
    )
    assert err_all.status_code == 200
    assert err_all.json()["total_count"] == 2
