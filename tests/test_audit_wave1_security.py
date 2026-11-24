"""Wave 1 Security & Access-Control Audit Regression Suite.

Covers:
- PB-CRIT-01: Router-wide RBAC (401 unauthenticated / 403 insufficient role),
  flash-fill locking & state guard, and JWT-authenticated WebSockets (1008 close).
- PB-CRIT-07: Production secret validation, unconditional webhook HMAC enforcement
  outside test mode, gated default staff seeding, and removal of 'temp123' fallback.
- PB-HIGH-01: Caretaker ground scope (including FULL_7S), discount & pricing override
  blocks, and settlement floor + PENDING_APPROVAL audit attribution.
- PB-HIGH-02: Maker-checker enforcement for expenses, payment approvals, cash handovers,
  and strict typed StaffUserUpsertRequest schema on /admin/users.
- PB-MED-01 / PB-MED-03: Public /slots PII redaction, HMAC-signed Match Pass URLs &
  phone masking, deletion of last_webhook.json dump, CORS restriction, BASE_URL host
  hardening, and systemd ReadWritePaths.
"""
import copy
import hmac
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

from backend.app.api.v1 import admin as admin_module
from backend.app.api.v1 import caretaker as caretaker_module
from backend.app.api.v1 import payments as payments_module
from backend.app.core.config import Settings, settings, DEFAULT_TURF_ID, DEFAULT_TURF_ID_STR
from backend.app.core.database import get_db
from backend.app.core.security import (
    generate_match_pass_signature,
    mask_phone_number,
    verify_match_pass_signature,
)
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.booking import Booking
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf
from backend.app.services import auth_service
from backend.app.services.auth_service import (
    create_access_token,
    load_staff_records,
    upsert_staff_user,
)


def _make_token(sub: str, mobile: str, role: str, name: str) -> str:
    return create_access_token({"sub": sub, "mobile": mobile, "role": role, "name": name})


