"""PitchBox Phase 1A Multi-Tenant Core Test Suite.

Implements the 4-Tier Test Architecture:
- Tier 1: Feature Coverage (Equivalence Classes & Happy Paths)
- Tier 2: Boundary & Corner Cases
- Tier 3: Cross-Feature Combinations (Multi-Tenant Isolation & RBAC)
- Tier 4: Real-World End-to-End Tenant Lifecycle Scenarios
"""
import inspect
import uuid
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest
import pytest_asyncio
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.core.database import get_db
from backend.app.main import app
from backend.app.models.base import Base, CheckinStatus, SlotStatus
from backend.app.models.booking import Booking
from backend.app.models.customer import Customer
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf
from backend.app.services import auth_service
from backend.app.services.auth_service import (
    UserAuthProfile,
    create_access_token,
    decode_access_token,
)

DEFAULT_CUSTOMER_ID: str = "cust_demo_001"
TEST_DATABASE_URL = "sqlite+aiosqlite://"


# ==========================================
# Fixtures & Helpers
# ==========================================

@pytest.fixture(autouse=True)
def isolated_staff_file(tmp_path, monkeypatch):
    """Isolates staff_users.json into a temporary directory per test function.
    Protects production data/staff_users.json from mutation.
    """
    temp_staff_file = tmp_path / "staff_users.json"
    monkeypatch.setattr(auth_service, "DATA_DIR", tmp_path)
    monkeypatch.setattr(auth_service, "STAFF_FILE", temp_staff_file)
    monkeypatch.setattr(auth_service, "_STAFF_CACHE", None)
    monkeypatch.setattr(auth_service, "_STAFF_CACHE_MTIME", 0.0)
    yield temp_staff_file
    monkeypatch.setattr(auth_service, "_STAFF_CACHE", None)
    monkeypatch.setattr(auth_service, "_STAFF_CACHE_MTIME", 0.0)


@pytest_asyncio.fixture(scope="function")
async def db_session():
    """Creates a clean in-memory SQLite database seeded with the default demo customer & turf."""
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
async def client(db_session):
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


# ==========================================
# TIER 1: Feature Coverage (Happy Paths)
# ==========================================

@pytest.mark.asyncio
async def test_tier1_super_admin_seed_auth(client: AsyncClient):
    """Tier 1.1: Login with seeded SUPER_ADMIN credentials returns valid token & profile."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"mobile": "9000000000", "password": "superadmin123"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["role"] == "SUPER_ADMIN"
    assert data["user"]["mobile"] == "9000000000"
    assert data["user"].get("is_demo") is False


@pytest.mark.asyncio
async def test_tier1_jwt_claims_structure(client: AsyncClient):
    """Tier 1.2: Decoded JWT contains all required multi-tenant claims."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"mobile": "9000000000", "password": "superadmin123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    claims = decode_access_token(token)

    assert claims["sub"] == "usr-superadmin-000" or claims.get("role") == "SUPER_ADMIN"
    assert claims["role"] == "SUPER_ADMIN"
    assert "customer_id" in claims
    assert "turf_id" in claims
    assert isinstance(claims.get("is_demo"), bool)
    assert claims["is_demo"] is False
    assert isinstance(claims.get("assigned_grounds"), list)
    assert "exp" in claims


@pytest.mark.asyncio
async def test_tier1_hq_rbac_super_admin_required(client: AsyncClient):
    """Tier 1.3: /api/v1/hq/tenants strictly enforces SUPER_ADMIN role."""
    # 1. Unauthenticated -> 401
    unauth_resp = await client.get("/api/v1/hq/tenants")
    assert unauth_resp.status_code == 401

    # 2. CARETAKER -> 403
    caretaker_headers = make_auth_headers(
        role="CARETAKER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-caretaker-003",
        mobile="7777777777",
    )
    caretaker_resp = await client.get("/api/v1/hq/tenants", headers=caretaker_headers)
    assert caretaker_resp.status_code == 403

    # 3. MANAGER -> 403
    manager_headers = make_auth_headers(
        role="MANAGER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-manager-002",
        mobile="8888888888",
    )
    manager_resp = await client.get("/api/v1/hq/tenants", headers=manager_headers)
    assert manager_resp.status_code == 403

    # 4. OWNER -> 403
    owner_headers = make_auth_headers(
        role="OWNER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-owner-001",
        mobile="9999999999",
    )
    owner_resp = await client.get("/api/v1/hq/tenants", headers=owner_headers)
    assert owner_resp.status_code == 403

    # 5. SUPER_ADMIN -> 200
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    sa_resp = await client.get("/api/v1/hq/tenants", headers=sa_headers)
    assert sa_resp.status_code == 200


