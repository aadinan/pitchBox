"""Unit and integration tests for PitchBox Expense Tracker and Partner Profit Splits."""
import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport

from backend.app.api.v1 import admin as admin_module
from backend.app.core.config import DEFAULT_TURF_ID, DEFAULT_TURF_ID_STR
from backend.app.core.database import get_db


@pytest.fixture
def mock_db_session():
    """Creates a mock AsyncSession with configurable EscrowLedger and Booking rows."""
    session = AsyncMock()

    escrow_row = MagicMock()
    escrow_row.total_collected = 10000.00
    escrow_row.created_at = datetime(2025, 5, 10, 12, 0, tzinfo=timezone.utc)

    booking_row = MagicMock()
    booking_row.payment_mode = "UPI_SOUNDBOX"
    booking_row.settled_amount = 15000.00
    booking_row.settled_at = datetime(2025, 5, 11, 18, 0, tzinfo=timezone.utc)

    escrow_res = MagicMock()
    escrow_res.scalars.return_value.all.return_value = [escrow_row]

    booking_res = MagicMock()
    booking_res.scalars.return_value.all.return_value = [booking_row]

    session.execute = AsyncMock(side_effect=[escrow_res, booking_res])
    return session


@pytest.fixture
def test_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mock_db_session: AsyncMock) -> FastAPI:
    """Sets up FastAPI app with tmp_path data directory and mocked DB dependency."""
    from backend.app.services.auth_service import get_current_user, UserAuthProfile

    monkeypatch.setattr(admin_module, "DATA_DIR", tmp_path)

    app = FastAPI()
    app.include_router(admin_module.router, prefix="/api/v1")

    async def _override_get_db():
        yield mock_db_session

    async def _override_get_current_user():
        return UserAuthProfile(
            id="usr-owner-001",
            name="Arjun Nair (Owner)",
            mobile="9999999999",
            role="OWNER",
            customer_id="cust_demo_001",
            turf_id=DEFAULT_TURF_ID_STR,
            assigned_grounds=["MCGA", "MCGB", "MCGC"],
            permissions={"viewFinance": True},
            status="Active",
        )

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _override_get_current_user
    return app


@pytest.mark.asyncio
async def test_log_expense_success(test_app: FastAPI, tmp_path: Path):
    turf_id = DEFAULT_TURF_ID
    payload = {
        "turf_id": str(turf_id),
        "category": "ELECTRICITY",
        "amount": 4250.50,
        "description": "May floodlight electricity bill",
        "expense_date": "2025-05-15",
        "recorded_by": "Vikram (Owner)",
    }

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.post("/api/v1/admin/expenses", json=payload)

    assert resp.status_code == 201
    data = resp.json()
    assert data["expense_id"].startswith("EXP_")
    assert data["turf_id"] == str(turf_id)
    assert data["category"] == "ELECTRICITY"
    assert data["amount"] == 4250.50
    assert data["description"] == "May floodlight electricity bill"
    assert data["expense_date"] == "2025-05-15"
    assert data["recorded_by"] == "Arjun Nair (Owner)"
    assert data["recorded_by_id"] == "usr-owner-001"

    saved_file = tmp_path / f"expenses_{turf_id}.json"
    assert saved_file.exists()
    stored = json.loads(saved_file.read_text(encoding="utf-8"))
    assert len(stored) == 1
    assert stored[0]["amount"] == 4250.50


@pytest.mark.asyncio
async def test_get_expenses_filtered_by_category(test_app: FastAPI):
    turf_id = DEFAULT_TURF_ID
    expenses = [
        {
            "turf_id": str(turf_id),
            "category": "ELECTRICITY",
            "amount": 3500.0,
            "description": "Floodlight EB bill",
            "expense_date": "2025-05-05",
            "recorded_by": "Vikram",
        },
        {
            "turf_id": str(turf_id),
            "category": "MAINTENANCE",
            "amount": 1800.0,
            "description": "Rubber infill top-up",
            "expense_date": "2025-05-08",
            "recorded_by": "Ramesh",
        },
        {
            "turf_id": str(turf_id),
            "category": "ELECTRICITY",
            "amount": 1200.0,
            "description": "Generator diesel backup",
            "expense_date": "2025-05-12",
            "recorded_by": "Vikram",
        },
    ]

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        for exp in expenses:
            create_resp = await client.post("/api/v1/admin/expenses", json=exp)
            assert create_resp.status_code == 201

        resp = await client.get(
            "/api/v1/admin/expenses",
            params={"turf_id": str(turf_id), "category": "ELECTRICITY"},
        )

    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 2
    assert all(item["category"] == "ELECTRICITY" for item in items)
    assert items[0]["expense_date"] == "2025-05-12"
    assert items[1]["expense_date"] == "2025-05-05"


@pytest.mark.asyncio
async def test_partner_profit_split_100pct_when_single_owner(test_app: FastAPI, tmp_path: Path):
    turf_id = DEFAULT_TURF_ID
    partners_file = tmp_path / f"partners_{turf_id}.json"
    partners_file.write_text(
        json.dumps([{"partner_name": "Primary Owner", "ownership_pct": 100.0}]),
        encoding="utf-8",
    )

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        # Log ₹5,000 expense in May 2025; mock DB has ₹10,000 + ₹15,000 = ₹25,000 gross revenue
        await client.post(
            "/api/v1/admin/expenses",
            json={
                "turf_id": str(turf_id),
                "category": "GROUNDSKEEPER_SALARY",
                "amount": 5000.0,
                "description": "Caretaker salary",
                "expense_date": "2025-05-01",
                "recorded_by": "Vikram",
            },
        )

        resp = await client.get(
            "/api/v1/admin/partner-profit",
            params={"turf_id": str(turf_id), "month": 5, "year": 2025},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["gross_revenue"] == 25000.0
    assert body["total_expenses"] == 5000.0
    assert body["net_profit"] == 20000.0
    assert len(body["partners"]) == 1
    assert body["partners"][0]["ownership_pct"] == 100.0
    assert body["partners"][0]["profit_share"] == 20000.0


@pytest.mark.asyncio
async def test_partner_profit_split_multipartner(test_app: FastAPI, tmp_path: Path):
    turf_id = DEFAULT_TURF_ID
    partners_file = tmp_path / f"partners_{turf_id}.json"
    partners_file.write_text(
        json.dumps(
            [
                {"partner_name": "Vikram (Managing Partner)", "ownership_pct": 50.0},
                {"partner_name": "Arjun (Investor)", "ownership_pct": 30.0},
                {"partner_name": "Kabir (Land Partner)", "ownership_pct": 20.0},
            ]
        ),
        encoding="utf-8",
    )

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        # Log ₹5,000 expense in May 2025; gross = ₹25,000 => net = ₹20,000
        await client.post(
            "/api/v1/admin/expenses",
            json={
                "turf_id": str(turf_id),
                "category": "ELECTRICITY",
                "amount": 5000.0,
                "description": "Monthly floodlight bill",
                "expense_date": "2025-05-10",
                "recorded_by": "Vikram",
            },
        )

        resp = await client.get(
            "/api/v1/admin/partner-profit",
            params={"turf_id": str(turf_id), "month": 5, "year": 2025},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["gross_revenue"] == 25000.0
    assert body["total_expenses"] == 5000.0
    assert body["net_profit"] == 20000.0
    assert len(body["partners"]) == 3

    shares = {p["partner_name"]: p["profit_share"] for p in body["partners"]}
    assert shares["Vikram (Managing Partner)"] == 10000.0
    assert shares["Arjun (Investor)"] == 6000.0
    assert shares["Kabir (Land Partner)"] == 4000.0
