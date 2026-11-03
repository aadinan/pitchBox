"""PitchBox WhatsApp 6-Step Interactive Deck Builder & Session State Machine.

Implements:
1. Omni-Step Session Schema (`BookingSessionState`)
2. 4-Pitch Linked Inventory Engine (`MCGA_5S`, `MCGB_5S`, `FULL_7S`, `MCGC_CRICKET`)
3. 6-Step Guided Interactive Payload Builders strictly adhering to Meta Cloud API limits:
   - List messages: max 10 rows per section, 24-char row title cap, 72-char row description cap.
   - Reply button messages: max 3 buttons, 20-char button title cap.
4. Linear ₹100/hr Micro-Advance & Balance Due Math.
"""
import uuid
import math
from datetime import datetime, timezone, timedelta, date as dt_date
from enum import Enum
from typing import Dict, List, Optional, Any, Tuple
from pydantic import BaseModel, Field


class GroundId(str, Enum):
    """Canonical Ground & Pitch Configurations."""
    MCGA_5S = "MCGA_5S"
    MCGB_5S = "MCGB_5S"
    FULL_7S = "FULL_7S"
    MCGC_CRICKET = "MCGC_CRICKET"


class DayPart(str, Enum):
    """Canonical Day-Part Time Windows."""
    MORNING = "MORNING"        # 06:00 - 12:00
    AFTERNOON = "AFTERNOON"    # 12:00 - 18:00
    FLOODLIGHT = "FLOODLIGHT"  # 18:00 - 06:00 (Cross-midnight)


class FunnelStep(str, Enum):
    """Canonical 6-Step Hybrid Funnel States."""
    GREETING = "GREETING"
    GROUND_SELECT = "GROUND_SELECT"
    DATE_SELECT = "DATE_SELECT"
    TIME_SELECT = "TIME_SELECT"
    SLOT_SELECT = "SLOT_SELECT"
    PREVIEW_HELD = "PREVIEW_HELD"
    PAID = "PAID"


GROUND_CATALOG: Dict[str, Dict[str, Any]] = {
    GroundId.MCGA_5S.value: {
        "id": GroundId.MCGA_5S.value,
        "title": "⚽ 5s Football - Pitch A",
        "short_title": "5s Pitch A (MCGA)",
        "sport": "football",
        "hourly_rate": 800.0,
        "physical_units": ["MCGA"],
        "description": "₹800/hr • FIFA Pro Turf • ₹100/hr Advance",
    },
    GroundId.MCGB_5S.value: {
        "id": GroundId.MCGB_5S.value,
        "title": "⚽ 5s Football - Pitch B",
        "short_title": "5s Pitch B (MCGB)",
        "sport": "football",
        "hourly_rate": 800.0,
        "physical_units": ["MCGB"],
        "description": "₹800/hr • FIFA Pro Turf • ₹100/hr Advance",
    },
    GroundId.FULL_7S.value: {
        "id": GroundId.FULL_7S.value,
        "title": "🏟️ 7s/9s Full Ground",
        "short_title": "7s/9s Full (MCGA+B)",
        "sport": "football",
        "hourly_rate": 1400.0,
        "physical_units": ["MCGA", "MCGB"],
        "description": "₹1,400/hr • Combines Pitch A+B • ₹100/hr Adv",
    },
    GroundId.MCGC_CRICKET.value: {
        "id": GroundId.MCGC_CRICKET.value,
        "title": "🏏 Box Cricket Arena",
        "short_title": "Box Cricket (MCGC)",
        "sport": "cricket",
        "hourly_rate": 1000.0,
        "physical_units": ["MCGC"],
        "description": "₹1,000/hr • High-Net Box Arena • ₹100/hr Adv",
    },
}


