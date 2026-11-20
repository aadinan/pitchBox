"""Tests for PitchBox Unified Ground Registry, Dynamic WhatsApp Decks & Consecutive Slot Generation.

Verifies:
1. Shared Ground Registry single source of truth across Admin API, Calendar UI, and WhatsApp.
2. Adding/editing a ground via /api/v1/admin/grounds immediately updates WhatsApp Select Ground interactive menu.
3. Zero-gap consecutive slot generation on /api/v1/slots across full operating hours (06:00 AM - 02:00 AM cross-midnight).
4. Dynamic day_rate (<18:00) and prime_rate (>=18:00) pricing across consecutive slots.
5. Deactivation immediately removes ground from WhatsApp interactive catalog.
"""
import uuid
from datetime import date, datetime, timezone
import pytest
from httpx import AsyncClient, ASGITransport

from backend.app.main import app
from backend.app.services.ground_registry import ground_registry
from backend.app.services.whatsapp_deck import WhatsAppDeckBuilder, GROUND_CATALOG


import pytest_asyncio


@pytest_asyncio.fixture
async def _sqlite_get_db():
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from sqlalchemy.pool import StaticPool
    from backend.app.models.base import Base
    from backend.app.core.database import get_db

    test_engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(bind=test_engine, expire_on_commit=False, class_=AsyncSession)

    async def _override_get_db():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db, None)
        await test_engine.dispose()


