"""Tests for TurfBox SaaS Backend Extensions:
- Multi-ground resolution (MCGA, MCGB, MCGC)
- Create Booking & List Bookings endpoints
- 8-Metric Financial Snapshot endpoint
"""
import uuid
from datetime import datetime, timezone, timedelta
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.main import app
from backend.app.core.database import get_db
from backend.app.models.base import Base
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.api.v1.caretaker import _resolve_ground_name, coerce_uuid, _BOOKING_EXT_METADATA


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
    _BOOKING_EXT_METADATA.clear()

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


def test_ground_tab_resolution_mcga_mcgb_mcgc():
    """Verifies multi-ground naming resolution for MCGA, MCGB, and MCGC."""
    assert _resolve_ground_name("MCGA") == "MCGA (7s Football)"
    assert _resolve_ground_name("ground-a") == "MCGA (7s Football)"
    assert _resolve_ground_name("MCGB") == "MCGB (5s Football)"
    assert _resolve_ground_name("ground-b") == "MCGB (5s Football)"
    assert _resolve_ground_name("MCGC") == "MCGC (Box Cricket)"
    assert _resolve_ground_name("ground-c") == "MCGC (Box Cricket)"


@pytest.mark.asyncio
async def test_create_booking_calculates_total_and_due(client: AsyncClient, db_session: AsyncSession):
    """Tests POST /api/v1/crm/bookings duration, discount, total, and due balance calculations."""
    turf_id = DEFAULT_TURF_ID
    turf = Turf(id=turf_id, name="Test Arena", phone="919876543210")
    pitch = Pitch(
        id=coerce_uuid(f"{turf_id}-MCGA"),
        turf_id=turf_id,
        name="MCGA",
        sport="football",
        pitch_type="7s",
    )
    db_session.add_all([turf, pitch])
    await db_session.commit()

    start_dt = datetime(2025, 5, 20, 18, 0, tzinfo=timezone.utc)
    end_dt = start_dt + timedelta(hours=2)

    payload = {
        "turf_id": str(turf_id),
        "ground_id": "MCGA",
        "pitch_type": "7s Football",
        "customer_name": "Abhishek Squad",
        "customer_phone": "+919876543210",
        "start_time": start_dt.isoformat(),
        "end_time": end_dt.isoformat(),
        "price_per_hour": 800.0,
        "discount": 100.0,
        "advance_paid": 300.0,
        "notes": "Floodlights required",
        "payment_mode": "UPI_SOUNDBOX",
    }

    resp = await client.post("/api/v1/crm/bookings", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()

    assert data["customer_name"] == "Abhishek Squad"
    assert data["ground_id"] == "MCGA"
    assert data["ground_name"] == "MCGA (7s Football)"
    assert data["total_amount"] == 1500.0  # (800 * 2) - 100
    assert data["advance_paid"] == 300.0
    assert data["due_balance"] == 1200.0
    assert data["payment_status"] == "Partially Paid"
    assert data["status"] == "Confirmed"
    assert data["booking_ref"].startswith("#")


@pytest.mark.asyncio
async def test_list_bookings_filtered_by_ground_and_search(client: AsyncClient, db_session: AsyncSession):
    """Tests GET /api/v1/crm/bookings filtering by ground_id and customer search."""
    turf_id = DEFAULT_TURF_ID
    turf = Turf(id=turf_id, name="Test Arena", phone="919876543210")
    db_session.add(turf)
    for g_code in ("MCGA", "MCGB", "MCGC"):
        db_session.add(
            Pitch(
                id=coerce_uuid(f"{turf_id}-{g_code}"),
                turf_id=turf_id,
                name=g_code,
                sport="football",
        pitch_type="7s",
            )
        )
    await db_session.commit()

    base_time = datetime(2025, 5, 21, 19, 0, tzinfo=timezone.utc)

    # Create 2 bookings on different grounds
    await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGA",
            "customer_name": "Rohan Strikers",
            "customer_phone": "9811112222",
            "start_time": base_time.isoformat(),
            "end_time": (base_time + timedelta(hours=1)).isoformat(),
            "price_per_hour": 1000.0,
            "advance_paid": 0.0,
        },
    )
    await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGC",
            "pitch_type": "Box Cricket",
            "customer_name": "Kochi Blasters Cricket",
            "customer_phone": "9833334444",
            "start_time": (base_time + timedelta(hours=2)).isoformat(),
            "end_time": (base_time + timedelta(hours=3)).isoformat(),
            "price_per_hour": 600.0,
            "advance_paid": 600.0,
        },
    )

    # Filter by MCGC
    resp_mcgc = await client.get("/api/v1/crm/bookings", params={"turf_id": str(turf_id), "ground_id": "MCGC"})
    assert resp_mcgc.status_code == 200
    mcgc_list = resp_mcgc.json()
    assert len(mcgc_list) == 1
    assert mcgc_list[0]["customer_name"] == "Kochi Blasters Cricket"
    assert mcgc_list[0]["payment_status"] == "Fully Paid"

    # Filter by search query
    resp_search = await client.get("/api/v1/crm/bookings", params={"turf_id": str(turf_id), "search": "Rohan"})
    assert resp_search.status_code == 200
    search_list = resp_search.json()
    assert len(search_list) == 1
    assert search_list[0]["ground_id"] == "MCGA"
    assert search_list[0]["payment_status"] == "Unpaid"


