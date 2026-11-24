"""Unit and integration tests for PitchBox Admin, Manager & Owner API endpoints."""
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import pytest

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.ledger import TurfBalance, EscrowLedger, OwnerAutoOffsetLedger
from backend.app.models.voucher import CreditVoucher


@pytest.mark.asyncio
async def test_admin_ledger_summary_and_uncapped_platform_fee(db_session, async_client):
    """Verifies ledger summary calculation, UPI vs Cash split, and uncapped ₹20/hr monthly fee."""
    turf_id = DEFAULT_TURF_ID
    pitch_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    turf = Turf(
        id=turf_id,
        name="Vikram Arena",
        phone="+919900011122",
    )
    pitch = Pitch(
        id=pitch_id,
        turf_id=turf_id,
        name="Pitch A (7s)",
        sport="football",
        pitch_type="7s",
    )
    slot1 = Slot(
        id=uuid.uuid4(),
        turf_id=turf_id,
        pitch_id=pitch_id,
        start_time=now,
        end_time=now + timedelta(hours=1),
        status="COMPLETED",
        price=Decimal("1200.00"),
    )
    slot2 = Slot(
        id=uuid.uuid4(),
        turf_id=turf_id,
        pitch_id=pitch_id,
        start_time=now + timedelta(hours=1),
        end_time=now + timedelta(hours=2),
        status="COMPLETED",
        price=Decimal("1200.00"),
    )
    db_session.add_all([turf, pitch, slot1, slot2])
    await db_session.flush()

    booking1 = Booking(
        id=uuid.uuid4(),
        booking_ref="PB-ADM01",
        turf_id=turf_id,
        pitch_id=pitch_id,
        slot_id=slot1.id,
        customer_phone="+919876543210",
        advance_paid=Decimal("100.00"),
        balance_due=Decimal("1100.00"),
        payment_mode="UPI_SOUNDBOX",
        settled_at=now,
    )
    booking2 = Booking(
        id=uuid.uuid4(),
        booking_ref="PB-ADM02",
        turf_id=turf_id,
        pitch_id=pitch_id,
        slot_id=slot2.id,
        customer_phone="+919876543211",
        advance_paid=Decimal("100.00"),
        balance_due=Decimal("1100.00"),
        payment_mode="CASH",
        settled_at=now,
    )
    db_session.add_all([booking1, booking2])
    await db_session.flush()

    escrow1 = EscrowLedger(
        turf_id=turf_id,
        booking_id=booking1.id,
        total_collected=Decimal("100.00"),
        platform_fee=Decimal("20.00"),
        turf_owner_share=Decimal("80.00"),
    )
    escrow2 = EscrowLedger(
        turf_id=turf_id,
        booking_id=booking2.id,
        total_collected=Decimal("100.00"),
        platform_fee=Decimal("20.00"),
        turf_owner_share=Decimal("80.00"),
    )
    offset = OwnerAutoOffsetLedger(
        turf_id=turf_id,
        booking_id=booking1.id,
        platform_fee_due=Decimal("20.00"),
        offset_status="OUTSTANDING",
    )
    turf_balance = TurfBalance(
        turf_id=turf_id,
        balance=Decimal("160.00"),
        platform_revenue=Decimal("3200.00"),  # Exceeds ₹2,999 cap
        platform_dues=Decimal("20.00"),
    )
    db_session.add_all([escrow1, escrow2, offset, turf_balance])
    await db_session.commit()

    res = await async_client.get(f"/api/v1/admin/ledger-summary?turf_id={turf_id}")
    assert res.status_code == 200
    data = res.json()
    assert data["advances_count"] == 2
    assert data["advances_total"] == 200.0
    assert data["owner_net_share"] == 160.0
    assert data["soundbox_upi_total"] == 1100.0
    assert data["cash_total"] == 1100.0
    assert data["auto_offset_balance"] == 20.0
    assert data["monthly_platform_fee"] == 3200.0
    assert data["platform_fee_total"] == 3200.0
    assert data["monthly_fee_cap"] is None
    assert data["is_cap_reached"] is False
    assert data["fee_cap_progress"] == 0.0
    assert data["completed_matches_count"] == 2


@pytest.mark.asyncio
async def test_admin_shift_close_variance_detection(async_client):
    """Tests caretaker shift close endpoint for shortfall, balanced, and surplus scenarios."""
    turf_id = DEFAULT_TURF_ID
    now = datetime.now(timezone.utc)

    # 1. Shortfall Scenario
    shortfall_payload = {
        "turf_id": str(turf_id),
        "caretaker_name": "Ramesh",
        "shift_start": (now - timedelta(hours=8)).isoformat(),
        "shift_end": now.isoformat(),
        "expected_cash": 4400.0,
        "actual_cash_counted": 3900.0,
        "notes": "₹500 note missing at counter",
    }
    res1 = await async_client.post("/api/v1/admin/shift-close", json=shortfall_payload)
    assert res1.status_code == 201
    d1 = res1.json()
    assert d1["variance"] == -500.0
    assert d1["variance_status"] == "SHORTFALL"
    assert d1["shortfall_alert"] is True

    # 2. Balanced Scenario
    balanced_payload = {
        **shortfall_payload,
        "actual_cash_counted": 4400.0,
    }
    res2 = await async_client.post("/api/v1/admin/shift-close", json=balanced_payload)
    assert res2.status_code == 201
    d2 = res2.json()
    assert d2["variance"] == 0.0
    assert d2["variance_status"] == "BALANCED"
    assert d2["shortfall_alert"] is False

    # 3. Surplus Scenario
    surplus_payload = {
        **shortfall_payload,
        "actual_cash_counted": 4600.0,
    }
    res3 = await async_client.post("/api/v1/admin/shift-close", json=surplus_payload)
    assert res3.status_code == 201
    d3 = res3.json()
    assert d3["variance"] == 200.0
    assert d3["variance_status"] == "SURPLUS"
    assert d3["shortfall_alert"] is False