@pytest.mark.asyncio
async def test_tier1_hq_onboard_tenant_success(client: AsyncClient, db_session: AsyncSession):
    """Tier 1.4: Onboarding a live tenant provisions Customer, Turf, 3 Pitches, Balance, and Owner."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    payload = {
        "name": "Apex Sports",
        "turf_name": "Apex Arena",
        "phone": "+919876543210",
        "owner_name": "Vikram Sharma",
        "owner_mobile": "9876543210",
        "hourly_rate_standard": 800.0,
        "hourly_rate_prime": 1200.0,
    }
    resp = await client.post("/api/v1/hq/tenants", json=payload, headers=sa_headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()

    assert data["customer_id"].startswith("cust_")
    assert data["turf_id"]
    assert data["owner_user_id"].startswith("usr-")
    assert len(data["one_time_password"]) >= 6
    assert data["must_reset_password"] is True
    assert data.get("is_demo") is False

    # Verify DB records
    cust_res = await db_session.execute(
        select(Customer).where(Customer.id == data["customer_id"])
    )
    cust = cust_res.scalar_one_or_none()
    assert cust is not None
    assert cust.name == "Apex Sports"
    assert cust.is_demo is False
    assert cust.is_active is True

    turf_uuid = uuid.UUID(data["turf_id"])
    turf_res = await db_session.execute(select(Turf).where(Turf.id == turf_uuid))
    turf = turf_res.scalar_one_or_none()
    assert turf is not None
    assert turf.customer_id == cust.id
    assert turf.name == "Apex Arena"
    assert turf.is_demo is False

    pitches_res = await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_uuid))
    pitches = pitches_res.scalars().all()
    assert len(pitches) == 3
    pitch_names = {p.name for p in pitches}
    assert pitch_names == {"5s Pitch A", "5s Pitch B", "Full 7s"}

    bal_res = await db_session.execute(
        select(TurfBalance).where(TurfBalance.turf_id == turf_uuid)
    )
    bal = bal_res.scalar_one_or_none()
    assert bal is not None
    assert bal.customer_id == cust.id


@pytest.mark.asyncio
async def test_tier1_hq_list_tenants_filtering(client: AsyncClient):
    """Tier 1.5: Listing tenants filters demo customer based on include_demo query param."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    # Onboard a live tenant first
    onboard_resp = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Kochi Kickers",
            "turf_name": "Kochi Arena",
            "phone": "+919876500001",
            "owner_name": "Rahul Menon",
            "owner_mobile": "9876500001",
            "hourly_rate_standard": 900.0,
            "hourly_rate_prime": 1400.0,
        },
        headers=sa_headers,
    )
    assert onboard_resp.status_code == 201
    live_cust_id = onboard_resp.json()["customer_id"]

    # include_demo=true returns both demo and live
    resp_all = await client.get("/api/v1/hq/tenants?include_demo=true", headers=sa_headers)
    assert resp_all.status_code == 200
    ids_all = {t["customer_id"] for t in resp_all.json()}
    assert DEFAULT_CUSTOMER_ID in ids_all
    assert live_cust_id in ids_all

    # include_demo=false returns only live tenants
    resp_live = await client.get("/api/v1/hq/tenants?include_demo=false", headers=sa_headers)
    assert resp_live.status_code == 200
    ids_live = {t["customer_id"] for t in resp_live.json()}
    assert DEFAULT_CUSTOMER_ID not in ids_live
    assert live_cust_id in ids_live


@pytest.mark.asyncio
async def test_tier1_hq_patch_tenant_status(client: AsyncClient, db_session: AsyncSession):
    """Tier 1.6: PATCH /api/v1/hq/tenants/{customer_id}/status updates subscription and active state."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    onboard_resp = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Calicut United",
            "turf_name": "Calicut Turf",
            "phone": "+919876500002",
            "owner_name": "Anand V",
            "owner_mobile": "9876500002",
        },
        headers=sa_headers,
    )
    assert onboard_resp.status_code == 201
    cust_id = onboard_resp.json()["customer_id"]

    patch_resp = await client.patch(
        f"/api/v1/hq/tenants/{cust_id}/status",
        json={"subscription_status": "ACTIVE", "is_active": False},
        headers=sa_headers,
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["customer_id"] == cust_id
    assert patched["subscription_status"] == "ACTIVE"
    assert patched["is_active"] is False

    res = db_session.expire_all()
    if inspect.isawaitable(res):
        await res
    cust = await db_session.get(Customer, cust_id)
    assert cust is not None
    assert cust.subscription_status == "ACTIVE"
    assert cust.is_active is False


@pytest.mark.asyncio
async def test_tier1_hq_revenue_summary(client: AsyncClient, db_session: AsyncSession):
    """Tier 1.7: GET /api/v1/hq/revenue-summary aggregates GMV, platform fees, and cap progress."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    onboard_resp = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Thrissur Titans",
            "turf_name": "Titans Arena",
            "phone": "+919876500003",
            "owner_name": "Suresh G",
            "owner_mobile": "9876500003",
        },
        headers=sa_headers,
    )
    assert onboard_resp.status_code == 201
    onboard_data = onboard_resp.json()
    turf_uuid = uuid.UUID(onboard_data["turf_id"])
    cust_id = onboard_data["customer_id"]

    # Seed escrow ledger record
    db_session.add(
        TurfEscrowLedger(
            turf_id=turf_uuid,
            customer_id=cust_id,
            total_collected=Decimal("2000.00"),
            platform_fee=Decimal("100.00"),
            turf_owner_share=Decimal("1900.00"),
            settlement_status="PENDING_KYC",
        )
    )
    bal_res = await db_session.execute(
        select(TurfBalance).where(TurfBalance.turf_id == turf_uuid)
    )
    bal = bal_res.scalar_one()
    bal.platform_revenue = Decimal("100.00")
    await db_session.commit()

    rev_resp = await client.get(
        "/api/v1/hq/revenue-summary?include_demo=false", headers=sa_headers
    )
    assert rev_resp.status_code == 200
    summary = rev_resp.json()
    assert float(summary["total_gmv"]) >= 2000.0
    assert float(summary["total_platform_fees"]) >= 100.0
    assert float(summary["total_booked_hours"]) >= 5.0
    assert "fee_cap_limit" not in summary
    assert len(summary["venues"]) >= 1
    venue = next(v for v in summary["venues"] if v["turf_id"] == str(turf_uuid))
    assert float(venue["gross_gmv"]) == 2000.0
    assert float(venue["platform_fee_earned"]) == 100.0
    assert float(venue["booked_hours"]) == 5.0
    assert float(venue["owner_payout_total"]) == 1900.0
    assert venue["easy_split_status"] in ("ACTIVE", "NOT_CONFIGURED")


