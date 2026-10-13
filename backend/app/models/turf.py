"""Turf Facility Model."""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym
from backend.app.models.base import Base, GUID, TZDateTime

if TYPE_CHECKING:
    from backend.app.models.pitch import Pitch
    from backend.app.models.slot import Slot
    from backend.app.models.booking import Booking
    from backend.app.models.voucher import CreditVoucher
    from backend.app.models.ledger import TurfBalance


class Turf(Base):
    """Turf Sports Facility Entity."""
    __tablename__ = "turfs"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    hourly_rate_standard: Mapped[float] = mapped_column(Numeric(10, 2), default=800.00)
    hourly_rate_prime: Mapped[float] = mapped_column(Numeric(10, 2), default=1200.00)
    rules_markdown: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Synonyms for backward compatibility
    phone_number = synonym("phone")

    # Relationships
    pitches: Mapped[List["Pitch"]] = relationship(
        "Pitch", back_populates="turf", cascade="all, delete-orphan"
    )
    courts = synonym("pitches")
    slots: Mapped[List["Slot"]] = relationship(
        "Slot", back_populates="turf", cascade="all, delete-orphan"
    )
    bookings: Mapped[List["Booking"]] = relationship("Booking", back_populates="turf")
    vouchers: Mapped[List["CreditVoucher"]] = relationship(
        "CreditVoucher", back_populates="turf", cascade="all, delete-orphan"
    )
    balance: Mapped[Optional["TurfBalance"]] = relationship(
        "TurfBalance", back_populates="turf", uselist=False, cascade="all, delete-orphan"
    )