@pytest.mark.asyncio
async def test_admin_ground_management_syncs_whatsapp_and_slots(_sqlite_get_db):
    from backend.app.services.auth_service import create_access_token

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
    ) as client:
        # 1. Verify active grounds from Admin API
        resp = await client.get("/api/v1/admin/grounds")
        assert resp.status_code == 200
        grounds = resp.json()
        assert len(grounds) >= 3
        codes = [g["code"] for g in grounds]
        assert "MCGA" in codes
        assert "MCGB" in codes

        # 2. Check initial WhatsApp Select Ground list
        initial_deck = WhatsAppDeckBuilder.build_step1_ground_list("919876543210")
        rows = initial_deck["interactive"]["action"]["sections"][0]["rows"]
        initial_row_ids = [r["id"] for r in rows]
        assert "ground_MCGA" in initial_row_ids
        assert "ground_MCGD" not in initial_row_ids

        # 3. Create a brand new dynamic ground MCGD via Admin API
        new_ground_payload = {
            "code": "MCGD",
            "name": "MCGD - 5s Cage Turf",
            "sport_type": "Football",
            "format_label": "5s Cage Turf",
            "open_time": "06:00",
            "close_time": "02:00",
            "slot_duration_minutes": 60,
            "day_rate": 750.0,
            "prime_rate": 1150.0,
            "linked_ground_codes": ["MCGD"],
            "is_active": True,
            "facilities": ["High-Tensile Cage Netting", "LED Floodlights"],
        }
        resp = await client.post("/api/v1/admin/grounds", json=new_ground_payload)
        assert resp.status_code == 201, resp.text
        created = resp.json()
        assert created["code"] == "MCGD"
        assert created["day_rate"] == 750.0
        assert created["prime_rate"] == 1150.0

        # 4. Verify WhatsApp Select Ground interactive menu updates IMMEDIATELY with zero restart
        updated_deck = WhatsAppDeckBuilder.build_step1_ground_list("919876543210")
        updated_rows = updated_deck["interactive"]["action"]["sections"][0]["rows"]
        mcgd_row = next((r for r in updated_rows if r["id"] == "ground_MCGD"), None)
        assert mcgd_row is not None, "Newly created ground MCGD must appear in WhatsApp Select Ground deck"
        assert "5s Cage Turf" in mcgd_row["title"]
        assert "₹1150/hr" in mcgd_row["description"]
        assert "MCGD" in GROUND_CATALOG

        # 5. Verify GET /api/v1/slots generates every consecutive slot across operating window (06:00 to 02:00)
        target_date = "2026-11-20"
        resp_slots = await client.get(f"/api/v1/slots?ground_id=MCGD&date={target_date}")
        assert resp_slots.status_code == 200, resp_slots.text
        slots = resp_slots.json()

        # Full window from 06:00 to 02:00 cross-midnight is exactly 20 consecutive hourly slots (zero gaps)
        assert len(slots) == 20, f"Expected 20 consecutive slots without gaps, got {len(slots)}"

        # Verify Morning slots (6am to 12pm) -> 6 slots, daytime rate ₹750
        morning_slots = [s for s in slots if s.get("day_part") == "Morning"]
        assert len(morning_slots) == 6
        assert morning_slots[0]["time_range"] == "6:00 AM - 7:00 AM"
        assert morning_slots[5]["time_range"] == "11:00 AM - 12:00 PM"
        for s in morning_slots:
            assert s["hourly_rate"] == 750.0

        # Verify Afternoon slots (12pm to 6pm) -> 6 slots, daytime rate ₹750
        afternoon_slots = [s for s in slots if s.get("day_part") == "Afternoon"]
        assert len(afternoon_slots) == 6
        assert afternoon_slots[0]["time_range"] == "12:00 PM - 1:00 PM"
        assert afternoon_slots[5]["time_range"] == "5:00 PM - 6:00 PM"
        for s in afternoon_slots:
            assert s["hourly_rate"] == 750.0

        # Verify Evening & Cross-Midnight slots (6pm to 2am) -> 8 slots, prime rate ₹1150
        evening_slots = [s for s in slots if s.get("day_part") == "Evening"]
        assert len(evening_slots) == 8
        assert evening_slots[0]["time_range"] == "6:00 PM - 7:00 PM"
        assert evening_slots[6]["time_range"] == "12:00 AM - 1:00 AM"
        assert evening_slots[7]["time_range"] == "1:00 AM - 2:00 AM"
        for s in evening_slots:
            assert s["hourly_rate"] == 1150.0

        # 6. Update ground pricing via Admin API (PUT /api/v1/admin/grounds/{id})
        update_payload = {
            "day_rate": 900.0,
            "prime_rate": 1500.0,
            "format_label": "Pro Cage Turf",
        }
        resp_update = await client.put(f"/api/v1/admin/grounds/{created['id']}", json=update_payload)
        assert resp_update.status_code == 200
        updated_ground = resp_update.json()
        assert updated_ground["day_rate"] == 900.0
        assert updated_ground["prime_rate"] == 1500.0

        # 7. Immediately verify updated WhatsApp deck & updated /api/v1/slots tariffs
        deck_after_update = WhatsAppDeckBuilder.build_step1_ground_list("919876543210")
        rows_after = deck_after_update["interactive"]["action"]["sections"][0]["rows"]
        mcgd_row_updated = next(r for r in rows_after if r["id"] == "ground_MCGD")
        assert "₹1500/hr" in mcgd_row_updated["description"]

        resp_slots_updated = await client.get(f"/api/v1/slots?ground_id=MCGD&date={target_date}")
        assert resp_slots_updated.status_code == 200
        updated_slots = resp_slots_updated.json()
        assert updated_slots[0]["hourly_rate"] == 900.0   # 06:00 AM slot
        assert updated_slots[-1]["hourly_rate"] == 1500.0  # 01:00 AM cross-midnight slot

        # 8. Deactivate ground and verify it drops from active list
        resp_delete = await client.delete(f"/api/v1/admin/grounds/{created['id']}")
        assert resp_delete.status_code == 200
        deck_after_delete = WhatsAppDeckBuilder.build_step1_ground_list("919876543210")
        rows_after_delete = deck_after_delete["interactive"]["action"]["sections"][0]["rows"]
        assert not any(r["id"] == "ground_MCGD" for r in rows_after_delete)
