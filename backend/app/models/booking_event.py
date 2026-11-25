"""Append-Only Booking Pipeline Observability Event Model."""
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import sqlalchemy as sa
from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, GUID, TZDateTime


class BookingEvent(Base):
    """Append-only observability event across hold, payment, webhook, and check-in stages."""

    __tablename__ = "booking_events"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    customer_id: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, index=True
    )
    turf_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, nullable=True, index=True
    )
    is_demo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.false()
    )
    booking_ref: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID,
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    __table_args__ = (
        Index("ix_booking_events_ref_created", "booking_ref", "created_at"),
        Index(
            "ix_booking_events_turf_stage_status_created",
            "turf_id",
            "stage",
            "status",
            "created_at",
        ),
    )
