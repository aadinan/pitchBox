"""Credit Voucher Entity Model."""
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Numeric, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym
from backend.app.models.base import Base, GUID, TZDateTime, VoucherStatus

if TYPE_CHECKING:
    from backend.app.models.turf import Turf
    from backend.app.models.booking import Booking


class CreditVoucher(Base):
    """Single-Venue Store Credit Voucher (Strictly 30-Day Expiry)."""
    __tablename__ = "turf_credit_vouchers"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    turf_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("turfs.id", ondelete="CASCADE"), nullable=False
    )
    customer_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    amount: Mapped[float] = mapped_column(Numeric(10, 2), default=80.00)  # Store credit amount
    status: Mapped[str] = mapped_column(
        String(20), default=VoucherStatus.ACTIVE.value, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc) + timedelta(days=30),
        nullable=False,
    )
    redeemed_booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    redeemed_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)

    # Synonym for backward compatibility
    voucher_id = synonym("id")

    # Relationships
    turf: Mapped["Turf"] = relationship("Turf", back_populates="vouchers")
    redeemed_booking: Mapped[Optional["Booking"]] = relationship(
        "Booking", foreign_keys=[redeemed_booking_id]
    )

    __table_args__ = (
        Index("idx_vouchers_phone_turf", "customer_phone", "turf_id", "status"),
    )


# TurfCreditVoucher alias for backward compatibility
TurfCreditVoucher = CreditVoucher