@pytest.mark.asyncio
async def test_tier1_resolve_tenant_scope_isolation():
    """Tier 1.8: Direct unit test of resolve_tenant_scope dependency guard."""
    from backend.app.services.auth_service import resolve_tenant_scope

    owner_user = UserAuthProfile(
        id="usr-owner-live",
        name="Live Owner",
        mobile="9876543210",
        role="OWNER",
        customer_id="cust_live_001",
        turf_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        is_demo=False,
    )

    async def _call_scope(current_user: UserAuthProfile, requested_turf_id: str | None = None) -> str:
        res = resolve_tenant_scope(current_user=current_user, requested_turf_id=requested_turf_id)
        if inspect.iscoroutine(res):
            return await res
        return res

    # Matching requested_turf_id succeeds
    scoped_id = await _call_scope(
        owner_user,
        requested_turf_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
    )
    assert scoped_id == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    # Mismatched requested_turf_id raises 403
    with pytest.raises(HTTPException) as exc_info:
        await _call_scope(
            owner_user,
            requested_turf_id="11111111-2222-3333-4444-555555555555",
        )
    assert exc_info.value.status_code == 403
    assert "Cross-tenant access denied" in exc_info.value.detail

    # SUPER_ADMIN can target any requested_turf_id
    super_admin = UserAuthProfile(
        id="usr-superadmin-000",
        name="HQ Admin",
        mobile="9000000000",
        role="SUPER_ADMIN",
        customer_id="cust_hq_000",
        turf_id=None,
        is_demo=False,
    )
    sa_scoped = await _call_scope(
        super_admin,
        requested_turf_id="11111111-2222-3333-4444-555555555555",
    )
    assert sa_scoped == "11111111-2222-3333-4444-555555555555"


# ==========================================
# TIER 2: Boundary & Corner Cases
# ==========================================

@pytest.mark.asyncio
async def test_tier2_super_admin_invalid_credentials(client: AsyncClient):
    """Tier 2.1: SUPER_ADMIN login with wrong password returns HTTP 401."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"mobile": "9000000000", "password": "wrong_password_123"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_tier2_malformed_or_expired_jwt(client: AsyncClient):
    """Tier 2.2: Malformed or expired JWT tokens are rejected with HTTP 401."""
    # Malformed token
    bad_resp = await client.get(
        "/api/v1/hq/tenants",
        headers={"Authorization": "Bearer invalid.token.payload"},
    )
    assert bad_resp.status_code == 401

    # Expired token
    expired_token = create_access_token(
        {
            "sub": "usr-superadmin-000",
            "mobile": "9000000000",
            "role": "SUPER_ADMIN",
            "name": "PitchBox HQ Admin",
        },
        expires_delta=timedelta(minutes=-10),
    )
    exp_resp = await client.get(
        "/api/v1/hq/tenants",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_resp.status_code == 401


@pytest.mark.asyncio
async def test_tier2_hq_patch_nonexistent_tenant(client: AsyncClient):
    """Tier 2.3: Patching a non-existent customer_id returns HTTP 404."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    resp = await client.patch(
        "/api/v1/hq/tenants/cust_nonexistent_999/status",
        json={"subscription_status": "SUSPENDED", "is_active": False},
        headers=sa_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_tier2_hq_onboard_duplicate_mobile(client: AsyncClient):
    """Tier 2.4: Onboarding a tenant with an already-registered staff mobile returns 400 or 422."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    # 9999999999 is already seeded for Demo Owner
    resp = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Duplicate Owner Corp",
            "turf_name": "Dup Arena",
            "phone": "+919999999999",
            "owner_name": "Dup Owner",
            "owner_mobile": "9999999999",
        },
        headers=sa_headers,
    )
    assert resp.status_code in (400, 422)


@pytest.mark.asyncio
async def test_tier2_hq_revenue_summary_empty_ledger(client: AsyncClient):
    """Tier 2.5: Revenue summary with zero ledger transactions returns 0.00 without division errors."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    resp = await client.get(
        "/api/v1/hq/revenue-summary?include_demo=false", headers=sa_headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert float(data["total_gmv"]) == 0.0
    assert float(data["total_platform_fees"]) == 0.0


# ==========================================
# TIER 3: Cross-Feature Combinations
# ==========================================

@pytest.mark.asyncio
async def test_tier3_cross_tenant_access_denial(client: AsyncClient):
    """Tier 3.1: Owner of Tenant A is blocked (403) from querying Tenant B's slots."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    # Onboard Tenant A
    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Tenant A Sports",
            "turf_name": "Turf A",
            "phone": "+919810000001",
            "owner_name": "Owner A",
            "owner_mobile": "9810000001",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()

    # Onboard Tenant B
    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Tenant B Sports",
            "turf_name": "Turf B",
            "phone": "+919810000002",
            "owner_name": "Owner B",
            "owner_mobile": "9810000002",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()

    owner_a_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_a["customer_id"],
        turf_id=tenant_a["turf_id"],
        is_demo=False,
        sub=tenant_a["owner_user_id"],
        mobile="9810000001",
        name="Owner A",
    )

    # Owner A accesses own Turf A -> 200 OK
    own_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={tenant_a['turf_id']}&target_date=2026-04-01",
        headers=owner_a_headers,
    )
    assert own_resp.status_code == 200

    # Owner A attempts to access Turf B -> 403 Forbidden
    cross_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={tenant_b['turf_id']}&target_date=2026-04-01",
        headers=owner_a_headers,
    )
    assert cross_resp.status_code == 403


@pytest.mark.asyncio
async def test_tier3_staff_cannot_access_demo_turf(client: AsyncClient):
    """Tier 3.2: Live tenant staff cannot query or modify the Demo Turf."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    resp_live = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Live Facility",
            "turf_name": "Live Pitch",
            "phone": "+919820000001",
            "owner_name": "Live Owner",
            "owner_mobile": "9820000001",
        },
        headers=sa_headers,
    )
    assert resp_live.status_code == 201
    live_data = resp_live.json()

    live_owner_headers = make_auth_headers(
        role="OWNER",
        customer_id=live_data["customer_id"],
        turf_id=live_data["turf_id"],
        is_demo=False,
        sub=live_data["owner_user_id"],
        mobile="9820000001",
        name="Live Owner",
    )

    demo_access_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={DEFAULT_TURF_ID}&target_date=2026-04-01",
        headers=live_owner_headers,
    )
    assert demo_access_resp.status_code == 403


