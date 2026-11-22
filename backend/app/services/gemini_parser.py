"""PitchBox Omni-Step Multilingual NLU & Voice Parameter Extractor.

Extracts structured booking parameters from unstructured text or voice notes
at ANY step in the WhatsApp funnel (English, Hinglish, Tanglish, Malayalam, Kannada).

Works seamlessly with:
1. Gemini 2.0 Flash / 1.5 Flash (`google-genai` SDK) when `GEMINI_API_KEY` is configured.
2. High-precision deterministic multilingual rule/regex extractor (<2ms latency) for
   instantaneous execution and 100% offline/test reliability.
"""
import asyncio
import re
import json
import logging
from datetime import datetime, timezone, timedelta, date as dt_date
from typing import Optional, Dict, Any, Tuple
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.services.whatsapp_deck import (
    GroundId,
    DayPart,
    BookingSessionState,
    infer_day_part,
)

logger = logging.getLogger("pitchbox.gemini_parser")

try:
    from google import genai
    from google.genai import types
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False


class OmniExtractedParams(BaseModel):
    """Structured entities extracted from an unstructured user utterance at any step."""
    intent_type: str = Field(
        default="BOOKING_UPDATE",
        description="BOOKING_UPDATE | FAQ_QUERY | CANCEL_HOLD | RESET_FLOW | DISCOUNT_REFUSAL | AGENT_HANDOFF",
    )
    ground_id: Optional[str] = Field(
        default=None,
        description="MCGA_5S, MCGB_5S, FULL_7S, or MCGC_CRICKET",
    )
    date: Optional[str] = Field(
        default=None,
        description="Resolved ISO date YYYY-MM-DD",
    )
    day_part: Optional[str] = Field(
        default=None,
        description="MORNING, AFTERNOON, or FLOODLIGHT",
    )
    start_time: Optional[str] = Field(
        default=None,
        description="24-hr HH:MM format, e.g. 20:00 or 01:00",
    )
    duration_minutes: Optional[int] = Field(
        default=None,
        description="Duration in minutes (60, 90, 120, 180)",
    )
    faq_topic: Optional[str] = Field(
        default=None,
        description="studs | rain | parking | washroom | water | general",
    )
    is_modification: bool = Field(
        default=False,
        description="True if user is pivoting/changing an existing selection",
    )
    confidence: float = Field(default=0.95, ge=0.0, le=1.0)


WEEKDAY_MAP = {
    "monday": 0, "mon": 0, "somwar": 0,
    "tuesday": 1, "tue": 1, "tues": 1, "mangalwar": 1,
    "wednesday": 2, "wed": 2, "budhwar": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3, "guruwar": 3,
    "friday": 4, "fri": 4, "shukrawar": 4,
    "saturday": 5, "sat": 5, "shaniwar": 5,
    "sunday": 6, "sun": 6, "raviwar": 6,
}

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


