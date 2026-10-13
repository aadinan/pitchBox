"""Comprehensive Test Suite for Meta WhatsApp Webhook Ingestion,
Cryptographic Security, WhatsApp Client Interactive Deck, and Gemini Audio Parser.
"""
import io
import hmac
import hashlib
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.app.core.config import settings
from backend.app.core.security import (
    verify_meta_signature,
    verify_payment_signature,
    verify_payment_gateway_signature,
)
from backend.app.services.whatsapp_client import WhatsAppClient, get_whatsapp_client
from backend.app.services.gemini_audio import (
    GeminiAudioParser,
    AudioConstraintError,
    ParseConfidenceError,
    ParsedBookingIntent,
    get_audio_parser,
)


# ============================================================================
# Meta Webhook Handshake & Inbound Tests
# ============================================================================

@pytest.mark.asyncio
async def test_meta_get_handshake_valid_token(async_client):
    """GET /api/v1/whatsapp with valid token returns challenge code."""
    token = settings.META_VERIFY_TOKEN
    challenge = "test_challenge_xyz"
    response = await async_client.get(
        f"/api/v1/whatsapp?hub.mode=subscribe&hub.verify_token={token}&hub.challenge={challenge}"
    )
    assert response.status_code == 200
    assert response.text == challenge


@pytest.mark.asyncio
async def test_meta_get_handshake_alias_route(async_client):
    """GET /webhook/whatsapp with valid token returns challenge code."""
    token = settings.META_VERIFY_TOKEN
    challenge = "test_challenge_alias_123"
    response = await async_client.get(
        f"/webhook/whatsapp?hub.mode=subscribe&hub.verify_token={token}&hub.challenge={challenge}"
    )
    assert response.status_code == 200
    assert response.text == challenge