@pytest.mark.asyncio
async def test_admin_bulk_block_slots(db_session, async_client):
    """Verifies bulk slot blocking across a time window for tournaments or rain."""
    turf_id = DEFAULT_TURF_ID
    pitch_id = uuid.uuid4()
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    turf = Turf(id=turf_id, name="Bulk Block Turf", phone="+919000011111")
    pitch = Pitch(
        id=pitch_id,
        turf_id=turf_id,
        name="Pitch B",
        sport="cricket",
        pitch_type="box",
    )
    s1 = Slot(
        id=uuid.uuid4(),
        turf_id=turf_id,
        pitch_id=pitch_id,
        start_time=now + timedelta(hours=1),
        end_time=now + timedelta(hours=2),
        status="AVAILABLE",
        price=Decimal("1000.00"),
    )
    s2 = Slot(
        id=uuid.uuid4(),
        turf_id=turf_id,
        pitch_id=pitch_id,
        start_time=now + timedelta(hours=2),
        end_time=now + timedelta(hours=3),
        status="AVAILABLE",
        price=Decimal("1000.00"),
    )
    s3 = Slot(
        id=uuid.uuid4(),
        turf_id=turf_id,
        pitch_id=pitch_id,
        start_time=now + timedelta(hours=6),
        end_time=now + timedelta(hours=7),
        status="AVAILABLE",
        price=Decimal("1000.00"),
    )
    db_session.add_all([turf, pitch, s1, s2, s3])
    await db_session.commit()

    block_payload = {
        "turf_id": str(turf_id),
        "pitch_ids": [str(pitch_id)],
        "start_time": (now + timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(hours=4)).isoformat(),
        "reason": "TOURNAMENT",
    }

    res = await async_client.post("/api/v1/admin/bulk-block", json=block_payload)
    assert res.status_code == 200
    data = res.json()
    assert data["blocked_count"] == 2
    assert data["reason"] == "TOURNAMENT"


@pytest.mark.asyncio
async def test_admin_vouchers_search(db_session, async_client):
    """Verifies querying turf credit vouchers by turf_id and customer phone filter."""
    turf_id = DEFAULT_TURF_ID
    now = datetime.now(timezone.utc)

    turf = Turf(id=turf_id, name="Voucher Turf", phone="+919000022222")
    v1 = CreditVoucher(
        id=uuid.uuid4(),
        turf_id=turf_id,
        customer_phone="+919876543210",
        amount=Decimal("80.00"),
        status="ACTIVE",
        expires_at=now + timedelta(days=90),
    )
    v2 = CreditVoucher(
        id=uuid.uuid4(),
        turf_id=turf_id,
        customer_phone="+919111222333",
        amount=Decimal("40.00"),
        status="REDEEMED",
        expires_at=now + timedelta(days=30),
    )
    db_session.add_all([turf, v1, v2])
    await db_session.commit()

    # Filter by phone
    res = await async_client.get(
        f"/api/v1/admin/vouchers?turf_id={turf_id}&phone=%2B919876543210"
    )
    assert res.status_code == 200
    filtered = res.json()
    assert len(filtered) == 1
    assert filtered[0]["customer_phone"] == "+919876543210"
    assert filtered[0]["amount"] == 80.0

    # All for turf
    res_all = await async_client.get(f"/api/v1/admin/vouchers?turf_id={turf_id}")
    assert res_all.status_code == 200
    assert len(res_all.json()) == 2


@pytest.mark.asyncio
async def test_admin_flash_fill_discount_broadcast(db_session, async_client):
    """Verifies 1-tap Flash-Fill discount rate update on an open or forfeited slot."""
    turf_id = DEFAULT_TURF_ID
    pitch_id = uuid.uuid4()
    slot_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    turf = Turf(id=turf_id, name="Flash Turf", phone="+919000033333")
    pitch = Pitch(
        id=pitch_id,
        turf_id=turf_id,
        name="Pitch C",
        sport="football",
        pitch_type="7s",
    )
    slot = Slot(
        id=slot_id,
        turf_id=turf_id,
        pitch_id=pitch_id,
        start_time=now + timedelta(hours=1),
        end_time=now + timedelta(hours=2),
        status="FORFEITED",
        price=Decimal("1200.00"),
    )
    db_session.add_all([turf, pitch, slot])
    await db_session.commit()

    flash_payload = {
        "turf_id": str(turf_id),
        "slot_id": str(slot_id),
        "discount_rate": 600.0,
    }

    res = await async_client.post("/api/v1/admin/flash-fill", json=flash_payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "flash_fill_broadcasted"
    assert data["previous_price"] == 1200.0
    assert data["discount_rate"] == 600.0
    assert data["broadcast_sent"] is True

    # Check updated price in DB
    await db_session.refresh(slot)
    assert float(slot.price) == 600.0
