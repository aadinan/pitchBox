"""User ORM Model for Staff Accounts & Electronic Terms Acceptance Telemetry."""
from datetime import datetime, timezone
from typing import Optional

import sqlalchemy as sa
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.config import CURRENT_TERMS_VERSION
from backend.app.models.base import Base, TZDateTime


class User(Base):
    """Persisted user/staff profile and Section 10A IT Act electronic terms telemetry."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Staff Member")
    mobile: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="CARETAKER")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Active", server_default="Active")
    customer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    turf_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Electronic Terms & Partner Agreement acceptance telemetry (IT Act Section 10A)
    terms_accepted_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime, nullable=True)
    terms_version: Mapped[Optional[str]] = mapped_column(
        String(32),
        default=CURRENT_TERMS_VERSION,
        server_default=CURRENT_TERMS_VERSION,
        nullable=True,
    )
    terms_accepted_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    terms_accepted_ua: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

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
