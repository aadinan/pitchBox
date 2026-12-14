"""Dynamic per-tenant configuration helpers (e.g., advance_per_hour)."""
from __future__ import annotations

import json
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

DEFAULT_ADVANCE_PER_HOUR = Decimal("100.00")
_SETTINGS_FILE = Path("data/facility_settings.json")


def read_facility_settings_file(settings_file: Path = _SETTINGS_FILE) -> dict[str, Any]:
    if settings_file.exists():
        try:
            raw = json.loads(settings_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
        except Exception:
            pass
    return {}


def get_configured_advance_per_hour_sync(
    turf: Any = None,
    settings_dict: Optional[dict[str, Any]] = None,
) -> float:
    """Resolves advance_per_hour from a Turf object, settings dict, or facility_settings.json."""
    if turf is not None:
        raw_val = getattr(turf, "advance_per_hour", None)
        if raw_val is not None:
            try:
                val = float(raw_val)
                if val > 0:
                    return val
            except (TypeError, ValueError):
                pass

    cfg = settings_dict if settings_dict is not None else read_facility_settings_file()
    for key in (
        "advance_per_hour",
        "linear_micro_advance",
        "linearMicroAdvancePerHour",
    ):
        raw_val = cfg.get(key)
        if raw_val is not None:
            try:
                val = float(raw_val)
                if val > 0:
                    return val
            except (TypeError, ValueError):
                pass

    return float(DEFAULT_ADVANCE_PER_HOUR)


async def get_turf_advance_per_hour(
    session: Optional[AsyncSession],
    turf_id: Optional[uuid.UUID | str] = None,
) -> float:
    """Async lookup for a turf's configured advance_per_hour (default ₹100/hr)."""
    turf_obj = None
    if session is not None and turf_id is not None:
        try:
            from backend.app.models.turf import Turf

            tid = turf_id if isinstance(turf_id, uuid.UUID) else uuid.UUID(str(turf_id))
            res = await session.execute(select(Turf).where(Turf.id == tid))
            turf_obj = res.scalar_one_or_none()
        except Exception:
            turf_obj = None
    return get_configured_advance_per_hour_sync(turf=turf_obj)
