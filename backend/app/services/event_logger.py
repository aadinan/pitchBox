"""Rollback-safe append-only BookingEvent observability logger."""
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from backend.app.core.database import async_session_factory, get_db
from backend.app.models.booking_event import BookingEvent
from backend.app.models.turf import Turf

logger = logging.getLogger("pitchbox.event_logger")

_SENSITIVE_KEY_TOKENS = ("token", "secret", "password", "signature")
_MAX_PAYLOAD_BYTES = 1024


def normalize_booking_ref(booking_ref: Optional[str]) -> str:
    """Normalizes correlation booking_ref (strips whitespace and leading '#')."""
    cleaned = str(booking_ref or "").strip().lstrip("#").upper()
    return cleaned[:64] if cleaned else "UNSPECIFIED"


def sanitize_event_payload(payload: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Strips sensitive keys recursively and caps serialized JSON at ~1 KB."""
    if payload is None or not isinstance(payload, dict):
        return None

    def _clean(value: Any) -> Any:
        if isinstance(value, dict):
            cleaned_dict: dict[str, Any] = {}
            for k, v in value.items():
                key_str = str(k)
                lower_key = key_str.lower()
                if any(tok in lower_key for tok in _SENSITIVE_KEY_TOKENS):
                    continue
                cleaned_dict[key_str] = _clean(v)
            return cleaned_dict
        if isinstance(value, list):
            return [_clean(item) for item in value[:25]]
        if isinstance(value, (str, int, float, bool)) or value is None:
            return value
        return str(value)

    sanitized = _clean(payload)
    try:
        encoded = json.dumps(sanitized, default=str)
    except Exception:
        return {"_truncated": True}

    if len(encoded.encode("utf-8")) <= _MAX_PAYLOAD_BYTES:
        return sanitized

    # Shrink oversized string values first, then trim keys if still > 1 KB
    trimmed: dict[str, Any] = {}
    for k, v in sanitized.items():
        if isinstance(v, str) and len(v) > 160:
            trimmed[k] = v[:157] + "..."
        else:
            trimmed[k] = v
        candidate = json.dumps({**trimmed, "_truncated": True}, default=str)
        if len(candidate.encode("utf-8")) > _MAX_PAYLOAD_BYTES:
            trimmed.pop(k, None)
            break

    trimmed["_truncated"] = True
    return trimmed


def _coerce_optional_uuid(val: Optional[uuid.UUID | str]) -> Optional[uuid.UUID]:
    if val is None or val == "":
        return None
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(str(val).strip())
    except Exception:
        return None


async def _open_isolated_session() -> AsyncSession:
    """Opens a brand-new short-lived AsyncSession independent of any caller transaction.

    In test environments where FastAPI get_db is overridden (e.g., in-memory SQLite),
    extracts the underlying Engine/Connection bind from the override without reusing
    the caller's active AsyncSession so failed events survive caller rollbacks.
    """
    override_fn = None
    try:
        from backend.app.main import app as fastapi_app

        override_fn = fastapi_app.dependency_overrides.get(get_db)
    except Exception:
        override_fn = None

    if override_fn is not None:
        dep = override_fn()
        if hasattr(dep, "__anext__"):
            try:
                ref_session = await dep.__anext__()
                bind = ref_session.get_bind()
                async_bind = bind if isinstance(bind, AsyncEngine) else AsyncEngine(bind)
                return AsyncSession(bind=async_bind, expire_on_commit=False)
            finally:
                try:
                    await dep.aclose()
                except Exception:
                    pass
        elif hasattr(dep, "__aenter__"):
            async with dep as ref_session:
                bind = ref_session.get_bind()
                async_bind = bind if isinstance(bind, AsyncEngine) else AsyncEngine(bind)
                return AsyncSession(bind=async_bind, expire_on_commit=False)

    return async_session_factory()


async def log_booking_event(
    *,
    booking_ref: str,
    channel: str,
    stage: str,
    status: str = "OK",
    customer_id: Optional[str] = None,
    turf_id: Optional[uuid.UUID | str] = None,
    is_demo: Optional[bool] = None,
    booking_id: Optional[uuid.UUID | str] = None,
    error_code: Optional[str] = None,
    latency_ms: Optional[int] = None,
    payload: Optional[dict[str, Any]] = None,
    payload_json: Optional[dict[str, Any]] = None,
) -> Optional[int]:
    """Persists an append-only BookingEvent in an independent transaction.

    Never raises: exceptions are logged and swallowed so observability can
    never break a live booking or webhook path.
    """
    try:
        norm_ref = normalize_booking_ref(booking_ref)
        turf_uuid = _coerce_optional_uuid(turf_id)
        booking_uuid = _coerce_optional_uuid(booking_id)
        raw_payload = payload if payload is not None else payload_json
        clean_payload = sanitize_event_payload(raw_payload)
        clean_error = str(error_code).strip()[:64] if error_code else None
        clean_channel = str(channel or "CRM").strip().upper()[:24]
        clean_stage = str(stage).strip().upper()[:40]
        clean_status = str(status or "OK").strip().upper()[:20]

        session = await _open_isolated_session()
        async with session:
            resolved_customer_id = customer_id
            resolved_is_demo = is_demo

            if turf_uuid is not None and (resolved_is_demo is None or not resolved_customer_id):
                try:
                    t_res = await session.execute(
                        select(Turf.customer_id, Turf.is_demo).where(Turf.id == turf_uuid)
                    )
                    row = t_res.first()
                    if row is not None:
                        if not resolved_customer_id:
                            resolved_customer_id = row[0]
                        if resolved_is_demo is None:
                            resolved_is_demo = bool(row[1])
                except Exception:
                    pass

            ev = BookingEvent(
                customer_id=resolved_customer_id,
                turf_id=turf_uuid,
                is_demo=bool(resolved_is_demo) if resolved_is_demo is not None else False,
                booking_ref=norm_ref,
                booking_id=booking_uuid,
                channel=clean_channel,
                stage=clean_stage,
                status=clean_status,
                error_code=clean_error,
                latency_ms=int(latency_ms) if latency_ms is not None else None,
                payload_json=clean_payload,
                created_at=datetime.now(timezone.utc),
            )
            session.add(ev)
            await session.commit()
            await session.refresh(ev)
            return ev.id
    except Exception as exc:
        logger.warning(
            "Failed to log booking_event (ref=%r stage=%r status=%r): %s",
            booking_ref,
            stage,
            status,
            exc,
        )
        return None
