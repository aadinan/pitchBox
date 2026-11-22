"""Payment Transaction Entity Model."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Numeric, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import Base, GUID, TZDateTime, PaymentMode, PaymentStatus

if TYPE_CHECKING:
    from backend.app.models.booking import Booking


class Payment(Base):
    """Payment Transaction Record for Bookings."""
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(GUID, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        default="cust_demo_001",
        server_default="cust_demo_001",
        index=True,
    )
    turf_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("turfs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    payment_mode: Mapped[str] = mapped_column(
        String(30), default=PaymentMode.UPI_ADVANCE.value, nullable=False
    )
    transaction_id: Mapped[Optional[str]] = mapped_column(
        String(100), unique=True, nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default=PaymentStatus.COMPLETED.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    booking: Mapped["Booking"] = relationship("Booking", back_populates="payments")

    __table_args__ = (
        Index("idx_payments_customer_turf", "customer_id", "turf_id"),
    )