@pytest.mark.asyncio
async def test_tier3_super_admin_dual_access(client: AsyncClient):
    """Tier 3.3: SUPER_ADMIN can access both Demo Turf and any Live Tenant Turf."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    resp_live = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Dual Check Facility",
            "turf_name": "Dual Pitch",
            "phone": "+919830000001",
            "owner_name": "Dual Owner",
            "owner_mobile": "9830000001",
        },
        headers=sa_headers,
    )
    assert resp_live.status_code == 201
    live_turf_id = resp_live.json()["turf_id"]

    # Access Demo Turf
    demo_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={DEFAULT_TURF_ID}&target_date=2026-04-01",
        headers=sa_headers,
    )
    assert demo_resp.status_code == 200

    # Access Live Tenant Turf
    live_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={live_turf_id}&target_date=2026-04-01",
        headers=sa_headers,
    )
    assert live_resp.status_code == 200


@pytest.mark.asyncio
async def test_tier3_suspended_tenant_rejection(client: AsyncClient):
    """Tier 3.4: Suspending a tenant via HQ PATCH disables their staff login and API access."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")
    onboard_resp = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Suspendable Sports",
            "turf_name": "Suspend Arena",
            "phone": "+919840000001",
            "owner_name": "Suspend Owner",
            "owner_mobile": "9840000001",
        },
        headers=sa_headers,
    )
    assert onboard_resp.status_code == 201
    tenant = onboard_resp.json()

    owner_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant["customer_id"],
        turf_id=tenant["turf_id"],
        is_demo=False,
        sub=tenant["owner_user_id"],
        mobile="9840000001",
        name="Suspend Owner",
    )

    # Suspend tenant via HQ PATCH
    patch_resp = await client.patch(
        f"/api/v1/hq/tenants/{tenant['customer_id']}/status",
        json={"subscription_status": "SUSPENDED", "is_active": False},
        headers=sa_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_active"] is False

    # Suspended owner access is rejected
    crm_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={tenant['turf_id']}&target_date=2026-04-01",
        headers=owner_headers,
    )
    assert crm_resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_tier3_idor_drain_offline_settlements_cross_tenant_rejected(
    client: AsyncClient, db_session: AsyncSession
):
    """Tier 3.5 (IDOR 1): Settle offline rejects cross-tenant booking settlement attempts with 403."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    # Onboard Tenant A
    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Alpha",
            "turf_name": "Turf Alpha",
            "phone": "+919830000001",
            "owner_name": "Owner Alpha",
            "owner_mobile": "9830000001",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()
    turf_a_uuid = uuid.UUID(tenant_a["turf_id"])

    # Onboard Tenant B
    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Beta",
            "turf_name": "Turf Beta",
            "phone": "+919830000002",
            "owner_name": "Owner Beta",
            "owner_mobile": "9830000002",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()

    # Create slot and booking under Tenant A
    pitch_a_res = await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_a_uuid))
    pitch_a = pitch_a_res.scalars().first()

    now_utc = datetime.now(timezone.utc)
    slot_a = Slot(
        id=uuid.uuid4(),
        turf_id=turf_a_uuid,
        pitch_id=pitch_a.id,
        start_time=now_utc - timedelta(hours=2),
        end_time=now_utc - timedelta(hours=1),
        status=SlotStatus.BOOKED.value,
        price=Decimal("1000.00"),
    )
    db_session.add(slot_a)
    await db_session.flush()

    booking_a = Booking(
        id=uuid.uuid4(),
        customer_id=tenant_a["customer_id"],
        turf_id=turf_a_uuid,
        pitch_id=pitch_a.id,
        slot_id=slot_a.id,
        booking_ref="PB-IDOR-A1",
        customer_phone="+919830000011",
        customer_name="Alpha Team",
        total_amount=Decimal("1000.00"),
        advance_paid=Decimal("100.00"),
        balance_due=Decimal("900.00"),
        checkin_status=CheckinStatus.PENDING.value,
    )
    db_session.add(booking_a)
    await db_session.commit()

    # Tenant B Caretaker / Owner attempts to settle Tenant A's booking
    owner_b_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_b["customer_id"],
        turf_id=tenant_b["turf_id"],
        is_demo=False,
        sub=tenant_b["owner_user_id"],
        mobile="9830000002",
        name="Owner Beta",
    )

    batch_payload = {
        "turf_id": tenant_b["turf_id"],
        "settlements": [
            {
                "booking_id": str(booking_a.id),
                "payment_mode": "CASH",
                "settled_amount": 900.0,
                "local_timestamp": now_utc.isoformat(),
                "swipe_token": "SWIPE-ATTACK-001",
            }
        ],
    }
    settle_resp = await client.post(
        "/api/v1/crm/settle-offline",
        json=batch_payload,
        headers=owner_b_headers,
    )
    assert settle_resp.status_code == 403
    assert "Cross-tenant" in settle_resp.text

    # Verify Tenant A booking was not modified
    b_res = await db_session.execute(select(Booking).where(Booking.id == booking_a.id))
    b_verify = b_res.scalar_one_or_none()
    assert b_verify is not None
    assert b_verify.settled_at is None


@pytest.mark.asyncio
async def test_tier3_idor_no_show_release_cross_tenant_rejected(
    client: AsyncClient, db_session: AsyncSession
):
    """Tier 3.6 (IDOR 2): No-show release rejects cross-tenant release attempts with 403."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Gamma",
            "turf_name": "Turf Gamma",
            "phone": "+919830000003",
            "owner_name": "Owner Gamma",
            "owner_mobile": "9830000003",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()
    turf_a_uuid = uuid.UUID(tenant_a["turf_id"])

    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Delta",
            "turf_name": "Turf Delta",
            "phone": "+919830000004",
            "owner_name": "Owner Delta",
            "owner_mobile": "9830000004",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()

    pitch_a_res = await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_a_uuid))
    pitch_a = pitch_a_res.scalars().first()

    now_utc = datetime.now(timezone.utc)
    slot_a = Slot(
        id=uuid.uuid4(),
        turf_id=turf_a_uuid,
        pitch_id=pitch_a.id,
        start_time=now_utc + timedelta(hours=1),
        end_time=now_utc + timedelta(hours=2),
        status=SlotStatus.BOOKED.value,
        price=Decimal("1000.00"),
    )
    db_session.add(slot_a)
    await db_session.commit()

    owner_b_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_b["customer_id"],
        turf_id=tenant_b["turf_id"],
        is_demo=False,
        sub=tenant_b["owner_user_id"],
        mobile="9830000004",
        name="Owner Delta",
    )

    # Attempt 1: Owner B tries to release Tenant A's slot by passing Tenant B's turf_id (precedence bypass attempt)
    rel_resp1 = await client.post(
        "/api/v1/crm/no-show-release",
        json={
            "slot_id": str(slot_a.id),
            "turf_id": tenant_b["turf_id"],
        },
        headers=owner_b_headers,
    )
    assert rel_resp1.status_code == 403

    # Attempt 2: Owner B tries to release Tenant A's slot by passing Tenant A's turf_id
    rel_resp2 = await client.post(
        "/api/v1/crm/no-show-release",
        json={
            "slot_id": str(slot_a.id),
            "turf_id": tenant_a["turf_id"],
        },
        headers=owner_b_headers,
    )
    assert rel_resp2.status_code == 403

    # Verify Tenant A slot status was not altered to AVAILABLE
    s_res = await db_session.execute(select(Slot).where(Slot.id == slot_a.id))
    s_verify = s_res.scalar_one_or_none()
    assert s_verify is not None
    assert s_verify.status == SlotStatus.BOOKED.value


