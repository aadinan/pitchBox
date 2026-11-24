"""Tests for Wave 2 Finance & Locking Audit Invariants:
1. Full 7s vs Half-Ground (MCGA/MCGB) conflict prevention & #PB-XXXXXX booking_ref format.
2. Duplicate payment webhook idempotency (preventing double voucher issuance).
3. Unsettled bookings excluded from ledger-summary revenue until settled.
4. Second cancellation rejection preventing TurfBalance double-crediting.
5. Partner equity split validation (must sum to 100%, unique partner names).
"""
import re
import uuid
from datetime import datetime, timezone, timedelta
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from backend.app.core.config import DEFAULT_TURF_ID, DEFAULT_TURF_ID_STR
from backend.app.main import app
from backend.app.core.database import get_db
from backend.app.models.base import Base
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.voucher import CreditVoucher
from backend.app.models.ledger import TurfBalance
from backend.app.api.v1.caretaker import coerce_uuid
from backend.app.crud.booking import execute_tiered_cancellation, SlotStateError


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession, tmp_path, monkeypatch):
    import backend.app.api.v1.admin as admin_module
    from backend.app.services.auth_service import create_access_token

    monkeypatch.setattr(admin_module, "DATA_DIR", tmp_path)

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
async def test_full_7s_vs_mcga_crm_409_conflict(client: AsyncClient, db_session: AsyncSession):
    """Verifies bidirectional conflict between FULL_7S and half-grounds (MCGA/MCGB) plus #PB-XXXXXX ref format."""
    turf_id = DEFAULT_TURF_ID
    turf = Turf(id=turf_id, name="Wave 2 Conflict Arena", phone="919876543210")
    db_session.add(turf)

    for g_code, p_type in (("MCGA", "5s"), ("MCGB", "5s"), ("FULL_7S", "7s")):
        db_session.add(
            Pitch(
                id=coerce_uuid(f"{turf_id}-{g_code}"),
                turf_id=turf_id,
                name=g_code,
                sport="football",
                pitch_type=p_type,
            )
        )
    await db_session.commit()

    base_start = datetime(2025, 6, 15, 18, 0, tzinfo=timezone.utc)
    base_end = base_start + timedelta(hours=1)

    # 1. Book MCGA on 18:00 - 19:00
    resp_mcga = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGA",
            "customer_name": "Half Pitch A Squad",
            "customer_phone": "+919800000001",
            "start_time": base_start.isoformat(),
            "end_time": base_end.isoformat(),
            "price_per_hour": 800.0,
            "advance_paid": 200.0,
        },
    )
    assert resp_mcga.status_code == 201, resp_mcga.text
    mcga_data = resp_mcga.json()

    # Verify booking_ref format matches #PB-<6-char-hex>
    assert re.match(r"^#PB-[0-9A-F]{6}$", mcga_data["booking_ref"]), (
        f"Expected #PB-XXXXXX format, got {mcga_data['booking_ref']}"
    )

    # 2. Attempt to book FULL_7S on overlapping window 18:00 - 19:00 -> Expect 409 Conflict
    resp_full_conflict = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "FULL_7S",
            "customer_name": "Full Pitch Conflict Team",
            "customer_phone": "+919800000002",
            "start_time": base_start.isoformat(),
            "end_time": base_end.isoformat(),
            "price_per_hour": 1500.0,
            "advance_paid": 300.0,
        },
    )
    assert resp_full_conflict.status_code == 409, resp_full_conflict.text

    # 3. Reverse direction: Book FULL_7S on a fresh window 20:00 - 21:00
    slot2_start = base_start + timedelta(hours=2)
    slot2_end = slot2_start + timedelta(hours=1)

    resp_full_ok = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "FULL_7S",
            "customer_name": "Full Pitch Primary Team",
            "customer_phone": "+919800000003",
            "start_time": slot2_start.isoformat(),
            "end_time": slot2_end.isoformat(),
            "price_per_hour": 1500.0,
            "advance_paid": 500.0,
        },
    )
    assert resp_full_ok.status_code == 201, resp_full_ok.text
    assert re.match(r"^#PB-[0-9A-F]{6}$", resp_full_ok.json()["booking_ref"])

    # 4. Attempt to book MCGA or MCGB during FULL_7S window (20:00 - 21:00) -> Expect 409 Conflict
    for half_ground in ("MCGA", "MCGB"):
        resp_half_conflict = await client.post(
            "/api/v1/crm/bookings",
            json={
                "turf_id": str(turf_id),
                "ground_id": half_ground,
                "customer_name": f"{half_ground} Intruder Team",
                "customer_phone": "+919800000004",
                "start_time": slot2_start.isoformat(),
                "end_time": slot2_end.isoformat(),
                "price_per_hour": 800.0,
                "advance_paid": 200.0,
            },
        )
        assert resp_half_conflict.status_code == 409, (
            f"Expected 409 when booking {half_ground} over FULL_7S, got {resp_half_conflict.status_code}"
        )


