"""PitchBox SQLAlchemy 2.0 Declarative Database Models."""
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional
from sqlalchemy import (
    String,
    Numeric,
    Text,
    DateTime,
    ForeignKey,
    Index,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.types import TypeDecorator, CHAR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base model class."""
    pass


class GUID(TypeDecorator):
    """Platform-independent GUID/UUID type.
    Uses PostgreSQL UUID type on PostgreSQL, CHAR(36) on SQLite.
    """
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        else:
            return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        elif dialect.name == "postgresql":
            return str(value)
        else:
            if not isinstance(value, uuid.UUID):
                return str(uuid.UUID(str(value)))
            else:
                return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        else:
            if not isinstance(value, uuid.UUID):
                return uuid.UUID(value)
            return value


class TZDateTime(TypeDecorator):
    """Platform-independent DateTime guaranteeing timezone-aware UTC datetimes."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None and isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class Turf(Base):
    """Turf Facility Entity."""
    __tablename__ = "turfs"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(20), nullable=False)
    hourly_rate_standard: Mapped[float] = mapped_column(Numeric(10, 2), default=800.00)
    hourly_rate_prime: Mapped[float] = mapped_column(Numeric(10, 2), default=1200.00)
    rules_markdown: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )

    courts: Mapped[list["Court"]] = relationship("Court", back_populates="turf")
    slots: Mapped[list["TurfSlot"]] = relationship("TurfSlot", back_populates="turf")


class Court(Base):
    """Pitch/Court within a Turf Facility."""
    __tablename__ = "courts"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)  # "Pitch 1", "Court A"
    sport: Mapped[str] = mapped_column(String(20), default="football")  # "football", "cricket"
    pitch_type: Mapped[str] = mapped_column(String(20), default="7s")  # "5s", "7s", "11s", "box"
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )

    turf: Mapped["Turf"] = relationship("Turf", back_populates="courts")
    slots: Mapped[list["TurfSlot"]] = relationship("TurfSlot", back_populates="court")


class TurfSlot(Base):
    """Hourly Facility Slot State Entity."""
    __tablename__ = "turf_slots"

    slot_id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False)
    court_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("courts.id", ondelete="RESTRICT"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        default="AVAILABLE",
        nullable=False,
        comment="AVAILABLE, HELD, BOOKED, IN_PLAY, COMPLETED, CANCELLED, FORFEITED, LATE_OVERDUE, NO_SHOW_RELEASED"
    )
    locked_by_user_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    hold_expires_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    hourly_rate: Mapped[float] = mapped_column(Numeric(10, 2), default=1000.00)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    turf: Mapped["Turf"] = relationship("Turf", back_populates="slots")
    court: Mapped["Court"] = relationship("Court", back_populates="slots")
    bookings: Mapped[list["Booking"]] = relationship("Booking", back_populates="slot")

    __table_args__ = (
        Index("idx_slots_lookup", "turf_id", "court_id", "start_time", "status"),
    )


class Booking(Base):
    """Customer Match Reservation Record."""
    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    booking_ref: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # "#AZD92"
    turf_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False)
    court_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("courts.id", ondelete="RESTRICT"), nullable=False)
    slot_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("turf_slots.slot_id", ondelete="RESTRICT"), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    customer_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    advance_paid: Mapped[float] = mapped_column(Numeric(10, 2), default=100.00)
    balance_due: Mapped[float] = mapped_column(Numeric(10, 2), default=900.00)
    payment_mode: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    checkin_status: Mapped[str] = mapped_column(String(20), default="PENDING")
    checkin_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    settled_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    slot: Mapped["TurfSlot"] = relationship("TurfSlot", back_populates="bookings")


class TurfCreditVoucher(Base):
    """Single-Venue Store Credit Voucher (30-Day Expiry)."""
    __tablename__ = "turf_credit_vouchers"

    voucher_id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(10, 2), default=80.00)  # Net advance credit
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")  # ACTIVE, REDEEMED, EXPIRED
    expires_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc) + timedelta(days=30),
        nullable=False
    )
    redeemed_booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    redeemed_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)

    __table_args__ = (
        Index("idx_vouchers_phone_turf", "customer_phone", "turf_id", "status"),
    )


class OwnerAutoOffsetLedger(Base):
    """Tracks platform fee liability when players pay 100% upfront directly to owner QR."""
    __tablename__ = "owner_auto_offset_ledger"

    offset_id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False)
    booking_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False)
    platform_fee_due: Mapped[float] = mapped_column(Numeric(10, 2), default=20.00)
    offset_status: Mapped[str] = mapped_column(String(20), default="OUTSTANDING")  # OUTSTANDING, RECOVERED
    recovered_from_booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    recovered_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)

    __table_args__ = (
        Index("idx_auto_offset_turf_status", "turf_id", "offset_status"),
    )


class TurfEscrowLedger(Base):
    """Pre-KYC Escrow and Payout Split Ledger."""
    __tablename__ = "turf_escrow_ledger"

    ledger_id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False)
    booking_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False)
    total_collected: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    platform_fee: Mapped[float] = mapped_column(Numeric(10, 2), default=20.00)
    turf_owner_share: Mapped[float] = mapped_column(Numeric(10, 2), default=80.00)
    settlement_status: Mapped[str] = mapped_column(String(20), default="PENDING_KYC")
    disbursement_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    settled_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)

    __table_args__ = (
        Index("idx_escrow_turf_status", "turf_id", "settlement_status"),
    )
