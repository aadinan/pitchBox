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

from backend.app.services.ground_registry import ground_registry, GroundConfig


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


class DynamicGroundCatalog(dict):
    """Dynamic catalog backed by GroundRegistry singleton."""

    def __getitem__(self, key: str) -> Dict[str, Any]:
        g = ground_registry.get_ground(key)
        if g:
            return g.to_whatsapp_catalog_entry()
        if super().__contains__(key):
            return super().__getitem__(key)
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        g = ground_registry.get_ground(key)
        if g:
            return g.to_whatsapp_catalog_entry()
        return super().get(key, default)

    def __contains__(self, key: object) -> bool:
        if isinstance(key, str) and ground_registry.get_ground(key):
            return True
        return super().__contains__(key)

    def values(self):
        return [g.to_whatsapp_catalog_entry() for g in ground_registry.get_active_grounds()]

    def items(self):
        return [(g.code, g.to_whatsapp_catalog_entry()) for g in ground_registry.get_active_grounds()]

    def keys(self):
        return [g.code for g in ground_registry.get_active_grounds()]

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(ground_registry.get_active_grounds())


GROUND_CATALOG: Dict[str, Dict[str, Any]] = DynamicGroundCatalog()


class BookingSessionState(BaseModel):
    """Persistent or In-Memory Omni-Step WhatsApp Conversation Session."""
    customer_phone: str
    customer_name: Optional[str] = None
    customer_id: str = "cust_demo_001"
    is_demo: bool = True
    turf_id: Optional[uuid.UUID] = None
    ground_id: Optional[str] = None
    date: Optional[str] = None              # YYYY-MM-DD
    day_part: Optional[str] = None          # MORNING, AFTERNOON, FLOODLIGHT
    start_time: Optional[str] = None        # HH:MM (24-hr)
    duration_minutes: int = 60
    standard_rate: Optional[float] = None
    prime_rate: Optional[float] = None
    advance_per_hour: float = 100.0
    cashfree_vendor_id: Optional[str] = None
    held_slot_ids: List[str] = Field(default_factory=list)
    total_amount: float = 0.0
    advance_amount: float = 0.0
    balance_due: float = 0.0
    current_step: str = FunnelStep.GREETING.value
    hold_expires_at: Optional[datetime] = None
    booking_ref: Optional[str] = None
    venue_name: str = "GreenPlay Arena"
    pending_txn_ref: Optional[str] = None
    pending_paid_full: bool = False
    cashfree_link_id: Optional[str] = None
    cashfree_cf_link_id: Optional[int] = None
    cashfree_link_url: Optional[str] = None

    def recalculate_pricing(self) -> None:
        """Calculates Total Ground Fee, Linear ₹100/hr Advance, and Balance Due.

        Uses venue-level standard_rate / prime_rate overrides when set on session
        (non-demo venues), falling back to GROUND_CATALOG defaults when None.
        """
        if not self.ground_id or self.ground_id not in GROUND_CATALOG:
            self.total_amount = 0.0
            self.advance_amount = 0.0
            self.balance_due = 0.0
            return

        cat_entry = GROUND_CATALOG[self.ground_id]
        is_prime = True
        if self.start_time:
            try:
                sh = int(self.start_time.split(":")[0])
                is_prime = (sh >= 18 or sh < 6)
            except Exception:
                is_prime = True
        elif self.day_part and self.day_part.upper() in (DayPart.MORNING.value, DayPart.AFTERNOON.value):
            is_prime = False

        if is_prime and self.prime_rate is not None:
            hourly_rate = float(self.prime_rate)
        elif (not is_prime) and self.standard_rate is not None:
            hourly_rate = float(self.standard_rate)
        else:
            hourly_rate = cat_entry.get("prime_rate" if is_prime else "day_rate", cat_entry.get("hourly_rate", 1000.0))

        hours = max(1.0, self.duration_minutes / 60.0)
        advance_units = max(1, math.ceil(self.duration_minutes / 60.0))
        adv_rate = float(self.advance_per_hour if self.advance_per_hour is not None else 100.0)

        self.total_amount = round(hourly_rate * hours, 2)
        self.advance_amount = round(adv_rate * advance_units, 2)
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
        # key: (effective_date_str, hour_str_HH:MM, physical_unit) -> dict(status, owner_phone, expires_at, lock_id)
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
    def _expand_dated_hours(date_str: str, start_time_24: str, duration_minutes: int) -> List[Tuple[str, str]]:
        """Expands start_time and duration into (effective_date_str, hour_str_HH:00) tuples with date rollover.
        For example, starting at 23:00 for 120m on '2026-12-04' yields:
        [('2026-12-04', '23:00'), ('2026-12-05', '00:00')]
        """
        try:
            base_dt = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
        except Exception:
            base_dt = dt_date.today()
        h, m = map(int, start_time_24.split(":"))
        num_hours = max(1, math.ceil(duration_minutes / 60.0))
        dated_buckets: List[Tuple[str, str]] = []
        for i in range(num_hours):
            total_h = h + i
            day_offset = total_h // 24
            eff_h = total_h % 24
            eff_date = (base_dt + timedelta(days=day_offset)).isoformat()
            dated_buckets.append((eff_date, f"{eff_h:02d}:00"))
        return dated_buckets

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
        dated_buckets = self._expand_dated_hours(date_str, start_time_24, duration_minutes)
        for eff_date, hr in dated_buckets:
            for unit in units:
                lock = self._locks.get((eff_date, hr, unit))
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
        dated_buckets = self._expand_dated_hours(date_str, start_time_24, duration_minutes)
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=hold_minutes)
        held_ids: List[str] = []

        for eff_date, hr in dated_buckets:
            for unit in units:
                lock_id = f"{eff_date}_{hr}_{unit}"
                self._locks[(eff_date, hr, unit)] = {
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

    def confirm_customer_holds(self, customer_phone: str, booking_ref: Optional[str] = None) -> List[str]:
        """Transitions all HELD locks for customer_phone to BOOKED and attaches booking_ref."""
        self._purge_expired()
        confirmed = []
        for k, v in self._locks.items():
            if v.get("owner_phone") == customer_phone and v.get("status") == "HELD":
                v["status"] = "BOOKED"
                v["expires_at"] = None
                if booking_ref:
                    v["booking_ref"] = booking_ref
                confirmed.append(v["lock_id"])
        return confirmed

    def register_external_lock(
        self,
        date_str: str,
        start_time_24: str,
        duration_minutes: int,
        physical_unit: str,
        status: str = "BOOKED",
        booking_ref: Optional[str] = None,
    ) -> None:
        """Registers a slot lock from PostgreSQL turf_slots or CRM so it is respected by WhatsApp."""
        dated_buckets = self._expand_dated_hours(date_str, start_time_24, duration_minutes)
        for eff_date, hr in dated_buckets:
            self._locks[(eff_date, hr, physical_unit)] = {
                "status": status,
                "owner_phone": "CRM_OR_DB",
                "expires_at": None,
                "lock_id": f"EXT_{eff_date}_{hr}_{physical_unit}",
                "booking_ref": booking_ref,
            }

    def release_lock_by_ref(self, booking_ref: str) -> int:
        """Releases all locks matching the given booking_ref."""
        if not booking_ref:
            return 0
        to_delete = [
            k for k, v in self._locks.items()
            if v.get("booking_ref") == booking_ref
        ]
        for k in to_delete:
            del self._locks[k]
        return len(to_delete)

    def list_available_slots(
        self,
        ground_id: str,
        date_str: str,
        day_part: str,
        duration_minutes: int = 60,
        exclude_phone: Optional[str] = None,
        advance_per_hour: float = 100.0,
    ) -> List[Dict[str, str]]:
        """Returns up to 10 open kickoff slots for the requested ground, date, and day_part,
        offering 1-hr and 2-hr package options."""
        self._purge_expired()
        ground = GROUND_CATALOG.get(ground_id, GROUND_CATALOG[GroundId.FULL_7S.value])
        rate = int(ground["hourly_rate"])
        adv_int = int(round(advance_per_hour))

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
                        "description": f"₹{rate} • ₹{adv_int} Adv • {ground['short_title']}"[:72],
                    })
                    if len(open_slots) >= 10:
                        break
                    # Check if 2-hour package is also available from this kickoff time
                    if self.is_available(ground_id, date_str, hr, 120, exclude_phone=exclude_phone):
                        open_slots.append({
                            "slot_time": f"{hr}_120",
                            "title": f"{format_12hr(hr)} (2 hrs)"[:24],
                            "full_window": f"{format_12hr(hr)} - {format_12hr(compute_end_time_24hr(hr, 120))}",
                            "description": f"₹{rate * 2} • ₹{adv_int * 2} Adv • {ground['short_title']}"[:72],
                        })
            else:
                # Specific multi-hour package requested (e.g. 120 mins)
                if self.is_available(ground_id, date_str, hr, duration_minutes, exclude_phone=exclude_phone):
                    hours_int = max(1, duration_minutes // 60)
                    adv_calc = adv_int * hours_int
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
        advance_per_hour: float = 100.0,
    ) -> dict:
        """Step 1: Ground & Sport Selection Interactive List (4 configurations)."""
        adv_int = int(round(advance_per_hour))
        body_text = preface_text or (
            f"👋 Welcome to 🏟️ {venue_name}!\n"
            f"⚡ Lock any pitch instantly with a ₹{adv_int}/hr advance.\n"
            f"Select your pitch below:"
        )
        active_grounds = ground_registry.get_active_grounds()
        rows = []
        for g in active_grounds[:10]:
            sport_emoji = "⚽" if "foot" in g.sport_type.lower() else ("🏏" if "crick" in g.sport_type.lower() else "🏟️")
            rows.append({
                "id": f"ground_{g.code}",
                "title": f"{sport_emoji} {g.format_label}"[:24],
                "description": f"₹{int(g.prime_rate)}/hr • {g.format_label} • ₹{adv_int}/hr Adv"[:72],
            })

        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "body": {"text": body_text[:1024]},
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
        """Step 2: Date Selection 3-Button Quick Reply ([Today] [Tomorrow] [Pick Date])."""
        base_date = today_date or datetime.now(timezone.utc).date()
        tmrw_date = base_date + timedelta(days=1)
        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["title"] if ground_info else "Selected Pitch"
        adv_int = int(round(getattr(session, "advance_per_hour", 100.0) or 100.0))

        body = (
            f"✅ *Pitch:* {ground_title}\n"
            f"💰 *Price:* ₹{int(ground_info['hourly_rate'])}/hr (₹{adv_int}/hr Advance)\n\n"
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
        """Step 2b: 10-Day Date Picker Interactive List when user taps 'Pick Date' (Meta 10-row limit)."""
        base_date = today_date or datetime.now(timezone.utc).date()
        ground_info = GROUND_CATALOG.get(session.ground_id or GroundId.FULL_7S.value)
        ground_title = ground_info["short_title"] if ground_info else "Pitch"
        rate = int(ground_info["hourly_rate"]) if ground_info else 1400

        rows = []
        for offset in range(10):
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
                    "sections": [{"title": "Next 10 Days", "rows": rows}],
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
            f"• 🌙 *Floodlight:* 6 PM – 3 AM"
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

        adv_int = int(round(getattr(session, "advance_per_hour", 100.0) or 100.0))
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
                        f"with *₹{adv_int}/hr advance*:"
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
            f"💡 _You can also reply 'make it 9pm' or 'change to 5s Pitch A' to adjust instantly._\n\n"
            f"By paying, you agree to our Terms, Privacy & Cancellation Policy\n"
            f"(https://boxmypitch.in/terms), (https://boxmypitch.in/privacy), (https://boxmypitch.in/refund-policy)"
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