@pytest.mark.asyncio
async def test_duplicate_payment_webhook_idempotency(client: AsyncClient, db_session: AsyncSession):
    """Verifies duplicate late-payment webhooks with the same txn_ref are idempotent and do not issue multiple vouchers."""
    now = datetime.now(timezone.utc)
    turf = Turf(name="Webhook Idempotency Turf", phone="+919876543213")
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="Pitch 1", sport="football")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=2),
        end_time=now + timedelta(hours=3),
        price=1000.00,
        status="BOOKED",  # Already booked so incoming payment triggers Golden Match Pass voucher
    )
    db_session.add(slot)
    await db_session.commit()

    webhook_payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_idemp_late_999",
                    "amount": 10000,  # ₹100
                    "contact": "+919911223344",
                    "notes": {
                        "slot_id": str(slot.id),
                        "turf_id": str(turf.id),
                        "is_full_payment": "false",
                    },
                }
            }
        },
    }

    # 1. First webhook call -> issues voucher
    resp1 = await client.post("/api/v1/payments/webhook", json=webhook_payload)
    assert resp1.status_code == 200, resp1.text
    data1 = resp1.json()
    assert data1["status"] in ("voucher_issued", "resolved_as_credit")
    assert data1["amount"] == 80.0

    # 2. Second identical webhook call -> idempotent 200 response, no second voucher
    resp2 = await client.post("/api/v1/payments/webhook", json=webhook_payload)
    assert resp2.status_code == 200, resp2.text
    data2 = resp2.json()
    assert data2["status"] in ("already_processed", "voucher_issued", "resolved_as_credit")

    # 3. Verify database has exactly 1 voucher for this customer/transaction
    voucher_stmt = select(CreditVoucher).where(CreditVoucher.customer_phone == "+919911223344")
    res = await db_session.execute(voucher_stmt)
    vouchers = res.scalars().all()
    assert len(vouchers) == 1, f"Expected exactly 1 voucher, found {len(vouchers)}"


@pytest.mark.asyncio
async def test_unsettled_bookings_excluded_from_ledger_summary(client: AsyncClient, db_session: AsyncSession):
    """Verifies unsettled bookings are excluded from ledger-summary revenue until settled."""
    turf_id = DEFAULT_TURF_ID
    now = datetime.now(timezone.utc)
    turf = Turf(id=turf_id, name="Ledger Summary Arena", phone="+919876543220")
    db_session.add(turf)
    await db_session.flush()

    pitch_id = coerce_uuid(f"{turf_id}-MCGA")
    pitch = Pitch(id=pitch_id, turf_id=turf_id, name="MCGA", sport="football", pitch_type="7s")
    db_session.add(pitch)
    await db_session.flush()

    slot = Slot(
        turf_id=turf_id,
        pitch_id=pitch_id,
        start_time=now,
        end_time=now + timedelta(hours=1),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#PB-A1B2C3",
        turf_id=turf_id,
        pitch_id=pitch_id,
        slot_id=slot.id,
        customer_name="Unsettled Squad",
        customer_phone="+919700001111",
        advance_paid=100.00,
        balance_due=900.00,
        payment_mode="UPI_SOUNDBOX",
        checkin_status="PENDING",
        settled_at=None,
    )
    db_session.add(booking)
    await db_session.commit()

    # 1. Query ledger-summary before settlement
    resp_before = await client.get(
        "/api/v1/admin/ledger-summary",
        params={"turf_id": str(turf_id), "month": now.month, "year": now.year},
    )
    assert resp_before.status_code == 200, resp_before.text
    summary_before = resp_before.json()
    assert summary_before["completed_matches_count"] == 0
    assert summary_before["soundbox_upi_total"] == 0.0

    # 2. Settle match via /api/v1/crm/settle
    settle_resp = await client.post(
        "/api/v1/crm/settle",
        json={
            "booking_id": str(booking.id),
            "turf_id": str(turf_id),
            "payment_mode": "UPI_SOUNDBOX",
            "settled_amount": 900.0,
        },
    )
    assert settle_resp.status_code == 200, settle_resp.text

    # 3. Query ledger-summary after settlement
    resp_after = await client.get(
        "/api/v1/admin/ledger-summary",
        params={"turf_id": str(turf_id), "month": now.month, "year": now.year},
    )
    assert resp_after.status_code == 200, resp_after.text
    summary_after = resp_after.json()
    assert summary_after["completed_matches_count"] == 1
    assert summary_after["soundbox_upi_total"] == 900.0