class OmniStepParser:
    """Hybrid Deterministic + Gemini LLM Omni-Step Parameter Extractor."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key if api_key is not None else getattr(settings, "GEMINI_API_KEY", None)
        self.client = None
        if HAS_GENAI and self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception as exc:
                logger.warning("Failed to initialize Gemini client: %s", exc)

    @staticmethod
    def _extract_ground(text_lower: str) -> Optional[str]:
        """Extracts canonical GroundId from English / Vernacular text."""
        # Cricket check
        if any(w in text_lower for w in ("cricket", "box cricket", "mcgc", "bat", "ipl", "pitch c")):
            return GroundId.MCGC_CRICKET.value

        # Explicit 7s / 9s / Full ground check
        if any(w in text_lower for w in (
            "7s", "7 a side", "7-a-side", "9s", "9 a side", "full ground",
            "full pitch", "both ground", "combined", "bada ground", "full turf",
        )):
            return GroundId.FULL_7S.value

        # Explicit Pitch B / MCGB
        if re.search(r"\b(mcgb|pitch\s*b|ground\s*b|court\s*b|5s\s*b)\b", text_lower):
            return GroundId.MCGB_5S.value

        # Explicit Pitch A / MCGA or generic 5s
        if re.search(r"\b(mcga|pitch\s*a|ground\s*a|court\s*a|5s\s*a|5s|5\s*a\s*side|5-a-side|chota\s*ground)\b", text_lower):
            return GroundId.MCGA_5S.value

        return None

    @staticmethod
    def _extract_date(text_lower: str, reference_date: dt_date) -> Optional[str]:
        """Resolves relative and explicit dates (today/aaj/innu/iniki, tomorrow/kal/nale/naalai, weekdays, ISO, '5 Nov')."""
        # 1. Explicit YYYY-MM-DD
        iso_match = re.search(r"\b(202\d-\d{2}-\d{2})\b", text_lower)
        if iso_match:
            return iso_match.group(1)

        # 2. Day after tomorrow (parso / day after tomorrow / mattenale)
        if any(w in text_lower for w in ("day after tomorrow", "parso", "parson", "mattenale")):
            return (reference_date + timedelta(days=2)).isoformat()

        # 3. Tomorrow (tomorrow / tmrw / kal / naalai / nale)
        if re.search(r"\b(tomorrow|tmrw|tmr|kal|naalai|nale|naale)\b", text_lower):
            return (reference_date + timedelta(days=1)).isoformat()

        # 4. Today / Tonight (today / tonight / tonite / aaj / iniki / innu / ivattu)
        if re.search(r"\b(today|tonight|tonite|aaj|iniki|inniku|innu|ivattu)\b", text_lower):
            return reference_date.isoformat()

        # 5. Day-Month phrases like "5 Nov", "5th Nov", "Nov 5", "04 Nov"
        dm_match = re.search(
            r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b",
            text_lower,
        )
        if dm_match:
            day = int(dm_match.group(1))
            m_str = dm_match.group(2)[:3]
            month = MONTH_MAP.get(m_str, 1)
            year = reference_date.year
            if month < reference_date.month or (month == reference_date.month and day < reference_date.day - 7):
                year += 1
            try:
                return dt_date(year, month, day).isoformat()
            except ValueError:
                pass

        md_match = re.search(
            r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\b",
            text_lower,
        )
        if md_match:
            m_str = md_match.group(1)[:3]
            day = int(md_match.group(2))
            month = MONTH_MAP.get(m_str, 1)
            year = reference_date.year
            if month < reference_date.month or (month == reference_date.month and day < reference_date.day - 7):
                year += 1
            try:
                return dt_date(year, month, day).isoformat()
            except ValueError:
                pass

        # 6. Day of week (e.g. "this friday", "sunday", "wednesday")
        for day_name, weekday_idx in WEEKDAY_MAP.items():
            if re.search(rf"\b{day_name}\b", text_lower):
                days_ahead = (weekday_idx - reference_date.weekday()) % 7
                if days_ahead == 0 and "next" in text_lower:
                    days_ahead = 7
                return (reference_date + timedelta(days=days_ahead)).isoformat()

        return None

    @staticmethod
    def _extract_time_and_duration(
        text_lower: str,
        existing_day_part: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[int], Optional[str]]:
        """Extracts (start_time_24hr, duration_minutes, day_part) from natural language."""
        day_part: Optional[str] = None

        # Detect vernacular / English day-part hints
        if any(w in text_lower for w in ("morning", "subah", "mrng", "kaalai", "ravile", "am")):
            day_part = DayPart.MORNING.value
        elif any(w in text_lower for w in ("afternoon", "dophar", "dopahar", "noon", "madhyanam")):
            day_part = DayPart.AFTERNOON.value
        elif any(w in text_lower for w in ("night", "tonight", "evening", "raat", "shaam", "floodlight", "pm", "rathri", "iravu")):
            day_part = DayPart.FLOODLIGHT.value

        duration_minutes: Optional[int] = None

        # Explicit duration phrases: "for 2 hours", "2 hrs", "90 mins", "1.5 hours", "2 ghante"
        dur_hr_match = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|ghant[ea])\b", text_lower)
        if dur_hr_match:
            hrs_val = float(dur_hr_match.group(1))
            if 0.5 <= hrs_val <= 6.0:
                duration_minutes = int(round(hrs_val * 60))

        dur_min_match = re.search(r"\b(60|90|120|180)\s*(?:mins?|minutes?)\b", text_lower)
        if dur_min_match:
            duration_minutes = int(dur_min_match.group(1))

        # Clean out pitch tokens (5s, 7s, 9s, 11s) and date tokens so numbers don't collide with hours
        cleaned = re.sub(r"\b(5s|7s|9s|11s|5-a-side|7-a-side)\b", " ", text_lower)
        cleaned = re.sub(r"\b202\d-\d{2}-\d{2}\b", " ", cleaned)
        cleaned = re.sub(r"\b\d+(?:\.\d+)?\s*(?:hours?|hrs?|ghant[ea]|mins?|minutes?)\b", " ", cleaned)

        # 1. Time Range Pattern: e.g. "8 to 10pm", "8pm - 10pm", "10 to 12", "11 to 1", "10pm - 12am", "11pm to 1am"
        range_pattern = re.compile(
            r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|-|se|till|until)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b"
        )
        rm = range_pattern.search(cleaned)
        if rm:
            h1 = int(rm.group(1))
            m1 = int(rm.group(2) or 0)
            mer1 = rm.group(3)
            h2 = int(rm.group(4))
            m2 = int(rm.group(5) or 0)
            mer2 = rm.group(6)

            # Resolve 24-hr start and end with sports turf heuristics:
            # Case 1: Both meridians specified
            if mer1 and mer2:
                h1_24 = 12 if h1 == 12 else (h1 + 12 if mer1.lower() == "pm" else (0 if h1 == 12 else h1))
                if mer1.lower() == "pm" and mer2.lower() == "am":
                    h2_24 = 24 if h2 == 12 else (24 + h2)
                else:
                    h2_24 = 12 if h2 == 12 else (h2 + 12 if mer2.lower() == "pm" else (0 if h2 == 12 else h2))
            # Case 2: Only mer2 specified (e.g. "8 to 10pm", "10 to 12am", "11 to 1am")
            elif mer2:
                if mer2.lower() == "am" and (h1 >= 6 or h1 in (10, 11)):
                    h1_24 = 12 if h1 == 12 else h1 + 12
                    h2_24 = 24 if h2 == 12 else (24 + h2)
                else:
                    h2_24 = 12 if h2 == 12 else (h2 + 12 if mer2.lower() == "pm" else (0 if h2 == 12 else h2))
                    h1_24 = 12 if h1 == 12 else (h1 + 12 if mer2.lower() == "pm" else (0 if h1 == 12 else h1))
            # Case 3: Only mer1 specified (e.g. "8pm to 10")
            elif mer1:
                h1_24 = 12 if h1 == 12 else (h1 + 12 if mer1.lower() == "pm" else (0 if h1 == 12 else h1))
                if mer1.lower() == "pm":
                    if h2 == 12:
                        h2_24 = 24
                    elif 1 <= h2 <= 5:
                        h2_24 = 24 + h2
                    else:
                        h2_24 = h2 + 12 if h2 < 12 else 12
                else:
                    h2_24 = 12 if h2 == 12 else (h2 + 12 if mer1.lower() == "pm" else (0 if h2 == 12 else h2))
            # Case 4: Neither meridian specified (e.g. "10 to 12", "11 to 1", "8 to 10")
            else:
                if day_part == DayPart.MORNING.value:
                    h1_24 = h1
                    h2_24 = 12 if h2 == 12 else h2
                else:
                    if 6 <= h1 <= 11:
                        h1_24 = h1 + 12
                        if h2 == 12:
                            h2_24 = 24  # 10 to 12 = 22:00 to 24:00 (2 hrs)
                        elif 1 <= h2 <= 5:
                            h2_24 = 24 + h2  # 11 to 1 = 23:00 to 01:00 (2 hrs)
                        elif h2 > h1:
                            h2_24 = h2 + 12
                        else:
                            h2_24 = 24 + h2
                    elif 1 <= h1 <= 5:
                        h1_24 = h1 + 12
                        h2_24 = h2 + 12 if h2 > h1 else 24 + h2
                    else:
                        h1_24 = h1
                        h2_24 = h2

            start_24 = f"{(h1_24 % 24):02d}:{m1:02d}"
            diff_mins = (h2_24 * 60 + m2) - (h1_24 * 60 + m1)
            if 30 <= diff_mins <= 360:
                duration_minutes = diff_mins
            return start_24, duration_minutes, infer_day_part(start_24)

        # 2. Single Time Pattern with meridian or baje/o'clock or 'at': e.g. "8pm", "8:30 pm", "at 9", "raat 8 baje", "1 am"
        single_pattern = re.compile(
            r"(?:\bat\s+|\bfrom\s+|\braat\s+|\bsubah\s+|\bshaam\s+)?\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje|o'clock|oclock)\b"
        )
        sm = single_pattern.search(cleaned)
        if sm:
            h = int(sm.group(1))
            m = int(sm.group(2) or 0)
            mer = sm.group(3)
            h24 = OmniStepParser._to_24h(h, mer if mer in ("am", "pm") else None, day_part or existing_day_part)
            start_24 = f"{h24:02d}:{m:02d}"
            return start_24, duration_minutes, infer_day_part(start_24)

        # 3. 24-hour explicit format like "20:00" or "07:00" or "at 9" when modifying time
        explicit_24 = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", cleaned)
        if explicit_24:
            h = int(explicit_24.group(1))
            m = int(explicit_24.group(2))
            h24 = OmniStepParser._to_24h(h, None, day_part or existing_day_part)
            start_24 = f"{h24:02d}:{m:02d}"
            return start_24, duration_minutes, infer_day_part(start_24)

        # 4. Contextual bare hour: e.g., "make it 9", "shift to 10", "at 8"
        bare_hour = re.search(r"\b(?:at|make\s+it|shift\s+to|change\s+to|book\s+at)\s+(\d{1,2})\b", cleaned)
        if bare_hour:
            h = int(bare_hour.group(1))
            if 1 <= h <= 23:
                h24 = OmniStepParser._to_24h(h, None, day_part or existing_day_part)
                start_24 = f"{h24:02d}:00"
                return start_24, duration_minutes, infer_day_part(start_24)

        return None, duration_minutes, day_part

    @staticmethod
    def _to_24h(hour: int, meridian: Optional[str], context_day_part: Optional[str]) -> int:
        """Converts a 1-12 or 0-23 hour into 24-hour format using meridian or day-part context."""
        if hour >= 13:
            return hour % 24
        if meridian == "am":
            return 0 if hour == 12 else hour
        if meridian == "pm":
            return 12 if hour == 12 else hour + 12

        # No explicit am/pm: use context_day_part or sports turf heuristic (6-11 usually PM if evening/default, unless morning)
        if context_day_part == DayPart.MORNING.value:
            return hour if hour <= 11 else 0
        if context_day_part == DayPart.AFTERNOON.value:
            return hour if hour == 12 else (hour + 12 if hour < 6 else hour)
        if context_day_part == DayPart.FLOODLIGHT.value:
            if 1 <= hour <= 3:
                return hour  # 1 AM - 3 AM late night floodlight
            return hour + 12 if hour < 12 else hour

        # Default turf heuristic: 6-11 without AM/PM defaults to evening prime time (18:00-23:00)
        if 6 <= hour <= 11:
            return hour + 12
        if 1 <= hour <= 5:
            return hour + 12
        return hour

    @staticmethod
    def _detect_faq_topic(text_lower: str) -> Optional[str]:
        """Checks if the user is asking a venue FAQ / policy question."""
        if any(w in text_lower for w in ("stud", "studs", "shoe", "shoes", "boot", "boots", "metal", "footwear")):
            return "studs"
        if any(w in text_lower for w in ("rain", "barish", "baarish", "weather", "wet", "washout", "drizzle")):
            return "rain"
        if any(w in text_lower for w in ("parking", "park", "car", "bike", "vehicle")):
            return "parking"
        if any(w in text_lower for w in ("water", "washroom", "changing room", "shower", "toilet", "amenities", "rules", "rule")):
            return "amenities"
        return None

    def parse_message(
        self,
        text: str,
        session: Optional[BookingSessionState] = None,
        reference_date: Optional[dt_date] = None,
    ) -> OmniExtractedParams:
        """Deterministically extracts all booking parameters from natural language text in <2ms."""
        ref_date = reference_date or datetime.now(timezone.utc).date()
        clean = text.strip()
        text_lower = clean.lower()

        # 1. Check for modification / pivot keywords
        is_mod = any(
            kw in text_lower
            for kw in ("actually", "instead", "change", "make it", "shift", "modify", "switch", "nahi", "badal")
        )

        # 2. Extract Ground, Date, Time, Duration
        ground_id = self._extract_ground(text_lower)
        date_str = self._extract_date(text_lower, ref_date)
        existing_dp = session.day_part if session else None
        start_time, duration_mins, day_part = self._extract_time_and_duration(text_lower, existing_dp)

        # 3. Check FAQ
        faq_topic = self._detect_faq_topic(text_lower)
        has_booking_entities = any(x is not None for x in (ground_id, date_str, start_time, duration_mins, day_part))

        if faq_topic and not has_booking_entities:
            return OmniExtractedParams(
                intent_type="FAQ_QUERY",
                faq_topic=faq_topic,
                confidence=0.98,
            )

        # 4. Check explicit cancel/release hold command
        if re.search(r"\b(cancel|stop|abort|release|quit|exit|band\s*karo|nahi\s*chahiye)\b", text_lower) and not has_booking_entities:
            return OmniExtractedParams(
                intent_type="CANCEL_HOLD",
                confidence=0.95,
            )

        return OmniExtractedParams(
            intent_type="BOOKING_UPDATE",
            ground_id=ground_id,
            date=date_str,
            day_part=day_part,
            start_time=start_time,
            duration_minutes=duration_mins,
            faq_topic=faq_topic,
            is_modification=is_mod,
            confidence=0.96,
        )

    async def parse_message_async(
        self,
        text: str,
        session: Optional[BookingSessionState] = None,
        reference_date: Optional[dt_date] = None,
    ) -> OmniExtractedParams:
        """Async wrapper that runs fast deterministic extraction first and optionally augments via Gemini Flash."""
        det_result = self.parse_message(text, session=session, reference_date=reference_date)
        # If deterministic parser already extracted concrete entities or FAQ, return immediately (<2ms)
        if (
            det_result.intent_type != "BOOKING_UPDATE"
            or det_result.ground_id
            or det_result.date
            or det_result.start_time
            or det_result.day_part
            or det_result.duration_minutes
            or not self.client
        ):
            return det_result

        # Optional Gemini LLM fallback for highly idiomatic / complex vernacular sentences
        ref_date = reference_date or datetime.now(timezone.utc).date()
        try:
            prompt = (
                f"Reference Date (Today): {ref_date.isoformat()}\n"
                f"Current Session State: {session.model_dump_json() if session else '{}'}\n"
                f"<user_message>{text}</user_message>\n\n"
                "Extract booking parameters into JSON matching OmniExtractedParams schema: "
                "ground_id (MCGA_5S, MCGB_5S, FULL_7S, MCGC_CRICKET or null), "
                "date (YYYY-MM-DD or null), day_part (MORNING, AFTERNOON, FLOODLIGHT or null), "
                "start_time (HH:MM 24hr or null), duration_minutes (int or null), "
                "intent_type (BOOKING_UPDATE, FAQ_QUERY, CANCEL_HOLD)."
            )
            model_name = getattr(settings, "GEMINI_MODEL", "gemini-flash-latest")
            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.0,
                ),
            )
            raw = json.loads(response.text)
            return OmniExtractedParams(**raw)
        except Exception as exc:
            logger.warning("Gemini fallback failed, using deterministic result: %s", exc)
            return det_result