@pytest.mark.asyncio
async def test_tier3_idor_live_ping_foreign_slot_rejected(
    client: AsyncClient, db_session: AsyncSession
):
    """Tier 3.7 (IDOR 3): Live availability ping rejects foreign slot IDs with 403."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Epsilon",
            "turf_name": "Turf Epsilon",
            "phone": "+919830000005",
            "owner_name": "Owner Epsilon",
            "owner_mobile": "9830000005",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()
    turf_a_uuid = uuid.UUID(tenant_a["turf_id"])

    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Zeta",
            "turf_name": "Turf Zeta",
            "phone": "+919830000006",
            "owner_name": "Owner Zeta",
            "owner_mobile": "9830000006",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()

    pitch_a_res = await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_a_uuid))
    pitch_a = pitch_a_res.scalars().first()

    now_utc = datetime.now(timezone.utc)
    slot_a = Slot(
        id=uuid.uuid4(),
        turf_id=turf_a_uuid,
        pitch_id=pitch_a.id,
        start_time=now_utc + timedelta(hours=3),
        end_time=now_utc + timedelta(hours=4),
        status=SlotStatus.AVAILABLE.value,
        price=Decimal("1000.00"),
    )
    db_session.add(slot_a)
    await db_session.commit()

    owner_b_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_b["customer_id"],
        turf_id=tenant_b["turf_id"],
        is_demo=False,
        sub=tenant_b["owner_user_id"],
        mobile="9830000006",
        name="Owner Zeta",
    )

    # Owner B calls live-ping on Tenant A's slot with Tenant B's turf_id
    ping_resp = await client.post(
        "/api/v1/crm/live-ping",
        json={
            "slot_id": str(slot_a.id),
            "turf_id": tenant_b["turf_id"],
            "mode": "CASH",
        },
        headers=owner_b_headers,
    )
    assert ping_resp.status_code == 403
    assert "Cross-tenant" in ping_resp.text

    # Verify slot was NOT locked into HELD
    s_res = await db_session.execute(select(Slot).where(Slot.id == slot_a.id))
    s_verify = s_res.scalar_one_or_none()
    assert s_verify is not None
    assert s_verify.status == SlotStatus.AVAILABLE.value


@pytest.mark.asyncio
async def test_tier3_idor_admin_users_foreign_turf_assignment_rejected(
    client: AsyncClient,
):
    """Tier 3.8 (IDOR 4): Admin user creation rejects foreign turf_id assignment by non-SUPER_ADMIN with 403."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Eta",
            "turf_name": "Turf Eta",
            "phone": "+919830000007",
            "owner_name": "Owner Eta",
            "owner_mobile": "9830000007",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()

    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Theta",
            "turf_name": "Turf Theta",
            "phone": "+919830000008",
            "owner_name": "Owner Theta",
            "owner_mobile": "9830000008",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()

    owner_a_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_a["customer_id"],
        turf_id=tenant_a["turf_id"],
        is_demo=False,
        sub=tenant_a["owner_user_id"],
        mobile="9830000007",
        name="Owner Eta",
    )

    # Owner A attempts to assign staff to Tenant B's turf
    bad_resp = await client.post(
        "/api/v1/admin/users",
        json={
            "name": "Intruder Caretaker",
            "mobile": "9830000099",
            "role": "CARETAKER",
            "turf_id": tenant_b["turf_id"],
            "customer_id": tenant_a["customer_id"],
            "password": "caretakerPass123",
        },
        headers=owner_a_headers,
    )
    assert bad_resp.status_code == 403
    assert "Cross-tenant turf assignment is forbidden" in bad_resp.text

    # Owner A assigns staff with their own turf_id -> 201 Created
    good_resp = await client.post(
        "/api/v1/admin/users",
        json={
            "name": "Legit Caretaker",
            "mobile": "9830000098",
            "role": "CARETAKER",
            "turf_id": tenant_a["turf_id"],
            "customer_id": tenant_a["customer_id"],
            "password": "caretakerPass123",
        },
        headers=owner_a_headers,
    )
    assert good_resp.status_code == 201
    assert good_resp.json()["turf_id"] == tenant_a["turf_id"]