@pytest_asyncio.fixture
async def wave1_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolated SQLite DB + isolated staff/data dirs + unauthenticated AsyncClient."""
    # Isolate staff JSON and admin data dir
    staff_file = tmp_path / "staff_users.json"
    monkeypatch.setattr(auth_service, "STAFF_FILE", staff_file)
    monkeypatch.setattr(admin_module, "DATA_DIR", tmp_path)

    # Snapshot payment store & metadata store so tests never leak state
    orig_payments = copy.deepcopy(payments_module._PAYMENT_RECORDS_STORE)
    orig_meta = copy.deepcopy(caretaker_module._BOOKING_EXT_METADATA)

    test_engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(
        bind=test_engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    async def _override_get_db():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    # Ensure seeded dev/test staff exist in isolated tmp staff_users.json
    records = load_staff_records()
    # Add a caretaker restricted strictly to MCGA and a suspended user
    records.append({
        "id": "usr-caretaker-mcga",
        "name": "Kiran (MCGA Only)",
        "mobile": "7777777701",
        "hashed_password": auth_service.hash_password("care1234"),
        "role": "CARETAKER",
        "assigned_grounds": ["MCGA"],
        "permissions": {"canManageBookings": True, "canRecordPayments": True},
        "status": "Active",
        "last_active": "Online",
    })
    records.append({
        "id": "usr-caretaker-ab",
        "name": "Ravi (MCGA+MCGB)",
        "mobile": "7777777702",
        "hashed_password": auth_service.hash_password("care1234"),
        "role": "CARETAKER",
        "assigned_grounds": ["MCGA", "MCGB"],
        "permissions": {"canManageBookings": True, "canRecordPayments": True},
        "status": "Active",
        "last_active": "Online",
    })
    records.append({
        "id": "usr-suspended-001",
        "name": "Suspended Staff",
        "mobile": "7777777799",
        "hashed_password": auth_service.hash_password("susp1234"),
        "role": "CARETAKER",
        "assigned_grounds": ["MCGA"],
        "permissions": {},
        "status": "Suspended",
        "last_active": "Offline",
    })
    auth_service.save_staff_records(records)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as unauth_client:
        yield {
            "client": unauth_client,
            "session_maker": session_maker,
            "tmp_path": tmp_path,
            "owner_token": _make_token("usr-owner-001", "9999999999", "OWNER", "Arjun Nair (Owner)"),
            "manager_token": _make_token("usr-manager-002", "8888888888", "MANAGER", "Salim Mohammed (Manager)"),
            "caretaker_mcga_token": _make_token("usr-caretaker-mcga", "7777777701", "CARETAKER", "Kiran (MCGA Only)"),
            "caretaker_ab_token": _make_token("usr-caretaker-ab", "7777777702", "CARETAKER", "Ravi (MCGA+MCGB)"),
            "suspended_token": _make_token("usr-suspended-001", "7777777799", "CARETAKER", "Suspended Staff"),
        }

    app.dependency_overrides.pop(get_db, None)
    await test_engine.dispose()
    payments_module._PAYMENT_RECORDS_STORE[:] = orig_payments
    caretaker_module._BOOKING_EXT_METADATA.clear()
    caretaker_module._BOOKING_EXT_METADATA.update(orig_meta)


# ============================================================================
# 1. PB-CRIT-01: Router-Wide RBAC (401 Unauthenticated on all newly protected routes)
# ============================================================================

@pytest.mark.asyncio
async def test_unauthenticated_401_on_all_newly_protected_routes(wave1_env):
    """Unauthenticated AsyncClient must receive 401 on all 12 newly protected routes."""
    client: AsyncClient = wave1_env["client"]
    turf_id = str(uuid.uuid4())
    slot_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    protected_calls = [
        ("GET", f"/api/v1/admin/ledger-summary?turf_id={turf_id}", None),
        ("GET", f"/api/v1/admin/financial-snapshot?turf_id={turf_id}", None),
        ("GET", f"/api/v1/admin/cash-handovers?turf_id={turf_id}", None),
        (
            "POST",
            "/api/v1/admin/shift-close",
            {
                "turf_id": turf_id,
                "caretaker_name": "Ramesh",
                "shift_start": (now - timedelta(hours=8)).isoformat(),
                "shift_end": now.isoformat(),
                "expected_cash": 1000.0,
                "actual_cash_counted": 1000.0,
            },
        ),
        (
            "POST",
            "/api/v1/admin/flash-fill",
            {"turf_id": turf_id, "slot_id": slot_id, "discount_rate": 600.0},
        ),
        ("GET", f"/api/v1/admin/reports?turf_id={turf_id}", None),
        (
            "POST",
            "/api/v1/payments/order",
            {"slot_id": slot_id, "payment_type": "advance", "hours": 1},
        ),
        ("GET", f"/api/v1/payments/turf/{turf_id}/balance", None),
        ("GET", "/api/v1/payments/records", None),
        ("GET", "/api/v1/payments/daily-register", None),
        (
            "POST",
            "/api/v1/crm/live-ping",
            {"slot_id": slot_id, "turf_id": turf_id, "mode": "CASH"},
        ),
        ("GET", f"/api/v1/crm/slots?turf_id={turf_id}", None),
    ]

    for method, url, body in protected_calls:
        resp = await client.request(method, url, json=body)
        assert resp.status_code == 401, f"Expected 401 for {method} {url}, got {resp.status_code}: {resp.text}"


@pytest.mark.asyncio
async def test_caretaker_blocked_from_admin_and_payment_ledger_routes(wave1_env):
    """CARETAKER must get 403 on OWNER/MANAGER router-protected admin and payments routes."""
    client: AsyncClient = wave1_env["client"]
    ct_headers = {"Authorization": f"Bearer {wave1_env['caretaker_mcga_token']}"}
    turf_id = str(uuid.uuid4())
    slot_id = str(uuid.uuid4())

    for method, url, body in [
        ("GET", f"/api/v1/admin/ledger-summary?turf_id={turf_id}", None),
        ("GET", f"/api/v1/admin/financial-snapshot?turf_id={turf_id}", None),
        ("POST", "/api/v1/admin/flash-fill", {"turf_id": turf_id, "slot_id": slot_id, "discount_rate": 500.0}),
        ("GET", "/api/v1/payments/records", None),
        ("GET", "/api/v1/payments/daily-register", None),
        ("GET", f"/api/v1/payments/turf/{turf_id}/balance", None),
    ]:
        resp = await client.request(method, url, json=body, headers=ct_headers)
        assert resp.status_code == 403, f"Expected 403 for CARETAKER on {method} {url}, got {resp.status_code}"


@pytest.mark.asyncio
async def test_flash_fill_locks_slot_and_rejects_booked_slots(wave1_env):
    """POST /api/v1/admin/flash-fill rejects BOOKED slots with 409 and allows FORFEITED/AVAILABLE."""
    client: AsyncClient = wave1_env["client"]
    owner_headers = {"Authorization": f"Bearer {wave1_env['owner_token']}"}
    session_maker = wave1_env["session_maker"]

    async with session_maker() as session:
        turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Flash Arena", phone="+919876543210")
        session.add(turf)
        await session.flush()
        pitch = Pitch(turf_id=turf.id, name="MCGA", sport="football", pitch_type="7s")
        session.add(pitch)
        await session.flush()
        now = datetime.now(timezone.utc) + timedelta(hours=3)
        booked_slot = Slot(
            turf_id=turf.id,
            pitch_id=pitch.id,
            start_time=now,
            end_time=now + timedelta(hours=1),
            status="BOOKED",
            price=1200.0,
        )
        forfeited_slot = Slot(
            turf_id=turf.id,
            pitch_id=pitch.id,
            start_time=now + timedelta(hours=2),
            end_time=now + timedelta(hours=3),
            status="FORFEITED",
            price=1200.0,
        )
        session.add_all([booked_slot, forfeited_slot])
        await session.commit()
        turf_id = str(turf.id)
        booked_id = str(booked_slot.id)
        forfeited_id = str(forfeited_slot.id)

    r_booked = await client.post(
        "/api/v1/admin/flash-fill",
        json={"turf_id": turf_id, "slot_id": booked_id, "discount_rate": 600.0},
        headers=owner_headers,
    )
    assert r_booked.status_code == 409

    r_forfeited = await client.post(
        "/api/v1/admin/flash-fill",
        json={"turf_id": turf_id, "slot_id": forfeited_id, "discount_rate": 650.0},
        headers=owner_headers,
    )
    assert r_forfeited.status_code == 200
    assert r_forfeited.json()["discount_rate"] == 650.0


def test_websocket_auth_rejects_invalid_and_accepts_active_staff(wave1_env):
    """WS /api/v1/crm/ws/{turf_id} closes with 1008 when unauthenticated/invalid/suspended, accepts valid JWT."""
    turf_id = DEFAULT_TURF_ID_STR
    tc = TestClient(app)

    # Missing token -> 1008
    with pytest.raises(WebSocketDisconnect) as exc_missing:
        with tc.websocket_connect(f"/api/v1/crm/ws/{turf_id}") as ws:
            ws.receive_text()
    assert exc_missing.value.code == 1008

    # Invalid token -> 1008
    with pytest.raises(WebSocketDisconnect) as exc_bad:
        with tc.websocket_connect(f"/api/v1/crm/ws/{turf_id}?token=not.a.valid.jwt") as ws:
            ws.receive_text()
    assert exc_bad.value.code == 1008

    # Suspended staff token -> 1008
    with pytest.raises(WebSocketDisconnect) as exc_susp:
        with tc.websocket_connect(f"/api/v1/crm/ws/{turf_id}?token={wave1_env['suspended_token']}") as ws:
            ws.receive_text()
    assert exc_susp.value.code == 1008

    # Valid active staff token -> accepts and answers ping/pong
    with tc.websocket_connect(f"/api/v1/crm/ws/{turf_id}?token={wave1_env['caretaker_mcga_token']}") as ws:
        ws.send_text("ping")
        assert ws.receive_text() == "pong"


# ============================================================================
# 2. PB-CRIT-07: Production Secret Validation, Webhook HMAC & Staff Seeding
# ============================================================================

def test_production_rejects_default_or_weak_secrets():
    """Settings validator raises ValueError for weak/default secrets in non-dev/test environments."""
    strong_jwt = "a" * 40
    strong_pay = "b" * 32
    strong_meta = "meta_prod_secret_999"

    # Default JWT_SECRET rejected in production (omitted -> default)
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            PAYMENT_GATEWAY_WEBHOOK_SECRET=strong_pay,
            META_APP_SECRET=strong_meta,
        )

    # Weak/short JWT_SECRET rejected in production
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET="short_weak_secret",
            PAYMENT_GATEWAY_WEBHOOK_SECRET=strong_pay,
            META_APP_SECRET=strong_meta,
        )

    # Default PAYMENT_GATEWAY_WEBHOOK_SECRET rejected in staging/production
    with pytest.raises(ValueError, match="PAYMENT_GATEWAY_WEBHOOK_SECRET"):
        Settings(
            _env_file=None,
            ENVIRONMENT="staging",
            JWT_SECRET=strong_jwt,
            META_APP_SECRET=strong_meta,
        )

    # Empty META_APP_SECRET rejected in production
    with pytest.raises(ValueError, match="META_APP_SECRET"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET=strong_jwt,
            PAYMENT_GATEWAY_WEBHOOK_SECRET=strong_pay,
            META_APP_SECRET="",
        )

    # Wildcard CORS rejected in production
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            JWT_SECRET=strong_jwt,
            PAYMENT_GATEWAY_WEBHOOK_SECRET=strong_pay,
            META_APP_SECRET=strong_meta,
            CORS_ORIGINS=["*"],
        )

    # Strong production secrets succeed
    ok = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        JWT_SECRET=strong_jwt,
        PAYMENT_GATEWAY_WEBHOOK_SECRET=strong_pay,
        META_APP_SECRET=strong_meta,
        CORS_ORIGINS=["https://app.pitchbox.in"],
    )
    assert ok.ENVIRONMENT == "production"


@pytest.mark.asyncio
async def test_webhooks_enforce_hmac_in_development_environment(wave1_env, monkeypatch):
    """Both WhatsApp and Payment webhooks enforce HMAC signatures in development (only bypassed in test)."""
    client: AsyncClient = wave1_env["client"]
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "META_APP_SECRET", "dev_meta_secret_123456")
    monkeypatch.setattr(settings, "PAYMENT_GATEWAY_WEBHOOK_SECRET", "dev_pay_secret_123456")

    r_wa = await client.post("/api/v1/whatsapp", json={"object": "whatsapp_business_account", "entry": []})
    assert r_wa.status_code == 403

    r_pay = await client.post("/api/v1/payments/webhook", json={"event_id": "evt_1", "slot_id": str(uuid.uuid4())})
    assert r_pay.status_code == 403


def test_staff_seeding_gated_in_production_and_no_temp123_fallback(tmp_path: Path, monkeypatch):
    """_DEFAULT_STAFF is not seeded in production and upsert_staff_user rejects missing password."""
    prod_staff_file = tmp_path / "prod_staff.json"
    monkeypatch.setattr(auth_service, "STAFF_FILE", prod_staff_file)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    assert load_staff_records() == []
    assert not prod_staff_file.exists()

    # Creating a new user without password must fail (no 'temp123' fallback)
    with pytest.raises(ValueError, match="Password is required"):
        upsert_staff_user({
            "name": "NoPass User",
            "mobile": "9111111111",
            "role": "CARETAKER",
        })

    # Direct hashed_password overwrite must be rejected
    with pytest.raises(ValueError, match="hashed_password"):
        upsert_staff_user({
            "name": "Injected User",
            "mobile": "9111111112",
            "role": "OWNER",
            "hashed_password": "$2b$12$fakehashvalue",
        })


# ============================================================================
# 3. PB-HIGH-01: Caretaker Ground Scope, Discounts, Price Override & Settlement Floor
# ============================================================================

@pytest.mark.asyncio
async def test_caretaker_ground_scope_discount_and_price_override_guards(wave1_env):
    """CARETAKER gets 403 on unassigned ground, FULL_7S without both halves, discount > 0, and price override."""
    client: AsyncClient = wave1_env["client"]
    ct_mcga_headers = {"Authorization": f"Bearer {wave1_env['caretaker_mcga_token']}"}
    ct_ab_headers = {"Authorization": f"Bearer {wave1_env['caretaker_ab_token']}"}
    turf_id = DEFAULT_TURF_ID_STR
    start_dt = datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc)  # daytime -> day_rate
    end_dt = start_dt + timedelta(hours=1)

    base_payload = {
        "turf_id": turf_id,
        "ground_id": "MCGA",
        "customer_name": "Squad Alpha",
        "customer_phone": "+919876543210",
        "start_time": start_dt.isoformat(),
        "end_time": end_dt.isoformat(),
        "discount": 0.0,
        "advance_paid": 100.0,
    }

    # Unassigned ground MCGC -> 403
    r_unassigned = await client.post(
        "/api/v1/crm/bookings",
        json={**base_payload, "ground_id": "MCGC"},
        headers=ct_mcga_headers,
    )
    assert r_unassigned.status_code == 403

    # FULL_7S when caretaker only has MCGA -> 403
    r_full7_denied = await client.post(
        "/api/v1/crm/bookings",
        json={**base_payload, "ground_id": "FULL_7S"},
        headers=ct_mcga_headers,
    )
    assert r_full7_denied.status_code == 403

    # FULL_7S when caretaker has both MCGA and MCGB -> 201
    r_full7_ok = await client.post(
        "/api/v1/crm/bookings",
        json={**base_payload, "ground_id": "FULL_7S"},
        headers=ct_ab_headers,
    )
    assert r_full7_ok.status_code == 201

    # Discount > 0 -> 403
    r_discount = await client.post(
        "/api/v1/crm/bookings",
        json={**base_payload, "discount": 150.0},
        headers=ct_mcga_headers,
    )
    assert r_discount.status_code == 403

    # Price override -> 403
    r_price = await client.post(
        "/api/v1/crm/bookings",
        json={**base_payload, "price_per_hour": 10.0},
        headers=ct_mcga_headers,
    )
    assert r_price.status_code == 403


@pytest.mark.asyncio
async def test_caretaker_settlement_floor_and_pending_approval_payment_entry(wave1_env):
    """CARETAKER cannot settle below balance_due on /pay, /settle, /settle-offline; valid settlement logs PENDING_APPROVAL."""
    client: AsyncClient = wave1_env["client"]
    ct_headers = {"Authorization": f"Bearer {wave1_env['caretaker_mcga_token']}"}
    session_maker = wave1_env["session_maker"]

    async def _seed_booking(ref: str, ground_code: str = "MCGA", balance_due: float = 1100.0):
        async with session_maker() as session:
            turf = await session.get(Turf, DEFAULT_TURF_ID)
            if not turf:
                turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Settle Arena", phone="+919876543210")
                session.add(turf)
                await session.flush()
            pitch_uuid = caretaker_module.coerce_uuid(f"{turf.id}-{ground_code}")
            pitch = await session.get(Pitch, pitch_uuid)
            if not pitch:
                pitch = Pitch(id=pitch_uuid, turf_id=turf.id, name=ground_code, sport="football", pitch_type="7s")
                session.add(pitch)
                await session.flush()
            st = datetime.now(timezone.utc) + timedelta(hours=1)
            slot = Slot(
                turf_id=turf.id,
                pitch_id=pitch.id,
                start_time=st,
                end_time=st + timedelta(hours=1),
                status="BOOKED",
                price=1200.0,
            )
            session.add(slot)
            await session.flush()
            booking = Booking(
                booking_ref=ref,
                turf_id=turf.id,
                pitch_id=pitch.id,
                slot_id=slot.id,
                customer_phone="+919876543210",
                customer_name="Captain Vikram",
                advance_paid=100.0,
                balance_due=balance_due,
                payment_mode="UPI_ADVANCE",
                checkin_status="ON_GROUND",
            )
            session.add(booking)
            await session.commit()
            return str(turf.id), str(booking.id)

    turf1, b1 = await _seed_booking("#STL101", "MCGA", 1100.0)
    turf2, b2 = await _seed_booking("#STL102", "MCGA", 1100.0)
    turf3, b3 = await _seed_booking("#STL103", "MCGA", 1100.0)

    # Under-settlement blocked on all three endpoints
    r_pay_low = await client.post(
        f"/api/v1/crm/bookings/{b1}/pay",
        json={"payment_mode": "CASH", "settled_amount": 500.0},
        headers=ct_headers,
    )
    assert r_pay_low.status_code == 403

    r_settle_low = await client.post(
        "/api/v1/crm/settle",
        json={"booking_id": b2, "payment_mode": "CASH", "settled_amount": 100.0},
        headers=ct_headers,
    )
    assert r_settle_low.status_code == 403

    r_off_low = await client.post(
        "/api/v1/crm/settle-offline",
        json={
            "turf_id": turf3,
            "settlements": [{
                "booking_id": b3,
                "payment_mode": "CASH",
                "settled_amount": 200.0,
                "local_timestamp": datetime.now(timezone.utc).isoformat(),
                "swipe_token": "SWP-LOW",
            }],
        },
        headers=ct_headers,
    )
    assert r_off_low.status_code == 403

    # Full settlement succeeds and writes a PENDING_APPROVAL record attributed to current_user.id
    r_pay_ok = await client.post(
        f"/api/v1/crm/bookings/{b1}/pay",
        json={"payment_mode": "CASH", "settled_amount": 1100.0},
        headers=ct_headers,
    )
    assert r_pay_ok.status_code == 200
    body = r_pay_ok.json()
    assert body["approval_status"] == "PENDING_APPROVAL"
    rec = next(p for p in payments_module._PAYMENT_RECORDS_STORE if p["payment_id"] == body["payment_id"])
    assert rec["recorded_by_id"] == "usr-caretaker-mcga"
    assert rec["approval_status"] == "PENDING_APPROVAL"


# ============================================================================
# 4. PB-HIGH-02: Maker-Checker & Strict Typed Staff Schema
# ============================================================================

@pytest.mark.asyncio
async def test_maker_checker_expenses_and_payment_approvals(wave1_env):
    """Manager expenses default to PENDING with derived recorded_by_id; Manager cannot self-approve expenses or payments."""
    client: AsyncClient = wave1_env["client"]
    mgr_headers = {"Authorization": f"Bearer {wave1_env['manager_token']}"}
    owner_headers = {"Authorization": f"Bearer {wave1_env['owner_token']}"}
    turf_id = DEFAULT_TURF_ID_STR

    # 1. Manager logs expense trying to spoof recorded_by and pre-approve it
    r_exp = await client.post(
        "/api/v1/admin/expenses",
        json={
            "turf_id": turf_id,
            "category": "MAINTENANCE",
            "amount": 1500.0,
            "description": "Goal net repair",
            "expense_date": "2026-11-20",
            "recorded_by": "Spoofed Name",
            "approval_status": "APPROVED",
        },
        headers=mgr_headers,
    )
    assert r_exp.status_code == 201
    exp = r_exp.json()
    assert exp["recorded_by"] == "Salim Mohammed (Manager)"
    assert exp["recorded_by_id"] == "usr-manager-002"
    assert exp["approval_status"] == "PENDING"

    # Manager cannot self-approve their own expense -> 403
    r_self_exp = await client.patch(
        f"/api/v1/admin/expenses/{exp['expense_id']}/status",
        json={"turf_id": turf_id, "approval_status": "APPROVED"},
        headers=mgr_headers,
    )
    assert r_self_exp.status_code == 403

    # Owner CAN approve the manager's expense -> 200
    r_owner_exp = await client.patch(
        f"/api/v1/admin/expenses/{exp['expense_id']}/status",
        json={"turf_id": turf_id, "approval_status": "APPROVED"},
        headers=owner_headers,
    )
    assert r_owner_exp.status_code == 200
    assert r_owner_exp.json()["approval_status"] == "APPROVED"

    # 2. Manager records an offline payment, then attempts self-approval -> 403
    r_pay = await client.post(
        "/api/v1/payments/offline",
        json={
            "booking_ref": "TB-SELF1",
            "customer_name": "Test Captain",
            "ground_id": "MCGA",
            "amount": 900.0,
            "payment_mode": "CASH",
            "collected_by": "Spoofed Collector",
        },
        headers=mgr_headers,
    )
    assert r_pay.status_code == 201
    pay_data = r_pay.json()["record"]
    assert pay_data["collected_by"] == "Salim Mohammed (Manager)"
    assert pay_data["recorded_by_id"] == "usr-manager-002"

    r_self_pay = await client.patch(
        f"/api/v1/payments/records/{pay_data['payment_id']}/approval",
        json={"approval_status": "APPROVED"},
        headers=mgr_headers,
    )
    assert r_self_pay.status_code == 403

    r_owner_pay = await client.patch(
        f"/api/v1/payments/records/{pay_data['payment_id']}/approval",
        json={"approval_status": "APPROVED"},
        headers=owner_headers,
    )
    assert r_owner_pay.status_code == 200
    assert r_owner_pay.json()["record"]["approval_status"] == "APPROVED"


@pytest.mark.asyncio
async def test_cash_handover_derives_from_staff_and_approve_alias_passes_user(wave1_env):
    """POST /admin/cash-handovers derives from_staff from current_user; approve alias passes _user=current_user."""
    client: AsyncClient = wave1_env["client"]
    ct_headers = {"Authorization": f"Bearer {wave1_env['caretaker_mcga_token']}"}
    owner_headers = {"Authorization": f"Bearer {wave1_env['owner_token']}"}
    turf_id = DEFAULT_TURF_ID_STR

    r_create = await client.post(
        "/api/v1/admin/cash-handovers",
        json={
            "turf_id": turf_id,
            "from_staff": "Someone Else",
            "to_recipient": "Arjun Nair (Owner)",
            "amount": 2500.0,
            "notes": "Evening drawer drop",
        },
        headers=ct_headers,
    )
    assert r_create.status_code == 201
    handover = r_create.json()["handovers"][0]
    assert handover["from_staff"] == "Kiran (MCGA Only)"

    r_approve = await client.post(
        f"/api/v1/admin/handovers/{handover['handover_id']}/approve",
        json={"turf_id": turf_id},
        headers=owner_headers,
    )
    assert r_approve.status_code == 200
    approved = next(h for h in r_approve.json()["handovers"] if h["handover_id"] == handover["handover_id"])
    assert approved["status"] == "APPROVED"
    assert approved["acted_by"] == "Arjun Nair (Owner)"


@pytest.mark.asyncio
async def test_admin_users_rejects_hashed_password_and_invalid_role(wave1_env):
    """POST /api/v1/admin/users enforces strict StaffUserUpsertRequest Pydantic schema."""
    client: AsyncClient = wave1_env["client"]
    owner_headers = {"Authorization": f"Bearer {wave1_env['owner_token']}"}

    # Extra field hashed_password rejected with 422
    r_hash = await client.post(
        "/api/v1/admin/users",
        json={
            "name": "Evil Admin",
            "mobile": "9000000001",
            "role": "OWNER",
            "hashed_password": "$2b$12$hacked",
        },
        headers=owner_headers,
    )
    assert r_hash.status_code == 422

    # Invalid role rejected with 422
    r_role = await client.post(
        "/api/v1/admin/users",
        json={
            "name": "Super Hacker",
            "mobile": "9000000002",
            "role": "SUPER_GOD_ADMIN",
            "password": "validpassword123",
        },
        headers=owner_headers,
    )
    assert r_role.status_code == 422

    # Missing password on new user rejected with 422 (no 'temp123' fallback)
    r_nopass = await client.post(
        "/api/v1/admin/users",
        json={
            "name": "NoPass Caretaker",
            "mobile": "9000000003",
            "role": "CARETAKER",
        },
        headers=owner_headers,
    )
    assert r_nopass.status_code == 422


# ============================================================================
# 5. PB-MED-01 & PB-MED-03: PII Redaction, Match Pass HMAC, CORS, Host Header & Systemd
# ============================================================================

@pytest.mark.asyncio
async def test_public_slots_redacts_pii_when_unauthenticated(wave1_env):
    """Unauthenticated GET /api/v1/slots redacts customer_name and booking_ref; authenticated sees them."""
    client: AsyncClient = wave1_env["client"]
    owner_headers = {"Authorization": f"Bearer {wave1_env['owner_token']}"}
    turf_id = DEFAULT_TURF_ID
    start_dt = datetime(2026, 11, 26, 19, 0, tzinfo=timezone.utc)
    end_dt = start_dt + timedelta(hours=1)

    caretaker_module._BOOKING_EXT_METADATA[str(uuid.uuid4())] = {
        "turf_id": str(turf_id),
        "ground_id": "MCGA",
        "customer_name": "Confidential Captain",
        "booking_ref": "#SECRET99",
        "start_time": start_dt,
        "end_time": end_dt,
        "status": "Confirmed",
    }

    r_public = await client.get(f"/api/v1/slots/{turf_id}?ground_id=MCGA&date=2026-11-26")
    assert r_public.status_code == 200
    for slot_item in r_public.json():
        assert "customer_name" not in slot_item
        assert "booking_ref" not in slot_item

    r_authed = await client.get(
        f"/api/v1/slots/{turf_id}?ground_id=MCGA&date=2026-11-26",
        headers=owner_headers,
    )
    assert r_authed.status_code == 200
    matched = [s for s in r_authed.json() if s.get("booking_ref") == "#SECRET99"]
    assert len(matched) == 1
    assert matched[0]["customer_name"] == "Confidential Captain"


@pytest.mark.asyncio
async def test_match_pass_requires_hmac_sig_and_masks_phone(wave1_env):
    """GET /api/v1/schedule/match-pass/{ref} enforces HMAC ?sig= and masks phone numbers."""
    client: AsyncClient = wave1_env["client"]
    session_maker = wave1_env["session_maker"]

    # Seed PB-9001 booking so DB lookup succeeds
    async with session_maker() as session:
        t_id = uuid.uuid4()
        turf = Turf(id=t_id, name="GreenPlay Sports Arena", phone="+919876543210")
        session.add(turf)
        await session.flush()
        pitch = Pitch(id=uuid.uuid4(), turf_id=t_id, name="MCGA", sport="football", pitch_type="7s")
        session.add(pitch)
        await session.flush()
        slot = Slot(
            id=uuid.uuid4(),
            turf_id=t_id,
            pitch_id=pitch.id,
            start_time=datetime(2026, 11, 25, 14, 30, tzinfo=timezone.utc),
            end_time=datetime(2026, 11, 25, 15, 30, tzinfo=timezone.utc),
            price=1000.0,
            status="BOOKED",
        )
        session.add(slot)
        await session.flush()
        booking = Booking(
            id=uuid.uuid4(),
            turf_id=t_id,
            pitch_id=pitch.id,
            slot_id=slot.id,
            booking_ref="PB-9001",
            customer_name="Squad Alpha",
            customer_phone="+919876543210",
            advance_paid=100.0,
            balance_due=900.0,
            checkin_status="CONFIRMED",
        )
        session.add(booking)
        await session.commit()

    # Phone masking unit check
    assert mask_phone_number("+919876543210") == "+91 ******3210"
    assert mask_phone_number("919876543210") == "+91 ******3210"
    assert mask_phone_number("9876543210") == "+91 ******3210"

    # Missing or invalid sig -> 403
    r_missing = await client.get("/api/v1/schedule/match-pass/PB-9001")
    assert r_missing.status_code == 403

    r_bad = await client.get("/api/v1/schedule/match-pass/PB-9001?sig=bad_signature")
    assert r_bad.status_code == 403

    # Valid sig -> 200 PNG
    sig = generate_match_pass_signature("PB-9001", settings.JWT_SECRET)
    assert verify_match_pass_signature("PB-9001", sig, settings.JWT_SECRET) is True
    r_ok = await client.get(f"/api/v1/schedule/match-pass/PB-9001?sig={sig}")
    assert r_ok.status_code == 200
    assert r_ok.headers["content-type"] == "image/png"
    assert r_ok.content[:8] == b"\x89PNG\r\n\x1a\n"

    # Unknown booking -> 404
    unknown_sig = generate_match_pass_signature("UNKNOWN-99", settings.SECRET_KEY)
    r_unknown = await client.get(f"/api/v1/schedule/match-pass/UNKNOWN-99?sig={unknown_sig}")
    assert r_unknown.status_code == 404

    # Query parameter tampering (paid=0, due=0, total=0) is completely ignored
    tampered_url = f"/api/v1/schedule/match-pass/PB-9001?sig={sig}&paid=0&due=0&total=0"
    r_tampered = await client.get(tampered_url)
    assert r_tampered.status_code == 200
    assert r_tampered.headers["content-type"] == "image/png"


@pytest.mark.asyncio
async def test_whatsapp_no_disk_dump_and_host_header_hardening(wave1_env, monkeypatch):
    """WhatsApp webhook must not write last_webhook.json and must use settings.BASE_URL over Host headers."""
    client: AsyncClient = wave1_env["client"]
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "BASE_URL", "https://trusted.pitchbox.in/")

    dump_path = Path("last_webhook.json")
    if dump_path.exists():
        dump_path.unlink()

    captured_base_urls = []

    async def _fake_dispatch(payload, base_url=None):
        captured_base_urls.append(base_url)

    from backend.app.api.v1 import whatsapp as wa_module
    monkeypatch.setattr(wa_module, "dispatch_whatsapp_event", _fake_dispatch)

    resp = await client.post(
        "/api/v1/whatsapp",
        json={"object": "whatsapp_business_account", "entry": []},
        headers={
            "Host": "evil.attacker.com",
            "X-Forwarded-Host": "phishing.attacker.com",
            "X-Forwarded-Proto": "http",
        },
    )
    assert resp.status_code == 200
    assert not dump_path.exists()
    assert captured_base_urls == ["https://trusted.pitchbox.in"]


def test_cors_restricted_and_systemd_readwritepaths():
    """CORSMiddleware must not allow '*' and deploy/pitchbox-api.service must include /opt/pitchbox/data."""
    from fastapi.middleware.cors import CORSMiddleware

    cors_mw = [m for m in app.user_middleware if m.cls is CORSMiddleware]
    assert len(cors_mw) == 1
    allow_origins = cors_mw[0].kwargs.get("allow_origins", [])
    assert "*" not in allow_origins
    assert allow_origins == settings.CORS_ORIGINS

    unit_text = Path("deploy/pitchbox-api.service").read_text(encoding="utf-8")
    assert "ReadWritePaths=" in unit_text
    assert "/opt/pitchbox/data" in unit_text