@pytest.mark.asyncio
async def test_second_cancellation_rejection_no_turf_balance_doubling(
    client: AsyncClient, db_session: AsyncSession
):
    """Verifies cancelling an already-cancelled booking is rejected (409 / SlotStateError) and does not double TurfBalance."""
    now = datetime.now(timezone.utc)
    turf = Turf(id=DEFAULT_TURF_ID, customer_id="cust_demo_001", name="Double Cancel Protection Turf", phone="+919876543255")
    db_session.add(turf)
    await db_session.flush()

    turf_bal = TurfBalance(turf_id=turf.id, balance=0.00, platform_dues=0.00)
    db_session.add(turf_bal)
    await db_session.flush()

    pitch = Pitch(turf_id=turf.id, name="MCGA", sport="football", pitch_type="7s")
    db_session.add(pitch)
    await db_session.flush()

    # Kickoff in 18 hours (Tier 2: 50% voucher ₹40, 50% owner credit ₹40)
    slot = Slot(
        turf_id=turf.id,
        pitch_id=pitch.id,
        start_time=now + timedelta(hours=18),
        end_time=now + timedelta(hours=19),
        price=1000.00,
        status="BOOKED",
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#PB-C2C2C2",
        turf_id=turf.id,
        pitch_id=pitch.id,
        slot_id=slot.id,
        customer_phone="+919876543255",
        advance_paid=100.00,
        balance_due=900.00,
        checkin_status="PENDING",
    )
    db_session.add(booking)
    await db_session.commit()

    # 1. First cancellation succeeds
    result = await execute_tiered_cancellation(db_session, booking.id, current_time=now)
    assert result["tier"] == 2
    assert result["owner_credited"] == 40.0

    await db_session.refresh(turf_bal)
    assert float(turf_bal.balance) == 40.0

    # 2. Second direct cancellation raises SlotStateError
    with pytest.raises(SlotStateError):
        await execute_tiered_cancellation(db_session, booking.id, current_time=now)

    # 3. Also verify HTTP endpoint returns 409 Conflict on second cancellation
    resp_http_cancel = await client.post(f"/api/v1/crm/bookings/{booking.id}/cancel")
    assert resp_http_cancel.status_code == 409, resp_http_cancel.text

    # 4. Verify TurfBalance remained ₹40.0 and did NOT double to ₹80.0
    await db_session.refresh(turf_bal)
    assert float(turf_bal.balance) == 40.0


@pytest.mark.asyncio
async def test_partner_splits_422_when_sum_not_100(client: AsyncClient):
    """Verifies POST /api/v1/admin/partners rejects splits not summing to 100% or with duplicate partner names."""
    turf_id = DEFAULT_TURF_ID_STR

    # 1. Allocations summing to 120% -> 422 Unprocessable Entity
    resp_invalid_sum = await client.post(
        "/api/v1/admin/partners",
        json={
            "turf_id": turf_id,
            "net_distributable": 100000.0,
            "allocations": [
                {"partner": "Arjun Nair", "share_pct": 60.0, "status": "PAID"},
                {"partner": "Siddharth Menon", "share_pct": 60.0, "status": "PENDING"},
            ],
        },
    )
    assert resp_invalid_sum.status_code == 422, resp_invalid_sum.text
    assert "100%" in resp_invalid_sum.text

    # 2. Allocations with duplicate partner names -> 422 Unprocessable Entity
    resp_duplicate_names = await client.post(
        "/api/v1/admin/partners",
        json={
            "turf_id": turf_id,
            "net_distributable": 100000.0,
            "allocations": [
                {"partner": "Arjun Nair", "share_pct": 50.0, "status": "PAID"},
                {"partner": "arjun nair", "share_pct": 50.0, "status": "PENDING"},
            ],
        },
    )
    assert resp_duplicate_names.status_code == 422, resp_duplicate_names.text

    # 3. Valid allocations summing to 100% -> 200 OK
    resp_valid = await client.post(
        "/api/v1/admin/partners",
        json={
            "turf_id": turf_id,
            "net_distributable": 100000.0,
            "allocations": [
                {"partner": "Arjun Nair", "share_pct": 70.0, "status": "PAID"},
                {"partner": "Siddharth Menon", "share_pct": 30.0, "status": "PENDING"},
            ],
        },
    )
    assert resp_valid.status_code == 200, resp_valid.text
    valid_data = resp_valid.json()
    assert len(valid_data["allocations"]) == 2
    assert valid_data["allocations"][0]["payout"] == 70000.0
    assert valid_data["allocations"][1]["payout"] == 30000.0
