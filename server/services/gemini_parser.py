"""PitchBox Multimodal Audio Parser (Gemini 1.5 Flash).
In-memory io.BytesIO streaming with strict <=20s duration and <=200KB byte ceilings.
Zero-DB semantic extraction injecting venue rules directly into prompt context.
"""
import io
import json
import logging
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
import httpx
from google import genai
from google.genai import types

from server.core.config import settings

logger = logging.getLogger(__name__)


class ExtractedSlotBooking(BaseModel):
    """Pydantic Schema for parsed slot entity extraction."""
    sport: str = Field(default="football", description="football or cricket")
    pitch_type: str = Field(default="7s", description="5s, 7s, 11s, or box")
    date: str = Field(description="ISO Date YYYY-MM-DD")
    start_time: str = Field(description="24-hour time string HH:MM")
    duration_minutes: int = Field(default=60, description="Duration in minutes (60, 90, 120)")
    confidence_score: float = Field(default=0.95, ge=0.0, le=1.0)


class AudioConstraintExceededError(Exception):
    """Raised when voice note exceeds 20s or 200 KB."""
    pass


class LowConfidenceAudioError(Exception):
    """Raised when acoustic background noise causes parsing confidence < 0.70."""
    pass


DEFAULT_VENUE_RULES = """
VENUE POLICIES & FAQS (GreenPlay Arena):
- Footwear: Rubber studs and turf shoes permitted. Metal studs strictly prohibited.
- Rain Policy: Matches interrupted by heavy rain receive an automated 30-day Match Credit voucher. Zero cash refund fee.
- Parking: Free two-wheeler and four-wheeler parking available on-site.
- Counter Balance: Remaining balance fee payable before kickoff via Soundbox UPI or Cash.
- Floodlights: Premium LED match lights active from 6:00 PM to 3:00 AM.
"""


class GeminiAudioParser:
    """Streams incoming WhatsApp audio directly into Gemini 1.5 Flash in memory."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.client = genai.Client(api_key=self.api_key) if self.api_key else None

    async def fetch_and_validate_audio(
        self,
        media_url: str,
        auth_token: str,
        duration_seconds: Optional[int] = None,
    ) -> io.BytesIO:
        """Downloads audio bytes directly into in-memory buffer with zero disk writes.
        Validates duration <= 20s and byte size <= 200 KB.
        """
        if duration_seconds is not None and duration_seconds > settings.VOICE_MAX_SECONDS:
            raise AudioConstraintExceededError(
                f"Audio duration {duration_seconds}s exceeds strict ceiling of {settings.VOICE_MAX_SECONDS}s."
            )

        headers = {"Authorization": f"Bearer {auth_token}"}
        async with httpx.AsyncClient(timeout=10.0) as http_client:
            response = await http_client.get(media_url, headers=headers)
            response.raise_for_status()

            raw_bytes = response.content
            if len(raw_bytes) > settings.VOICE_MAX_BYTES:
                raise AudioConstraintExceededError(
                    f"Audio payload size {len(raw_bytes)} bytes exceeds ceiling of {settings.VOICE_MAX_BYTES} bytes."
                )

            buffer = io.BytesIO(raw_bytes)
            buffer.seek(0)
            return buffer

    async def parse_audio_stream(
        self,
        audio_buffer: io.BytesIO,
        mime_type: str = "audio/ogg",
        venue_rules: Optional[str] = None,
    ) -> ExtractedSlotBooking:
        """Streams audio bytes into Gemini 1.5 Flash and extracts structured JSON."""
        if not self.client:
            # Fallback mock for testing environments without live API key
            logger.warning("GEMINI_API_KEY not configured. Returning deterministic mock extraction.")
            return ExtractedSlotBooking(
                sport="football",
                pitch_type="7s",
                date="2026-10-10",
                start_time="20:00",
                duration_minutes=60,
                confidence_score=0.95
            )

        rules_context = venue_rules or DEFAULT_VENUE_RULES
        system_instruction = f"""
You are the PitchBox Concierge AI for box cricket and football turf operations.
Analyze the user's voice note and extract the match booking details according to these active venue rules:
{rules_context}

Return strictly a valid JSON object matching this schema:
{{
  "sport": "football" | "cricket",
  "pitch_type": "5s" | "7s" | "11s" | "box",
  "date": "YYYY-MM-DD",
  "start_time": "HH:MM",
  "duration_minutes": 60 | 90 | 120,
  "confidence_score": 0.00 to 1.00
}}

If date is relative (e.g., 'aaj', 'kal', 'Friday'), compute based on current date.
If confidence is low due to stadium echo, whistling, or traffic horns, set confidence_score < 0.70.
"""
        audio_bytes = audio_buffer.getvalue()
        
        try:
            response = self.client.models.generate_content(
                model="gemini-1.5-flash",
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                    "Extract match booking details in JSON.",
                ],
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            data = json.loads(response.text)
            parsed = ExtractedSlotBooking(**data)
            
            if parsed.confidence_score < 0.70:
                raise LowConfidenceAudioError("Audio parsing confidence is below 0.70.")
                
            return parsed
        except (json.JSONDecodeError, KeyError) as e:
            logger.error("Failed to parse Gemini output: %s", e)
            raise LowConfidenceAudioError("Malformed JSON output from model.")
