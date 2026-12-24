"""Booking Entity Model."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
import sqlalchemy as sa
from sqlalchemy import String, Integer, Numeric, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym
from backend.app.models.base import Base, GUID, TZDateTime, CheckinStatus, BookingChannel

if TYPE_CHECKING:
    from backend.app.models.turf import Turf
    from backend.app.models.pitch import Pitch
    from backend.app.models.slot import Slot
    from backend.app.models.payment import Payment
    from backend.app.models.ledger import TurfEscrowLedger, AutoOffsetLedger


class Booking(Base):
    """Customer Match Reservation Record."""
    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        default="cust_demo_001",
        server_default="cust_demo_001",
        index=True,
    )
    booking_ref: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    turf_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False
    )
    pitch_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("pitches.id", ondelete="RESTRICT"), nullable=False
    )
    slot_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("turf_slots.id", ondelete="RESTRICT"), nullable=False
    )
    ground_id: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    customer_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    customer_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    unit_rate_snapshot: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("1000.00"), nullable=False
    )
    discount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    advance_paid: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("100.00"))
    balance_due: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("900.00"))
    cash_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    upi_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    reschedule_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    payment_mode: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    booking_channel: Mapped[str] = mapped_column(
        String(24),
        default=BookingChannel.WHATSAPP.value,
        server_default=BookingChannel.WHATSAPP.value,
        nullable=False,
        index=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    checkin_status: Mapped[str] = mapped_column(
        String(20), default=CheckinStatus.PENDING.value, nullable=False
    )
    checkin_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    settled_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    settled_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    settlement_mode: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Synonyms for backward compatibility
    court_id = synonym("pitch_id")

    # Relationships
    turf: Mapped["Turf"] = relationship("Turf", back_populates="bookings")
    pitch: Mapped["Pitch"] = relationship("Pitch", back_populates="bookings")
    court = synonym("pitch")
    slot: Mapped["Slot"] = relationship(
        "Slot",
        back_populates="bookings",
        foreign_keys=[slot_id],
    )
    payments: Mapped[List["Payment"]] = relationship(
        "Payment", back_populates="booking", cascade="all, delete-orphan"
    )
    escrow_entries: Mapped[List["TurfEscrowLedger"]] = relationship(
        "TurfEscrowLedger", back_populates="booking"
    )
    offset_entries: Mapped[List["AutoOffsetLedger"]] = relationship(
        "AutoOffsetLedger",
        foreign_keys="AutoOffsetLedger.booking_id",
        back_populates="booking",
    )

    __table_args__ = (
        Index(
            "uq_active_booking_per_slot",
            "slot_id",
            unique=True,
            postgresql_where=sa.text(
                "checkin_status NOT IN ('CANCELLED', 'FORFEITED', 'NO_SHOW')"
            ),
        ),
        Index("idx_bookings_lookup", "turf_id", "slot_id", "customer_phone", "created_at"),
        Index("idx_bookings_customer_turf", "customer_id", "turf_id"),
        Index("idx_bookings_channel", "booking_channel"),
    )
