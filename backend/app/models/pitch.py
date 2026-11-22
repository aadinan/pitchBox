"""Pitch / Court Entity Model."""
import uuid
from datetime import datetime, timezone
from typing import List, TYPE_CHECKING
from sqlalchemy import String, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import Base, GUID, TZDateTime

if TYPE_CHECKING:
    from backend.app.models.turf import Turf
    from backend.app.models.slot import Slot
    from backend.app.models.booking import Booking


class Pitch(Base):
    """Pitch / Court within a Turf Facility."""
    __tablename__ = "pitches"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        default="cust_demo_001",
        server_default="cust_demo_001",
        index=True,
    )
    turf_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g., "Pitch A", "Court 1"
    sport: Mapped[str] = mapped_column(String(20), default="football")  # "football", "cricket"
    pitch_type: Mapped[str] = mapped_column(String(20), default="7s")  # "5s", "7s", "11s", "box"
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    turf: Mapped["Turf"] = relationship("Turf", back_populates="pitches")
    slots: Mapped[List["Slot"]] = relationship(
        "Slot", back_populates="pitch", cascade="all, delete-orphan"
    )
    bookings: Mapped[List["Booking"]] = relationship("Booking", back_populates="pitch")

    __table_args__ = (
        Index("idx_pitches_customer_turf", "customer_id", "turf_id"),
    )


# Court alias for interchangeable domain terminology
Court = Pitch
