"""FinTech and Escrow Ledger Entity Models."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Numeric, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym
from backend.app.models.base import Base, GUID, TZDateTime

if TYPE_CHECKING:
    from backend.app.models.turf import Turf
    from backend.app.models.booking import Booking


class TurfBalance(Base):
    """Venue Balance and Platform Dues Aggregate Entity."""
    __tablename__ = "turf_balances"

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
        GUID, ForeignKey("turfs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    balance: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    platform_dues: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    platform_revenue: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), server_default="0.00", nullable=False
    )
    total_withdrawn: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    last_payout_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    turf: Mapped["Turf"] = relationship("Turf", back_populates="balance")

    __table_args__ = (
        Index("idx_turf_balances_customer_turf", "customer_id", "turf_id"),
    )


class TurfEscrowLedger(Base):
    """Pre-KYC Escrow and Payout Split Ledger."""
    __tablename__ = "turf_escrow_ledger"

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
        GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=True
    )
    total_collected: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    platform_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("20.00"))
    turf_owner_share: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("80.00"))
    settlement_status: Mapped[str] = mapped_column(
        String(20), default="PENDING_KYC", nullable=False
    )
    disbursement_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    settled_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)

    # Synonym for backward compatibility
    ledger_id = synonym("id")

    # Relationships
    turf: Mapped["Turf"] = relationship("Turf")
    booking: Mapped["Booking"] = relationship("Booking", back_populates="escrow_entries")

    __table_args__ = (
        Index("idx_escrow_turf_status", "turf_id", "settlement_status"),
        Index("idx_turf_escrow_ledger_customer_turf", "customer_id", "turf_id"),
    )


class AutoOffsetLedger(Base):
    """Tracks platform fee liability when players pay 100% upfront directly to owner QR."""
    __tablename__ = "owner_auto_offset_ledger"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("turfs.id", ondelete="RESTRICT"), nullable=False
    )
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=True
    )
    platform_fee_due: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("20.00"))
    offset_status: Mapped[str] = mapped_column(
        String(20), default="OUTSTANDING", nullable=False
    )
    recovered_from_booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    recovered_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)

    # Synonym for backward compatibility
    offset_id = synonym("id")

    # Relationships
    turf: Mapped["Turf"] = relationship("Turf")
    booking: Mapped["Booking"] = relationship(
        "Booking", foreign_keys=[booking_id], back_populates="offset_entries"
    )
    recovered_from_booking: Mapped[Optional["Booking"]] = relationship(
        "Booking", foreign_keys=[recovered_from_booking_id]
    )

    __table_args__ = (
        Index("idx_auto_offset_turf_status", "turf_id", "offset_status"),
    )


# OwnerAutoOffsetLedger alias for backward compatibility
OwnerAutoOffsetLedger = AutoOffsetLedger
EscrowLedger = TurfEscrowLedger
