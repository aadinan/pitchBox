"""PitchBox Phase 1B Multi-Number WhatsApp Routing, Uncapped Fee,
Cashfree Sandbox/Live Easy Split Isolation & HQ Integrations Test Suite.

Follows the async SQLite + FastAPI TestClient architecture established in
tests/test_phase1a_multi_tenant.py and covers:
1. Multi-number WhatsApp routing (Venue A vs Venue B vs Demo Tenant,
   session/inventory isolation, custom venue hourly rates, decrypted WABA
   tokens, suspended/paused venue guard, unregistered prod phone_number_id).
2. Uncapped ₹20/hr platform fee (>200 hrs / >₹4,000 fee across
   admin/ledger-summary, admin/partner-profit, and hq/revenue-summary).
3. Cashfree Sandbox vs Live Easy Split isolation (payment link endpoint,
   credentials, order_splits enforcement, and authoritative DB Turf.is_demo
   webhook HMAC verification + EASY_SPLIT_SCHEDULED ledger settlement).
4. HQ integration settings (SUPER_ADMIN RBAC, Fernet encryption,
   waba_token_configured flag, zero token leakage, unique phone_number_id).
"""
import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.api.v1 import admin as admin_module
from backend.app.api.v1 import caretaker as caretaker_module
from backend.app.api.v1 import payments as payments_module
from backend.app.api.v1 import whatsapp as whatsapp_module
from backend.app.core.config import DEFAULT_TURF_ID, settings
from backend.app.core.database import get_db
from backend.app.core.security import decrypt_waba_token, encrypt_waba_token
from backend.app.main import app
from backend.app.models.base import Base, CheckinStatus, SlotStatus
from backend.app.models.booking import Booking
from backend.app.models.customer import Customer
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf
from backend.app.services import auth_service
from backend.app.services.auth_service import create_access_token
from backend.app.services.cashfree_service import (
    CASHFREE_LIVE_BASE_URL,
    CASHFREE_SANDBOX_BASE_URL,
    CashfreeService,
    cashfree_service,
)
from backend.app.services.whatsapp_deck import GROUND_CATALOG

DEFAULT_CUSTOMER_ID: str = "cust_demo_001"
TEST_DATABASE_URL = "sqlite+aiosqlite://"


# ==========================================
# Fixtures & Helpers
# ==========================================


@pytest.fixture(autouse=True)
def isolated_runtime_state(tmp_path, monkeypatch):
    """Isolates filesystem stores and in-memory singletons per test function."""
    temp_staff_file = tmp_path / "staff_users.json"
    monkeypatch.setattr(auth_service, "DATA_DIR", tmp_path)
    monkeypatch.setattr(auth_service, "STAFF_FILE", temp_staff_file)
    monkeypatch.setattr(auth_service, "_STAFF_CACHE", None)
    monkeypatch.setattr(auth_service, "_STAFF_CACHE_MTIME", 0.0)
    monkeypatch.setattr(admin_module, "DATA_DIR", tmp_path)

    whatsapp_module.SESSION_STORE.clear()
    whatsapp_module.INVENTORY_MANAGER._locks.clear()
    whatsapp_module.BOOKING_ENGINE._venue_inventories.clear()
    whatsapp_module._PROCESSED_MSG_IDS.clear()
    whatsapp_module._SENDER_LOCKS.clear()
    caretaker_module._BOOKING_EXT_METADATA.clear()
    payments_module._PAYMENT_RECORDS_STORE.clear()
    payments_module._DAILY_REGISTER_OUTFLOWS.clear()

    yield tmp_path

    whatsapp_module.SESSION_STORE.clear()
    whatsapp_module.INVENTORY_MANAGER._locks.clear()
    whatsapp_module.BOOKING_ENGINE._venue_inventories.clear()
    whatsapp_module._PROCESSED_MSG_IDS.clear()
    whatsapp_module._SENDER_LOCKS.clear()
    caretaker_module._BOOKING_EXT_METADATA.clear()
    payments_module._PAYMENT_RECORDS_STORE.clear()
    payments_module._DAILY_REGISTER_OUTFLOWS.clear()
    monkeypatch.setattr(auth_service, "_STAFF_CACHE", None)
    monkeypatch.setattr(auth_service, "_STAFF_CACHE_MTIME", 0.0)