@pytest.mark.asyncio
async def test_financial_snapshot_8_metrics(client: AsyncClient, db_session: AsyncSession):
    """Tests GET /api/v1/admin/financial-snapshot returns all 8 TurfBox financial KPIs."""
    turf_id = DEFAULT_TURF_ID
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    turf = Turf(id=turf_id, name="Snapshot Arena", phone="919876543210")
    db_session.add(turf)
    for g_code in ("MCGA", "MCGB", "MCGC"):
        db_session.add(
            Pitch(
                id=coerce_uuid(f"{turf_id}-{g_code}"),
                turf_id=turf_id,
                name=g_code,
                sport="football",
        pitch_type="7s",
            )
        )
    await db_session.commit()

    # 1. Create a CASH booking (fully paid 1000)
    await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGA",
            "customer_name": "Cash Team",
            "customer_phone": "9000011111",
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(hours=1)).isoformat(),
            "price_per_hour": 1000.0,
            "advance_paid": 1000.0,
            "payment_mode": "CASH",
        },
    )

    # 2. Create an Online Partially Paid booking (advance 200, due 600)
    await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGB",
            "customer_name": "UPI Team",
            "customer_phone": "9000022222",
            "start_time": (now + timedelta(hours=2)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
            "price_per_hour": 800.0,
            "advance_paid": 200.0,
            "payment_mode": "UPI_SOUNDBOX",
        },
    )

    # 3. Log an operating expense of ₹300
    await client.post(
        "/api/v1/admin/expenses",
        json={
            "turf_id": str(turf_id),
            "category": "ELECTRICITY",
            "amount": 300.0,
            "description": "Floodlight bill",
            "expense_date": now.date().isoformat(),
            "recorded_by": "Owner",
        },
    )

    snap_resp = await client.get(
        "/api/v1/admin/financial-snapshot",
        params={"turf_id": str(turf_id), "month": now.month, "year": now.year},
    )
    assert snap_resp.status_code == 200, snap_resp.text
    snap = snap_resp.json()

    assert snap["revenue_approved"] == 1800.0
    assert snap["cash_collected"] == 1000.0
    assert snap["online_collected_net"] == 200.0
    assert snap["total_expenses"] == 300.0
    assert snap["net_revenue"] == 1500.0
    assert snap["current_holding_cash"] == 700.0
    assert snap["physical_cash_with_staff"] == 700.0
    assert snap["pending_approval"] == 1
    assert snap["revenue_by_ground"]["MCGA"] == 1000.0
    assert snap["revenue_by_ground"]["MCGB"] == 800.0
    assert snap["cash_vs_online"] == {"cash": 1000.0, "online": 200.0}

    # Verify alias /api/v1/admin/dashboard-snapshot
    alias_resp = await client.get(
        "/api/v1/admin/dashboard-snapshot",
        params={"turf_id": str(turf_id), "month": now.month, "year": now.year},
    )
    assert alias_resp.status_code == 200
    assert alias_resp.json() == snap


@pytest.mark.asyncio
async def test_pay_cancel_and_delete_booking_actions(client: AsyncClient, db_session: AsyncSession):
    """Tests POST /pay, POST /cancel, and DELETE /bookings/{id} CRM actions."""
    turf_id = DEFAULT_TURF_ID
    turf = Turf(id=turf_id, name="Action Arena", phone="919876543210")
    pitch = Pitch(
        id=coerce_uuid(f"{turf_id}-MCGA"),
        turf_id=turf_id,
        name="MCGA",
        sport="football",
        pitch_type="7s",
    )
    db_session.add_all([turf, pitch])
    await db_session.commit()

    future_start = datetime.now(timezone.utc) + timedelta(hours=6)

    # 1. Create booking to pay due balance
    create_resp1 = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGA",
            "customer_name": "Pay Squad",
            "customer_phone": "9111222333",
            "start_time": future_start.isoformat(),
            "end_time": (future_start + timedelta(hours=1)).isoformat(),
            "price_per_hour": 800.0,
            "advance_paid": 200.0,
        },
    )
    b1_id = create_resp1.json()["booking_id"]

    pay_resp = await client.post(
        f"/api/v1/crm/bookings/{b1_id}/pay",
        json={"payment_mode": "UPI_SOUNDBOX", "settled_amount": 600.0},
    )
    assert pay_resp.status_code == 200
    assert pay_resp.json()["payment_status"] == "Fully Paid"

    # 2. Create booking >4h ahead and cancel (Golden Pass)
    create_resp2 = await client.post(
        "/api/v1/crm/bookings",
        json={
            "turf_id": str(turf_id),
            "ground_id": "MCGA",
            "customer_name": "Cancel Squad",
            "customer_phone": "9444555666",
            "start_time": (future_start + timedelta(hours=2)).isoformat(),
            "end_time": (future_start + timedelta(hours=3)).isoformat(),
            "price_per_hour": 800.0,
            "advance_paid": 200.0,
        },
    )
    b2_id = create_resp2.json()["booking_id"]

    cancel_resp = await client.post(f"/api/v1/crm/bookings/{b2_id}/cancel")
    assert cancel_resp.status_code == 200
    cancel_data = cancel_resp.json()
    assert cancel_data["tier"] in ("1", "2", "3", "GOLDEN_PASS")
    assert cancel_data["status"] == "cancelled"

    # 3. Delete booking
    del_resp = await client.delete(f"/api/v1/crm/bookings/{b2_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"