@pytest.mark.asyncio
async def test_tier3_idor_public_slots_pii_redacted_for_foreign_tenant(
    client: AsyncClient,
):
    """Tier 3.9 (IDOR 5): Public slots endpoint redacts customer PII when queried by foreign staff."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Iota",
            "turf_name": "Turf Iota",
            "phone": "+919830000009",
            "owner_name": "Owner Iota",
            "owner_mobile": "9830000009",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()

    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Kappa",
            "turf_name": "Turf Kappa",
            "phone": "+919830000010",
            "owner_name": "Owner Kappa",
            "owner_mobile": "9830000010",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()

    owner_a_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_a["customer_id"],
        turf_id=tenant_a["turf_id"],
        is_demo=False,
        sub=tenant_a["owner_user_id"],
        mobile="9830000009",
        name="Owner Iota",
    )
    owner_b_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_b["customer_id"],
        turf_id=tenant_b["turf_id"],
        is_demo=False,
        sub=tenant_b["owner_user_id"],
        mobile="9830000010",
        name="Owner Kappa",
    )

    # Owner A creates an active booking via CRM endpoint with IST-aligned hour
    ist_tz = timezone(timedelta(hours=5, minutes=30))
    start_dt_ist = datetime.now(ist_tz).replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)
    end_dt_ist = start_dt_ist + timedelta(hours=1)
    start_dt = start_dt_ist.astimezone(timezone.utc)
    end_dt = end_dt_ist.astimezone(timezone.utc)

    b_resp = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": tenant_a["turf_id"],
            "ground_id": "MCGA",
            "pitch_type": "7s Football",
            "customer_name": "High Profile VIP",
            "customer_phone": "+919830000019",
            "start_time": start_dt.isoformat(),
            "end_time": end_dt.isoformat(),
            "advance_paid": 100.0,
            "payment_mode": "UPI_SOUNDBOX",
        },
        headers=owner_a_headers,
    )
    assert b_resp.status_code == 201
    booking_ref = b_resp.json()["booking_ref"]

    # 1. Unauthenticated query -> PII redacted
    unauth_resp = await client.get(f"/api/v1/slots/{tenant_a['turf_id']}")
    assert unauth_resp.status_code == 200
    for s in unauth_resp.json():
        assert "customer_name" not in s
        assert "booking_ref" not in s

    # 2. Foreign tenant staff query -> PII redacted
    foreign_resp = await client.get(
        f"/api/v1/slots/{tenant_a['turf_id']}",
        headers=owner_b_headers,
    )
    assert foreign_resp.status_code == 200
    for s in foreign_resp.json():
        assert "customer_name" not in s
        assert "booking_ref" not in s

    # 3. Same tenant staff query -> PII visible
    own_resp = await client.get(
        f"/api/v1/slots/{tenant_a['turf_id']}",
        headers=owner_a_headers,
    )
    assert own_resp.status_code == 200
    vip_slots = [s for s in own_resp.json() if s.get("booking_ref") == booking_ref]
    assert len(vip_slots) > 0
    assert vip_slots[0]["customer_name"] == "High Profile VIP"

    # 4. SUPER_ADMIN query -> PII visible
    sa_resp = await client.get(
        f"/api/v1/slots/{tenant_a['turf_id']}",
        headers=sa_headers,
    )
    assert sa_resp.status_code == 200
    sa_vip = [s for s in sa_resp.json() if s.get("booking_ref") == booking_ref]
    assert len(sa_vip) > 0
    assert sa_vip[0]["customer_name"] == "High Profile VIP"


@pytest.mark.asyncio
async def test_tier3_idor_hq_router_dependency_super_admin_enforced(
    client: AsyncClient,
):
    """Tier 3.10 (IDOR 6): PitchBox HQ router dependencies enforce SUPER_ADMIN role defense-in-depth."""
    from backend.app.api.v1.hq import router as hq_router

    # Verify router-level dependencies definition
    assert len(hq_router.dependencies) > 0

    # Test that non-SUPER_ADMIN staff cannot access HQ endpoints
    owner_headers = make_auth_headers(
        role="OWNER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-owner-001",
        mobile="9999999999",
    )
    caretaker_headers = make_auth_headers(
        role="CARETAKER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-caretaker-003",
        mobile="7777777777",
    )
    manager_headers = make_auth_headers(
        role="MANAGER",
        customer_id=DEFAULT_CUSTOMER_ID,
        turf_id=str(DEFAULT_TURF_ID),
        is_demo=True,
        sub="usr-manager-002",
        mobile="8888888888",
    )

    resp_owner = await client.get("/api/v1/hq/tenants", headers=owner_headers)
    assert resp_owner.status_code == 403

    resp_ct = await client.get("/api/v1/hq/revenue-summary", headers=caretaker_headers)
    assert resp_ct.status_code == 403

    resp_mgr = await client.get("/api/v1/hq/tenants", headers=manager_headers)
    assert resp_mgr.status_code == 403


@pytest.mark.asyncio
async def test_tier3_idor_no_show_release_asymmetric_slot_booking_rejected(
    client: AsyncClient, db_session: AsyncSession
):
    """Tier 3.11 (IDOR): No-show release rejects asymmetric cross-tenant slot/booking pairs with 403."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Asym A",
            "turf_name": "Turf Asym A",
            "phone": "+919830000021",
            "owner_name": "Owner Asym A",
            "owner_mobile": "9830000021",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()
    turf_a_uuid = uuid.UUID(tenant_a["turf_id"])

    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Asym B",
            "turf_name": "Turf Asym B",
            "phone": "+919830000022",
            "owner_name": "Owner Asym B",
            "owner_mobile": "9830000022",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()
    turf_b_uuid = uuid.UUID(tenant_b["turf_id"])

    pitch_a_res = await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_a_uuid))
    pitch_a = pitch_a_res.scalars().first()

    pitch_b_res = await db_session.execute(select(Pitch).where(Pitch.turf_id == turf_b_uuid))
    pitch_b = pitch_b_res.scalars().first()

    now_utc = datetime.now(timezone.utc)
    slot_a = Slot(
        id=uuid.uuid4(),
        turf_id=turf_a_uuid,
        pitch_id=pitch_a.id,
        start_time=now_utc + timedelta(hours=1),
        end_time=now_utc + timedelta(hours=2),
        status=SlotStatus.BOOKED.value,
        price=Decimal("1000.00"),
    )
    booking_a = Booking(
        id=uuid.uuid4(),
        customer_id=tenant_a["customer_id"],
        booking_ref="PB-ASYM-A",
        turf_id=turf_a_uuid,
        pitch_id=pitch_a.id,
        slot_id=slot_a.id,
        customer_phone="+919830000021",
        customer_name="Squad Asym A",
        duration_minutes=60,
        total_amount=Decimal("1000.00"),
        discount=Decimal("0.00"),
        advance_paid=Decimal("100.00"),
        balance_due=Decimal("900.00"),
        checkin_status=CheckinStatus.PENDING.value,
    )
    db_session.add_all([slot_a, booking_a])

    slot_b = Slot(
        id=uuid.uuid4(),
        turf_id=turf_b_uuid,
        pitch_id=pitch_b.id,
        start_time=now_utc + timedelta(hours=1),
        end_time=now_utc + timedelta(hours=2),
        status=SlotStatus.BOOKED.value,
        price=Decimal("1000.00"),
    )
    booking_b = Booking(
        id=uuid.uuid4(),
        customer_id=tenant_b["customer_id"],
        booking_ref="PB-ASYM-B",
        turf_id=turf_b_uuid,
        pitch_id=pitch_b.id,
        slot_id=slot_b.id,
        customer_phone="+919830000022",
        customer_name="Squad Asym B",
        duration_minutes=60,
        total_amount=Decimal("1000.00"),
        discount=Decimal("0.00"),
        advance_paid=Decimal("100.00"),
        balance_due=Decimal("900.00"),
        checkin_status=CheckinStatus.PENDING.value,
    )
    db_session.add_all([slot_b, booking_b])
    await db_session.commit()

    owner_b_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_b["customer_id"],
        turf_id=tenant_b["turf_id"],
        is_demo=False,
        sub=tenant_b["owner_user_id"],
        mobile="9830000022",
        name="Owner Asym B",
    )

    # Attack 1: Own slot_id (Tenant B) paired with foreign booking_id (Tenant A)
    resp1 = await client.post(
        "/api/v1/crm/no-show-release",
        json={
            "slot_id": str(slot_b.id),
            "booking_id": str(booking_a.id),
            "turf_id": tenant_b["turf_id"],
        },
        headers=owner_b_headers,
    )
    assert resp1.status_code == 403
    assert "Cross-tenant booking access denied" in resp1.text

    # Attack 2: Foreign slot_id (Tenant A) paired with own booking_id (Tenant B)
    resp2 = await client.post(
        "/api/v1/crm/no-show-release",
        json={
            "slot_id": str(slot_a.id),
            "booking_id": str(booking_b.id),
            "turf_id": tenant_b["turf_id"],
        },
        headers=owner_b_headers,
    )
    assert resp2.status_code == 403
    assert ("Cross-tenant slot access denied" in resp2.text or "Cross-tenant access denied" in resp2.text)

    # Verify neither foreign booking nor slot were altered
    b_verify = (await db_session.execute(select(Booking).where(Booking.id == booking_a.id))).scalar_one()
    assert b_verify.checkin_status == CheckinStatus.PENDING.value

    s_verify = (await db_session.execute(select(Slot).where(Slot.id == slot_a.id))).scalar_one()
    assert s_verify.status == SlotStatus.BOOKED.value


