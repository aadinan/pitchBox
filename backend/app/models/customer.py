"""Customer (Tenant) Model."""
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
import sqlalchemy as sa
from sqlalchemy import String, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import Base, TZDateTime

if TYPE_CHECKING:
    from backend.app.models.turf import Turf


class Customer(Base):
    """Customer Tenant Entity for PitchBox Multi-Tenancy."""
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    subscription_status: Mapped[str] = mapped_column(
        String(32), default="TRIAL", server_default="TRIAL", nullable=False
    )
    cashfree_vendor_id: Mapped[Optional[str]] = mapped_column(
        String(120), unique=True, nullable=True
    )
    owner_user_id: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    is_demo: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.text("false"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=sa.text("true"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        server_default=sa.func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        server_default=sa.func.now(),
        nullable=False,
    )

    # Relationships
    turfs: Mapped[List["Turf"]] = relationship(
        "Turf", back_populates="customer", cascade="all, delete-orphan", lazy="selectin"
    )
