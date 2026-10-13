"""Tests for WhatsApp voice note in-memory guardrails and audio parsing constraints."""
import io
import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from server.services.gemini_parser import (
    GeminiAudioParser,
    AudioConstraintExceededError,
    LowConfidenceAudioError,
    ExtractedSlotBooking,
)
from server.core.config import settings


@pytest.mark.asyncio
async def test_audio_duration_ceiling_exceeded():
    """Verifies that voice notes longer than 20 seconds are rejected immediately."""
    parser = GeminiAudioParser(api_key=None)

    # Attempt to fetch audio with declared duration of 25 seconds (> 20s ceiling)
    with pytest.raises(AudioConstraintExceededError) as exc_info:
        await parser.fetch_and_validate_audio(
            media_url="https://graph.facebook.com/v21.0/audio_123",
            auth_token="fake_token",
            duration_seconds=25,
        )

    assert "exceeds strict ceiling of 20s" in str(exc_info.value)


@pytest.mark.asyncio
async def test_audio_bytes_ceiling_exceeded():
    """Verifies that voice note payloads larger than 200 KB are rejected."""
    parser = GeminiAudioParser(api_key=None)

    # Mock an HTTP response with 250 KB payload (> 204,800 bytes)
    mock_response = AsyncMock()
    mock_response.content = b"0" * (250 * 1024)
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.get", return_value=mock_response):
        with pytest.raises(AudioConstraintExceededError) as exc_info:
            await parser.fetch_and_validate_audio(
                media_url="https://graph.facebook.com/v21.0/audio_large",
                auth_token="fake_token",
                duration_seconds=15,
            )

        assert "exceeds ceiling of 204800 bytes" in str(exc_info.value)


@pytest.mark.asyncio
async def test_audio_valid_in_memory_stream():
    """Verifies valid audio loads into BytesIO without writing to disk."""
    parser = GeminiAudioParser(api_key=None)

    sample_audio_bytes = b"OggS_fake_audio_opus_stream"
    mock_response = AsyncMock()
    mock_response.content = sample_audio_bytes
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.get", return_value=mock_response):
        buffer = await parser.fetch_and_validate_audio(
            media_url="https://graph.facebook.com/v21.0/audio_valid",
            auth_token="fake_token",
            duration_seconds=12,
        )

        assert isinstance(buffer, io.BytesIO)
        assert buffer.getvalue() == sample_audio_bytes


@pytest.mark.asyncio
async def test_parser_fallback_mode_without_live_gemini_key():
    """Verifies deterministic fallback schema extraction when live API key is unset."""
    parser = GeminiAudioParser(api_key=None)
    parser.client = None

    fake_stream = io.BytesIO(b"audio_bytes")
    result = await parser.parse_audio_stream(fake_stream)

    assert isinstance(result, ExtractedSlotBooking)
    assert result.sport == "football"
    assert result.pitch_type == "7s"
    assert result.duration_minutes == 60
    assert result.confidence_score >= 0.70