class BookingSessionState(BaseModel):
    """Persistent or In-Memory Omni-Step WhatsApp Conversation Session."""
    customer_phone: str
    ground_id: Optional[str] = None
    date: Optional[str] = None              # YYYY-MM-DD
    day_part: Optional[str] = None          # MORNING, AFTERNOON, FLOODLIGHT
    start_time: Optional[str] = None        # HH:MM (24-hr)
    duration_minutes: int = 60
    held_slot_ids: List[str] = Field(default_factory=list)
    total_amount: float = 0.0
    advance_amount: float = 0.0
    balance_due: float = 0.0
    current_step: str = FunnelStep.GREETING.value
    hold_expires_at: Optional[datetime] = None
    booking_ref: Optional[str] = None
    venue_name: str = "GreenPlay Arena"

    def recalculate_pricing(self) -> None:
        """Calculates Total Ground Fee, Linear ₹100/hr Advance, and Balance Due."""
        if not self.ground_id or self.ground_id not in GROUND_CATALOG:
            self.total_amount = 0.0
            self.advance_amount = 0.0
            self.balance_due = 0.0
            return

        hourly_rate = GROUND_CATALOG[self.ground_id]["hourly_rate"]
        hours = max(1.0, self.duration_minutes / 60.0)
        advance_units = max(1, math.ceil(self.duration_minutes / 60.0))

        self.total_amount = round(hourly_rate * hours, 2)
        self.advance_amount = round(100.0 * advance_units, 2)
        self.balance_due = max(0.0, round(self.total_amount - self.advance_amount, 2))

    def missing_step(self) -> FunnelStep:
        """Determines the earliest incomplete step in the funnel for Fast-Forwarding."""
        if not self.ground_id:
            return FunnelStep.GROUND_SELECT
        if not self.date:
            return FunnelStep.DATE_SELECT
        if not self.start_time and not self.day_part:
            return FunnelStep.TIME_SELECT
        if not self.start_time:
            return FunnelStep.SLOT_SELECT
        if self.current_step == FunnelStep.PAID.value:
            return FunnelStep.PAID
        return FunnelStep.PREVIEW_HELD


def format_12hr(time_24: str) -> str:
    """Converts '20:00' -> '08:00 PM', '01:00' -> '01:00 AM'."""
    try:
        parts = time_24.strip().split(":")
        h = int(parts[0]) % 24
        m = int(parts[1]) if len(parts) > 1 else 0
        period = "AM" if h < 12 else "PM"
        h12 = h % 12
        if h12 == 0:
            h12 = 12
        return f"{h12:02d}:{m:02d} {period}"
    except Exception:
        return time_24


def compute_end_time_24hr(start_time_24: str, duration_minutes: int) -> str:
    """Computes end time in HH:MM (24hr), supporting cross-midnight."""
    try:
        h, m = map(int, start_time_24.strip().split(":"))
        total_mins = (h * 60 + m + duration_minutes) % (24 * 60)
        end_h = total_mins // 60
        end_m = total_mins % 60
        return f"{end_h:02d}:{end_m:02d}"
    except Exception:
        return start_time_24


def infer_day_part(start_time_24: str) -> str:
    """Maps a 24-hr HH:MM string to MORNING, AFTERNOON, or FLOODLIGHT."""
    try:
        hour = int(start_time_24.split(":")[0])
        if 6 <= hour < 12:
            return DayPart.MORNING.value
        elif 12 <= hour < 18:
            return DayPart.AFTERNOON.value
        else:
            return DayPart.FLOODLIGHT.value
    except Exception:
        return DayPart.FLOODLIGHT.value