@pytest.mark.asyncio
async def test_tier3_idor_admin_users_formatted_super_admin_mobile_rejected(
    client: AsyncClient,
):
    """Tier 3.12 (IDOR): Admin user upsert rejects formatted SUPER_ADMIN mobile variants with 403."""
    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Kappa",
            "turf_name": "Turf Kappa",
            "phone": "+919830000010",
            "owner_name": "Owner Kappa",
            "owner_mobile": "9830000010",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()

    owner_a_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_a["customer_id"],
        turf_id=tenant_a["turf_id"],
        is_demo=False,
        sub=tenant_a["owner_user_id"],
        mobile="9830000010",
        name="Owner Kappa",
    )

    formatted_variants = [
        "+91 90000-00000",
        "+919000000000",
        "90000 00000",
        "+91 (900) 000-0000",
    ]
    for variant in formatted_variants:
        resp = await client.post(
            "/api/v1/admin/users",
            json={
                "name": "Malicious Hijacker",
                "mobile": variant,
                "role": "CARETAKER",
                "turf_id": tenant_a["turf_id"],
                "customer_id": tenant_a["customer_id"],
                "password": "hijackPassword123",
            },
            headers=owner_a_headers,
        )
        assert resp.status_code == 403
        assert "Cannot modify a SUPER_ADMIN account" in resp.text

    sa_account = auth_service.get_staff_by_mobile("9000000000")
    assert sa_account is not None
    assert sa_account["role"] == "SUPER_ADMIN"
    assert sa_account["name"] == "Super Admin (BoxMyPitch HQ)"


