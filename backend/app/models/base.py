"""PitchBox Declarative Base and Custom Cross-Platform Column Types."""
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import CHAR, TypeDecorator


class Base(DeclarativeBase):
    """Base class for all PitchBox SQLAlchemy 2.0 ORM models."""
    pass


class GUID(TypeDecorator):
    """Platform-independent GUID/UUID type.

    Uses PostgreSQL native UUID type on PostgreSQL, CHAR(36) on SQLite.
    Automatically handles string/UUID conversions bidirectionally.
    """
    impl = CHAR(36)
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return value
        if dialect.name == "postgresql":
            return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
        return str(value) if isinstance(value, uuid.UUID) else str(uuid.UUID(str(value)))

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return value
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))


class TZDateTime(TypeDecorator):
    """Platform-independent DateTime type guaranteeing timezone-aware UTC datetimes.

    Ensures datetimes returned from database (including SQLite) always possess
    explicit timezone.utc information.
    """
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        if value is not None and isinstance(value, datetime):
            if value.tzinfo is None:
                return value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc)
        return value

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        if value is not None and isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class SlotStatus(str, Enum):
    """Enumeration of lifecycle states for a facility slot."""
    AVAILABLE = "AVAILABLE"
    HELD = "HELD"
    BOOKED = "BOOKED"
    IN_PLAY = "IN_PLAY"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FORFEITED = "FORFEITED"
    LATE_OVERDUE = "LATE_OVERDUE"
    NO_SHOW_RELEASED = "NO_SHOW_RELEASED"


class PaymentStatus(str, Enum):
    """Payment transaction statuses."""
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"


class PaymentMode(str, Enum):
    """Supported payment settlement modes."""
    UPI_ADVANCE = "UPI_ADVANCE"
    UPI_FULL = "UPI_FULL"
    UPI_SOUNDBOX = "UPI_SOUNDBOX"
    CASH = "CASH"
    SPLIT = "SPLIT"
    VOUCHER = "VOUCHER"


class VoucherStatus(str, Enum):
    """Store credit voucher status."""
    ACTIVE = "ACTIVE"
    REDEEMED = "REDEEMED"
    EXPIRED = "EXPIRED"


class BookingChannel(str, Enum):
    """Canonical booking acquisition channel."""
    WHATSAPP = "WHATSAPP"
    WEB_PORTAL = "WEB_PORTAL"
    WALK_IN = "WALK_IN"
    CRM = "CRM"


class CheckinStatus(str, Enum):
    """Ground caretaker match check-in statuses."""
    PENDING = "PENDING"
    ON_GROUND = "ON_GROUND"
    IN_TRANSIT = "IN_TRANSIT"


class LedgerEntryType(str, Enum):
    """Ledger transaction entry types."""
    CREDIT = "CREDIT"
    DEBIT = "DEBIT"
    ADVANCE_CREDIT = "ADVANCE_CREDIT"
    FULL_PAYMENT = "FULL_PAYMENT"
    OFFSET_RECOVERY = "OFFSET_RECOVERY"
    REFUND_REVERSAL = "REFUND_REVERSAL"
    COMPLETED = "COMPLETED"
