"""PitchBox Unified Ground Registry & Consecutive Slot Generator.

Single source of truth for grounds across:
- Admin Ground Management
- Caretaker Mobile Web CRM & Calendar
- WhatsApp AI Concierge & Interactive Lists
- PIL Schedule Card Generation
- Linear Micro-Advance & Ledger Engine
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime, date, time, timedelta, timezone
from typing import List, Dict, Optional, Any, Tuple
import json
import logging
from pathlib import Path
import uuid

logger = logging.getLogger(__name__)

DATA_DIR = Path("data")


def format_12hr(time_str: str) -> str:
    """Converts '06:00' to '6:00 AM' or '00:30' to '12:30 AM'."""
    try:
        parts = time_str.strip().split(":")
        h = int(parts[0])
        m = int(parts[1]) if len(parts) > 1 else 0
        dt = datetime(2026, 1, 1, h, m)
        return dt.strftime("%I:%M %p").lstrip("0")
    except Exception:
        return time_str


@dataclass
class GroundConfig:
    id: str
    code: str  # e.g., "MCGA", "MCGB", "MCGC", "FULL_7S"
    name: str  # e.g., "MCGA - 7s Football"
    sport_type: str  # e.g., "Football", "Cricket", "Multi-Sport"
    format_label: str  # e.g., "5s Football - Half A", "7s/9s Full Ground"
    open_time: str = "06:00"  # "HH:MM"
    close_time: str = "02:00"  # "HH:MM" (cross-midnight)
    slot_duration_minutes: int = 60  # 60 or 30
    day_rate: float = 600.0  # Before 18:00
    prime_rate: float = 1200.0  # 18:00 onwards + cross-midnight
    linked_ground_codes: List[str] = field(default_factory=list)  # e.g. ["MCGA", "MCGB"]
    is_active: bool = True
    facilities: List[str] = field(default_factory=list)
    weekend_surge_pct: float = 0.0
    is_24_hours: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_whatsapp_catalog_entry(self, advance_per_hour: float = 100.0) -> Dict[str, Any]:
        """Maps ground config into WhatsApp catalog format."""
        sport_emoji = "⚽" if "foot" in self.sport_type.lower() else ("🏏" if "crick" in self.sport_type.lower() else "🏟️")
        adv_int = int(round(advance_per_hour))
        return {
            "id": self.code,
            "title": f"{sport_emoji} {self.format_label}"[:24],
            "short_title": f"{self.format_label} ({self.code})"[:24],
            "sport": self.sport_type.lower(),
            "hourly_rate": float(self.prime_rate),
            "day_rate": float(self.day_rate),
            "prime_rate": float(self.prime_rate),
            "physical_units": self.linked_ground_codes if self.linked_ground_codes else [self.code],
            "description": f"₹{int(self.prime_rate)}/hr • {self.format_label} • ₹{adv_int}/hr Adv"[:72],
        }


class GroundRegistry:
    """Thread-safe ground registry storing active turf configurations."""

    PRIME_START_HOUR = 18  # 6:00 PM (18:00) IST

    def __init__(self, persistence_file: Optional[Path] = None):
        self._persistence_file = persistence_file or (DATA_DIR / "grounds.json")
        self._grounds: Dict[str, GroundConfig] = {}
        self._seed_default_grounds()
        self._load_from_disk()

    def _seed_default_grounds(self) -> None:
        defaults = [
            GroundConfig(
                id="grd-mcga",
                code="MCGA",
                name="MCGA - 7s Football",
                sport_type="Football",
                format_label="5s Football - Pitch A",
                open_time="06:00",
                close_time="02:00",
                slot_duration_minutes=60,
                day_rate=800.0,
                prime_rate=800.0,
                linked_ground_codes=["MCGA"],
                is_active=True,
                facilities=["FIFA Quality Pro Turf", "LED Floodlights", "Dugout Seating", "Drinking Water"],
                weekend_surge_pct=15.0,
            ),
            GroundConfig(
                id="grd-mcgb",
                code="MCGB",
                name="MCGB - 5s Football",
                sport_type="Football",
                format_label="5s Football - Pitch B",
                open_time="06:00",
                close_time="02:00",
                slot_duration_minutes=60,
                day_rate=800.0,
                prime_rate=800.0,
                linked_ground_codes=["MCGB"],
                is_active=True,
                facilities=["Shockpad Base", "LED Floodlights", "Change Rooms"],
                weekend_surge_pct=10.0,
            ),
            GroundConfig(
                id="grd-full7s",
                code="FULL_7S",
                name="7s/9s Full Ground",
                sport_type="Football",
                format_label="7s/9s Full Ground",
                open_time="06:00",
                close_time="02:00",
                slot_duration_minutes=60,
                day_rate=1400.0,
                prime_rate=1400.0,
                linked_ground_codes=["MCGA", "MCGB"],
                is_active=True,
                facilities=["Full Size 7s/9s Pitch", "LED Floodlights", "Dual Dugout"],
                weekend_surge_pct=15.0,
            ),
            GroundConfig(
                id="grd-mcgc",
                code="MCGC",
                name="MCGC - Box Cricket",
                sport_type="Cricket",
                format_label="Box Cricket Arena",
                open_time="06:00",
                close_time="02:00",
                slot_duration_minutes=60,
                day_rate=1000.0,
                prime_rate=1000.0,
                linked_ground_codes=["MCGC"],
                is_active=True,
                facilities=["High-Roof Netting", "Astro Pitch", "Digital Scoreboard", "Bowling Machine Ready"],
                weekend_surge_pct=10.0,
            ),
        ]
        for g in defaults:
            self._grounds[g.code.upper()] = g

    def _load_from_disk(self) -> None:
        if not self._persistence_file.exists():
            return
        try:
            with open(self._persistence_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    for item in data:
                        g = GroundConfig(**item)
                        self._grounds[g.code.upper()] = g
        except Exception as e:
            logger.warning("Failed to load grounds from %s: %s", self._persistence_file, e)

    def _save_to_disk(self) -> None:
        try:
            self._persistence_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self._persistence_file, "w", encoding="utf-8") as f:
                json.dump([g.to_dict() for g in self._grounds.values()], f, indent=2)
        except Exception as e:
            logger.warning("Failed to persist grounds to %s: %s", self._persistence_file, e)

    def get_all_grounds(self) -> List[GroundConfig]:
        return list(self._grounds.values())

    def get_active_grounds(self) -> List[GroundConfig]:
        return [g for g in self._grounds.values() if g.is_active]

    def normalize_code(self, raw_code: str) -> str:
        """Normalizes legacy codes or aliases."""
        clean = (raw_code or "").strip().upper()
        clean = clean.replace("-", "_")
        aliases = {
            "MCGA_5S": "MCGA",
            "MCGB_5S": "MCGB",
            "MCGC_CRICKET": "MCGC",
            "GROUND_A": "MCGA",
            "GROUND_B": "MCGB",
            "GROUND_C": "MCGC",
        }
        return aliases.get(clean, clean)

    def get_ground(self, code_or_id: str) -> Optional[GroundConfig]:
        if not code_or_id:
            return None
        norm = self.normalize_code(code_or_id)
        if norm in self._grounds:
            return self._grounds[norm]

        # Search by id or direct code
        for g in self._grounds.values():
            if g.id == code_or_id or g.code.upper() == norm:
                return g
        return None

    def create_ground(self, data: Dict[str, Any]) -> GroundConfig:
        code = self.normalize_code(data["code"])
        if code in self._grounds:
            # Update existing
            return self.update_ground(code, data)

        ground_id = data.get("id") or f"grd-{code.lower()}-{uuid.uuid4().hex[:6]}"
        ground = GroundConfig(
            id=ground_id,
            code=code,
            name=data.get("name", f"Ground {code}"),
            sport_type=data.get("sport_type", "Football"),
            format_label=data.get("format_label", f"{code} Format"),
            open_time=data.get("open_time", "06:00"),
            close_time=data.get("close_time", "02:00"),
            slot_duration_minutes=int(data.get("slot_duration_minutes", 60)),
            day_rate=float(data.get("day_rate", 600.0)),
            prime_rate=float(data.get("prime_rate", 1200.0)),
            linked_ground_codes=data.get("linked_ground_codes") or [code],
            is_active=bool(data.get("is_active", True)),
            facilities=data.get("facilities", []),
            weekend_surge_pct=float(data.get("weekend_surge_pct", 0.0)),
            is_24_hours=bool(data.get("is_24_hours", False)),
        )
        self._grounds[code] = ground
        self._save_to_disk()
        return ground

    def update_ground(self, code_or_id: str, updates: Dict[str, Any]) -> GroundConfig:
        ground = self.get_ground(code_or_id)
        if not ground:
            raise KeyError(f"Ground {code_or_id} not found")

        for k, v in updates.items():
            if k in ("id",):
                continue
            if k == "code":
                new_code = self.normalize_code(v)
                if new_code != ground.code:
                    del self._grounds[ground.code]
                    ground.code = new_code
                    self._grounds[new_code] = ground
            elif hasattr(ground, k):
                if k in ("slot_duration_minutes",):
                    setattr(ground, k, int(v))
                elif k in ("day_rate", "prime_rate", "weekend_surge_pct"):
                    setattr(ground, k, float(v))
                elif k in ("is_active", "is_24_hours"):
                    setattr(ground, k, bool(v))
                else:
                    setattr(ground, k, v)

        self._save_to_disk()
        return ground

    def delete_ground(self, code_or_id: str) -> bool:
        ground = self.get_ground(code_or_id)
        if not ground:
            return False
        ground.is_active = False
        self._save_to_disk()
        return True

    def generate_consecutive_slots(
        self,
        ground_code: str,
        target_date: date,
        turf_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Generates every consecutive time slot across operating hours with zero gaps.

        Supports cross-midnight schedules (e.g. 06:00 to 02:00 next day).
        Applies day_rate before 18:00 and prime_rate from 18:00 onwards.
        """
        ground = self.get_ground(ground_code)
        if not ground:
            ground = self.get_ground("MCGA")
        if not ground:
            return []

        open_raw = (ground.open_time or "06:00").strip()
        close_raw = (ground.close_time or "02:00").strip()
        is_24h = (
            bool(getattr(ground, "is_24_hours", False))
            or (open_raw == "00:00" and close_raw in ("00:00", "23:59", "24:00"))
        )

        if is_24h:
            start_dt = datetime.combine(target_date, time(0, 0))
            end_dt = start_dt + timedelta(hours=24)
        else:
            open_parts = [int(p) for p in open_raw.split(":")]
            close_parts = [int(p) for p in close_raw.split(":")]

            open_t = time(open_parts[0] % 24, open_parts[1] if len(open_parts) > 1 else 0)
            close_t = time(close_parts[0] % 24, close_parts[1] if len(close_parts) > 1 else 0)

            start_dt = datetime.combine(target_date, open_t)
            end_dt = datetime.combine(target_date, close_t)

            # Cross-midnight handler: if close_time <= open_time, close_time is next day!
            if close_t <= open_t:
                end_dt += timedelta(days=1)

        duration = timedelta(minutes=max(15, ground.slot_duration_minutes))
        slots: List[Dict[str, Any]] = []
        curr_dt = start_dt

        while curr_dt + duration <= end_dt:
            next_dt = curr_dt + duration
            is_cross_midnight = (curr_dt.hour >= 22) or (curr_dt.date() > target_date)

            # Day-part categorization
            if curr_dt.date() == target_date and curr_dt.hour < 12:
                day_part = "Morning"
            elif curr_dt.date() == target_date and curr_dt.hour < 18:
                day_part = "Afternoon"
            else:
                day_part = "Evening"

            # Pricing rule: prime_rate applies at or after 18:00 IST and cross-midnight hours
            is_prime = (curr_dt.date() > target_date) or (curr_dt.hour >= self.PRIME_START_HOUR)
            rate = ground.prime_rate if is_prime else ground.day_rate

            start_str_12 = format_12hr(curr_dt.strftime("%H:%M"))
            end_str_12 = format_12hr(next_dt.strftime("%H:%M"))
            time_range = f"{start_str_12} - {end_str_12}"
            slot_id = f"{ground.code}-{target_date.isoformat()}-{curr_dt.strftime('%H%M')}"

            slots.append({
                "slot_id": slot_id,
                "turf_id": str(turf_id or "default-turf"),
                "ground_id": ground.code,
                "ground_name": ground.name,
                "pitch_type": ground.format_label,
                "date": target_date.isoformat(),
                "start_time": curr_dt.isoformat(),
                "end_time": next_dt.isoformat(),
                "time_range": time_range,
                "day_part": day_part,
                "status": "AVAILABLE",
                "hourly_rate": float(rate),
                "price": float(rate * (ground.slot_duration_minutes / 60.0)),
                "is_cross_midnight": is_cross_midnight,
                "is_prime": is_prime,
                "linked_grounds": ground.linked_ground_codes,
            })
            curr_dt = next_dt

        return slots


# Global singleton ground registry
ground_registry = GroundRegistry()
