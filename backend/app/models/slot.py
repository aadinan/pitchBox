"""Slot / TurfSlot Entity Model."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Numeric, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym
from backend.app.models.base import Base, GUID, TZDateTime, SlotStatus

if TYPE_CHECKING:
    from backend.app.models.turf import Turf
    from backend.app.models.pitch import Pitch
    from backend.app.models.booking import Booking


class Slot(Base):
    """Hourly Facility Slot State Entity."""
    __tablename__ = "turf_slots"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False
    )
    pitch_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("pitches.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID,
        ForeignKey("bookings.id", ondelete="SET NULL", use_alter=True, name="fk_turf_slots_booking_id"),
        nullable=True,
    )
    start_time: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        default=SlotStatus.AVAILABLE.value,
        nullable=False,
        comment="AVAILABLE, HELD, BOOKED, IN_PLAY, COMPLETED, CANCELLED, FORFEITED, LATE_OVERDUE, NO_SHOW_RELEASED",
    )
    locked_by_user_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    hold_expires_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("1000.00"))
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Synonyms for backward compatibility
    slot_id = synonym("id")
    court_id = synonym("pitch_id")
    hourly_rate = synonym("price")

    # Relationships
    turf: Mapped["Turf"] = relationship("Turf", back_populates="slots")
    pitch: Mapped["Pitch"] = relationship("Pitch", back_populates="slots")
    court = synonym("pitch")
    bookings: Mapped[List["Booking"]] = relationship(
        "Booking",
        back_populates="slot",
        foreign_keys="Booking.slot_id",
    )

    __table_args__ = (
        Index("idx_slots_lookup", "turf_id", "pitch_id", "start_time", "status"),
    )


# TurfSlot alias for canonical naming
TurfSlot = Slot
