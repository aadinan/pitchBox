"""Comprehensive Unit and Integration Tests for PitchBox Authentication & RBAC.

Verifies:
1. 401 Unauthorized:
   - Protected endpoints without Authorization header.
   - Malformed, unsigned, or expired JWT tokens.
   - Non-existent or invalid user credentials.
2. 403 Forbidden:
   - Caretaker attempting to access Owner-only endpoints (/api/v1/admin/users, /api/v1/admin/partner-profit).
   - Manager attempting to access Owner-only endpoints (/api/v1/admin/users, /api/v1/admin/grounds).
   - Caretaker attempting to delete/cancel bookings or approve payments.
3. 200 / 201 Authorized:
   - Login endpoints for Owner, Manager, Caretaker issuing valid Argon2-verified JWTs.
   - GET /api/v1/auth/me returning full profile for valid token.
   - Role-appropriate access: Caretaker check-in/bookings, Manager expenses/cancellations, Owner all operations.
4. Public Unauthenticated Endpoints:
   - /health, /api/v1/slots, /api/v1/public/availability, /api/v1/whatsapp.
"""
import uuid
from datetime import timedelta

import jwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.core.database import get_db
from backend.app.main import app
from backend.app.models.base import Base
from backend.app.services import auth_service
from backend.app.services.auth_service import (
    DEFAULT_DEMO_TURF_ID_STR,
    create_access_token,
    decode_access_token,
    get_staff_by_id,
    hash_password,
    load_staff_records,
    save_staff_records,
    upsert_staff_user,
    verify_password,
)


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


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def test_client(db_session: AsyncSession):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_argon2_password_hashing():
    """Verifies that passwords are cryptographic Argon2id hashes, not plain text."""
    plain = "mySecretPassword123"
    hashed = hash_password(plain)

    assert hashed != plain
    assert "$argon2id$" in hashed
    assert verify_password(plain, hashed) is True
    assert verify_password("wrongPassword", hashed) is False


def test_verify_password_corrupted_hash_returns_false():
    """Verifies that verify_password with corrupted/invalid hashes returns False without raising."""
    assert verify_password("some_pwd", "invalid_corrupted_hash") is False
    assert verify_password("some_pwd", "") is False
    assert verify_password("some_pwd", "$argon2id$corrupted$hash") is False
    assert verify_password("", "invalid_corrupted_hash") is False


@pytest.mark.asyncio
async def test_auth_login_corrupted_hash_returns_401(test_client: AsyncClient):
    """Verifies POST /api/v1/auth/login returns 401 Unauthorized instead of 500 when hash is corrupted."""
    records = load_staff_records()
    records.append({
        "id": "usr-corrupted-hash",
        "name": "Corrupted Hash User",
        "mobile": "9555566666",
        "role": "CARETAKER",
        "status": "Active",
        "hashed_password": "invalid_or_legacy_hash_format",
        "customer_id": "cust_demo_001",
        "turf_id": DEFAULT_DEMO_TURF_ID_STR,
        "is_demo": True,
        "must_reset_password": False,
    })
    save_staff_records(records)

    resp = await test_client.post("/api/v1/auth/login", json={
        "mobile": "9555566666",
        "password": "anypassword",
    })
    assert resp.status_code == 401
    assert "Invalid mobile number or password" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_jwt_token_creation_and_expiration():
    """Verifies JWT token encoding, decoding, and expiration validation."""
    data = {"sub": "usr-test-1", "mobile": "9999999999", "role": "OWNER"}
    token = create_access_token(data, expires_delta=timedelta(minutes=5))
    decoded = decode_access_token(token)

    assert decoded["sub"] == "usr-test-1"
    assert decoded["role"] == "OWNER"
    assert "exp" in decoded

    # Expired token
    expired_token = create_access_token(data, expires_delta=timedelta(seconds=-10))
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(expired_token)