@pytest_asyncio.fixture(scope="function")
async def db_session():
    """Creates a clean in-memory SQLite DB seeded with the Demo customer, turf, and balance."""
    test_engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=test_engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
    async with session_factory() as session:
        demo_customer = Customer(
            id=DEFAULT_CUSTOMER_ID,
            name="Greenfield Demo Sports Arena",
            subscription_status="ACTIVE",
            owner_user_id="usr-owner-001",
            is_demo=True,
            is_active=True,
        )
        session.add(demo_customer)
        await session.flush()

        demo_turf = Turf(
            id=DEFAULT_TURF_ID,
            customer_id=DEFAULT_CUSTOMER_ID,
            name="Greenfield Demo Turf",
            phone="+919999999999",
            hourly_rate_standard=800.00,
            hourly_rate_prime=1200.00,
            is_demo=True,
        )
        session.add(demo_turf)
        await session.flush()

        demo_pitch = Pitch(
            id=uuid.uuid4(),
            customer_id=DEFAULT_CUSTOMER_ID,
            turf_id=DEFAULT_TURF_ID,
            name="5s Pitch A",
            sport="cricket_football",
            pitch_type="5s",
        )
        session.add(demo_pitch)

        demo_balance = TurfBalance(
            turf_id=DEFAULT_TURF_ID,
            customer_id=DEFAULT_CUSTOMER_ID,
            balance=Decimal("0.00"),
            platform_dues=Decimal("0.00"),
            platform_revenue=Decimal("0.00"),
        )
        session.add(demo_balance)
        await session.commit()

        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession):
    """Yields an AsyncClient bound to the FastAPI app with overridden test db_session."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_db, None)


def make_auth_headers(
    role: str = "SUPER_ADMIN",
    customer_id: str | None = "cust_hq_000",
    turf_id: str | None = None,
    is_demo: bool = False,
    sub: str = "usr-superadmin-000",
    mobile: str = "9000000000",
    name: str = "PitchBox HQ Admin",
) -> dict[str, str]:
    """Generates an Authorization Bearer header with multi-tenant JWT claims."""
    token = create_access_token(
        {
            "sub": sub,
            "mobile": mobile,
            "role": role,
            "name": name,
            "customer_id": customer_id,
            "turf_id": turf_id,
            "is_demo": is_demo,
            "assigned_grounds": ["MCGA", "MCGB", "MCGC"],
        }
    )
    return {"Authorization": f"Bearer {token}"}


def sign_cashfree_webhook(raw_body: bytes, timestamp: str, secret: str) -> str:
    """Computes Cashfree Base64(HMAC-SHA256(timestamp + raw_body, secret))."""
    signed_payload = timestamp.encode("utf-8") + raw_body
    digest = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def _pick_standard_ground_id() -> str:
    """Selects a 5s ground ID from GROUND_CATALOG (falling back to the first catalog entry)."""
    for gid in GROUND_CATALOG:
        if "5S" in gid.upper() or "FULL" not in gid.upper():
            return gid
    return next(iter(GROUND_CATALOG.keys()))


class SpyWhatsAppClient:
    """Drop-in spy for WhatsAppClient that records credentials and outbound messages."""

    instances: list["SpyWhatsAppClient"] = []

    def __init__(self, token: str = "", phone_number_id: str = "", **_kwargs):
        self.token = token
        self.phone_number_id = phone_number_id
        self.sent_messages: list[dict[str, Any]] = []
        self.sent_texts: list[tuple[str, str]] = []
        self.sent_images: list[dict[str, Any]] = []
        SpyWhatsAppClient.instances.append(self)

    async def send_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.sent_messages.append(payload)
        return {"ok": True}

    async def send_text_message(self, recipient_phone: str, text: str) -> dict[str, Any]:
        self.sent_texts.append((recipient_phone, text))
        return {"ok": True}

    async def send_image_message(
        self, recipient_phone: str, image_url: str, caption: str = ""
    ) -> dict[str, Any]:
        self.sent_images.append(
            {"to": recipient_phone, "image_url": image_url, "caption": caption}
        )
        return {"ok": True}

    async def send_daypart_filter_list(self, *args, **kwargs) -> dict[str, Any]:
        self.sent_messages.append({"type": "daypart_filter", "args": args, "kwargs": kwargs})
        return {"ok": True}


@pytest.fixture
def spy_whatsapp_client(monkeypatch):
    """Patches WhatsAppClient in whatsapp and whatsapp_client modules with SpyWhatsAppClient."""
    SpyWhatsAppClient.instances = []
    monkeypatch.setattr(whatsapp_module, "WhatsAppClient", SpyWhatsAppClient)
    from backend.app.services import whatsapp_client as wa_client_module

    monkeypatch.setattr(wa_client_module, "WhatsAppClient", SpyWhatsAppClient)
    yield SpyWhatsAppClient
    SpyWhatsAppClient.instances = []


@pytest.fixture
def cashfree_dual_keys(monkeypatch):
    """Configures distinct Cashfree Sandbox and Live credentials on settings."""
    keys = {
        "sandbox_app_id": "TEST_SANDBOX_APP_ID_1B",
        "sandbox_secret": "TEST_SANDBOX_SECRET_KEY_1B",
        "live_app_id": "PROD_LIVE_APP_ID_1B",
        "live_secret": "PROD_LIVE_SECRET_KEY_1B",
    }
    monkeypatch.setattr(settings, "CASHFREE_SANDBOX_APP_ID", keys["sandbox_app_id"], raising=False)
    monkeypatch.setattr(settings, "CASHFREE_SANDBOX_SECRET_KEY", keys["sandbox_secret"], raising=False)
    monkeypatch.setattr(settings, "CASHFREE_LIVE_APP_ID", keys["live_app_id"], raising=False)
    monkeypatch.setattr(settings, "CASHFREE_LIVE_SECRET_KEY", keys["live_secret"], raising=False)
    monkeypatch.setattr(settings, "CASHFREE_APP_ID", "GENERIC_FALLBACK_APP_ID", raising=False)
    monkeypatch.setattr(settings, "CASHFREE_SECRET_KEY", "GENERIC_FALLBACK_SECRET", raising=False)
    return keys


async def _onboard_tenant(
    client: AsyncClient,
    *,
    name: str,
    turf_name: str,
    owner_mobile: str,
    hourly_rate_standard: float = 900.0,
    hourly_rate_prime: float = 1500.0,
    cashfree_vendor_id: str | None = None,
    whatsapp_phone_number_id: str | None = None,
) -> dict[str, Any]:
    """Helper to onboard a live tenant via HQ API."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    payload: dict[str, Any] = {
        "name": name,
        "turf_name": turf_name,
        "phone": f"+91{owner_mobile}",
        "owner_name": f"{name} Owner",
        "owner_mobile": owner_mobile,
        "hourly_rate_standard": hourly_rate_standard,
        "hourly_rate_prime": hourly_rate_prime,
    }
    if cashfree_vendor_id is not None:
        payload["cashfree_vendor_id"] = cashfree_vendor_id
    if whatsapp_phone_number_id is not None:
        payload["whatsapp_phone_number_id"] = whatsapp_phone_number_id

    resp = await client.post("/api/v1/hq/tenants", json=payload, headers=sa_headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _interactive_reply_msg(sender: str, reply_id: str, reply_type: str = "button_reply") -> dict[str, Any]:
    """Builds an inbound Meta WhatsApp Cloud API interactive message payload."""
    return {
        "id": f"wamid.{uuid.uuid4().hex}",
        "from": sender,
        "type": "interactive",
        "interactive": {
            "type": reply_type,
            reply_type: {"id": reply_id, "title": reply_id},
        },
    }


# ==========================================
# 1. MULTI-NUMBER WHATSAPP ROUTING
# ==========================================


@pytest.mark.asyncio
async def test_whatsapp_multi_venue_routing_isolation_rates_and_decrypted_tokens(
    client: AsyncClient,
    db_session: AsyncSession,
    spy_whatsapp_client,
    monkeypatch,
):
    """Requirement 1A: Distinct phone_number_ids route to Venue A, Venue B, and Demo Tenant
    with isolated sessions & inventories, custom venue hourly rates, and decrypted per-venue
    WABA access tokens passed to WhatsAppClient.
    """
    demo_test_phone_id = "wa_meta_test_demo_000"
    demo_default_token = "EAAG_DEMO_DEFAULT_WABA_TOKEN"
    monkeypatch.setattr(settings, "META_TEST_PHONE_NUMBER_ID", demo_test_phone_id, raising=False)
    monkeypatch.setattr(settings, "META_WHATSAPP_TOKEN", demo_default_token, raising=False)

    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    # Onboard Venue A (Standard ₹900, Prime ₹1500) & Venue B (Standard ₹1100, Prime ₹2200)
    tenant_a = await _onboard_tenant(
        client,
        name="Alpha Turf Club",
        turf_name="Alpha Arena",
        owner_mobile="9811000001",
        hourly_rate_standard=900.0,
        hourly_rate_prime=1500.0,
    )
    tenant_b = await _onboard_tenant(
        client,
        name="Beta Sports Hub",
        turf_name="Beta Arena",
        owner_mobile="9811000002",
        hourly_rate_standard=1100.0,
        hourly_rate_prime=2200.0,
    )

    phone_id_a = "wa_phone_venue_a_101"
    token_a = "EAAG_VENUE_A_SECRET_WABA_TOKEN_101"
    phone_id_b = "wa_phone_venue_b_202"
    token_b = "EAAG_VENUE_B_SECRET_WABA_TOKEN_202"

    patch_a = await client.patch(
        f"/api/v1/hq/tenants/{tenant_a['customer_id']}/integrations",
        json={
            "whatsapp_phone_number_id": phone_id_a,
            "waba_access_token": token_a,
            "cashfree_vendor_id": "cf_vendor_alpha_101",
        },
        headers=sa_headers,
    )
    assert patch_a.status_code == 200, patch_a.text

    patch_b = await client.patch(
        f"/api/v1/hq/tenants/{tenant_b['customer_id']}/integrations",
        json={
            "whatsapp_phone_number_id": phone_id_b,
            "waba_access_token": token_b,
            "cashfree_vendor_id": "cf_vendor_beta_202",
        },
        headers=sa_headers,
    )
    assert patch_b.status_code == 200, patch_b.text

    # Same player books identical ground, date, and prime kickoff (20:00) on ALL 3 venues
    player_phone = "+919876501234"
    ground_id = _pick_standard_ground_id()
    target_date = (datetime.now(timezone.utc).date() + timedelta(days=2)).isoformat()

    async def _complete_hold_flow(phone_number_id: str) -> list[SpyWhatsAppClient]:
        before_count = len(spy_whatsapp_client.instances)
        meta = {"phone_number_id": phone_number_id}
        await whatsapp_module.process_single_whatsapp_message(
            _interactive_reply_msg(player_phone, f"ground_{ground_id}", "list_reply"),
            metadata=meta,
            db=db_session,
        )
        await whatsapp_module.process_single_whatsapp_message(
            _interactive_reply_msg(player_phone, f"date_{target_date}", "button_reply"),
            metadata=meta,
            db=db_session,
        )
        await whatsapp_module.process_single_whatsapp_message(
            _interactive_reply_msg(player_phone, "time_20:00_60", "list_reply"),
            metadata=meta,
            db=db_session,
        )
        return spy_whatsapp_client.instances[before_count:]

    clients_a = await _complete_hold_flow(phone_id_a)
    clients_b = await _complete_hold_flow(phone_id_b)
    clients_demo = await _complete_hold_flow(demo_test_phone_id)

    # Verify decrypted per-venue WABA access tokens & phone_number_ids passed to WhatsAppClient
    assert len(clients_a) == 3
    assert all(c.token == token_a and c.phone_number_id == phone_id_a for c in clients_a)

    assert len(clients_b) == 3
    assert all(c.token == token_b and c.phone_number_id == phone_id_b for c in clients_b)

    assert len(clients_demo) == 3
    assert all(
        c.token == demo_default_token and c.phone_number_id == demo_test_phone_id
        for c in clients_demo
    )

    # Verify isolated sessions in SESSION_STORE for same player across Venue A, Venue B, Demo
    turf_a_uuid = uuid.UUID(tenant_a["turf_id"])
    turf_b_uuid = uuid.UUID(tenant_b["turf_id"])
    sess_a = whatsapp_module.SESSION_STORE[f"{turf_a_uuid}:{player_phone}"]
    sess_b = whatsapp_module.SESSION_STORE[f"{turf_b_uuid}:{player_phone}"]
    sess_demo = whatsapp_module.SESSION_STORE[player_phone]

    assert sess_a.turf_id == turf_a_uuid
    assert sess_a.customer_id == tenant_a["customer_id"]
    assert sess_a.venue_name == "Alpha Arena"
    assert sess_a.is_demo is False
    assert sess_a.standard_rate == 900.0
    assert sess_a.prime_rate == 1500.0
    assert sess_a.cashfree_vendor_id == "cf_vendor_alpha_101"
    assert sess_a.current_step == "PREVIEW_HELD"
    assert len(sess_a.held_slot_ids) >= 1

    assert sess_b.turf_id == turf_b_uuid
    assert sess_b.customer_id == tenant_b["customer_id"]
    assert sess_b.venue_name == "Beta Arena"
    assert sess_b.is_demo is False
    assert sess_b.standard_rate == 1100.0
    assert sess_b.prime_rate == 2200.0
    assert sess_b.cashfree_vendor_id == "cf_vendor_beta_202"
    assert sess_b.current_step == "PREVIEW_HELD"
    assert len(sess_b.held_slot_ids) >= 1

    assert sess_demo.turf_id == DEFAULT_TURF_ID
    assert sess_demo.customer_id == DEFAULT_CUSTOMER_ID
    assert sess_demo.is_demo is True
    assert sess_demo.standard_rate is None
    assert sess_demo.prime_rate is None
    assert sess_demo.current_step == "PREVIEW_HELD"
    assert len(sess_demo.held_slot_ids) >= 1

    # Custom venue prime rates applied accurately on hold preview
    assert sess_a.total_amount == 1500.0
    assert sess_b.total_amount == 2200.0
    assert sess_a.total_amount != sess_b.total_amount

    # Verify inventory isolation: releasing holds on Venue A does NOT affect Venue B or Demo
    inv_a = whatsapp_module.BOOKING_ENGINE._get_inventory(turf_a_uuid)
    inv_b = whatsapp_module.BOOKING_ENGINE._get_inventory(turf_b_uuid)
    inv_demo = whatsapp_module.BOOKING_ENGINE._get_inventory(DEFAULT_TURF_ID)
    assert inv_a is not inv_b
    assert inv_a is not inv_demo
    assert inv_b is not inv_demo

    inv_a.release_customer_holds(player_phone)
    assert len(inv_a._locks) == 0
    assert len(inv_b._locks) > 0
    assert len(inv_demo._locks) > 0

    # Verify custom venue standard (daytime 10:00) rate on Venue A
    await whatsapp_module.process_single_whatsapp_message(
        _interactive_reply_msg(player_phone, "time_10:00_60", "list_reply"),
        metadata={"phone_number_id": phone_id_a},
        db=db_session,
    )
    assert sess_a.total_amount == 900.0


@pytest.mark.asyncio
async def test_whatsapp_suspended_venue_returns_paused_without_holds(
    client: AsyncClient,
    db_session: AsyncSession,
    spy_whatsapp_client,
):
    """Requirement 1B: Suspended/paused venue replies with exact pause notice and creates no holds."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    tenant = await _onboard_tenant(
        client,
        name="Paused Sports Club",
        turf_name="Paused Arena",
        owner_mobile="9811000010",
    )
    phone_id = "wa_phone_paused_303"
    token = "EAAG_PAUSED_VENUE_TOKEN"

    patch_int = await client.patch(
        f"/api/v1/hq/tenants/{tenant['customer_id']}/integrations",
        json={"whatsapp_phone_number_id": phone_id, "waba_access_token": token},
        headers=sa_headers,
    )
    assert patch_int.status_code == 200

    # Suspend tenant via HQ status endpoint
    patch_status = await client.patch(
        f"/api/v1/hq/tenants/{tenant['customer_id']}/status",
        json={"subscription_status": "SUSPENDED", "is_active": False},
        headers=sa_headers,
    )
    assert patch_status.status_code == 200

    player_phone = "+919876599999"
    await whatsapp_module.process_single_whatsapp_message(
        {
            "id": f"wamid.{uuid.uuid4().hex}",
            "from": player_phone,
            "type": "text",
            "text": {"body": "Book 5s Pitch A tomorrow 8pm"},
        },
        metadata={"phone_number_id": phone_id},
        db=db_session,
    )

    assert len(spy_whatsapp_client.instances) == 1
    wa = spy_whatsapp_client.instances[0]
    assert wa.token == token
    assert wa.phone_number_id == phone_id
    assert wa.sent_texts == [
        (player_phone, "Bookings for this venue are temporarily paused.")
    ]
    assert len(wa.sent_messages) == 0

    # No session or inventory hold was created for the paused venue
    turf_uuid = uuid.UUID(tenant["turf_id"])
    assert f"{turf_uuid}:{player_phone}" not in whatsapp_module.SESSION_STORE
    assert len(whatsapp_module.BOOKING_ENGINE._get_inventory(turf_uuid)._locks) == 0


@pytest.mark.asyncio
async def test_whatsapp_unregistered_phone_number_id_ignored_in_production(
    db_session: AsyncSession,
    spy_whatsapp_client,
    monkeypatch,
):
    """Requirement 1C: Unregistered (or empty) phone_number_id in production is ignored safely
    without creating holds or outbound messages, while META_TEST_PHONE_NUMBER_ID still routes
    strictly to Demo Tenant.
    """
    monkeypatch.setattr(settings, "ENVIRONMENT", "production", raising=False)
    monkeypatch.setattr(settings, "META_TEST_PHONE_NUMBER_ID", "wa_meta_test_prod_999", raising=False)
    monkeypatch.setattr(settings, "META_WHATSAPP_TOKEN", "EAAG_DEMO_PROD_TOKEN", raising=False)

    player_phone = "+919800011122"

    # 1. Unknown phone_number_id in production -> unrouted, ignored safely
    ctx_unknown = await whatsapp_module.resolve_venue_from_phone_number_id(
        "wa_unregistered_999999", db=db_session
    )
    assert ctx_unknown.routed is False
    assert ctx_unknown.is_active is False

    await whatsapp_module.process_single_whatsapp_message(
        {
            "id": f"wamid.{uuid.uuid4().hex}",
            "from": player_phone,
            "type": "text",
            "text": {"body": "Book 5s pitch tomorrow 8pm"},
        },
        metadata={"phone_number_id": "wa_unregistered_999999"},
        db=db_session,
    )

    # 2. Empty phone_number_id in production -> unrouted, ignored safely
    await whatsapp_module.process_single_whatsapp_message(
        {
            "id": f"wamid.{uuid.uuid4().hex}",
            "from": player_phone,
            "type": "text",
            "text": {"body": "hi"},
        },
        metadata={},
        db=db_session,
    )

    assert len(spy_whatsapp_client.instances) == 0
    assert len(whatsapp_module.SESSION_STORE) == 0
    assert len(whatsapp_module.INVENTORY_MANAGER._locks) == 0
    assert len(whatsapp_module.BOOKING_ENGINE._venue_inventories) == 0

    # 3. META_TEST_PHONE_NUMBER_ID in production -> strictly routes to Demo Tenant
    ctx_demo = await whatsapp_module.resolve_venue_from_phone_number_id(
        "wa_meta_test_prod_999", db=db_session
    )
    assert ctx_demo.routed is True
    assert ctx_demo.is_demo is True
    assert ctx_demo.customer_id == DEFAULT_CUSTOMER_ID
    assert ctx_demo.turf_id == DEFAULT_TURF_ID


# ==========================================
# 2. UNCAPPED ₹20/HR PLATFORM FEE
# ==========================================


@pytest.mark.asyncio
async def test_uncapped_platform_fee_over_200_hours_across_admin_and_hq(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Requirement 2A: Booking 210 hours (>₹2,999 old cap) accrues full ₹4,200.00 fee
    in admin/ledger-summary, admin/partner-profit, and hq/revenue-summary with no cap,
    and hq/revenue-summary returns booked_hours, gross_gmv, platform_fee_earned,
    owner_payout_total, and easy_split_status with no cap fields.
    """
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    # Onboard Venue 1 (with cashfree_vendor_id -> easy_split_status == ACTIVE)
    tenant_1 = await _onboard_tenant(
        client,
        name="Mega Arena Sports",
        turf_name="Mega Arena",
        owner_mobile="9822000001",
        cashfree_vendor_id="cf_vendor_mega_001",
    )
    # Onboard Venue 2 (without cashfree_vendor_id -> easy_split_status == NOT_CONFIGURED)
    tenant_2 = await _onboard_tenant(
        client,
        name="Standard Turf Club",
        turf_name="Standard Turf",
        owner_mobile="9822000002",
        cashfree_vendor_id=None,
    )

    turf_1_uuid = uuid.UUID(tenant_1["turf_id"])
    cust_1_id = tenant_1["customer_id"]

    pitch_res = await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_1_uuid))
    pitch_1 = pitch_res.scalars().first()
    assert pitch_1 is not None

    # Seed 70 confirmed 3-hour bookings = 210 booked hours -> ₹4,200.00 uncapped fee
    now_utc = datetime.now(timezone.utc)
    base_start = now_utc.replace(minute=0, second=0, microsecond=0)

    for idx in range(70):
        s_start = base_start + timedelta(hours=idx * 4)
        s_end = s_start + timedelta(hours=3)
        slot = Slot(
            id=uuid.uuid4(),
            turf_id=turf_1_uuid,
            pitch_id=pitch_1.id,
            start_time=s_start,
            end_time=s_end,
            status=SlotStatus.BOOKED.value,
            price=Decimal("3000.00"),
        )
        db_session.add(slot)

        booking = Booking(
            id=uuid.uuid4(),
            customer_id=cust_1_id,
            turf_id=turf_1_uuid,
            pitch_id=pitch_1.id,
            slot_id=slot.id,
            booking_ref=f"PB-UC-{idx:03d}",
            customer_phone=f"+9198220{idx:05d}",
            customer_name=f"Squad {idx}",
            duration_minutes=180,
            total_amount=Decimal("3000.00"),
            discount=Decimal("0.00"),
            advance_paid=Decimal("300.00"),
            balance_due=Decimal("2700.00"),
            checkin_status=CheckinStatus.ON_GROUND.value,
            settled_at=now_utc,
        )
        db_session.add(booking)

        escrow = TurfEscrowLedger(
            turf_id=turf_1_uuid,
            customer_id=cust_1_id,
            booking_id=booking.id,
            total_collected=Decimal("300.00"),
            turf_owner_share=Decimal("240.00"),
            platform_fee=Decimal("60.00"),  # 3 hrs * ₹20/hr
            settlement_status="EASY_SPLIT_SCHEDULED",
        )
        db_session.add(escrow)

    bal_res = await db_session.execute(
        select(TurfBalance).where(TurfBalance.turf_id == turf_1_uuid)
    )
    bal = bal_res.scalar_one()
    bal.balance = Decimal("16800.00")
    bal.platform_revenue = Decimal("4200.00")

    # Seed Demo Turf ledger row to verify include_demo=false excludes demo metrics
    db_session.add(
        TurfEscrowLedger(
            turf_id=DEFAULT_TURF_ID,
            customer_id=DEFAULT_CUSTOMER_ID,
            total_collected=Decimal("5000.00"),
            turf_owner_share=Decimal("4000.00"),
            platform_fee=Decimal("1000.00"),
            settlement_status="PENDING_KYC",
        )
    )
    await db_session.commit()

    owner_1_headers = make_auth_headers(
        role="OWNER",
        customer_id=cust_1_id,
        turf_id=tenant_1["turf_id"],
        is_demo=False,
        sub=tenant_1["owner_user_id"],
        mobile="9822000001",
        name="Mega Arena Owner",
    )

    # 1) GET /api/v1/admin/ledger-summary -> uncapped ₹4,200.00
    ledger_resp = await client.get(
        f"/api/v1/admin/ledger-summary?turf_id={turf_1_uuid}",
        headers=owner_1_headers,
    )
    assert ledger_resp.status_code == 200, ledger_resp.text
    ledger_data = ledger_resp.json()
    assert ledger_data["platform_fee_total"] == 4200.0
    assert ledger_data["monthly_platform_fee"] == 4200.0
    assert ledger_data["monthly_fee_cap"] is None
    assert ledger_data["is_cap_reached"] is False
    assert ledger_data["fee_cap_progress"] == 0.0
    assert ledger_data["advances_count"] == 70
    assert ledger_data["advances_total"] == 21000.0
    assert ledger_data["owner_net_share"] == 16800.0

    # 2) GET /api/v1/admin/partner-profit -> uncapped ₹4,200.00
    profit_resp = await client.get(
        f"/api/v1/admin/partner-profit?turf_id={turf_1_uuid}&month={now_utc.month}&year={now_utc.year}",
        headers=owner_1_headers,
    )
    assert profit_resp.status_code == 200, profit_resp.text
    profit_data = profit_resp.json()
    assert profit_data["platform_fee"] == 4200.0
    assert profit_data["platform_fee_cap"] is None
    assert profit_data["gross_revenue"] == 210000.0
    assert profit_data["net_profit"] == 205800.0
    assert sum(p["fee_share"] for p in profit_data["partners"]) == 4200.0
    assert sum(p["profit_share"] for p in profit_data["partners"]) == 205800.0

    # 3) GET /api/v1/hq/revenue-summary?include_demo=false -> uncapped ₹4,200.00 & no cap fields
    hq_rev_resp = await client.get(
        "/api/v1/hq/revenue-summary?include_demo=false",
        headers=sa_headers,
    )
    assert hq_rev_resp.status_code == 200, hq_rev_resp.text
    hq_rev = hq_rev_resp.json()

    # Strictly verify NO cap fields exist at top level or per-venue
    forbidden_cap_keys = {
        "monthly_fee_cap",
        "fee_cap_limit",
        "platform_fee_cap",
        "is_cap_reached",
        "fee_cap_progress",
    }
    assert forbidden_cap_keys.isdisjoint(hq_rev.keys())

    assert hq_rev["total_platform_fees"] == 4200.0
    assert hq_rev["total_booked_hours"] == 210.0
    assert hq_rev["total_gmv"] == 21000.0
    assert hq_rev["total_owner_payout"] == 16800.0

    venues_by_id = {v["turf_id"]: v for v in hq_rev["venues"]}
    assert str(DEFAULT_TURF_ID) not in venues_by_id
    assert str(turf_1_uuid) in venues_by_id
    assert tenant_2["turf_id"] in venues_by_id

    v1 = venues_by_id[str(turf_1_uuid)]
    assert forbidden_cap_keys.isdisjoint(v1.keys())
    assert v1["booked_hours"] == 210.0
    assert v1["gross_gmv"] == 21000.0
    assert v1["platform_fee_earned"] == 4200.0
    assert v1["owner_payout_total"] == 16800.0
    assert v1["easy_split_status"] == "ACTIVE"

    v2 = venues_by_id[tenant_2["turf_id"]]
    assert forbidden_cap_keys.isdisjoint(v2.keys())
    assert v2["booked_hours"] == 0.0
    assert v2["easy_split_status"] == "NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_uncapped_platform_fee_derived_purely_from_booking_hours(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Requirement 2B: Even without escrow rows, 205 booked hours in Booking rows accrue
    the full uncapped ₹4,100.00 fee (205 * ₹20/hr) in ledger-summary and partner-profit.
    """
    tenant = await _onboard_tenant(
        client,
        name="Hours Only Arena",
        turf_name="Hours Arena",
        owner_mobile="9822000099",
    )
    turf_uuid = uuid.UUID(tenant["turf_id"])
    pitch = (
        await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_uuid))
    ).scalars().first()
    assert pitch is not None

    now_utc = datetime.now(timezone.utc)
    # 41 bookings * 5 hours (300 mins) = 205 booked hours -> ₹4,100.00 fee
    for idx in range(41):
        slot = Slot(
            id=uuid.uuid4(),
            turf_id=turf_uuid,
            pitch_id=pitch.id,
            start_time=now_utc + timedelta(hours=idx * 6),
            end_time=now_utc + timedelta(hours=idx * 6 + 5),
            status=SlotStatus.BOOKED.value,
            price=Decimal("5000.00"),
        )
        db_session.add(slot)
        db_session.add(
            Booking(
                id=uuid.uuid4(),
                customer_id=tenant["customer_id"],
                turf_id=turf_uuid,
                pitch_id=pitch.id,
                slot_id=slot.id,
                booking_ref=f"PB-HR-{idx:03d}",
                customer_phone=f"+9198229{idx:05d}",
                customer_name=f"Hours Squad {idx}",
                duration_minutes=300,
                total_amount=Decimal("5000.00"),
                discount=Decimal("0.00"),
                advance_paid=Decimal("500.00"),
                balance_due=Decimal("4500.00"),
                checkin_status=CheckinStatus.ON_GROUND.value,
                settled_at=now_utc,
            )
        )
    await db_session.commit()

    owner_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant["customer_id"],
        turf_id=tenant["turf_id"],
        is_demo=False,
        sub=tenant["owner_user_id"],
        mobile="9822000099",
        name="Hours Owner",
    )

    ledger_resp = await client.get(
        f"/api/v1/admin/ledger-summary?turf_id={turf_uuid}",
        headers=owner_headers,
    )
    assert ledger_resp.status_code == 200
    assert ledger_resp.json()["platform_fee_total"] == 4100.0
    assert ledger_resp.json()["monthly_fee_cap"] is None

    profit_resp = await client.get(
        f"/api/v1/admin/partner-profit?turf_id={turf_uuid}&month={now_utc.month}&year={now_utc.year}",
        headers=owner_headers,
    )
    assert profit_resp.status_code == 200
    assert profit_resp.json()["platform_fee"] == 4100.0
    assert profit_resp.json()["platform_fee_cap"] is None


# ==========================================
# 3. CASHFREE SANDBOX VS LIVE EASY SPLIT ISOLATION
# ==========================================


@pytest.mark.asyncio
async def test_cashfree_service_sandbox_vs_live_easy_split_isolation(cashfree_dual_keys):
    """Requirement 3A: CashfreeService routes Demo Tenant (is_demo=True) to Sandbox PG + SANDBOX
    keys and NEVER attaches order_splits even when vendor_id/order_splits are passed; Live Tenant
    (is_demo=False) routes to Live PG + LIVE keys and attaches exact order_splits.
    """
    captured_requests: list[dict[str, Any]] = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_requests.append(
            {
                "url": str(request.url),
                "headers": dict(request.headers),
                "body": body,
            }
        )
        return httpx.Response(
            200,
            json={
                "cf_link_id": 99001122,
                "link_id": body["link_id"],
                "link_url": f"https://payments.cashfree.com/links/{body['link_id']}",
                "link_status": "ACTIVE",
            },
        )

    cf = CashfreeService(transport=httpx.MockTransport(mock_handler))

    # 1) Demo Tenant (is_demo=True): MUST hit Sandbox, use SANDBOX keys, and OMIT order_splits
    demo_res = await cf.create_payment_link(
        link_id="PBX_DEMO_LINK_001",
        link_amount=100.00,
        link_purpose="Demo Turf Booking",
        customer_phone="+919876543210",
        is_demo=True,
        vendor_id="cf_vendor_should_be_ignored",
        owner_share_inr=80.00,
        order_splits=[{"vendor_id": "cf_vendor_should_be_ignored", "amount": 80.00}],
    )
    assert demo_res["environment"] == "SANDBOX"
    assert demo_res["order_splits"] is None

    demo_req = captured_requests[0]
    assert demo_req["url"] == f"{CASHFREE_SANDBOX_BASE_URL}/links"
    assert demo_req["headers"]["x-client-id"] == cashfree_dual_keys["sandbox_app_id"]
    assert demo_req["headers"]["x-client-secret"] == cashfree_dual_keys["sandbox_secret"]
    assert "order_splits" not in demo_req["body"]

    # 2) Live Tenant (is_demo=False): MUST hit Live API, use LIVE keys, and attach order_splits
    live_res = await cf.create_payment_link(
        link_id="PBX_LIVE_LINK_001",
        link_amount=200.00,
        link_purpose="Live Turf 2-Hr Advance",
        customer_phone="+919876543210",
        is_demo=False,
        vendor_id="cf_vendor_live_alpha",
        owner_share_inr=160.00,  # ₹200 - (2 hrs * ₹20)
    )
    assert live_res["environment"] == "LIVE"
    assert live_res["order_splits"] == [{"vendor_id": "cf_vendor_live_alpha", "amount": 160.0}]

    live_req = captured_requests[1]
    assert live_req["url"] == f"{CASHFREE_LIVE_BASE_URL}/links"
    assert live_req["headers"]["x-client-id"] == cashfree_dual_keys["live_app_id"]
    assert live_req["headers"]["x-client-secret"] == cashfree_dual_keys["live_secret"]
    assert live_req["body"]["order_splits"] == [
        {"vendor_id": "cf_vendor_live_alpha", "amount": 160.0}
    ]


@pytest.mark.asyncio
async def test_whatsapp_payment_link_enforces_sandbox_vs_live_easy_split(
    client: AsyncClient,
    db_session: AsyncSession,
    spy_whatsapp_client,
    cashfree_dual_keys,
    monkeypatch,
):
    """Requirement 3B: WhatsApp Step 5 payment link generation routes Demo Tenant to Sandbox
    (no order_splits) and Live Tenant with cashfree_vendor_id to Live PG with Easy Split.
    """
    captured_requests: list[dict[str, Any]] = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_requests.append(
            {
                "url": str(request.url),
                "headers": dict(request.headers),
                "body": body,
            }
        )
        return httpx.Response(
            200,
            json={
                "cf_link_id": 554433,
                "link_id": body["link_id"],
                "link_url": f"https://payments.cashfree.com/links/{body['link_id']}",
                "link_status": "ACTIVE",
            },
        )

    monkeypatch.setattr(cashfree_service, "_transport", httpx.MockTransport(mock_handler))
    monkeypatch.setattr(settings, "META_TEST_PHONE_NUMBER_ID", "wa_demo_pay_test", raising=False)

    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    live_tenant = await _onboard_tenant(
        client,
        name="EasySplit Live Venue",
        turf_name="EasySplit Arena",
        owner_mobile="9833000001",
        hourly_rate_standard=1000.0,
        hourly_rate_prime=1400.0,
    )
    live_phone_id = "wa_live_easysplit_501"
    patch_resp = await client.patch(
        f"/api/v1/hq/tenants/{live_tenant['customer_id']}/integrations",
        json={
            "whatsapp_phone_number_id": live_phone_id,
            "waba_access_token": "EAAG_EASYSPLIT_LIVE_TOKEN",
            "cashfree_vendor_id": "cf_vendor_easysplit_501",
        },
        headers=sa_headers,
    )
    assert patch_resp.status_code == 200

    ground_id = _pick_standard_ground_id()
    target_date = (datetime.now(timezone.utc).date() + timedelta(days=3)).isoformat()
    player_phone = "+919876511111"

    # Trigger hold + advance payment link on Demo Tenant
    for reply_id, rtype in [
        (f"ground_{ground_id}", "list_reply"),
        (f"date_{target_date}", "button_reply"),
        ("time_20:00_60", "list_reply"),
        ("pay_adv_demo_slot", "button_reply"),
    ]:
        await whatsapp_module.process_single_whatsapp_message(
            _interactive_reply_msg(player_phone, reply_id, rtype),
            metadata={"phone_number_id": "wa_demo_pay_test"},
            db=db_session,
        )

    # Trigger hold + advance payment link on Live Tenant
    for reply_id, rtype in [
        (f"ground_{ground_id}", "list_reply"),
        (f"date_{target_date}", "button_reply"),
        ("time_20:00_60", "list_reply"),
        ("pay_adv_live_slot", "button_reply"),
    ]:
        await whatsapp_module.process_single_whatsapp_message(
            _interactive_reply_msg(player_phone, reply_id, rtype),
            metadata={"phone_number_id": live_phone_id},
            db=db_session,
        )

    assert len(captured_requests) == 2

    # First call: Demo Tenant -> Sandbox + no order_splits
    demo_req = captured_requests[0]
    assert demo_req["url"] == f"{CASHFREE_SANDBOX_BASE_URL}/links"
    assert demo_req["headers"]["x-client-id"] == cashfree_dual_keys["sandbox_app_id"]
    assert "order_splits" not in demo_req["body"]
    assert demo_req["body"]["link_notes"]["is_demo"] == "true"

    # Second call: Live Tenant -> Live API + order_splits for ₹80.00 (₹100 adv - ₹20 fee)
    live_req = captured_requests[1]
    assert live_req["url"] == f"{CASHFREE_LIVE_BASE_URL}/links"
    assert live_req["headers"]["x-client-id"] == cashfree_dual_keys["live_app_id"]
    assert live_req["body"]["order_splits"] == [
        {"vendor_id": "cf_vendor_easysplit_501", "amount": 80.0}
    ]
    assert live_req["body"]["link_notes"]["is_demo"] == "false"
    assert live_req["body"]["link_notes"]["turf_id"] == live_tenant["turf_id"]
    assert live_req["body"]["link_notes"]["vendor_id"] == "cf_vendor_easysplit_501"


@pytest.mark.asyncio
async def test_cashfree_webhook_hmac_isolation_authoritative_db_and_easy_split_ledger(
    client: AsyncClient,
    db_session: AsyncSession,
    spy_whatsapp_client,
    cashfree_dual_keys,
):
    """Requirement 3C: Cashfree webhook verifies HMAC using Sandbox secret for Demo Turf
    and Live secret for Live Turf, rejects cross-environment or tampered link_notes.is_demo
    signatures based on authoritative DB Turf.is_demo, and records EASY_SPLIT_SCHEDULED.
    """
    live_tenant = await _onboard_tenant(
        client,
        name="Webhook Live Sports",
        turf_name="Webhook Live Arena",
        owner_mobile="9833000002",
        cashfree_vendor_id="cf_vendor_webhook_live",
    )
    live_turf_uuid = uuid.UUID(live_tenant["turf_id"])
    live_cust_id = live_tenant["customer_id"]

    demo_pitch = (
        await db_session.execute(select(Pitch).where(Pitch.turf_id == DEFAULT_TURF_ID))
    ).scalars().first()
    live_pitch = (
        await db_session.execute(select(Pitch).where(Pitch.turf_id == live_turf_uuid))
    ).scalars().first()
    assert demo_pitch is not None and live_pitch is not None

    now_utc = datetime.now(timezone.utc)

    async def _create_held_slot(turf_id: uuid.UUID, pitch_id: uuid.UUID, offset_hrs: int) -> Slot:
        s = Slot(
            id=uuid.uuid4(),
            turf_id=turf_id,
            pitch_id=pitch_id,
            start_time=now_utc + timedelta(hours=offset_hrs),
            end_time=now_utc + timedelta(hours=offset_hrs + 1),
            status=SlotStatus.HELD.value,
            hold_expires_at=now_utc + timedelta(minutes=5),
            price=Decimal("1000.00"),
        )
        db_session.add(s)
        await db_session.commit()
        return s

    demo_slot = await _create_held_slot(DEFAULT_TURF_ID, demo_pitch.id, 2)
    live_slot_1 = await _create_held_slot(live_turf_uuid, live_pitch.id, 3)
    live_slot_2 = await _create_held_slot(live_turf_uuid, live_pitch.id, 5)

    def _build_webhook_payload(
        *,
        turf_id: uuid.UUID,
        customer_id: str,
        slot_id: uuid.UUID,
        claimed_is_demo: str,
        txn_id: str,
    ) -> bytes:
        body = {
            "type": "PAYMENT_LINK_EVENT",
            "data": {
                "cf_link_id": txn_id,
                "link_id": f"LINK_{txn_id}",
                "link_status": "PAID",
                "link_amount": 100.00,
                "link_amount_paid": 100.00,
                "customer_details": {
                    "customer_phone": "+919876543210",
                    "customer_name": "Captain Test",
                },
                "order": {
                    "transaction_id": txn_id,
                    "order_amount": 100.00,
                },
                "link_notes": {
                    "turf_id": str(turf_id),
                    "customer_id": customer_id,
                    "slot_id": str(slot_id),
                    "is_demo": claimed_is_demo,
                    "payment_type": "ADVANCE",
                    "hours": "1",
                },
            },
        }
        return json.dumps(body).encode("utf-8")

    ts = str(int(time.time()))

    # 1) Demo Turf signed with LIVE secret -> 401 rejected
    raw_demo_bad = _build_webhook_payload(
        turf_id=DEFAULT_TURF_ID,
        customer_id=DEFAULT_CUSTOMER_ID,
        slot_id=demo_slot.id,
        claimed_is_demo="false",  # tampered!
        txn_id=f"cf_demo_bad_{uuid.uuid4().hex[:8]}",
    )
    resp_demo_bad = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_demo_bad,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": sign_cashfree_webhook(
                raw_demo_bad, ts, cashfree_dual_keys["live_secret"]
            ),
        },
    )
    assert resp_demo_bad.status_code == 401

    # 2) Demo Turf signed with SANDBOX secret -> 200 OK, is_demo=True, PENDING_KYC
    raw_demo_ok = _build_webhook_payload(
        turf_id=DEFAULT_TURF_ID,
        customer_id=DEFAULT_CUSTOMER_ID,
        slot_id=demo_slot.id,
        claimed_is_demo="true",
        txn_id=f"cf_demo_ok_{uuid.uuid4().hex[:8]}",
    )
    resp_demo_ok = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_demo_ok,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": sign_cashfree_webhook(
                raw_demo_ok, ts, cashfree_dual_keys["sandbox_secret"]
            ),
        },
    )
    assert resp_demo_ok.status_code == 200, resp_demo_ok.text
    demo_ok_data = resp_demo_ok.json()
    assert demo_ok_data["status"] == "confirmed"
    assert demo_ok_data["is_demo"] is True
    assert demo_ok_data["settlement_status"] == "PENDING_KYC"

    # 3) TAMPERED ATTACK: Live Turf with link_notes.is_demo="true" signed with SANDBOX secret -> 401!
    # Authoritative DB Turf.is_demo=False MUST override tampered link_notes.is_demo="true".
    raw_live_tampered_sandbox = _build_webhook_payload(
        turf_id=live_turf_uuid,
        customer_id=live_cust_id,
        slot_id=live_slot_1.id,
        claimed_is_demo="true",  # attacker attempts sandbox downgrade
        txn_id=f"cf_live_tamper_{uuid.uuid4().hex[:8]}",
    )
    resp_live_tampered_sandbox = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_live_tampered_sandbox,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": sign_cashfree_webhook(
                raw_live_tampered_sandbox, ts, cashfree_dual_keys["sandbox_secret"]
            ),
        },
    )
    assert resp_live_tampered_sandbox.status_code == 401

    # Verify live_slot_1 remained HELD (untouched)
    slot_1_check = (
        await db_session.execute(select(Slot).where(Slot.id == live_slot_1.id))
    ).scalar_one()
    assert slot_1_check.status == SlotStatus.HELD.value

    # 4) Live Turf with tampered link_notes.is_demo="true" BUT signed with LIVE secret -> 200 OK
    # DB Turf.is_demo=False overrides tampered note -> EASY_SPLIT_SCHEDULED!
    raw_live_tampered_live_sig = _build_webhook_payload(
        turf_id=live_turf_uuid,
        customer_id=live_cust_id,
        slot_id=live_slot_1.id,
        claimed_is_demo="true",  # overridden by DB Turf.is_demo=False
        txn_id=f"cf_live_auth_{uuid.uuid4().hex[:8]}",
    )
    resp_live_auth = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_live_tampered_live_sig,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": sign_cashfree_webhook(
                raw_live_tampered_live_sig, ts, cashfree_dual_keys["live_secret"]
            ),
        },
    )
    assert resp_live_auth.status_code == 200, resp_live_auth.text
    live_auth_data = resp_live_auth.json()
    assert live_auth_data["status"] == "confirmed"
    assert live_auth_data["is_demo"] is False
    assert live_auth_data["settlement_status"] == "EASY_SPLIT_SCHEDULED"

    # 5) Normal Live Turf webhook signed with LIVE secret -> 200 OK, EASY_SPLIT_SCHEDULED in DB
    raw_live_ok = _build_webhook_payload(
        turf_id=live_turf_uuid,
        customer_id=live_cust_id,
        slot_id=live_slot_2.id,
        claimed_is_demo="false",
        txn_id=f"cf_live_ok_{uuid.uuid4().hex[:8]}",
    )
    resp_live_ok = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_live_ok,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": sign_cashfree_webhook(
                raw_live_ok, ts, cashfree_dual_keys["live_secret"]
            ),
        },
    )
    assert resp_live_ok.status_code == 200, resp_live_ok.text
    assert resp_live_ok.json()["settlement_status"] == "EASY_SPLIT_SCHEDULED"

    # Verify DB ledger rows and slot status
    live_slot_2_id = live_slot_2.id
    db_session.expire_all()
    live_ledgers = (
        await db_session.execute(
            select(TurfEscrowLedger).where(TurfEscrowLedger.turf_id == live_turf_uuid)
        )
    ).scalars().all()
    assert len(live_ledgers) == 2
    assert all(row.settlement_status == "EASY_SPLIT_SCHEDULED" for row in live_ledgers)
    assert all(row.customer_id == live_cust_id for row in live_ledgers)

    slot_2_check = (
        await db_session.execute(select(Slot).where(Slot.id == live_slot_2_id))
    ).scalar_one()
    assert slot_2_check.status == SlotStatus.BOOKED.value

    # 6) Omitted turf_id + spoofed is_demo="true" targeting live slot_id, signed with SANDBOX secret -> 401
    spoofed_body = json.loads(raw_live_ok.decode("utf-8"))
    spoofed_body["data"]["link_notes"].pop("turf_id", None)
    spoofed_body["data"]["link_notes"]["is_demo"] = "true"
    spoofed_body["data"]["cf_link_id"] = f"cf_spoof_slot_{uuid.uuid4().hex[:8]}"
    spoofed_body["data"]["order"]["transaction_id"] = spoofed_body["data"]["cf_link_id"]
    raw_spoofed = json.dumps(spoofed_body).encode("utf-8")
    resp_spoofed = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=raw_spoofed,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": sign_cashfree_webhook(
                raw_spoofed, ts, cashfree_dual_keys["sandbox_secret"]
            ),
        },
    )
    assert resp_spoofed.status_code == 401, resp_spoofed.text


# ==========================================
# 4. HQ INTEGRATION SETTINGS & RBAC
# ==========================================


@pytest.mark.asyncio
async def test_hq_integrations_rbac_strictly_super_admin_only(client: AsyncClient):
    """Requirement 4A: PATCH /api/v1/hq/tenants/{customer_id}/integrations rejects unauthenticated,
    CARETAKER, MANAGER, and OWNER requests, allowing only SUPER_ADMIN.
    """
    tenant = await _onboard_tenant(
        client,
        name="RBAC Integration Club",
        turf_name="RBAC Arena",
        owner_mobile="9844000001",
    )
    endpoint = f"/api/v1/hq/tenants/{tenant['customer_id']}/integrations"
    payload = {
        "whatsapp_phone_number_id": "wa_rbac_phone_001",
        "waba_access_token": "EAAG_RBAC_SECRET_TOKEN",
        "cashfree_vendor_id": "cf_vendor_rbac_001",
    }

    # Unauthenticated -> 401
    unauth = await client.patch(endpoint, json=payload)
    assert unauth.status_code == 401

    # OWNER -> 403
    owner_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant["customer_id"],
        turf_id=tenant["turf_id"],
        is_demo=False,
        sub=tenant["owner_user_id"],
        mobile="9844000001",
    )
    owner_resp = await client.patch(endpoint, json=payload, headers=owner_headers)
    assert owner_resp.status_code == 403

    # MANAGER -> 403
    mgr_headers = make_auth_headers(
        role="MANAGER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-manager-002",
        mobile="8888888888",
    )
    mgr_resp = await client.patch(endpoint, json=payload, headers=mgr_headers)
    assert mgr_resp.status_code == 403

    # CARETAKER -> 403
    ct_headers = make_auth_headers(
        role="CARETAKER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-caretaker-003",
        mobile="7777777777",
    )
    ct_resp = await client.patch(endpoint, json=payload, headers=ct_headers)
    assert ct_resp.status_code == 403

    # SUPER_ADMIN -> 200
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    sa_resp = await client.patch(endpoint, json=payload, headers=sa_headers)
    assert sa_resp.status_code == 200, sa_resp.text


@pytest.mark.asyncio
async def test_hq_integrations_fernet_encryption_no_token_leak_and_unique_phone_id(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Requirement 4B: Integrations endpoint encrypts waba_access_token via Fernet, sets
    waba_token_configured=True, never leaks raw or encrypted tokens in PATCH or GET /hq/tenants,
    and returns HTTP 400 on duplicate whatsapp_phone_number_id.
    """
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    tenant_a = await _onboard_tenant(
        client,
        name="Encrypted Turf A",
        turf_name="Encrypted Arena A",
        owner_mobile="9855000001",
    )
    tenant_b = await _onboard_tenant(
        client,
        name="Encrypted Turf B",
        turf_name="Encrypted Arena B",
        owner_mobile="9855000002",
    )

    raw_waba_token = "EAAG_SUPER_SECRET_PER_VENUE_WABA_TOKEN_998877"
    unique_phone_id = "wa_unique_phone_id_777"

    # 1) Configure integrations for Tenant A
    patch_a = await client.patch(
        f"/api/v1/hq/tenants/{tenant_a['customer_id']}/integrations",
        json={
            "whatsapp_phone_number_id": unique_phone_id,
            "waba_access_token": raw_waba_token,
            "cashfree_vendor_id": "cf_vendor_enc_a",
        },
        headers=sa_headers,
    )
    assert patch_a.status_code == 200, patch_a.text
    patch_a_data = patch_a.json()
    assert patch_a_data["customer_id"] == tenant_a["customer_id"]
    assert patch_a_data["turf_id"] == tenant_a["turf_id"]
    assert patch_a_data["whatsapp_phone_number_id"] == unique_phone_id
    assert patch_a_data["cashfree_vendor_id"] == "cf_vendor_enc_a"
    assert patch_a_data["waba_token_configured"] is True

    # Verify Fernet ciphertext stored in DB decrypts back to raw token
    db_session.expire_all()
    turf_a = (
        await db_session.execute(
            select(Turf).where(Turf.id == uuid.UUID(tenant_a["turf_id"]))
        )
    ).scalar_one()
    encrypted_val = turf_a.waba_access_token_enc
    assert encrypted_val is not None
    assert encrypted_val != raw_waba_token
    assert raw_waba_token not in encrypted_val
    assert decrypt_waba_token(encrypted_val) == raw_waba_token
    # Double-check encrypt_waba_token round-trips cleanly
    assert decrypt_waba_token(encrypt_waba_token(raw_waba_token)) == raw_waba_token

    # Verify ZERO leakage of raw token or encrypted ciphertext in PATCH response
    assert "waba_access_token" not in patch_a_data
    assert "waba_access_token_enc" not in patch_a_data
    assert raw_waba_token not in patch_a.text
    assert encrypted_val not in patch_a.text

    # Verify ZERO leakage and waba_token_configured=True in GET /api/v1/hq/tenants
    list_resp = await client.get("/api/v1/hq/tenants?include_demo=true", headers=sa_headers)
    assert list_resp.status_code == 200
    assert raw_waba_token not in list_resp.text
    assert encrypted_val not in list_resp.text

    listed_a = next(
        t for t in list_resp.json() if t["customer_id"] == tenant_a["customer_id"]
    )
    assert listed_a["whatsapp_phone_number_id"] == unique_phone_id
    assert listed_a["cashfree_vendor_id"] == "cf_vendor_enc_a"
    assert listed_a["waba_token_configured"] is True
    assert listed_a["turfs"][0]["waba_token_configured"] is True
    assert "waba_access_token" not in listed_a
    assert "waba_access_token_enc" not in listed_a["turfs"][0]

    # 2) Duplicate whatsapp_phone_number_id on Tenant B -> HTTP 400
    dup_resp = await client.patch(
        f"/api/v1/hq/tenants/{tenant_b['customer_id']}/integrations",
        json={"whatsapp_phone_number_id": unique_phone_id},
        headers=sa_headers,
    )
    assert dup_resp.status_code == 400, dup_resp.text

    # 3) Clearing waba_access_token resets waba_token_configured=False
    clear_resp = await client.patch(
        f"/api/v1/hq/tenants/{tenant_a['customer_id']}/integrations",
        json={"waba_access_token": ""},
        headers=sa_headers,
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["waba_token_configured"] is False

    # 4) Non-existent customer_id -> HTTP 404
    not_found_resp = await client.patch(
        "/api/v1/hq/tenants/cust_missing_999/integrations",
        json={"cashfree_vendor_id": "cf_none"},
        headers=sa_headers,
    )
    assert not_found_resp.status_code == 404


# ==========================================
# 5. END-TO-END PHASE 1B LIVE TENANT FLOW
# ==========================================


@pytest.mark.asyncio
async def test_phase1b_end_to_end_live_venue_routing_split_and_revenue(
    client: AsyncClient,
    db_session: AsyncSession,
    spy_whatsapp_client,
    cashfree_dual_keys,
    monkeypatch,
):
    """End-to-End Scenario: SUPER_ADMIN onboards Live Venue -> configures WABA & Cashfree Easy
    Split integrations -> customer books via dedicated WhatsApp number -> Live Cashfree payment
    link created with Easy Split -> Live-signed Cashfree webhook settles slot & records
    EASY_SPLIT_SCHEDULED -> HQ revenue summary reflects exact booked hours and ACTIVE Easy Split.
    """
    captured_cf: list[dict[str, Any]] = []

    def cf_mock_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_cf.append({"url": str(request.url), "body": body})
        return httpx.Response(
            200,
            json={
                "cf_link_id": 887766,
                "link_id": body["link_id"],
                "link_url": f"https://payments.cashfree.com/links/{body['link_id']}",
                "link_status": "ACTIVE",
            },
        )

    monkeypatch.setattr(cashfree_service, "_transport", httpx.MockTransport(cf_mock_handler))

    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    # 1. Onboard Live Venue
    tenant = await _onboard_tenant(
        client,
        name="Premier Pitch Club",
        turf_name="Premier Arena",
        owner_mobile="9866000001",
        hourly_rate_standard=1200.0,
        hourly_rate_prime=1800.0,
    )
    turf_uuid = uuid.UUID(tenant["turf_id"])
    cust_id = tenant["customer_id"]

    # 2. Configure WhatsApp phone_number_id, WABA token (Fernet encrypted), and Cashfree vendor_id
    venue_phone_id = "wa_premier_live_888"
    venue_waba_token = "EAAG_PREMIER_LIVE_TOKEN_888"
    venue_vendor_id = "cf_vendor_premier_888"

    int_resp = await client.patch(
        f"/api/v1/hq/tenants/{cust_id}/integrations",
        json={
            "whatsapp_phone_number_id": venue_phone_id,
            "waba_access_token": venue_waba_token,
            "cashfree_vendor_id": venue_vendor_id,
        },
        headers=sa_headers,
    )
    assert int_resp.status_code == 200
    assert int_resp.json()["waba_token_configured"] is True

    # 3. Customer holds a 2-hour prime slot via dedicated WhatsApp number & requests advance link
    player_phone = "+919866123456"
    ground_id = _pick_standard_ground_id()
    target_date = (datetime.now(timezone.utc).date() + timedelta(days=2)).isoformat()

    for reply_id, rtype in [
        (f"ground_{ground_id}", "list_reply"),
        (f"date_{target_date}", "button_reply"),
        ("time_20:00_120", "list_reply"),
        ("pay_adv_premier", "button_reply"),
    ]:
        await whatsapp_module.process_single_whatsapp_message(
            _interactive_reply_msg(player_phone, reply_id, rtype),
            metadata={"phone_number_id": venue_phone_id},
            db=db_session,
        )

    assert all(c.token == venue_waba_token for c in spy_whatsapp_client.instances)
    assert len(captured_cf) == 1
    assert captured_cf[0]["url"] == f"{CASHFREE_LIVE_BASE_URL}/links"
    # 2-hr advance = ₹200; platform fee = 2 * ₹20 = ₹40; owner share = ₹160
    assert captured_cf[0]["body"]["order_splits"] == [
        {"vendor_id": venue_vendor_id, "amount": 160.0}
    ]
    created_link_id = captured_cf[0]["body"]["link_id"]

    # 4. Cashfree Live Webhook confirms settlement
    ts = str(int(time.time()))
    txn_id = f"cf_e2e_txn_{uuid.uuid4().hex[:8]}"
    webhook_payload = json.dumps(
        {
            "type": "PAYMENT_LINK_EVENT",
            "data": {
                "cf_link_id": 887766,
                "link_id": created_link_id,
                "link_status": "PAID",
                "link_amount": 200.00,
                "link_amount_paid": 200.00,
                "customer_details": {
                    "customer_phone": player_phone,
                    "customer_name": "Premier Captain",
                },
                "order": {"transaction_id": txn_id, "order_amount": 200.00},
                "link_notes": {
                    "turf_id": str(turf_uuid),
                    "customer_id": cust_id,
                    "is_demo": "false",
                    "payment_type": "ADVANCE",
                    "hours": "2",
                },
            },
        }
    ).encode("utf-8")

    wh_resp = await client.post(
        "/api/v1/payments/webhook/cashfree",
        content=webhook_payload,
        headers={
            "Content-Type": "application/json",
            "x-webhook-timestamp": ts,
            "x-webhook-signature": sign_cashfree_webhook(
                webhook_payload, ts, cashfree_dual_keys["live_secret"]
            ),
        },
    )
    assert wh_resp.status_code == 200, wh_resp.text
    wh_data = wh_resp.json()
    assert wh_data["status"] == "confirmed"
    assert wh_data["is_demo"] is False
    assert wh_data["settlement_status"] == "EASY_SPLIT_SCHEDULED"

    # 5. HQ Revenue Summary shows exact 2.0 booked hours, ₹40 platform fee, ₹160 owner payout, ACTIVE Easy Split
    rev_resp = await client.get(
        "/api/v1/hq/revenue-summary?include_demo=false",
        headers=sa_headers,
    )
    assert rev_resp.status_code == 200
    venue_summary = next(
        v for v in rev_resp.json()["venues"] if v["turf_id"] == str(turf_uuid)
    )
    assert venue_summary["booked_hours"] == 2.0
    assert venue_summary["gross_gmv"] == 200.0
    assert venue_summary["platform_fee_earned"] == 40.0
    assert venue_summary["owner_payout_total"] == 160.0
    assert venue_summary["easy_split_status"] == "ACTIVE"
