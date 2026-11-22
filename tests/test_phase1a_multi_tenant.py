"""PitchBox Phase 1A Multi-Tenant Core Test Suite.

Implements the 4-Tier Test Architecture:
- Tier 1: Feature Coverage (Equivalence Classes & Happy Paths)
- Tier 2: Boundary & Corner Cases
- Tier 3: Cross-Feature Combinations (Multi-Tenant Isolation & RBAC)
- Tier 4: Real-World End-to-End Tenant Lifecycle Scenarios
"""
import inspect
import uuid
from datetime import timedelta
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
from backend.app.models.base import Base
from backend.app.models.customer import Customer
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
from backend.app.models.pitch import Pitch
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

    await db_session.expire_all()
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
    assert float(summary["fee_cap_limit"]) == 2999.0
    assert len(summary["venues"]) >= 1
    venue = next(v for v in summary["venues"] if v["turf_id"] == str(turf_uuid))
    assert float(venue["gmv"]) == 2000.0
    assert float(venue["platform_fees"]) == 100.0
    assert venue["fee_cap_progress_pct"] > 0.0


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