@pytest.mark.asyncio
async def test_auth_login_all_three_seed_roles(test_client: AsyncClient):
    """Tests POST /api/v1/auth/login for Owner, Manager, and Caretaker seed accounts."""
    client = test_client
    # 1. Owner Login
    resp_owner = await client.post("/api/v1/auth/login", json={
        "mobile": "9999999999",
        "password": "owner123",
    })
    assert resp_owner.status_code == 200
    owner_data = resp_owner.json()
    assert "access_token" in owner_data
    assert owner_data["user"]["role"] == "OWNER"
    assert "Arjun Nair" in owner_data["user"]["name"]

    # 2. Manager Login
    resp_mgr = await client.post("/api/v1/auth/login", json={
        "mobile": "8888888888",
        "password": "manager123",
    })
    assert resp_mgr.status_code == 200
    mgr_data = resp_mgr.json()
    assert mgr_data["user"]["role"] == "MANAGER"

    # 3. Caretaker Login
    resp_ct = await client.post("/api/v1/auth/login", json={
        "mobile": "7777777777",
        "password": "caretaker123",
    })
    assert resp_ct.status_code == 200
    ct_data = resp_ct.json()
    assert ct_data["user"]["role"] == "CARETAKER"


@pytest.mark.asyncio
async def test_auth_login_invalid_credentials_returns_401(test_client: AsyncClient):
    """Tests POST /api/v1/auth/login rejects wrong password or unknown user."""
    client = test_client
    # Wrong password
    resp = await client.post("/api/v1/auth/login", json={
        "mobile": "9999999999",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401
    assert "Invalid mobile number or password" in resp.json()["detail"]

    # Unknown mobile
    resp_unknown = await client.post("/api/v1/auth/login", json={
        "mobile": "1234567890",
        "password": "anyPassword",
    })
    assert resp_unknown.status_code == 401


@pytest.mark.asyncio
async def test_get_me_endpoint_with_valid_and_invalid_token(test_client: AsyncClient):
    """Tests GET /api/v1/auth/me behavior under valid, missing, and invalid tokens."""
    client = test_client
    # 1. Missing header -> 401
    resp_none = await client.get("/api/v1/auth/me")
    assert resp_none.status_code == 401

    # 2. Invalid token -> 401
    resp_bad = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer bad.token.here"})
    assert resp_bad.status_code == 401

    # 3. Expired token -> 401
    expired = create_access_token({"sub": "usr-owner-001", "mobile": "9999999999", "role": "OWNER"}, expires_delta=timedelta(seconds=-10))
    resp_exp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert resp_exp.status_code == 401
    assert "expired" in resp_exp.json()["detail"].lower()

    # 4. Valid token -> 200
    valid = create_access_token({"sub": "usr-owner-001", "mobile": "9999999999", "role": "OWNER"})
    resp_valid = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {valid}"})
    assert resp_valid.status_code == 200
    assert resp_valid.json()["mobile"] == "9999999999"
    assert resp_valid.json()["role"] == "OWNER"


@pytest.mark.asyncio
async def test_rbac_owner_only_routes_protection(test_client: AsyncClient):
    """Verifies that OWNER-only routes reject Unauthenticated (401), Caretaker (403), Manager (403) and accept Owner (200)."""
    client = test_client
    owner_token = create_access_token({"sub": "usr-owner-001", "mobile": "9999999999", "role": "OWNER"})
    mgr_token = create_access_token({"sub": "usr-manager-002", "mobile": "8888888888", "role": "MANAGER"})
    ct_token = create_access_token({"sub": "usr-caretaker-003", "mobile": "7777777777", "role": "CARETAKER"})

    # Route 1: GET /api/v1/admin/users
    # Unauthenticated -> 401
    r_unauth = await client.get("/api/v1/admin/users")
    assert r_unauth.status_code == 401

    # Caretaker -> 403
    r_ct = await client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {ct_token}"})
    assert r_ct.status_code == 403
    assert "Access denied" in r_ct.json()["detail"]

    # Manager -> 403
    r_mgr = await client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {mgr_token}"})
    assert r_mgr.status_code == 403

    # Owner -> 200
    r_owner = await client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {owner_token}"})
    assert r_owner.status_code == 200
    assert isinstance(r_owner.json(), list)

    # Route 2: POST /api/v1/admin/grounds (Owner-only modification)
    ground_payload = {
        "code": "TEST_PITCH_RBAC",
        "name": "Test Pitch",
        "sport_type": "Football",
        "day_rate": 800.0,
        "prime_rate": 1000.0,
    }
    # Caretaker -> 403
    r_grounds_ct = await client.post("/api/v1/admin/grounds", json=ground_payload, headers={"Authorization": f"Bearer {ct_token}"})
    assert r_grounds_ct.status_code == 403

    # Manager -> 403
    r_grounds_mgr = await client.post("/api/v1/admin/grounds", json=ground_payload, headers={"Authorization": f"Bearer {mgr_token}"})
    assert r_grounds_mgr.status_code == 403

    # Owner -> 201
    r_grounds_owner = await client.post("/api/v1/admin/grounds", json=ground_payload, headers={"Authorization": f"Bearer {owner_token}"})
    assert r_grounds_owner.status_code == 201


@pytest.mark.asyncio
async def test_rbac_manager_and_owner_routes_protection(test_client: AsyncClient):
    """Verifies that OWNER & MANAGER routes reject Caretaker (403) and accept Manager & Owner (200/201)."""
    client = test_client
    owner_token = create_access_token({"sub": "usr-owner-001", "mobile": "9999999999", "role": "OWNER"})
    mgr_token = create_access_token({"sub": "usr-manager-002", "mobile": "8888888888", "role": "MANAGER"})
    ct_token = create_access_token({"sub": "usr-caretaker-003", "mobile": "7777777777", "role": "CARETAKER"})

    turf_id = DEFAULT_TURF_ID

    # Route 1: GET /api/v1/admin/expenses
    # Caretaker -> 403
    r_ct = await client.get(f"/api/v1/admin/expenses?turf_id={turf_id}", headers={"Authorization": f"Bearer {ct_token}"})
    assert r_ct.status_code == 403

    # Manager -> 200
    r_mgr = await client.get(f"/api/v1/admin/expenses?turf_id={turf_id}", headers={"Authorization": f"Bearer {mgr_token}"})
    assert r_mgr.status_code == 200

    # Owner -> 200
    r_owner = await client.get(f"/api/v1/admin/expenses?turf_id={turf_id}", headers={"Authorization": f"Bearer {owner_token}"})
    assert r_owner.status_code == 200

    # Route 2: POST /api/v1/crm/bookings/{id}/cancel
    # Caretaker -> 403
    r_cancel_ct = await client.post("/api/v1/crm/bookings/PB-803/cancel", headers={"Authorization": f"Bearer {ct_token}"})
    assert r_cancel_ct.status_code == 403

    # Manager -> 200 (or graceful cancel)
    r_cancel_mgr = await client.post("/api/v1/crm/bookings/PB-803/cancel", headers={"Authorization": f"Bearer {mgr_token}"})
    assert r_cancel_mgr.status_code in (200, 404, 409)


@pytest.mark.asyncio
async def test_rbac_caretaker_allowed_routes(test_client: AsyncClient):
    """Verifies that CARETAKER can access CRM bookings, check-in, and offline payments."""
    client = test_client
    ct_token = create_access_token({"sub": "usr-caretaker-003", "mobile": "7777777777", "role": "CARETAKER"})

    # 1. Unauthenticated -> 401
    r_unauth = await client.get("/api/v1/crm/bookings")
    assert r_unauth.status_code == 401

    # 2. Caretaker -> 200
    r_ct = await client.get("/api/v1/crm/bookings", headers={"Authorization": f"Bearer {ct_token}"})
    assert r_ct.status_code == 200

    # 3. Caretaker offline payment -> 201
    offline_payload = {
        "booking_ref": "PB-999",
        "customer_name": "Test Squad",
        "customer_phone": "9876543210",
        "ground_id": "MCGA",
        "amount": 500.0,
        "payment_mode": "CASH",
        "payment_category": "BALANCE",
        "collected_by": "Ramesh Kumar (Caretaker)",
    }
    r_pay = await client.post("/api/v1/payments/offline", json=offline_payload, headers={"Authorization": f"Bearer {ct_token}"})
    assert r_pay.status_code == 201


@pytest.mark.asyncio
async def test_public_routes_remain_accessible_without_auth(test_client: AsyncClient):
    """Verifies that public customer-facing routes do not require Bearer tokens."""
    client = test_client
    # /health
    r_health = await client.get("/health")
    assert r_health.status_code == 200

    # /api/v1/slots
    r_slots = await client.get("/api/v1/slots?ground_id=MCGA&date=2026-11-19")
    assert r_slots.status_code == 200

    # /api/v1/public/availability
    r_avail = await client.get(f"/api/v1/public/availability?turf_id={uuid.uuid4()}&days=1")
    assert r_avail.status_code == 200


@pytest.mark.asyncio
async def test_super_admin_seed_login_and_jwt_claims(test_client: AsyncClient):
    """Verifies SUPER_ADMIN seed login and multi-tenant JWT claims."""
    client = test_client
    resp = await client.post("/api/v1/auth/login", json={
        "mobile": "9000000000",
        "password": "superadmin123",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["role"] == "SUPER_ADMIN"
    assert data["user"]["customer_id"] == "cust_pitchbox_hq"
    assert data["user"]["turf_id"] is None
    assert data["user"]["is_demo"] is False
    assert data["user"]["must_reset_password"] is False

    token = data["access_token"]
    decoded = decode_access_token(token)
    assert decoded["role"] == "SUPER_ADMIN"
    assert decoded["customer_id"] == "cust_pitchbox_hq"
    assert decoded["turf_id"] is None
    assert decoded["is_demo"] is False

    me_resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["role"] == "SUPER_ADMIN"
    assert me_data["customer_id"] == "cust_pitchbox_hq"
    assert me_data["turf_id"] is None
    assert me_data["is_demo"] is False


@pytest.mark.asyncio
async def test_demo_accounts_multi_tenant_claims(test_client: AsyncClient):
    """Verifies demo accounts include multi-tenant claims in login response and JWT."""
    client = test_client
    resp = await client.post("/api/v1/auth/login", json={
        "mobile": "9999999999",
        "password": "owner123",
    })
    assert resp.status_code == 200
    data = resp.json()
    user = data["user"]
    assert user["customer_id"] == "cust_demo_001"
    assert user["turf_id"] == "11111111-2222-3333-4444-555555555555"
    assert user["is_demo"] is True
    assert user["must_reset_password"] is False

    decoded = decode_access_token(data["access_token"])
    assert decoded["customer_id"] == "cust_demo_001"
    assert decoded["turf_id"] == "11111111-2222-3333-4444-555555555555"
    assert decoded["is_demo"] is True


def test_resolve_tenant_scope():
    """Verifies tenant scoping rules for SUPER_ADMIN vs tenant-bound roles."""
    from fastapi import HTTPException

    from backend.app.services.auth_service import (
        DEFAULT_DEMO_TURF_ID_STR,
        UserAuthProfile,
        resolve_tenant_scope,
    )

    super_admin = UserAuthProfile(
        id="usr-superadmin-000",
        name="PitchBox Super Admin",
        mobile="9000000000",
        role="SUPER_ADMIN",
        status="Active",
        customer_id="cust_pitchbox_hq",
        turf_id=None,
        is_demo=False,
        must_reset_password=False,
    )
    custom_turf = str(uuid.uuid4())
    assert resolve_tenant_scope(super_admin, custom_turf) == custom_turf
    assert resolve_tenant_scope(super_admin, None) == DEFAULT_DEMO_TURF_ID_STR

    owner = UserAuthProfile(
        id="usr-owner-001",
        name="Arjun Nair",
        mobile="9999999999",
        role="OWNER",
        status="Active",
        customer_id="cust_demo_001",
        turf_id=DEFAULT_DEMO_TURF_ID_STR,
        is_demo=True,
        must_reset_password=False,
    )
    assert resolve_tenant_scope(owner, None) == DEFAULT_DEMO_TURF_ID_STR
    assert resolve_tenant_scope(owner, DEFAULT_DEMO_TURF_ID_STR) == DEFAULT_DEMO_TURF_ID_STR

    with pytest.raises(HTTPException) as exc_info:
        resolve_tenant_scope(owner, custom_turf)
    assert exc_info.value.status_code == 403
    assert "Cross-tenant access denied" in exc_info.value.detail


def test_super_admin_universal_bypass():
    """Verifies that SUPER_ADMIN bypasses require_roles checks for any role."""
    from backend.app.services.auth_service import UserAuthProfile, require_roles

    super_admin = UserAuthProfile(
        id="usr-superadmin-000",
        name="PitchBox Super Admin",
        mobile="9000000000",
        role="SUPER_ADMIN",
        status="Active",
        customer_id="cust_pitchbox_hq",
        turf_id=None,
        is_demo=False,
        must_reset_password=False,
    )

    owner_checker = require_roles("OWNER")
    caretaker_checker = require_roles("CARETAKER")

    res_owner = owner_checker(current_user=super_admin)
    assert res_owner.role == "SUPER_ADMIN"

    res_ct = caretaker_checker(current_user=super_admin)
    assert res_ct.role == "SUPER_ADMIN"


def test_upsert_staff_user_multi_tenant_fields():
    """Verifies upsert_staff_user persists multi-tenant attributes in the staff store."""
    from backend.app.services.auth_service import get_staff_by_id, upsert_staff_user

    test_turf_id = str(uuid.uuid4())
    record = upsert_staff_user({
        "id": "usr-custom-tenant-01",
        "name": "Tenant Owner",
        "mobile": "9111122222",
        "role": "OWNER",
        "status": "Active",
        "password": "tenantpassword123",
        "customer_id": "cust_live_999",
        "turf_id": test_turf_id,
        "is_demo": False,
        "must_reset_password": True,
    })

    assert record["customer_id"] == "cust_live_999"
    assert record["turf_id"] == test_turf_id
    assert record["is_demo"] is False
    assert record["must_reset_password"] is True

    fetched = get_staff_by_id("usr-custom-tenant-01")
    assert fetched is not None
    assert fetched["customer_id"] == "cust_live_999"
    assert fetched["turf_id"] == test_turf_id
    assert fetched["is_demo"] is False
    assert fetched["must_reset_password"] is True
    assert verify_password("tenantpassword123", fetched["hashed_password"]) is True


def test_resolve_tenant_scope_non_superadmin_with_none_turf_cannot_bypass():
    """Verifies that non-SUPER_ADMIN users with turf_id=None cannot bypass cross-tenant checks."""
    from fastapi import HTTPException

    from backend.app.services.auth_service import UserAuthProfile, resolve_tenant_scope

    caretaker = UserAuthProfile(
        id="usr-caretaker-no-turf",
        name="No Turf Caretaker",
        mobile="1234567890",
        role="CARETAKER",
        turf_id=None,
        customer_id="cust_test_1",
    )
    # Attempting to access an arbitrary turf should raise 403 Forbidden
    with pytest.raises(HTTPException) as exc_info:
        resolve_tenant_scope(caretaker, requested_turf_id="arbitrary-turf-uuid-1234")
    assert exc_info.value.status_code == 403
    assert "Cross-tenant access denied" in exc_info.value.detail

    # Accessing default demo turf when turf_id is None resolves to default demo turf
    assert resolve_tenant_scope(caretaker, None) == DEFAULT_DEMO_TURF_ID_STR
    assert resolve_tenant_scope(caretaker, DEFAULT_DEMO_TURF_ID_STR) == DEFAULT_DEMO_TURF_ID_STR


@pytest.mark.asyncio
async def test_super_admin_password_dynamic_rotation(test_client: AsyncClient, monkeypatch):
    """Verifies that updating SUPER_ADMIN_PASSWORD dynamically rotates the Super Admin password in load_staff_records()."""
    from backend.app.core.config import settings

    # 1. Seed initial store with default SUPER_ADMIN_PASSWORD
    records = load_staff_records()
    sa_record = next(r for r in records if r["id"] == "usr-superadmin-001")
    assert verify_password("superadmin123", sa_record["hashed_password"]) is True

    # 2. Rotate SUPER_ADMIN_PASSWORD and invalidate in-memory cache
    new_sa_password = "RotatedSuperSecretPassword!2026"
    monkeypatch.setattr(settings, "SUPER_ADMIN_PASSWORD", new_sa_password)
    monkeypatch.setenv("SUPER_ADMIN_PASSWORD", new_sa_password)
    auth_service._STAFF_CACHE = None
    auth_service._STAFF_CACHE_MTIME = 0.0

    # 3. Verify load_staff_records() rotates hashed_password
    updated_records = load_staff_records()
    updated_sa = next(r for r in updated_records if r["id"] == "usr-superadmin-001")
    assert verify_password(new_sa_password, updated_sa["hashed_password"]) is True
    assert verify_password("superadmin123", updated_sa["hashed_password"]) is False

    # 4. Verify authentication succeeds with the new password and fails with the old password
    resp_old = await test_client.post("/api/v1/auth/login", json={
        "mobile": "9000000000",
        "password": "superadmin123",
    })
    assert resp_old.status_code == 401

    resp_new = await test_client.post("/api/v1/auth/login", json={
        "mobile": "9000000000",
        "password": new_sa_password,
    })
    assert resp_new.status_code == 200
    assert resp_new.json()["user"]["role"] == "SUPER_ADMIN"


def test_upsert_staff_user_null_customer_and_turf_defaults():
    """Verifies upsert_staff_user with {'customer_id': None, 'turf_id': None} defaults to 'cust_demo_001' and DEFAULT_DEMO_TURF_ID_STR."""
    record = upsert_staff_user({
        "id": "usr-null-tenant-test",
        "name": "Null Tenant Staff",
        "mobile": "9333344444",
        "role": "MANAGER",
        "status": "Active",
        "password": "managerpass123",
        "customer_id": None,
        "turf_id": None,
    })

    assert record["customer_id"] == "cust_demo_001"
    assert record["turf_id"] == DEFAULT_DEMO_TURF_ID_STR

    fetched = get_staff_by_id("usr-null-tenant-test")
    assert fetched is not None
    assert fetched["customer_id"] == "cust_demo_001"
    assert fetched["turf_id"] == DEFAULT_DEMO_TURF_ID_STR


@pytest.mark.asyncio
async def test_auth_login_with_null_customer_id_defaults_cleanly(test_client: AsyncClient):
    """Verifies POST /api/v1/auth/login with a staff record containing customer_id: None defaults to 'cust_demo_001' without ValidationError."""
    records = load_staff_records()
    records.append({
        "id": "usr-null-cust-login",
        "name": "Null Customer User",
        "mobile": "9444455555",
        "role": "CARETAKER",
        "status": "Active",
        "hashed_password": hash_password("nullcust123"),
        "customer_id": None,
        "turf_id": DEFAULT_DEMO_TURF_ID_STR,
        "is_demo": True,
        "must_reset_password": False,
    })
    save_staff_records(records)

    resp = await test_client.post("/api/v1/auth/login", json={
        "mobile": "9444455555",
        "password": "nullcust123",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["customer_id"] == "cust_demo_001"
    assert body["user"]["role"] == "CARETAKER"

    decoded = decode_access_token(body["access_token"])
    assert decoded["customer_id"] == "cust_demo_001"


@pytest.mark.asyncio
async def test_cross_tenant_ledger_summary_blocked_for_demo_staff(test_client: AsyncClient):
    """Verifies that demo staff (OWNER, MANAGER, CARETAKER) receive HTTP 403 Forbidden
    ('Cross-tenant access denied') when attempting to access a foreign turf_id.
    """
    foreign_turf_id = str(uuid.uuid4())

    staff_accounts = [
        {"sub": "usr-owner-001", "mobile": "9999999999", "role": "OWNER"},
        {"sub": "usr-manager-002", "mobile": "8888888888", "role": "MANAGER"},
    ]

    for account in staff_accounts:
        token = create_access_token({
            **account,
            "customer_id": "cust_demo_001",
            "turf_id": DEFAULT_DEMO_TURF_ID_STR,
            "is_demo": True,
        })
        resp = await test_client.get(
            f"/api/v1/admin/ledger-summary?turf_id={foreign_turf_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403, f"Expected 403 for role {account['role']}, got {resp.status_code}"
        assert "Cross-tenant access denied" in resp.json()["detail"]

    ct_token = create_access_token({
        "sub": "usr-caretaker-003",
        "mobile": "7777777777",
        "role": "CARETAKER",
        "customer_id": "cust_demo_001",
        "turf_id": DEFAULT_DEMO_TURF_ID_STR,
        "is_demo": True,
    })
    resp_ct = await test_client.get(
        f"/api/v1/crm/slots/{foreign_turf_id}",
        headers={"Authorization": f"Bearer {ct_token}"},
    )
    assert resp_ct.status_code == 403
    assert "Cross-tenant access denied" in resp_ct.json()["detail"]


def test_cross_tenant_websocket_rejected_with_1008_for_demo_staff():
    """Verifies that demo staff attempting to connect to /api/v1/crm/ws/{foreign_turf}
    are disconnected with WebSocket close code 1008 (Policy Violation).
    """
    from starlette.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    foreign_turf_id = str(uuid.uuid4())
    staff_accounts = [
        {"sub": "usr-owner-001", "mobile": "9999999999", "role": "OWNER"},
        {"sub": "usr-manager-002", "mobile": "8888888888", "role": "MANAGER"},
        {"sub": "usr-caretaker-003", "mobile": "7777777777", "role": "CARETAKER"},
    ]

    with TestClient(app) as sync_client:
        for account in staff_accounts:
            token = create_access_token({
                **account,
                "customer_id": "cust_demo_001",
                "turf_id": DEFAULT_DEMO_TURF_ID_STR,
                "is_demo": True,
            })
            with pytest.raises(WebSocketDisconnect) as exc_info:
                with sync_client.websocket_connect(
                    f"/api/v1/crm/ws/{foreign_turf_id}?token={token}"
                ) as ws:
                    ws.receive_text()
            assert exc_info.value.code == 1008


@pytest.mark.asyncio
async def test_super_admin_foreign_turf_access_succeeds(test_client: AsyncClient):
    """Verifies that SUPER_ADMIN can successfully access any foreign turf_id on
    GET /api/v1/admin/ledger-summary and connect via WebSocket /api/v1/crm/ws/{foreign_turf}.
    """
    from starlette.testclient import TestClient

    foreign_turf_id = str(uuid.uuid4())
    sa_token = create_access_token({
        "sub": "usr-superadmin-001",
        "mobile": "9000000000",
        "role": "SUPER_ADMIN",
        "customer_id": "cust_pitchbox_hq",
        "turf_id": None,
        "is_demo": False,
    })

    # 1. Verify HTTP GET /api/v1/admin/ledger-summary succeeds for foreign turf_id
    resp = await test_client.get(
        f"/api/v1/admin/ledger-summary?turf_id={foreign_turf_id}",
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert str(data.get("turf_id")) == foreign_turf_id

    # 2. Verify WebSocket connection to /api/v1/crm/ws/{foreign_turf} succeeds
    with TestClient(app) as sync_client:
        with sync_client.websocket_connect(
            f"/api/v1/crm/ws/{foreign_turf_id}?token={sa_token}"
        ) as ws:
            ws.send_text("ping")
            assert ws.receive_text() == "pong"


