"""Tests for FastAPI HTTP Endpoints (Health, Caretaker, Payments, Webhook)."""
import uuid
import pytest
from datetime import datetime, timezone, timedelta
from server.db.models import Turf, Court, TurfSlot, Booking
from server.core.config import settings
from backend.app.core.config import DEFAULT_TURF_ID


@pytest.mark.asyncio
async def test_health_check_endpoint(client):
    """Verifies that the /health endpoint returns 200 and healthy status."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "BoxMyPitch"


@pytest.mark.asyncio
async def test_root_endpoint(client):
    """Verifies that the root endpoint returns API information."""
    response = await client.get("/")
    assert response.status_code == 200
    assert "BoxMyPitch" in response.json()["message"]


@pytest.mark.asyncio
async def test_meta_webhook_handshake_success(client):
    """Verifies Meta Webhook GET challenge verification with valid token."""
    token = settings.META_WEBHOOK_VERIFY_TOKEN
    challenge = "challenge_code_98765"
    response = await client.get(
        f"/webhook/whatsapp?hub.mode=subscribe&hub.verify_token={token}&hub.challenge={challenge}"
    )
    assert response.status_code == 200
    assert response.text == challenge


@pytest.mark.asyncio
async def test_meta_webhook_handshake_failure(client):
    """Verifies Meta Webhook GET rejects invalid tokens with 403."""
    response = await client.get(
        "/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=wrong_token&hub.challenge=test"
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_meta_webhook_inbound_ack(client):
    """Verifies POST /webhook/whatsapp receives message and returns ACK immediately."""
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "12345",
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "from": "919876543210",
                                    "id": "wamid.123",
                                    "type": "text",
                                    "text": {"body": "Need 7s turf tomorrow at 8pm"},
                                }
                            ]
                        }
                    }
                ],
            }
        ],
    }
    response = await client.post("/webhook/whatsapp", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["ack"] is True


@pytest.mark.asyncio
async def test_create_payment_order_advance(client, db_session):
    """Verifies POST /api/v1/payments/create-order generates valid UPI order."""
    turf = Turf(id=DEFAULT_TURF_ID, name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    start_time = datetime.now(timezone.utc) + timedelta(hours=2)
    slot = TurfSlot(
        turf_id=turf.id,
        court_id=court.id,
        start_time=start_time,
        end_time=start_time + timedelta(hours=1),
        status="AVAILABLE",
        hourly_rate=1200.00,
    )
    db_session.add(slot)
    await db_session.commit()

    order_payload = {
        "slot_id": str(slot.slot_id),
        "turf_id": str(turf.id),
        "customer_phone": "+919876543210",
        "duration_hours": 1,
        "is_full_payment": False,
    }
    response = await client.post("/api/v1/payments/create-order", json=order_payload)
    assert response.status_code == 201
    data = response.json()
    assert data["amount_rupees"] == 100.00
    assert "upi://" in data["upi_intent_string"]
    assert data["order_id"].startswith("ORD_")


@pytest.mark.asyncio
async def test_caretaker_live_ping_lock(client, db_session):
    """Verifies POST /api/v1/crm/live-ping locks available slot for 5 minutes."""
    turf = Turf(id=DEFAULT_TURF_ID, name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    start_time = datetime.now(timezone.utc) + timedelta(hours=3)
    slot = TurfSlot(
        turf_id=turf.id,
        court_id=court.id,
        start_time=start_time,
        end_time=start_time + timedelta(hours=1),
        status="AVAILABLE",
        hourly_rate=1200.00,
    )
    db_session.add(slot)
    await db_session.commit()

    ping_payload = {
        "slot_id": str(slot.slot_id),
        "turf_id": str(turf.id),
        "mode": "UPI_SOUNDBOX",
    }
    response = await client.post("/api/v1/crm/live-ping", json=ping_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["can_proceed"] is True
    assert data["status"] == "HELD"


@pytest.mark.asyncio
async def test_caretaker_checkin_and_settle(client, db_session):
    """Verifies check-in and post-match balance settlement via CRM API."""
    turf = Turf(id=DEFAULT_TURF_ID, name="GreenPlay Arena", phone_number="+919876543210")
    db_session.add(turf)
    await db_session.flush()

    court = Court(turf_id=turf.id, name="Pitch 1", sport="football", pitch_type="7s")
    db_session.add(court)
    await db_session.flush()

    slot = TurfSlot(
        turf_id=turf.id,
        court_id=court.id,
        start_time=datetime.now(timezone.utc) + timedelta(hours=1),
        end_time=datetime.now(timezone.utc) + timedelta(hours=2),
        status="BOOKED",
        hourly_rate=1200.00,
    )
    db_session.add(slot)
    await db_session.flush()

    booking = Booking(
        booking_ref="#P101",
        turf_id=turf.id,
        court_id=court.id,
        slot_id=slot.slot_id,
        customer_phone="+919876543210",
        advance_paid=100.00,
        balance_due=1100.00,
        payment_mode="ONLINE_ADVANCE",
    )
    db_session.add(booking)
    await db_session.commit()

    # 1. Check-in
    checkin_res = await client.post("/api/v1/crm/checkin", json={"booking_id": str(booking.id)})
    assert checkin_res.status_code == 200
    assert checkin_res.json()["status"] == "in_play"

    # 2. Settle match balance
    settle_res = await client.post(
        "/api/v1/crm/settle",
        json={
            "booking_id": str(booking.id),
            "payment_mode": "UPI_SOUNDBOX",
            "settled_amount": 1100.00,
        },
    )
    assert settle_res.status_code == 200
    assert settle_res.json()["status"] == "completed"
