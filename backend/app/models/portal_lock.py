"""Consumer Web Portal Slot Lock Model.

Tracks 5-minute atomic holds created via /api/v1/slots/lock so locks survive
across API workers, browser reloads, and asynchronous Cashfree webhooks.
"""
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, GUID, TZDateTime


class PortalSlotLock(Base):
    """Durable 5-minute slot hold record for WEB_PORTAL bookings."""

    __tablename__ = "portal_slot_locks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    turf_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pitch_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("pitches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(
        String(64), nullable=False, default="cust_demo_001", server_default="cust_demo_001"
    )
    date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD (IST)
    start_times_json: Mapped[str] = mapped_column(Text, nullable=False)  # JSON array of "HH:MM"
    slot_ids_json: Mapped[str] = mapped_column(Text, nullable=False)  # JSON array of UUID strings
    hours: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    customer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    payment_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="ADVANCE")

    total_tariff: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    advance_per_hour: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("100.00"))
    platform_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("20.00"))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    payable_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    balance_due: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))

    coupon_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    voucher_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("turf_credit_vouchers.id", ondelete="SET NULL"), nullable=True
    )

    cashfree_order_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True, index=True)
    payment_session_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payment_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cashfree_env: Mapped[str] = mapped_column(String(16), nullable=False, default="sandbox")

    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="LOCKED",
        index=True,
        comment="LOCKED, CONFIRMED, RELEASED, EXPIRED",
    )
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    booking_ref: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    txn_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    expires_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc) + timedelta(minutes=5),
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("idx_portal_locks_status_expires", "status", "expires_at"),
        Index("idx_portal_locks_turf_pitch_date", "turf_id", "pitch_id", "date"),
    )