@pytest.mark.asyncio
async def test_tier3_idor_slots_in_memory_metadata_tenant_isolation(
    client: AsyncClient,
):
    """Tier 3.13 (IDOR): Slots generator isolates _BOOKING_EXT_METADATA across tenants."""
    from backend.app.api.v1.caretaker import _BOOKING_EXT_METADATA

    sa_headers = make_auth_headers(role="SUPER_ADMIN")

    resp_a = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Lambda",
            "turf_name": "Turf Lambda",
            "phone": "+919830000011",
            "owner_name": "Owner Lambda",
            "owner_mobile": "9830000011",
        },
        headers=sa_headers,
    )
    assert resp_a.status_code == 201
    tenant_a = resp_a.json()

    resp_b = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Arena Mu",
            "turf_name": "Turf Mu",
            "phone": "+919830000012",
            "owner_name": "Owner Mu",
            "owner_mobile": "9830000012",
        },
        headers=sa_headers,
    )
    assert resp_b.status_code == 201
    tenant_b = resp_b.json()

    owner_b_headers = make_auth_headers(
        role="OWNER",
        customer_id=tenant_b["customer_id"],
        turf_id=tenant_b["turf_id"],
        is_demo=False,
        sub=tenant_b["owner_user_id"],
        mobile="9830000012",
        name="Owner Mu",
    )

    now_utc = datetime.now(timezone.utc)
    target_date = (now_utc + timedelta(days=1)).strftime("%Y-%m-%d")
    slot_start = datetime.strptime(f"{target_date} 18:00", "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    slot_end = slot_start + timedelta(hours=1)

    meta_key = f"mock-meta-{uuid.uuid4()}"
    _BOOKING_EXT_METADATA[meta_key] = {
        "turf_id": tenant_a["turf_id"],
        "ground_id": "MCGA",
        "start_time": slot_start.isoformat(),
        "end_time": slot_end.isoformat(),
        "status": "Booked",
        "customer_name": "Secret Tenant A VIP",
        "booking_ref": "REF-SECRET-A",
        "source": "WALK_IN",
    }

    try:
        b_slots_resp = await client.get(
            f"/api/v1/crm/slots?turf_id={tenant_b['turf_id']}&target_date={target_date}&ground_id=MCGA",
            headers=owner_b_headers,
        )
        assert b_slots_resp.status_code == 200
        slots = b_slots_resp.json()

        for s in slots:
            assert s.get("customer_name") != "Secret Tenant A VIP"
            assert s.get("booking_ref") != "REF-SECRET-A"
    finally:
        _BOOKING_EXT_METADATA.pop(meta_key, None)


# ==========================================
# TIER 4: Real-World End-to-End Scenarios
# ==========================================

@pytest.mark.asyncio
async def test_tier4_complete_tenant_lifecycle(client: AsyncClient):
    """Tier 4.1: Complete end-to-end multi-tenant lifecycle from HQ login to tenant operation."""
    # Step 1: SUPER_ADMIN logs in
    sa_login = await client.post(
        "/api/v1/auth/login",
        json={"mobile": "9000000000", "password": "superadmin123"},
    )
    assert sa_login.status_code == 200
    sa_token = sa_login.json()["access_token"]
    sa_headers = {"Authorization": f"Bearer {sa_token}"}

    # Step 2: SUPER_ADMIN onboards "Strikers Arena"
    onboard_resp = await client.post(
        "/api/v1/hq/tenants",
        json={
            "name": "Strikers Sports Club",
            "turf_name": "Strikers Arena",
            "phone": "+919811122233",
            "owner_name": "Karthik Nair",
            "owner_mobile": "9811122233",
            "hourly_rate_standard": 1000.0,
            "hourly_rate_prime": 1500.0,
        },
        headers=sa_headers,
    )
    assert onboard_resp.status_code == 201
    onboard_data = onboard_resp.json()
    customer_id = onboard_data["customer_id"]
    turf_id = onboard_data["turf_id"]
    otp_password = onboard_data["one_time_password"]
    assert onboard_data["must_reset_password"] is True

    # Step 3: SUPER_ADMIN lists live tenants to confirm "Strikers Arena" is present
    list_resp = await client.get(
        "/api/v1/hq/tenants?include_demo=false", headers=sa_headers
    )
    assert list_resp.status_code == 200
    listed_ids = [t["customer_id"] for t in list_resp.json()]
    assert customer_id in listed_ids

    # Step 4: New Owner logs in with generated one-time password
    owner_login = await client.post(
        "/api/v1/auth/login",
        json={"mobile": "9811122233", "password": otp_password},
    )
    assert owner_login.status_code == 200
    owner_login_data = owner_login.json()
    assert owner_login_data["user"]["role"] == "OWNER"
    assert owner_login_data["user"]["customer_id"] == customer_id
    assert owner_login_data["user"]["turf_id"] == turf_id
    assert owner_login_data["user"]["must_reset_password"] is True
    owner_headers = {"Authorization": f"Bearer {owner_login_data['access_token']}"}

    # Step 5: Owner queries their own venue slots -> 200 OK
    own_slots_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={turf_id}&target_date=2026-04-01",
        headers=owner_headers,
    )
    assert own_slots_resp.status_code == 200

    # Step 6: Owner attempts to query Demo Turf slots -> 403 Forbidden
    demo_slots_resp = await client.get(
        f"/api/v1/crm/slots?turf_id={DEFAULT_TURF_ID}&target_date=2026-04-01",
        headers=owner_headers,
    )
    assert demo_slots_resp.status_code == 403

    # Step 7: SUPER_ADMIN updates subscription status to ACTIVE
    patch_resp = await client.patch(
        f"/api/v1/hq/tenants/{customer_id}/status",
        json={"subscription_status": "ACTIVE", "is_active": True},
        headers=sa_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["subscription_status"] == "ACTIVE"

    # Step 8: SUPER_ADMIN queries revenue summary to verify tenant venue is indexed
    rev_resp = await client.get(
        "/api/v1/hq/revenue-summary?include_demo=false", headers=sa_headers
    )
    assert rev_resp.status_code == 200
    venue_ids = [v["turf_id"] for v in rev_resp.json().get("venues", [])]
    assert turf_id in venue_ids