@pytest.mark.asyncio
async def test_meta_get_handshake_invalid_token(async_client):
    """GET /api/v1/whatsapp with wrong token returns 403 Forbidden."""
    response = await async_client.get(
        "/api/v1/whatsapp?hub.mode=subscribe&hub.verify_token=wrong_token&hub.challenge=test_challenge_xyz"
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Verification token mismatch"


@pytest.mark.asyncio
async def test_meta_get_handshake_missing_mode(async_client):
    """GET /api/v1/whatsapp missing hub.mode returns 403 Forbidden."""
    token = settings.META_VERIFY_TOKEN
    response = await async_client.get(
        f"/api/v1/whatsapp?hub.verify_token={token}&hub.challenge=test_challenge_xyz"
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_meta_post_valid_signature_development(async_client, monkeypatch):
    """POST /api/v1/whatsapp in development bypasses signature and returns immediate ACK."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "entry_123",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "messages": [
                                {
                                    "id": "wamid.test1",
                                    "from": "919876543210",
                                    "type": "text",
                                    "text": {"body": "Book football 7s tomorrow at 8pm"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    response = await async_client.post("/api/v1/whatsapp", json=payload)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "ack": True}


@pytest.mark.asyncio
async def test_meta_post_invalid_signature_production(async_client, monkeypatch):
    """POST /api/v1/whatsapp in production with invalid HMAC signature returns 403."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "META_APP_SECRET", "super_secret_app_key_456")

    payload = {"object": "whatsapp_business_account", "entry": []}
    headers = {"X-Hub-Signature-256": "sha256=invalid_tampered_signature"}

    response = await async_client.post("/api/v1/whatsapp", json=payload, headers=headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid signature"


@pytest.mark.asyncio
async def test_meta_post_valid_signature_production(async_client, monkeypatch):
    """POST /api/v1/whatsapp in production with valid HMAC-SHA256 returns 200 ACK."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    app_secret = "super_secret_app_key_456"
    monkeypatch.setattr(settings, "META_APP_SECRET", app_secret)

    raw_body = b'{"object":"whatsapp_business_account","entry":[]}'
    computed_hash = hmac.new(
        key=app_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()

    headers = {
        "X-Hub-Signature-256": f"sha256={computed_hash}",
        "Content-Type": "application/json",
    }
    response = await async_client.post("/api/v1/whatsapp", content=raw_body, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "ack": True}


@pytest.mark.asyncio
async def test_meta_post_malformed_json(async_client, monkeypatch):
    """POST /api/v1/whatsapp with malformed JSON body returns 400 Bad Request."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    headers = {"Content-Type": "application/json"}
    response = await async_client.post("/api/v1/whatsapp", content=b"{not valid json...", headers=headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON payload"


# ============================================================================
# Cryptographic Security Unit Tests
# ============================================================================

def test_security_verify_meta_signature_valid():
    """Unit test verify_meta_signature with valid HMAC."""
    raw_body = b'{"test":"data_payload"}'
    secret = "secret_key_prod_789"
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    header = f"sha256={digest}"

    assert verify_meta_signature(raw_body, header, secret) is True


def test_security_verify_meta_signature_tampered():
    """Unit test verify_meta_signature with tampered payload."""
    raw_body = b'{"test":"original_payload"}'
    tampered_body = b'{"test":"tampered_payload"}'
    secret = "secret_key_prod_789"
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    header = f"sha256={digest}"

    assert verify_meta_signature(tampered_body, header, secret) is False


def test_security_verify_meta_signature_missing_prefix():
    """Unit test verify_meta_signature with invalid format / missing prefix."""
    raw_body = b'{"test":"payload"}'
    secret = "secret_key_prod_789"
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    assert verify_meta_signature(raw_body, digest, secret) is False
    assert verify_meta_signature(raw_body, f"sha1={digest}", secret) is False
    assert verify_meta_signature(raw_body, f"md5={digest}", secret) is False
    assert verify_meta_signature(raw_body, None, secret) is False
    assert verify_meta_signature(raw_body, "", secret) is False
    assert verify_meta_signature(raw_body, f"sha256={digest}", "") is False


# ============================================================================
# Audio Parser Guardrail Tests
# ============================================================================

@pytest.mark.asyncio
async def test_audio_parser_duration_ceiling():
    """Voice note declared duration exceeding 20s is rejected immediately."""
    parser = GeminiAudioParser(api_key=None)
    with pytest.raises(AudioConstraintError) as exc_info:
        await parser.fetch_audio_to_buffer(
            media_url="https://graph.facebook.com/v21.0/audio_1",
            auth_token="meta_token",
            declared_duration_seconds=25,
        )
    assert "25s exceeds 20s ceiling" in str(exc_info.value)


@pytest.mark.asyncio
async def test_audio_parser_bytes_ceiling():
    """Voice note byte size exceeding 200KB is rejected without disk writes."""
    parser = GeminiAudioParser(api_key=None)
    mock_resp = AsyncMock()
    mock_resp.content = b"x" * (250 * 1024)  # 250 KB
    mock_resp.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        with pytest.raises(AudioConstraintError) as exc_info:
            await parser.fetch_audio_to_buffer(
                media_url="https://graph.facebook.com/v21.0/audio_heavy",
                auth_token="meta_token",
                declared_duration_seconds=15,
            )
        assert "exceeds 204800 bytes ceiling" in str(exc_info.value)


@pytest.mark.asyncio
async def test_audio_parser_fallback_mode():
    """Parser without live client returns deterministic ParsedBookingIntent."""
    parser = GeminiAudioParser(api_key=None)
    parser.client = None
    buffer = io.BytesIO(b"fake_voice_bytes")

    result = await parser.parse_booking_intent(buffer)
    assert isinstance(result, ParsedBookingIntent)
    assert result.sport == "football"
    assert result.pitch_type == "7s"
    assert result.duration_minutes == 60
    assert result.confidence_score >= 0.70


# ============================================================================
# WhatsApp Client Interactive Message Structure Tests
# ============================================================================

@pytest.mark.asyncio
async def test_whatsapp_client_dual_payment_deck_structure():
    """send_dual_payment_deck constructs payload with exactly 3 buttons."""
    client = WhatsAppClient(token="mock_token", phone_number_id="123456789")
    mock_send = AsyncMock(return_value={"messaging_product": "whatsapp", "messages": [{"id": "wamid.btn"}]})
    client.send_message = mock_send

    await client.send_dual_payment_deck(
        recipient_phone="919876543210",
        slot_id="slot_uuid_abc",
        turf_name="Apex Arena",
        match_date_str="2026-10-15",
        kickoff_time_str="20:00",
        hourly_rate=1200.0,
        duration_hours=2,
    )

    mock_send.assert_called_once()
    payload = mock_send.call_args[0][0]

    assert payload["type"] == "interactive"
    assert payload["interactive"]["type"] == "button"
    buttons = payload["interactive"]["action"]["buttons"]
    assert len(buttons) == 3

    reply_ids = [btn["reply"]["id"] for btn in buttons]
    assert "pay_adv_slot_uuid_abc" in reply_ids
    assert "pay_full_slot_uuid_abc" in reply_ids
    assert "change_slot_uuid_abc" in reply_ids

    # Advance = 100 * 2 = 200, Total = 2400, Balance = 2200
    button_titles = [btn["reply"]["title"] for btn in buttons]
    assert "💳 Pay ₹200 Advance" in button_titles
    assert "💰 Pay Full Fee" in button_titles
    assert "🔄 Change / Cancel" in button_titles


@pytest.mark.asyncio
async def test_whatsapp_client_slot_list_cap_at_10_rows():
    """send_slot_availability_list hard-caps list rows at 10 to comply with Meta limit."""
    client = WhatsAppClient(token="mock_token", phone_number_id="123456789")
    mock_send = AsyncMock(return_value={"messaging_product": "whatsapp", "messages": [{"id": "wamid.list"}]})
    client.send_message = mock_send

    slots = [
        {
            "slot_id": f"uuid_{i}",
            "time_label": f"{i:02d}:00 - {i+1:02d}:00",
            "rate_desc": f"Standard ₹{800 + i * 50}/hr",
        }
        for i in range(15)
    ]

    await client.send_slot_availability_list(
        recipient_phone="919876543210",
        turf_name="Apex Arena",
        target_date_str="2026-10-15",
        open_slots=slots,
        day_part="prime",
    )

    mock_send.assert_called_once()
    payload = mock_send.call_args[0][0]

    assert payload["type"] == "interactive"
    assert payload["interactive"]["type"] == "list"
    sections = payload["interactive"]["action"]["sections"]
    assert len(sections) == 1
    rows = sections[0]["rows"]
    assert len(rows) == 10  # Must be hard-capped at 10


def test_security_verify_payment_signature_valid():
    """Unit test verify_payment_signature with valid HMAC and optional sha256= prefix."""
    raw_body = b'{"payment_id":"pay_123","status":"captured"}'
    secret = "secret_payment_webhook_456"
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    assert verify_payment_signature(raw_body, digest, secret) is True
    assert verify_payment_signature(raw_body, f"sha256={digest}", secret) is True


def test_security_verify_payment_signature_tampered():
    """Unit test verify_payment_signature with tampered body or invalid inputs."""
    raw_body = b'{"payment_id":"pay_123","status":"captured"}'
    tampered = b'{"payment_id":"pay_123","status":"failed"}'
    secret = "secret_payment_webhook_456"
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    assert verify_payment_signature(tampered, digest, secret) is False
    assert verify_payment_signature(raw_body, None, secret) is False
    assert verify_payment_signature(raw_body, "", secret) is False
    assert verify_payment_signature(raw_body, digest, "") is False


@pytest.mark.asyncio
async def test_audio_parser_low_confidence_raises_error():
    """Parser raises ParseConfidenceError when Gemini returns confidence < 0.70."""
    parser = GeminiAudioParser(api_key="mock_key")
    mock_resp = MagicMock()
    mock_resp.text = '{"sport": "football", "pitch_type": "7s", "date": "2026-10-15", "start_time": "20:00", "duration_minutes": 60, "confidence_score": 0.45}'
    parser.client = MagicMock()
    parser.client.models.generate_content = MagicMock(return_value=mock_resp)

    buffer = io.BytesIO(b"fake_noisy_audio")
    with pytest.raises(ParseConfidenceError) as exc_info:
        await parser.parse_booking_intent(buffer)
    assert "confidence too low" in str(exc_info.value)


@pytest.mark.asyncio
async def test_audio_parser_valid_intent_parsing():
    """Parser parses valid JSON into ParsedBookingIntent."""
    parser = GeminiAudioParser(api_key="mock_key")
    mock_resp = MagicMock()
    mock_resp.text = '{"sport": "cricket", "pitch_type": "box", "date": "2026-10-16", "start_time": "18:00", "duration_minutes": 90, "confidence_score": 0.92}'
    parser.client = MagicMock()
    parser.client.models.generate_content = MagicMock(return_value=mock_resp)

    buffer = io.BytesIO(b"fake_clear_audio")
    result = await parser.parse_booking_intent(buffer)
    assert isinstance(result, ParsedBookingIntent)
    assert result.sport == "cricket"
    assert result.pitch_type == "box"
    assert result.date == "2026-10-16"
    assert result.start_time == "18:00"
    assert result.duration_minutes == 90
    assert result.confidence_score == 0.92


@pytest.mark.asyncio
async def test_whatsapp_client_match_ticket():
    """send_match_ticket constructs branded text message."""
    client = WhatsAppClient(token="mock_token", phone_number_id="123456789")
    mock_send = AsyncMock(return_value={"status": "sent"})
    client.send_message = mock_send

    await client.send_match_ticket(
        recipient_phone="919876543210",
        booking_ref="PB-2026-001",
        turf_name="Apex Arena",
        match_date_str="2026-10-15",
        kickoff_time_str="20:00",
        total_fee=2400.0,
        advance_paid=200.0,
        balance_due=2200.0,
    )
    mock_send.assert_called_once()
    payload = mock_send.call_args[0][0]
    assert payload["type"] == "text"
    assert "PB-2026-001" in payload["text"]["body"]
    assert "₹2,400" in payload["text"]["body"]
    assert "₹200" in payload["text"]["body"]
    assert "₹2,200" in payload["text"]["body"]


@pytest.mark.asyncio
async def test_whatsapp_client_daypart_filter_list():
    """send_daypart_filter_list constructs interactive list with 3 filter rows."""
    client = WhatsAppClient(token="mock_token", phone_number_id="123456789")
    mock_send = AsyncMock(return_value={"status": "sent"})
    client.send_message = mock_send

    await client.send_daypart_filter_list(
        recipient_phone="919876543210",
        turf_name="Apex Arena",
        target_date_str="2026-10-15",
    )
    mock_send.assert_called_once()
    payload = mock_send.call_args[0][0]
    assert payload["type"] == "interactive"
    assert payload["interactive"]["type"] == "list"
    rows = payload["interactive"]["action"]["sections"][0]["rows"]
    assert len(rows) == 3
    assert rows[0]["id"] == "filter_morning"
    assert rows[1]["id"] == "filter_afternoon"
    assert rows[2]["id"] == "filter_prime"


@pytest.mark.asyncio
async def test_whatsapp_client_daypart_labels():
    """send_slot_availability_list uses emoji day-part labels."""
    client = WhatsAppClient(token="mock_token", phone_number_id="123456789")
    mock_send = AsyncMock(return_value={"status": "sent"})
    client.send_message = mock_send

    slots = [{"slot_id": "1", "time_label": "07:00 - 08:00", "rate_desc": "Standard ₹800"}]
    await client.send_slot_availability_list(
        recipient_phone="919876543210",
        turf_name="Apex Arena",
        target_date_str="2026-10-15",
        open_slots=slots,
        day_part="morning",
    )
    payload = mock_send.call_args[0][0]
    section_title = payload["interactive"]["action"]["sections"][0]["title"]
    assert section_title == "🌅 Morning"
