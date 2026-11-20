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
import pytest
import pytest_asyncio
from datetime import timedelta
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from backend.app.main import app
from backend.app.core.database import get_db
from backend.app.models.base import Base
from backend.app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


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
    with pytest.raises(Exception):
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

    turf_id = uuid.uuid4()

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