class LinkedInventoryManager:
    """In-memory + DB-compatible Linked Ground Inventory Manager.

    Enforces the Linked Ground Invariant:
    - FULL_7S requires BOTH physical units ['MCGA', 'MCGB'] to be free.
    - Locking FULL_7S locks both 'MCGA' and 'MCGB'.
    - Locking MCGA_5S locks 'MCGA', which blocks FULL_7S but leaves MCGB_5S open.
    """

    def __init__(self) -> None:
        # key: (date_str, hour_str_HH:MM, physical_unit) -> dict(status, owner_phone, expires_at, lock_id)
        self._locks: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    def _purge_expired(self) -> None:
        now = datetime.now(timezone.utc)
        expired_keys = [
            k for k, v in self._locks.items()
            if v.get("status") == "HELD" and v.get("expires_at") and v["expires_at"] < now
        ]
        for k in expired_keys:
            del self._locks[k]

    @staticmethod
    def _expand_hours(start_time_24: str, duration_minutes: int) -> List[str]:
        """Expands start_time and duration into hourly bucket keys."""
        h, m = map(int, start_time_24.split(":"))
        num_hours = max(1, math.ceil(duration_minutes / 60.0))
        buckets = []
        for i in range(num_hours):
            cur_h = (h + i) % 24
            buckets.append(f"{cur_h:02d}:00")
        return buckets

    def is_available(
        self,
        ground_id: str,
        date_str: str,
        start_time_24: str,
        duration_minutes: int = 60,
        exclude_phone: Optional[str] = None,
    ) -> bool:
        """Checks if all physical units required by ground_id are free across the duration."""
        self._purge_expired()
        ground = GROUND_CATALOG.get(ground_id)
        if not ground:
            return False
        units = ground["physical_units"]
        hours = self._expand_hours(start_time_24, duration_minutes)
        for hr in hours:
            for unit in units:
                lock = self._locks.get((date_str, hr, unit))
                if lock:
                    if exclude_phone and lock.get("owner_phone") == exclude_phone and lock.get("status") == "HELD":
                        continue
                    return False
        return True

    def acquire_hold(
        self,
        ground_id: str,
        date_str: str,
        start_time_24: str,
        duration_minutes: int,
        customer_phone: str,
        hold_minutes: int = 5,
    ) -> Tuple[bool, List[str], Optional[datetime]]:
        """Atomically acquires a 5-minute hold across all required physical units."""
        self._purge_expired()
        if not self.is_available(ground_id, date_str, start_time_24, duration_minutes, exclude_phone=customer_phone):
            return False, [], None

        # First release any previous HELD locks owned by this customer
        self.release_customer_holds(customer_phone)

        ground = GROUND_CATALOG[ground_id]
        units = ground["physical_units"]
        hours = self._expand_hours(start_time_24, duration_minutes)
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=hold_minutes)
        held_ids: List[str] = []

        for hr in hours:
            for unit in units:
                lock_id = f"{date_str}_{hr}_{unit}"
                self._locks[(date_str, hr, unit)] = {
                    "status": "HELD",
                    "owner_phone": customer_phone,
                    "expires_at": expires_at,
                    "lock_id": lock_id,
                    "ground_id": ground_id,
                }
                held_ids.append(lock_id)

        return True, held_ids, expires_at

    def release_customer_holds(self, customer_phone: str) -> int:
        """Releases all active HELD locks owned by customer_phone."""
        to_delete = [
            k for k, v in self._locks.items()
            if v.get("owner_phone") == customer_phone and v.get("status") == "HELD"
        ]
        for k in to_delete:
            del self._locks[k]
        return len(to_delete)

    def confirm_customer_holds(self, customer_phone: str) -> List[str]:
        """Transitions all HELD locks for customer_phone to BOOKED."""
        self._purge_expired()
        confirmed = []
        for k, v in self._locks.items():
            if v.get("owner_phone") == customer_phone and v.get("status") == "HELD":
                v["status"] = "BOOKED"
                v["expires_at"] = None
                confirmed.append(v["lock_id"])
        return confirmed

    def list_available_slots(
        self,
        ground_id: str,
        date_str: str,
        day_part: str,
        duration_minutes: int = 60,
        exclude_phone: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """Returns up to 10 open kickoff slots for the requested ground, date, and day_part,
        offering 1-hr and 2-hr package options."""
        self._purge_expired()
        ground = GROUND_CATALOG.get(ground_id, GROUND_CATALOG[GroundId.FULL_7S.value])
        rate = int(ground["hourly_rate"])

        if day_part == DayPart.MORNING.value:
            candidate_hours = [f"{h:02d}:00" for h in range(6, 12)]
        elif day_part == DayPart.AFTERNOON.value:
            candidate_hours = [f"{h:02d}:00" for h in range(12, 18)]
        else:
            # FLOODLIGHT: 18:00 to 23:00 + 00:00 to 02:00
            candidate_hours = [f"{h:02d}:00" for h in range(18, 24)] + ["00:00", "01:00", "02:00"]

        open_slots: List[Dict[str, str]] = []
        for hr in candidate_hours:
            if len(open_slots) >= 10:
                break
            if duration_minutes <= 60:
                # 1-hour package
                if self.is_available(ground_id, date_str, hr, 60, exclude_phone=exclude_phone):
                    open_slots.append({
                        "slot_time": f"{hr}_60",
                        "title": f"{format_12hr(hr)} (1 hr)"[:24],
                        "full_window": f"{format_12hr(hr)} - {format_12hr(compute_end_time_24hr(hr, 60))}",
                        "description": f"₹{rate} • ₹100 Adv • {ground['short_title']}"[:72],
                    })
                    if len(open_slots) >= 10:
                        break
                    # Check if 2-hour package is also available from this kickoff time
                    if self.is_available(ground_id, date_str, hr, 120, exclude_phone=exclude_phone):
                        open_slots.append({
                            "slot_time": f"{hr}_120",
                            "title": f"{format_12hr(hr)} (2 hrs)"[:24],
                            "full_window": f"{format_12hr(hr)} - {format_12hr(compute_end_time_24hr(hr, 120))}",
                            "description": f"₹{rate * 2} • ₹200 Adv • {ground['short_title']}"[:72],
                        })
            else:
                # Specific multi-hour package requested (e.g. 120 mins)
                if self.is_available(ground_id, date_str, hr, duration_minutes, exclude_phone=exclude_phone):
                    hours_int = max(1, duration_minutes // 60)
                    adv_calc = 100 * hours_int
                    tot_calc = rate * hours_int
                    open_slots.append({
                        "slot_time": f"{hr}_{duration_minutes}",
                        "title": f"{format_12hr(hr)} ({hours_int} hrs)"[:24],
                        "full_window": f"{format_12hr(hr)} - {format_12hr(compute_end_time_24hr(hr, duration_minutes))}",
                        "description": f"₹{tot_calc} • ₹{adv_calc} Adv • {ground['short_title']}"[:72],
                    })
        return open_slots[:10]


class WhatsAppDeckBuilder:
    """Builds strict Meta Cloud API Interactive Payloads for the 6-Step Funnel."""

    @staticmethod
    def build_step1_ground_list(
        recipient_phone: str,
        venue_name: str = "GreenPlay Arena",
        preface_text: Optional[str] = None,
    ) -> dict:
        """Step 1: Ground & Sport Selection Interactive List (4 configurations)."""
        body_text = preface_text or (
            f"👋 *Welcome to {venue_name}!*\n"
            f"⚡ Lock any pitch instantly with a *₹100/hr micro-advance*.\n\n"
            f"Select your pitch below, or simply type/voice your plan (e.g. *'Tomorrow 8 PM 7s full ground'*):"
        )
        rows = []
        for gid in [
            GroundId.MCGA_5S.value,
            GroundId.MCGB_5S.value,
            GroundId.FULL_7S.value,
            GroundId.MCGC_CRICKET.value,
        ]:
            info = GROUND_CATALOG[gid]
            rows.append({
                "id": f"ground_{gid}",
                "title": info["title"][:24],
                "description": info["description"][:72],
            })

        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "header": {"type": "text", "text": f"🏟️ {venue_name}"[:60]},
                "body": {"text": body_text[:1024]},
                "footer": {"text": "Type or send a voice note anytime to skip steps"},
                "action": {
                    "button": "Select Ground",
                    "sections": [
                        {
                            "title": "Available Pitches",
                            "rows": rows,
                        }
                    ],
                },
            },
        }

    @staticmethod
    def build_step2_date_buttons(
        recipient_phone: str,
        session: BookingSessionState,
        today_date: Optional[dt_date] = None,
    ) -> dict:
        """Step 2: Date Selection 3-Button Quick Reply ([Today] [Tomorrow] [Next 7 Days])."""
        base_date = today_date or datetime.now(timezone.utc).date()
        tmrw_date = base_date + timedelta(days=1)
        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["title"] if ground_info else "Selected Pitch"

        body = (
            f"✅ *Pitch:* {ground_title}\n"
            f"💰 *Tariff:* ₹{int(ground_info['hourly_rate'])}/hr (₹100/hr Advance)\n\n"
            f"📅 *Which day are you playing?*\n\n"
            f"💡 _Or simply type any date and time (e.g. 'Wednesday 8pm to 10pm' or '5 Nov 9pm')._"
        )
        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body},
                "action": {
                    "buttons": [
                        {
                            "type": "reply",
                            "reply": {
                                "id": f"date_{base_date.isoformat()}",
                                "title": f"📅 Today ({base_date.strftime('%d %b')})"[:20],
                            },
                        },
                        {
                            "type": "reply",
                            "reply": {
                                "id": f"date_{tmrw_date.isoformat()}",
                                "title": f"📅 Tmrw ({tmrw_date.strftime('%d %b')})"[:20],
                            },
                        },
                        {
                            "type": "reply",
                            "reply": {
                                "id": "date_PICK_LIST",
                                "title": "🗓️ Pick Date",
                            },
                        },
                    ]
                },
            },
        }

    @staticmethod
    def build_step2_extended_date_list(
        recipient_phone: str,
        session: BookingSessionState,
        today_date: Optional[dt_date] = None,
    ) -> dict:
        """Step 2b: 7-Day Date Picker Interactive List when user taps 'Pick Date'."""
        base_date = today_date or datetime.now(timezone.utc).date()
        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["short_title"] if ground_info else "Pitch"
        rate = int(ground_info["hourly_rate"]) if ground_info else 1400

        rows = []
        for offset in range(7):
            d = base_date + timedelta(days=offset)
            title = d.strftime("%a, %d %b")
            label = "Today" if offset == 0 else ("Tomorrow" if offset == 1 else d.strftime("%A"))
            rows.append({
                "id": f"date_{d.isoformat()}",
                "title": title[:24],
                "description": f"{label} • Open slots at ₹{rate}/hr"[:72],
            })

        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "header": {"type": "text", "text": "Select Date from Calendar"[:60]},
                "body": {"text": f"Select your match date for *{ground_title}*:"},
                "action": {
                    "button": "Select Date",
                    "sections": [{"title": "Next 7 Days", "rows": rows}],
                },
            },
        }

    @staticmethod
    def build_step3_daypart_buttons(
        recipient_phone: str,
        session: BookingSessionState,
    ) -> dict:
        """Step 3: Time Window (Day-Part) 3-Button Deck."""
        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["short_title"] if ground_info else "Pitch"
        body = (
            f"🏟️ *Pitch:* {ground_title}\n"
            f"📅 *Date:* {session.date}\n\n"
            f"⏰ *Select your preferred kickoff session:*\n"
            f"• 🌅 *Morning:* 6 AM – 12 PM\n"
            f"• ☀️ *Afternoon:* 12 PM – 6 PM\n"
            f"• 🌙 *Floodlight:* 6 PM – 3 AM\n\n"
            f"_(Or type an exact time like '8pm to 10pm')_"
        )
        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body},
                "action": {
                    "buttons": [
                        {"type": "reply", "reply": {"id": f"daypart_{DayPart.MORNING.value}", "title": "🌅 Morning"}},
                        {"type": "reply", "reply": {"id": f"daypart_{DayPart.AFTERNOON.value}", "title": "☀️ Afternoon"}},
                        {"type": "reply", "reply": {"id": f"daypart_{DayPart.FLOODLIGHT.value}", "title": "🌙 Floodlight"}},
                    ]
                },
            },
        }

    @staticmethod
    def build_step4_slot_list(
        recipient_phone: str,
        session: BookingSessionState,
        open_slots: List[Dict[str, str]],
    ) -> dict:
        """Step 4: Vacant Kickoff Slot Picker (Strictly <= 10 rows, 24-char title cap)."""
        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["short_title"] if ground_info else "Pitch"
        rows = [
            {
                "id": f"time_{s['slot_time']}",
                "title": s["title"][:24],
                "description": s["description"][:72],
            }
            for s in open_slots[:10]
        ]

        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "header": {"type": "text", "text": f"⏰ {ground_title} — {session.date}"[:60]},
                "body": {
                    "text": (
                        f"Select an available kickoff slot below to place a 5-minute lock "
                        f"with *₹100/hr advance*:"
                    )
                },
                "action": {
                    "button": "Pick Kickoff Time",
                    "sections": [
                        {
                            "title": f"{session.day_part or 'Available'} Slots"[:24],
                            "rows": rows,
                        }
                    ],
                },
            },
        }

    @staticmethod
    def build_step5_preview_and_payment_deck(
        recipient_phone: str,
        session: BookingSessionState,
        notice_banner: Optional[str] = None,
    ) -> dict:
        """Step 5: Booking Preview Card + 3-Button Payment Deck.

        Buttons:
        - [💳 Pay ₹{advance} Advance]
        - [💰 Pay Full ₹{total}]
        - [🔄 Change / Cancel]
        """
        session.recalculate_pricing()
        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["title"] if ground_info else session.ground_id
        start_12 = format_12hr(session.start_time or "20:00")
        end_24 = compute_end_time_24hr(session.start_time or "20:00", session.duration_minutes)
        end_12 = format_12hr(end_24)
        hrs = session.duration_minutes / 60.0
        hrs_str = f"{int(hrs)} hr" if hrs.is_integer() else f"{hrs:.1f} hrs"

        adv_int = int(session.advance_amount)
        tot_int = int(session.total_amount)
        bal_int = int(session.balance_due)

        header_prefix = f"{notice_banner}\n\n" if notice_banner else ""
        body = (
            f"{header_prefix}"
            f"🔒 *SLOT HELD FOR 5 MINUTES*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🏟️ *Ground:* {ground_title}\n"
            f"📅 *Date:* {session.date}\n"
            f"⏰ *Time:* {start_12} – {end_12} ({hrs_str})\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💵 *Total Ground Fee:* ₹{tot_int:,}\n"
            f"⚡ *Advance to Lock:* *₹{adv_int:,}*\n"
            f"🏟️ *Balance at Turf:* ₹{bal_int:,}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💡 _You can also reply 'make it 9pm' or 'change to 5s Pitch A' to adjust instantly._"
        )

        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body[:1024]},
                "action": {
                    "buttons": [
                        {
                            "type": "reply",
                            "reply": {
                                "id": f"pay_adv_{session.ground_id}_{session.date}_{session.start_time}",
                                "title": f"💳 Pay ₹{adv_int} Advance"[:20],
                            },
                        },
                        {
                            "type": "reply",
                            "reply": {
                                "id": f"pay_full_{session.ground_id}_{session.date}_{session.start_time}",
                                "title": f"💰 Pay Full ₹{tot_int}"[:20],
                            },
                        },
                        {
                            "type": "reply",
                            "reply": {
                                "id": "action_change_cancel",
                                "title": "🔄 Change / Cancel",
                            },
                        },
                    ]
                },
            },
        }

    @staticmethod
    def build_step6_match_ticket(
        recipient_phone: str,
        session: BookingSessionState,
        paid_full: bool = False,
        upi_txn_id: Optional[str] = None,
    ) -> dict:
        """Step 6: Confirmed Match Pass with QR Check-in Reference & Map Pin."""
        session.recalculate_pricing()
        if not session.booking_ref:
            clean_phone = "".join(filter(str.isdigit, session.customer_phone))
            prefix = clean_phone[-2:] if len(clean_phone) >= 2 else "PB"
            session.booking_ref = f"#{prefix}{uuid.uuid4().hex[:4].upper()}"

        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["title"] if ground_info else session.ground_id
        start_12 = format_12hr(session.start_time or "20:00")
        end_12 = format_12hr(compute_end_time_24hr(session.start_time or "20:00", session.duration_minutes))

        paid_amt = int(session.total_amount if paid_full else session.advance_amount)
        bal_amt = 0 if paid_full else int(session.balance_due)
        txn_str = upi_txn_id or f"UPI{uuid.uuid4().hex[:8].upper()}"

        ticket_text = (
            f"🎟️ *MATCH PASS CONFIRMED* — `{session.booking_ref}`\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🏟️ *Venue:* {session.venue_name}\n"
            f"⚽ *Pitch:* {ground_title}\n"
            f"📅 *Date:* {session.date}\n"
            f"⏰ *Kickoff:* {start_12} – {end_12}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"• Total Match Fee: ₹{int(session.total_amount):,}\n"
            f"• Paid Online ({txn_str}): *₹{paid_amt:,}*\n"
            f"• Balance Due at Ground: *₹{bal_amt:,}*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📍 *Google Maps:* https://maps.google.com/?q=GreenPlay+Arena\n"
            f"📲 Show Pass `{session.booking_ref}` to the caretaker at kickoff!"
        )
        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "text",
            "text": {"body": ticket_text},
        }
