"""PitchBox Admin, Manager & Owner Operations API Endpoints.

Provides financial ledger aggregation, uncapped ₹20/hr platform fee tracking,
caretaker shift handover variance auditing, atomic cash handover requests,
bulk slot blocking, voucher search, 1-tap Flash-Fill discount broadcasts,
operating expense logging & approval, partner profit split reconciliation,
and date-range analytics reports.
"""
import json
import uuid
import logging
from pathlib import Path
from typing import List, Optional, Literal, Dict, Any, Union, Set
from datetime import datetime, date, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, Depends, HTTPException, Query, Body, status
from pydantic import BaseModel, Field, AliasChoices, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, cast, String

from backend.app.core.database import get_db
from backend.app.models.slot import Slot
from backend.app.models.pitch import Pitch
from backend.app.models.booking import Booking
from backend.app.models.ledger import TurfBalance, EscrowLedger, OwnerAutoOffsetLedger
from backend.app.models.voucher import CreditVoucher
from backend.app.services.websocket_manager import ws_manager
from backend.app.services.ground_registry import ground_registry
from backend.app.api.v1.caretaker import _BOOKING_EXT_METADATA, coerce_uuid
from backend.app.services.auth_service import (
    _clean_mobile,
    require_roles,
    resolve_tenant_scope,
    list_staff_public,
    upsert_staff_user,
    delete_staff_user,
    StaffUserPublic,
    StaffUserUpsertRequest,
    UserAuthProfile,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin",
    tags=["Admin Operations"],
    dependencies=[Depends(require_roles("OWNER", "MANAGER"))],
)
staff_router = APIRouter(
    prefix="/admin",
    tags=["Admin Operations"],
    dependencies=[Depends(require_roles("OWNER", "MANAGER", "CARETAKER"))],
)

PLATFORM_FEE_PER_HOUR_DEC = Decimal("20.00")
DEFAULT_TURF_ID = uuid.UUID("11111111-2222-3333-4444-555555555555")
DATA_DIR = Path("data")


def _q2(val: Any) -> Decimal:
    """Quantizes any numeric value to 2 decimal places using ROUND_HALF_UP."""
    if val is None:
        return Decimal("0.00")
    if isinstance(val, (int, float, Decimal)):
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0.00")


def _booking_duration_hours(booking: Any) -> Decimal:
    """Returns exact quantized booking duration in hours if numeric/datetime bounds exist, else 0.00."""
    meta = _BOOKING_EXT_METADATA.get(str(getattr(booking, "id", "")), {})
    raw_hours = meta.get("duration_hours")
    if isinstance(raw_hours, (int, float, Decimal)):
        hours_dec = _q2(raw_hours)
        if hours_dec > Decimal("0.00"):
            return hours_dec

    attr_hours = getattr(booking, "duration_hours", None)
    if isinstance(attr_hours, (int, float, Decimal)):
        hours_dec = _q2(attr_hours)
        if hours_dec > Decimal("0.00"):
            return hours_dec

    dur_mins = getattr(booking, "duration_minutes", None)
    if isinstance(dur_mins, (int, float, Decimal)) and not isinstance(dur_mins, bool) and dur_mins > 0:
        hours_dec = (Decimal(str(dur_mins)) / Decimal("60")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if hours_dec > Decimal("0.00"):
            return hours_dec

    start_dt = getattr(booking, "start_time", None)
    end_dt = getattr(booking, "end_time", None)
    if isinstance(start_dt, datetime) and isinstance(end_dt, datetime) and end_dt > start_dt:
        seconds_dec = Decimal(str((end_dt - start_dt).total_seconds()))
        hours_dec = (seconds_dec / Decimal("3600")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if hours_dec > Decimal("0.00"):
            return hours_dec

    return Decimal("0.00")


# ==========================================
# Pydantic Schemas
# ==========================================

class LedgerSummaryResponse(BaseModel):
    turf_id: uuid.UUID
    advances_count: int
    advances_total: float
    owner_net_share: float
    platform_fee_total: float
    monthly_platform_fee: float
    monthly_fee_cap: Optional[float] = None
    is_cap_reached: bool = False
    fee_cap_progress: float = 0.0
    soundbox_upi_total: float
    cash_total: float
    split_total: float
    auto_offset_balance: float
    today_total_revenue: float
    completed_matches_count: int
    confirmed_booked_hours: float = 0.0
    advance_per_hour: float = 100.0


class FinancialSnapshotResponse(BaseModel):
    turf_id: uuid.UUID
    month: int
    year: int
    revenue_approved: float          # Total approved bookings revenue
    cash_collected: float            # Total cash settled on-ground
    online_collected_net: float      # Total UPI Soundbox + online advance net
    physical_cash_with_staff: float  # Current cash held by caretakers (cash_collected - petty cash)
    pending_approval: int            # Count of unsettled / pending bookings
    total_expenses: float            # Sum of logged expenses for this month
    net_revenue: float               # revenue_approved - total_expenses
    current_holding_cash: float      # cash_collected - total_expenses
    revenue_by_ground: Dict[str, float]  # {"MCGA": ..., "MCGB": ..., "MCGC": ...}
    cash_vs_online: Dict[str, float]     # {"cash": ..., "online": ...}


class ShiftCloseRequest(BaseModel):
    turf_id: uuid.UUID
    caretaker_name: str = Field(..., min_length=1, max_length=100)
    shift_start: datetime
    shift_end: datetime
    expected_cash: float = Field(..., ge=0.0)
    actual_cash_counted: float = Field(..., ge=0.0)
    notes: Optional[str] = None


class ShiftCloseResponse(BaseModel):
    handover_id: str
    turf_id: uuid.UUID
    caretaker_name: str
    shift_start: datetime
    shift_end: datetime
    expected_cash: float
    actual_cash_counted: float
    variance: float
    variance_status: Literal["BALANCED", "SHORTFALL", "SURPLUS"]
    shortfall_alert: bool
    closed_at: datetime
    notes: Optional[str] = None


class StaffHoldingItem(BaseModel):
    staff_name: str
    role: str
    cash_in_hand: float
    pending_handover: float


class HandoverRequestCreate(BaseModel):
    turf_id: uuid.UUID
    from_staff: Optional[str] = Field(default=None, max_length=100)
    to_recipient: str = Field(..., min_length=1, max_length=100)
    amount: float = Field(..., gt=0.0)
    notes: Optional[str] = Field(default="", max_length=500)


class HandoverActionRequest(BaseModel):
    turf_id: uuid.UUID
    action: Literal["APPROVE", "REJECT"]
    acted_by: str = Field(default="Owner", max_length=100)


class HandoverRecordResponse(BaseModel):
    handover_id: str
    turf_id: str
    from_staff: str
    to_recipient: str
    amount: float
    notes: str
    status: Literal["PENDING", "APPROVED", "REJECTED"]
    created_at: str
    acted_at: Optional[str] = None
    acted_by: Optional[str] = None


class CashHandoverOverviewResponse(BaseModel):
    turf_id: str
    total_physical_cash: float
    total_pending_handover: float
    staff_holdings: List[StaffHoldingItem]
    handovers: List[HandoverRecordResponse]


class BulkBlockRequest(BaseModel):
    turf_id: uuid.UUID
    pitch_ids: Optional[List[Any]] = None
    start_time: datetime
    end_time: datetime
    reason: str = Field(default="MAINTENANCE", description="MAINTENANCE, TOURNAMENT, or RAIN")
    selected_days: Optional[List[str]] = None


class BulkBlockResponse(BaseModel):
    turf_id: uuid.UUID
    blocked_count: int
    reason: str
    slot_ids: List[str]


class VoucherItemResponse(BaseModel):
    voucher_id: str
    turf_id: str
    customer_phone: str
    amount: float
    status: str
    expires_at: str
    created_at: Optional[str] = None
    redeemed_at: Optional[str] = None


class CreateVoucherRequest(BaseModel):
    turf_id: uuid.UUID
    customer_phone: str = Field(..., min_length=1, max_length=32)
    amount: float = Field(..., gt=0.0)
    code: Optional[str] = Field(default=None, max_length=50)
    expires_days: int = Field(default=30, ge=1)


class FlashFillRequest(BaseModel):
    turf_id: uuid.UUID
    slot_id: uuid.UUID
    discount_rate: float = Field(..., gt=0.0, description="Discounted hourly price, e.g. 600.0")


class FlashFillResponse(BaseModel):
    status: str
    slot_id: str
    turf_id: str
    previous_price: float
    discount_rate: float
    broadcast_sent: bool


ExpenseCategory = Literal[
    "ELECTRICITY",
    "WATER",
    "MAINTENANCE",
    "GROUNDSKEEPER_SALARY",
    "EQUIPMENT",
    "MISCELLANEOUS",
]


class ExpenseCreate(BaseModel):
    turf_id: uuid.UUID
    title: Optional[str] = Field(default=None, max_length=200)
    category: str = Field(..., max_length=100)
    amount: float = Field(..., gt=0)
    description: str = Field(default="", max_length=500)
    expense_date: date
    recorded_by: Optional[str] = Field(default=None, max_length=100)
    payment_mode: Literal["CASH", "ONLINE"] = Field(default="CASH")
    approval_status: Literal["APPROVED", "PENDING", "REJECTED"] = Field(default="APPROVED")


class ExpenseStatusUpdate(BaseModel):
    turf_id: uuid.UUID
    approval_status: Literal["APPROVED", "REJECTED"]


class ExpenseResponse(BaseModel):
    expense_id: str
    turf_id: str
    title: str
    category: str
    amount: float
    description: str
    expense_date: str
    recorded_by: str
    recorded_by_id: Optional[str] = None
    payment_mode: str = "CASH"
    approval_status: str = "APPROVED"
    created_at: str


class PartnerAllocationItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Optional[str] = None
    partner_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices("partner_name", "partner", "name"),
    )
    ownership_pct: Decimal = Field(
        ...,
        ge=Decimal("0.01"),
        le=Decimal("100.00"),
        validation_alias=AliasChoices("ownership_pct", "equity_pct", "share_pct"),
    )
    holding_cash: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    status: str = Field(default="Active")


class PartnerShare(BaseModel):
    partner_name: str
    ownership_pct: float
    revenue_share: float = 0.0
    expense_share: float = 0.0
    fee_share: float = 0.0
    profit_share: float
    current_holding_cash: float = 0.0
    net_settlement_due: float = 0.0


class PartnerProfitResponse(BaseModel):
    turf_id: str
    month: int
    year: int
    gross_revenue: float
    total_expenses: float
    platform_fee: float = 0.0
    platform_fee_cap: Optional[float] = None
    net_profit: float
    partners: List[PartnerShare]


class StaffCollectionReportRow(BaseModel):
    staff_name: str
    role: str
    bookings_handled: int
    cash_collected: float
    online_collected: float
    expenses_paid_cash: float
    net_cash_holding: float


class GroundReportRow(BaseModel):
    ground_id: str
    ground_name: str
    bookings_count: int
    hours_booked: float
    revenue: float
    platform_fee: float = 0.0
    share_pct: float


class DateRangeReportResponse(BaseModel):
    turf_id: str
    start_date: str
    end_date: str
    total_revenue: float
    total_bookings: int
    total_hours: float
    platform_fee_total: float = 0.0
    cash_collected: float
    online_collected: float
    cash_pct: float
    online_pct: float
    total_expenses: float
    net_operating_income: float
    ground_breakdown: List[GroundReportRow]
    staff_performance: List[StaffCollectionReportRow]


# ==========================================
# JSON Persistence Helpers (MVP)
# ==========================================

def _get_expenses_file(turf_id: uuid.UUID) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / f"expenses_{turf_id}.json"


def _get_partners_file(turf_id: uuid.UUID) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / f"partners_{turf_id}.json"


def _get_handovers_file(turf_id: uuid.UUID) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / f"handovers_{turf_id}.json"


def _get_staff_holdings_file(turf_id: uuid.UUID) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / f"staff_holdings_{turf_id}.json"


def _normalize_expense_item(item: dict, turf_id: uuid.UUID) -> dict:
    return {
        "expense_id": item.get("expense_id", f"EXP_{uuid.uuid4().hex[:8].upper()}"),
        "turf_id": str(item.get("turf_id", turf_id)),
        "title": item.get("title") or item.get("description") or item.get("category", "Operating Expense"),
        "category": item.get("category", "MISCELLANEOUS"),
        "amount": float(_q2(item.get("amount", 0.0))),
        "description": item.get("description", ""),
        "expense_date": item.get("expense_date", date.today().isoformat()),
        "recorded_by": item.get("recorded_by", "Caretaker"),
        "recorded_by_id": item.get("recorded_by_id"),
        "payment_mode": item.get("payment_mode", "CASH"),
        "approval_status": item.get("approval_status", "APPROVED"),
        "created_at": item.get("created_at", datetime.now(timezone.utc).isoformat()),
    }


def _read_expenses(turf_id: uuid.UUID) -> List[dict]:
    file_path = _get_expenses_file(turf_id)
    if not file_path.exists():
        return []
    try:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            return []
        data = json.loads(content)
        if not isinstance(data, list):
            return []
        return [_normalize_expense_item(x, turf_id) for x in data]
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed reading expenses file %s: %s", file_path, exc)
        return []


def _write_expenses(turf_id: uuid.UUID, records: List[dict]) -> None:
    file_path = _get_expenses_file(turf_id)
    file_path.write_text(json.dumps(records, indent=2), encoding="utf-8")


def _append_expense(turf_id: uuid.UUID, record: dict) -> None:
    existing = _read_expenses(turf_id)
    existing.append(_normalize_expense_item(record, turf_id))
    _write_expenses(turf_id, existing)


def _read_partners(
    turf_id: uuid.UUID,
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> List[dict]:
    file_path = _get_partners_file(turf_id)
    default_single = [{"id": "p-1", "partner_name": "Primary Owner", "name": "Primary Owner", "ownership_pct": 100.0, "equity_pct": 100.0, "holding_cash": 0.0, "status": "Active"}]
    demo_turfs = {
        "00000000-0000-0000-0000-000000000001",
        "11111111-2222-3333-4444-555555555555",
    }
    default_partners = (
        [
            {"id": "p-1", "partner_name": "Imran Bhai (Managing Partner)", "name": "Imran Bhai (Managing Partner)", "ownership_pct": 50.0, "equity_pct": 50.0, "holding_cash": 0.0, "status": "Active"},
            {"id": "p-2", "partner_name": "Raza Partner", "name": "Raza Partner", "ownership_pct": 30.0, "equity_pct": 30.0, "holding_cash": 0.0, "status": "Active"},
            {"id": "p-3", "partner_name": "Zaid Investor", "name": "Zaid Investor", "ownership_pct": 20.0, "equity_pct": 20.0, "holding_cash": 0.0, "status": "Active"},
        ]
        if str(turf_id) in demo_turfs
        else default_single
    )
    if not file_path.exists():
        return default_partners
    try:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            return default_partners
        data = json.loads(content)
        if isinstance(data, list) and len(data) > 0:
            return data
        if isinstance(data, dict):
            versions = data.get("versions")
            if isinstance(versions, dict) and versions:
                if year is not None and month is not None:
                    target_key = f"{year:04d}-{month:02d}"
                    if target_key in versions:
                        return versions[target_key]
                    prior_keys = sorted(k for k in versions.keys() if k <= target_key)
                    if prior_keys:
                        return versions[prior_keys[-1]]
                latest_keys = sorted(versions.keys())
                if latest_keys and isinstance(versions[latest_keys[-1]], list):
                    return versions[latest_keys[-1]]
            if isinstance(data.get("partners"), list) and len(data["partners"]) > 0:
                return data["partners"]
        return default_partners
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed reading partners file %s: %s", file_path, exc)
        return default_partners


def _write_partners(
    turf_id: uuid.UUID,
    partners: List[dict],
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> None:
    file_path = _get_partners_file(turf_id)
    now = datetime.now(timezone.utc)
    eff_year = year or now.year
    eff_month = month or now.month
    period_key = f"{eff_year:04d}-{eff_month:02d}"

    store: Dict[str, Any] = {"partners": partners, "versions": {}}
    if file_path.exists():
        try:
            existing = json.loads(file_path.read_text(encoding="utf-8").strip() or "{}")
            if isinstance(existing, dict):
                store["versions"] = existing.get("versions", {})
            elif isinstance(existing, list) and existing:
                store["versions"]["0000-00"] = existing
        except (json.JSONDecodeError, OSError):
            pass

    store["partners"] = partners
    store["versions"][period_key] = partners
    file_path.write_text(json.dumps(store, indent=2), encoding="utf-8")


def _read_staff_holdings(turf_id: uuid.UUID) -> List[dict]:
    file_path = _get_staff_holdings_file(turf_id)
    default_staff: List[dict] = []
    if not file_path.exists():
        return default_staff
    try:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            return default_staff
        data = json.loads(content)
        return data if isinstance(data, list) else default_staff
    except (json.JSONDecodeError, OSError):
        return default_staff


def _write_staff_holdings(turf_id: uuid.UUID, holdings: List[dict]) -> None:
    file_path = _get_staff_holdings_file(turf_id)
    file_path.write_text(json.dumps(holdings, indent=2), encoding="utf-8")


def _read_handovers(turf_id: uuid.UUID) -> List[dict]:
    file_path = _get_handovers_file(turf_id)
    default_handovers: List[dict] = []
    if not file_path.exists():
        return default_handovers
    try:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            return default_handovers
        data = json.loads(content)
        return data if isinstance(data, list) else default_handovers
    except (json.JSONDecodeError, OSError):
        return default_handovers


def _write_handovers(turf_id: uuid.UUID, records: List[dict]) -> None:
    file_path = _get_handovers_file(turf_id)
    file_path.write_text(json.dumps(records, indent=2), encoding="utf-8")


# ==========================================
# Endpoints
# ==========================================

@router.get("/ledger-summary", response_model=LedgerSummaryResponse)
async def get_ledger_summary(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Computes daily and monthly financial metrics, UPI vs Cash splits, and uncapped ₹20/hr platform fee."""
    turf_id = coerce_uuid(resolve_tenant_scope(current_user, turf_id))
    excluded_booking_statuses = {"HELD", "CANCELLED", "FORFEITED", "NO_SHOW", "NO_SHOW_RELEASED"}
    excluded_escrow_statuses = {"REVERSED_CANCELLED", "OFFSET_RECOVERED", "CANCELLED", "FORFEITED"}

    escrow_stmt = select(EscrowLedger).where(EscrowLedger.turf_id == turf_id)
    escrow_res = await session.execute(escrow_stmt)
    escrow_rows = escrow_res.scalars().all()

    advances_count = len(escrow_rows)
    advances_total = _q2(sum((_q2(r.total_collected) for r in escrow_rows), Decimal("0.00")))
    owner_net_share = _q2(sum((_q2(r.turf_owner_share) for r in escrow_rows), Decimal("0.00")))
    escrow_platform_fee = _q2(
        sum(
            (
                _q2(r.platform_fee)
                for r in escrow_rows
                if (getattr(r, "settlement_status", "") or "").upper() not in excluded_escrow_statuses
            ),
            Decimal("0.00"),
        )
    )

    bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id)
    bal_res = await session.execute(bal_stmt)
    turf_bal = bal_res.scalar_one_or_none()

    offset_stmt = select(OwnerAutoOffsetLedger).where(
        OwnerAutoOffsetLedger.turf_id == turf_id,
        OwnerAutoOffsetLedger.offset_status == "OUTSTANDING",
    )
    offset_res = await session.execute(offset_stmt)
    offset_rows = offset_res.scalars().all()
    auto_offset_balance = _q2(sum((_q2(r.platform_fee_due) for r in offset_rows), Decimal("0.00")))

    if turf_bal and _q2(turf_bal.platform_dues) > auto_offset_balance:
        auto_offset_balance = _q2(turf_bal.platform_dues)

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    soundbox_upi_total = Decimal("0.00")
    cash_total = Decimal("0.00")
    split_total = Decimal("0.00")
    completed_matches_count = 0
    confirmed_booked_hours = Decimal("0.00")

    for b in bookings:
        checkin_status = (getattr(b, "checkin_status", "") or "").upper()
        booking_status = (getattr(b, "status", "") or "").upper()
        if checkin_status not in excluded_booking_statuses and booking_status not in excluded_booking_statuses:
            b_hrs = _booking_duration_hours(b)
            if b_hrs <= Decimal("0.00"):
                b_hrs = Decimal("1.00")
            confirmed_booked_hours = _q2(confirmed_booked_hours + b_hrs)

        if getattr(b, "settled_at", None) is not None and checkin_status not in ("CANCELLED", "FORFEITED"):
            completed_matches_count += 1
            mode = (getattr(b, "payment_mode", None) or getattr(b, "settlement_mode", None) or "UPI_SOUNDBOX").upper()
            settled_amt = _q2(getattr(b, "settled_amount", None) or getattr(b, "balance_due", Decimal("0.00")) or Decimal("0.00"))
            if mode == "UPI_SOUNDBOX":
                soundbox_upi_total = _q2(soundbox_upi_total + settled_amt)
            elif mode == "CASH":
                cash_total = _q2(cash_total + settled_amt)
            elif mode == "SPLIT":
                split_cash = _q2(getattr(b, "cash_amount", None) or Decimal("0.00"))
                split_upi = _q2(getattr(b, "upi_amount", None) or Decimal("0.00"))
                if (split_cash + split_upi) > Decimal("0.00"):
                    cash_total = _q2(cash_total + split_cash)
                    soundbox_upi_total = _q2(soundbox_upi_total + split_upi)
                else:
                    split_total = _q2(split_total + settled_amt)

    hours_platform_fee = _q2(confirmed_booked_hours * PLATFORM_FEE_PER_HOUR_DEC)
    turf_bal_platform_fee = (
        _q2(getattr(turf_bal, "platform_revenue", None)) if turf_bal else Decimal("0.00")
    )
    uncapped_platform_fee = _q2(max(escrow_platform_fee, turf_bal_platform_fee, hours_platform_fee))

    today_total_revenue = _q2(advances_total + soundbox_upi_total + cash_total + split_total)

    from backend.app.services.tenant_config import get_turf_advance_per_hour
    adv_per_hour = await get_turf_advance_per_hour(session, turf_id)

    return LedgerSummaryResponse(
        turf_id=turf_id,
        advances_count=advances_count,
        advances_total=float(advances_total),
        owner_net_share=float(owner_net_share),
        platform_fee_total=float(uncapped_platform_fee),
        monthly_platform_fee=float(uncapped_platform_fee),
        monthly_fee_cap=None,
        is_cap_reached=False,
        fee_cap_progress=0.0,
        soundbox_upi_total=float(soundbox_upi_total),
        cash_total=float(cash_total),
        split_total=float(split_total),
        auto_offset_balance=float(auto_offset_balance),
        today_total_revenue=float(today_total_revenue),
        completed_matches_count=completed_matches_count,
        confirmed_booked_hours=float(confirmed_booked_hours),
        advance_per_hour=float(adv_per_hour),
    )


@router.get("/financial-snapshot", response_model=FinancialSnapshotResponse)
@router.get("/dashboard-snapshot", response_model=FinancialSnapshotResponse)
async def get_financial_snapshot(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    month: Optional[int] = Query(default=None, ge=1, le=12, description="Target month (1-12)"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100, description="Target year"),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Calculates the 8-metric financial snapshot for the TurfBox Owner Dashboard."""
    turf_id = coerce_uuid(resolve_tenant_scope(current_user, turf_id))
    now = datetime.now(timezone.utc)
    target_month = month or now.month
    target_year = year or now.year

    escrow_stmt = select(EscrowLedger).where(EscrowLedger.turf_id == turf_id)
    escrow_res = await session.execute(escrow_stmt)
    escrow_rows = escrow_res.scalars().all()

    escrow_net = Decimal("0.00")
    for r in escrow_rows:
        c_dt = getattr(r, "created_at", None)
        if c_dt is None or (c_dt.month == target_month and c_dt.year == target_year):
            escrow_net += _q2(r.turf_owner_share if r.turf_owner_share is not None else r.total_collected)

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    cash_collected = Decimal("0.00")
    online_booking_collected = Decimal("0.00")
    pending_approval = 0
    revenue_by_ground_dec: Dict[str, Decimal] = {
        "MCGA": Decimal("0.00"),
        "MCGB": Decimal("0.00"),
        "MCGC": Decimal("0.00"),
    }

    for b in bookings:
        b_dt = getattr(b, "settled_at", None) or getattr(b, "created_at", None)
        if b_dt is not None and (b_dt.month != target_month or b_dt.year != target_year):
            continue

        checkin_status = getattr(b, "checkin_status", "") or ""
        if checkin_status in ("CANCELLED", "FORFEITED"):
            continue

        meta = _BOOKING_EXT_METADATA.get(str(b.id), {})
        b_ground = meta.get("ground_id")
        if not b_ground:
            if b.pitch_id == coerce_uuid(f"{turf_id}-MCGB"):
                b_ground = "MCGB"
            elif b.pitch_id == coerce_uuid(f"{turf_id}-MCGC"):
                b_ground = "MCGC"
            else:
                b_ground = "MCGA"
        b_ground = b_ground.upper()
        if b_ground not in revenue_by_ground_dec:
            revenue_by_ground_dec[b_ground] = Decimal("0.00")

        adv = _q2(b.advance_paid)
        due = _q2(b.balance_due)
        mode = (getattr(b, "payment_mode", None) or getattr(b, "settlement_mode", None) or "UPI_SOUNDBOX").upper()
        is_settled = getattr(b, "settled_at", None) is not None and checkin_status not in ("CANCELLED", "FORFEITED")

        if not is_settled and due > Decimal("0.00"):
            pending_approval += 1

        if is_settled:
            settled_val = _q2(getattr(b, "settled_amount", None) or getattr(b, "balance_due", Decimal("0.00")) or Decimal("0.00"))
            if mode == "CASH":
                cash_collected += settled_val
                online_booking_collected += adv
            else:
                online_booking_collected += adv + settled_val

            booking_total_rev = _q2(meta.get("total_amount", adv + settled_val))
            revenue_by_ground_dec[b_ground] = _q2(revenue_by_ground_dec[b_ground] + booking_total_rev)
        else:
            if mode == "CASH":
                cash_collected += adv
            else:
                online_booking_collected += adv
            booking_total_rev = _q2(meta.get("total_amount", adv + due))
            revenue_by_ground_dec[b_ground] = _q2(revenue_by_ground_dec[b_ground] + booking_total_rev)

    online_collected_net = _q2(max(online_booking_collected, escrow_net))
    cash_collected = _q2(cash_collected)
    revenue_approved = _q2(
        max(
            cash_collected + online_collected_net,
            sum(revenue_by_ground_dec.values(), Decimal("0.00")),
        )
    )

    raw_expenses = _read_expenses(turf_id)
    total_expenses = Decimal("0.00")
    for item in raw_expenses:
        if item.get("approval_status", "APPROVED") == "REJECTED":
            continue
        try:
            exp_date = date.fromisoformat(item["expense_date"])
        except (KeyError, ValueError):
            continue
        if exp_date.month == target_month and exp_date.year == target_year:
            total_expenses += _q2(item.get("amount", 0.0))

    total_expenses = _q2(total_expenses)
    net_revenue = _q2(revenue_approved - total_expenses)
    current_holding_cash = _q2(cash_collected - total_expenses)
    physical_cash_with_staff = _q2(max(Decimal("0.00"), cash_collected - total_expenses))

    return FinancialSnapshotResponse(
        turf_id=turf_id,
        month=target_month,
        year=target_year,
        revenue_approved=float(revenue_approved),
        cash_collected=float(cash_collected),
        online_collected_net=float(online_collected_net),
        physical_cash_with_staff=float(physical_cash_with_staff),
        pending_approval=pending_approval,
        total_expenses=float(total_expenses),
        net_revenue=float(net_revenue),
        current_holding_cash=float(current_holding_cash),
        revenue_by_ground={k: float(_q2(v)) for k, v in revenue_by_ground_dec.items()},
        cash_vs_online={
            "cash": float(cash_collected),
            "online": float(online_collected_net),
        },
    )


# ==========================================
# Cash Handover Endpoints
# ==========================================

@router.get("/cash-handovers", response_model=CashHandoverOverviewResponse)
async def get_cash_handover_overview(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Returns live 'Who's Holding Money' staff cards and handover request ledger."""
    turf_id = coerce_uuid(resolve_tenant_scope(current_user, turf_id))
    holdings = _read_staff_holdings(turf_id)
    handovers = _read_handovers(turf_id)

    total_cash = _q2(sum((_q2(h.get("cash_in_hand", 0.0)) for h in holdings), Decimal("0.00")))
    total_pending = _q2(
        sum(
            (_q2(r.get("amount", 0.0)) for r in handovers if r.get("status") == "PENDING"),
            Decimal("0.00"),
        )
    )

    return CashHandoverOverviewResponse(
        turf_id=str(turf_id),
        total_physical_cash=float(total_cash),
        total_pending_handover=float(total_pending),
        staff_holdings=[StaffHoldingItem(**h) for h in holdings],
        handovers=[HandoverRecordResponse(**r) for r in handovers],
    )


@staff_router.post("/cash-handovers", response_model=CashHandoverOverviewResponse, status_code=status.HTTP_201_CREATED)
async def create_cash_handover_request(
    payload: HandoverRequestCreate,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Creates a new cash handover request attributed strictly to the authenticated staff member."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))
    holdings = _read_staff_holdings(payload.turf_id)
    handovers = _read_handovers(payload.turf_id)

    derived_from_staff = current_user.name
    amt_dec = _q2(payload.amount)

    staff_entry = None
    for s in holdings:
        if s["staff_name"].lower() == derived_from_staff.lower():
            staff_entry = s
            break

    if staff_entry is not None:
        cash_in_hand = _q2(staff_entry.get("cash_in_hand", 0.0))
        pending_handover = _q2(staff_entry.get("pending_handover", 0.0))
        available_cash = max(Decimal("0.00"), cash_in_hand - pending_handover)
        if amt_dec > available_cash:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Requested handover amount (₹{amt_dec:.2f}) exceeds available cash in hand (₹{available_cash:.2f}).",
            )
        staff_entry["pending_handover"] = float(_q2(pending_handover + amt_dec))
    else:
        holdings.append({
            "staff_name": derived_from_staff,
            "role": current_user.role.title(),
            "cash_in_hand": float(amt_dec),
            "pending_handover": float(amt_dec),
        })

    new_record = {
        "handover_id": f"HND_{uuid.uuid4().hex[:6].upper()}",
        "turf_id": str(payload.turf_id),
        "from_staff": derived_from_staff,
        "from_staff_id": current_user.id,
        "to_recipient": payload.to_recipient,
        "amount": float(amt_dec),
        "notes": payload.notes or "",
        "status": "PENDING",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "acted_at": None,
        "acted_by": None,
    }
    handovers.insert(0, new_record)

    _write_staff_holdings(payload.turf_id, holdings)
    _write_handovers(payload.turf_id, handovers)

    return await get_cash_handover_overview(turf_id=payload.turf_id, current_user=current_user)


@router.post("/cash-handovers/{handover_id}/action", response_model=CashHandoverOverviewResponse)
async def act_on_cash_handover(
    handover_id: str,
    payload: HandoverActionRequest,
    _user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Atomically approves or rejects a pending cash handover and updates staff/owner holding balances."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(_user, payload.turf_id))
    holdings = _read_staff_holdings(payload.turf_id)
    handovers = _read_handovers(payload.turf_id)

    target = None
    for item in handovers:
        if item.get("handover_id") == handover_id:
            target = item
            break

    if not target:
        raise HTTPException(status_code=404, detail="Handover request not found")

    if target.get("status") != "PENDING":
        raise HTTPException(status_code=400, detail=f"Handover already {target.get('status')}")

    amt = _q2(target.get("amount", 0.0))
    from_name = target.get("from_staff", "")
    to_name = target.get("to_recipient", "")

    if payload.action == "APPROVE":
        target["status"] = "APPROVED"
        for s in holdings:
            if s["staff_name"].lower() == from_name.lower():
                s["cash_in_hand"] = float(_q2(max(Decimal("0.00"), _q2(s.get("cash_in_hand", 0.0)) - amt)))
                s["pending_handover"] = float(_q2(max(Decimal("0.00"), _q2(s.get("pending_handover", 0.0)) - amt)))
                break

        recipient_found = False
        for s in holdings:
            if s["staff_name"].lower() == to_name.lower():
                s["cash_in_hand"] = float(_q2(_q2(s.get("cash_in_hand", 0.0)) + amt))
                recipient_found = True
                break
        if not recipient_found:
            holdings.append({
                "staff_name": to_name,
                "role": "Managing Partner",
                "cash_in_hand": float(amt),
                "pending_handover": 0.0,
            })
    else:
        target["status"] = "REJECTED"
        for s in holdings:
            if s["staff_name"].lower() == from_name.lower():
                s["pending_handover"] = float(_q2(max(Decimal("0.00"), _q2(s.get("pending_handover", 0.0)) - amt)))
                break

    target["acted_at"] = datetime.now(timezone.utc).isoformat()
    target["acted_by"] = _user.name if isinstance(_user, UserAuthProfile) else payload.acted_by

    _write_staff_holdings(payload.turf_id, holdings)
    _write_handovers(payload.turf_id, handovers)

    return await get_cash_handover_overview(turf_id=payload.turf_id, current_user=_user)


@router.post("/shift-close", response_model=ShiftCloseResponse, status_code=status.HTTP_201_CREATED)
async def close_caretaker_shift(
    payload: ShiftCloseRequest,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Audits caretaker cash drawer handover and flags any cash shortfall immediately."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))
    variance_dec = _q2(_q2(payload.actual_cash_counted) - _q2(payload.expected_cash))
    variance = float(variance_dec)
    if variance_dec == Decimal("0.00"):
        variance_status: Literal["BALANCED", "SHORTFALL", "SURPLUS"] = "BALANCED"
    elif variance_dec < Decimal("0.00"):
        variance_status = "SHORTFALL"
    else:
        variance_status = "SURPLUS"

    shortfall_alert = variance_dec < Decimal("0.00")
    now = datetime.now(timezone.utc)
    handover_id = f"SHF_{uuid.uuid4().hex[:8].upper()}"

    if shortfall_alert:
        logger.warning(
            "Cash shortfall detected for turf %s by %s: variance ₹%.2f",
            payload.turf_id,
            payload.caretaker_name,
            variance,
        )

    await ws_manager.broadcast_event(
        turf_id=str(payload.turf_id),
        event_type="SHIFT_CLOSED",
        data={
            "handover_id": handover_id,
            "caretaker_name": payload.caretaker_name,
            "variance": variance,
            "variance_status": variance_status,
            "shortfall_alert": shortfall_alert,
        },
    )

    return ShiftCloseResponse(
        handover_id=handover_id,
        turf_id=payload.turf_id,
        caretaker_name=payload.caretaker_name,
        shift_start=payload.shift_start,
        shift_end=payload.shift_end,
        expected_cash=payload.expected_cash,
        actual_cash_counted=payload.actual_cash_counted,
        variance=variance,
        variance_status=variance_status,
        shortfall_alert=shortfall_alert,
        closed_at=now,
        notes=payload.notes,
    )


@router.post("/bulk-block", response_model=BulkBlockResponse)
async def bulk_block_slots(
    payload: BulkBlockRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Blocks multiple available slots across a date/time window for maintenance, rain, or tournaments."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be after start_time")

    resolved_pitch_uuids: Optional[List[uuid.UUID]] = None
    if payload.pitch_ids:
        resolved_pitch_uuids = []
        unresolved_codes: Set[str] = set()
        for p in payload.pitch_ids:
            try:
                resolved_pitch_uuids.append(uuid.UUID(str(p)))
            except ValueError:
                unresolved_codes.add(str(p).upper())
        if unresolved_codes:
            pitches_res = await session.execute(
                select(Pitch).where(Pitch.turf_id == payload.turf_id)
            )
            for pitch in pitches_res.scalars().all():
                p_name_upper = pitch.name.upper()
                for code in unresolved_codes:
                    if (
                        code in p_name_upper
                        or (code == "MCGA" and ("A" in p_name_upper or "7S" in p_name_upper))
                        or (code == "MCGB" and ("B" in p_name_upper or "5S" in p_name_upper))
                        or (code == "MCGC" and ("C" in p_name_upper or "CRICKET" in p_name_upper or "BOX" in p_name_upper))
                    ):
                        resolved_pitch_uuids.append(pitch.id)

    stmt = select(Slot).where(
        Slot.turf_id == payload.turf_id,
        Slot.start_time >= payload.start_time,
        Slot.end_time <= payload.end_time,
    )
    if resolved_pitch_uuids is not None:
        if resolved_pitch_uuids:
            stmt = stmt.where(Slot.pitch_id.in_(resolved_pitch_uuids))
        else:
            stmt = stmt.where(False)

    result = await session.execute(stmt)
    slots = result.scalars().all()

    day_abbrs = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}
    selected_day_indices: Optional[Set[int]] = None
    if payload.selected_days:
        selected_day_indices = set()
        for d in payload.selected_days:
            clean_d = str(d)[:3].upper()
            if clean_d in day_abbrs:
                selected_day_indices.add(day_abbrs[clean_d])

    blocked_ids: List[str] = []
    now = datetime.now(timezone.utc)
    for slot in slots:
        if selected_day_indices is not None and slot.start_time.weekday() not in selected_day_indices:
            continue
        if slot.status in ("AVAILABLE", "HELD"):
            slot.status = "BLOCKED"
            slot.updated_at = now
            blocked_ids.append(str(slot.id))

    await session.commit()

    await ws_manager.broadcast_event(
        turf_id=str(payload.turf_id),
        event_type="SLOTS_BULK_BLOCKED",
        data={
            "blocked_count": len(blocked_ids),
            "slot_ids": blocked_ids,
            "reason": payload.reason,
        },
    )

    return BulkBlockResponse(
        turf_id=payload.turf_id,
        blocked_count=len(blocked_ids),
        reason=payload.reason,
        slot_ids=blocked_ids,
    )


@router.get("/vouchers", response_model=List[VoucherItemResponse])
async def list_turf_vouchers(
    turf_id: uuid.UUID = Query(..., description="Turf UUID"),
    phone: Optional[str] = Query(None, description="Optional customer phone filter"),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Queries single-venue store credit vouchers (90-day Golden Match Passes & 30-day Tier-1 credits)."""
    turf_id = coerce_uuid(resolve_tenant_scope(current_user, turf_id))
    stmt = select(CreditVoucher).where(CreditVoucher.turf_id == turf_id)
    if phone:
        clean_phone = phone.strip()
        stmt = stmt.where(CreditVoucher.customer_phone.contains(clean_phone))

    stmt = stmt.order_by(CreditVoucher.created_at.desc())
    result = await session.execute(stmt)
    vouchers = result.scalars().all()

    return [
        VoucherItemResponse(
            voucher_id=str(v.id),
            turf_id=str(v.turf_id),
            customer_phone=v.customer_phone,
            amount=float(_q2(v.amount)),
            status=v.status,
            expires_at=v.expires_at.isoformat() if v.expires_at else "",
            created_at=v.created_at.isoformat() if getattr(v, "created_at", None) else None,
            redeemed_at=v.redeemed_at.isoformat() if getattr(v, "redeemed_at", None) else None,
        )
        for v in vouchers
    ]


@router.post("/vouchers", response_model=VoucherItemResponse, status_code=status.HTTP_201_CREATED)
async def create_turf_voucher(
    payload: CreateVoucherRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Creates a new single-venue store credit voucher."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))
    now = datetime.now(timezone.utc)
    voucher = CreditVoucher(
        id=uuid.uuid4(),
        turf_id=payload.turf_id,
        customer_phone=payload.customer_phone.strip(),
        amount=_q2(payload.amount),
        status="ACTIVE",
        expires_at=now + timedelta(days=payload.expires_days),
        created_at=now,
    )
    if payload.code and hasattr(voucher, "code"):
        voucher.code = payload.code.strip().upper()

    session.add(voucher)
    await session.commit()
    await session.refresh(voucher)

    return VoucherItemResponse(
        voucher_id=str(voucher.id),
        turf_id=str(voucher.turf_id),
        customer_phone=voucher.customer_phone,
        amount=float(_q2(voucher.amount)),
        status=voucher.status,
        expires_at=voucher.expires_at.isoformat() if voucher.expires_at else "",
        created_at=voucher.created_at.isoformat() if getattr(voucher, "created_at", None) else None,
        redeemed_at=voucher.redeemed_at.isoformat() if getattr(voucher, "redeemed_at", None) else None,
    )


@router.post("/vouchers/{voucher_id}/redeem", response_model=VoucherItemResponse)
async def redeem_turf_voucher(
    voucher_id: str,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Redeems an active single-venue credit voucher."""
    voucher: Optional[CreditVoucher] = None
    try:
        v_uuid = uuid.UUID(voucher_id)
        stmt = select(CreditVoucher).where(CreditVoucher.id == v_uuid).with_for_update()
        res = await session.execute(stmt)
        voucher = res.scalar_one_or_none()
    except ValueError:
        pass

    if not voucher:
        stmt = (
            select(CreditVoucher)
            .where(CreditVoucher.code == voucher_id.upper())
            .with_for_update()
        )
        res = await session.execute(stmt)
        voucher = res.scalar_one_or_none()

    if not voucher:
        clean_prefix = voucher_id.upper().replace("VCH-", "")
        stmt = (
            select(CreditVoucher)
            .where(cast(CreditVoucher.id, String).startswith(clean_prefix.lower()))
            .with_for_update()
        )
        res = await session.execute(stmt)
        voucher = res.scalar_one_or_none()

    if not voucher:
        raise HTTPException(status_code=404, detail="Voucher not found")

    resolve_tenant_scope(current_user, voucher.turf_id)

    if voucher.status == "REDEEMED":
        raise HTTPException(status_code=400, detail="Voucher already redeemed")

    now = datetime.now(timezone.utc)
    if voucher.expires_at and voucher.expires_at < now:
        raise HTTPException(status_code=400, detail="Voucher has expired")

    voucher.status = "REDEEMED"
    voucher.redeemed_at = now
    await session.commit()
    await session.refresh(voucher)

    return VoucherItemResponse(
        voucher_id=str(voucher.id),
        turf_id=str(voucher.turf_id),
        customer_phone=voucher.customer_phone,
        amount=float(_q2(voucher.amount)),
        status=voucher.status,
        expires_at=voucher.expires_at.isoformat() if voucher.expires_at else "",
        created_at=voucher.created_at.isoformat() if getattr(voucher, "created_at", None) else None,
        redeemed_at=voucher.redeemed_at.isoformat() if getattr(voucher, "redeemed_at", None) else None,
    )


@router.post("/flash-fill", response_model=FlashFillResponse)
async def trigger_flash_fill(
    payload: FlashFillRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Applies a dead-hour or last-minute discount rate to an open/forfeited slot and broadcasts alert."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))
    stmt = (
        select(Slot)
        .where(Slot.id == payload.slot_id, Slot.turf_id == payload.turf_id)
        .with_for_update()
    )
    result = await session.execute(stmt)
    slot = result.scalar_one_or_none()

    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found for given turf")

    if slot.status not in ("AVAILABLE", "FORFEITED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Flash-Fill can only target AVAILABLE or FORFEITED slots (current state: {slot.status})",
        )

    previous_price = float(_q2(slot.price))
    slot.price = _q2(payload.discount_rate)
    if slot.status == "FORFEITED":
        slot.status = "AVAILABLE"
    slot.updated_at = datetime.now(timezone.utc)
    await session.commit()

    await ws_manager.broadcast_event(
        turf_id=str(payload.turf_id),
        event_type="FLASH_FILL_ACTIVE",
        data={
            "slot_id": str(slot.id),
            "previous_price": previous_price,
            "discount_rate": payload.discount_rate,
            "status": slot.status,
        },
    )

    return FlashFillResponse(
        status="flash_fill_broadcasted",
        slot_id=str(slot.id),
        turf_id=str(payload.turf_id),
        previous_price=previous_price,
        discount_rate=payload.discount_rate,
        broadcast_sent=True,
    )


# ==========================================
# Expenses Endpoints
# ==========================================

@router.post("/expenses", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
async def log_turf_expense(
    payload: ExpenseCreate,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Logs a turf operating expense to data/expenses_{turf_id}.json with maker-checker enforcement."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))
    expense_id = f"EXP_{uuid.uuid4().hex[:8].upper()}"
    created_at = datetime.now(timezone.utc).isoformat()
    resolved_title = (payload.title or payload.description or payload.category).strip()

    is_owner = (current_user.role or "").upper() == "OWNER"
    enforced_approval_status = payload.approval_status if is_owner else "PENDING"

    record = {
        "expense_id": expense_id,
        "turf_id": str(payload.turf_id),
        "title": resolved_title,
        "category": payload.category,
        "amount": float(_q2(payload.amount)),
        "description": payload.description or resolved_title,
        "expense_date": payload.expense_date.isoformat(),
        "recorded_by": current_user.name,
        "recorded_by_id": current_user.id,
        "payment_mode": payload.payment_mode,
        "approval_status": enforced_approval_status,
        "created_at": created_at,
    }
    _append_expense(payload.turf_id, record)

    return ExpenseResponse(**record)


@router.patch("/expenses/{expense_id}/status", response_model=ExpenseResponse)
async def update_expense_approval_status(
    expense_id: str,
    payload: ExpenseStatusUpdate,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Updates the approval status (APPROVED / REJECTED) of an operating expense."""
    payload.turf_id = coerce_uuid(resolve_tenant_scope(current_user, payload.turf_id))
    records = _read_expenses(payload.turf_id)
    updated_item = None
    for item in records:
        if item.get("expense_id") == expense_id:
            if (
                (current_user.role or "").upper() == "MANAGER"
                and item.get("recorded_by_id")
                and item.get("recorded_by_id") == current_user.id
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Maker-checker violation: Managers cannot self-approve expenses they recorded.",
                )
            item["approval_status"] = payload.approval_status
            updated_item = item
            break

    if not updated_item:
        raise HTTPException(status_code=404, detail="Expense record not found")

    _write_expenses(payload.turf_id, records)
    return ExpenseResponse(**updated_item)


@router.get("/expenses", response_model=List[ExpenseResponse])
async def get_turf_expenses(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    start_date: Optional[date] = Query(None, description="Optional start date inclusive"),
    end_date: Optional[date] = Query(None, description="Optional end date inclusive"),
    category: Optional[str] = Query(None, description="Optional expense category filter"),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Lists turf operating expenses with optional date range and category filters."""
    turf_id = coerce_uuid(resolve_tenant_scope(current_user, turf_id))
    raw_expenses = _read_expenses(turf_id)
    filtered: List[ExpenseResponse] = []

    for item in raw_expenses:
        try:
            exp_date = date.fromisoformat(item["expense_date"])
        except (KeyError, ValueError):
            continue

        if start_date and exp_date < start_date:
            continue
        if end_date and exp_date > end_date:
            continue
        if category and item.get("category") != category:
            continue

        filtered.append(ExpenseResponse(**item))

    filtered.sort(key=lambda x: (x.expense_date, x.created_at), reverse=True)
    return filtered


# ==========================================
# Partner Profit & Reports Endpoints
# ==========================================

@router.get("/partner-profit", response_model=PartnerProfitResponse)
async def get_partner_profit_split(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    month: int = Query(..., ge=1, le=12, description="Target month (1-12)"),
    year: int = Query(..., ge=2000, le=2100, description="Target year"),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Computes monthly gross revenue, approved expenses, uncapped ₹20/hr PitchBox fee, and partner profit splits."""
    turf_id = coerce_uuid(resolve_tenant_scope(current_user, turf_id))
    excluded_booking_statuses = {"HELD", "CANCELLED", "FORFEITED", "NO_SHOW", "NO_SHOW_RELEASED"}
    excluded_escrow_statuses = {"REVERSED_CANCELLED", "OFFSET_RECOVERED", "CANCELLED", "FORFEITED"}

    escrow_stmt = select(EscrowLedger).where(EscrowLedger.turf_id == turf_id)
    escrow_res = await session.execute(escrow_stmt)
    escrow_rows = escrow_res.scalars().all()

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    invalid_booking_ids = {
        getattr(b, "id", None)
        for b in bookings
        if (getattr(b, "checkin_status", "") or "").upper() in excluded_booking_statuses
        or (getattr(b, "status", "") or "").upper() in excluded_booking_statuses
    } - {None}

    advances_total = Decimal("0.00")
    filtered_escrow_rows = []
    for r in escrow_rows:
        settlement_status = (getattr(r, "settlement_status", "") or "").upper()
        if settlement_status in excluded_escrow_statuses:
            continue
        if getattr(r, "booking_id", None) in invalid_booking_ids:
            continue
        created_dt = getattr(r, "created_at", None)
        if created_dt is None or (created_dt.month == month and created_dt.year == year):
            advances_total = _q2(advances_total + _q2(getattr(r, "total_collected", Decimal("0.00"))))
            filtered_escrow_rows.append(r)

    escrow_platform_fee = _q2(
        sum(
            (
                _q2(getattr(r, "platform_fee", Decimal("0.00")))
                for r in filtered_escrow_rows
                if getattr(r, "platform_fee", None) is not None
            ),
            Decimal("0.00"),
        )
    )

    settlement_total = Decimal("0.00")
    confirmed_booked_hours = Decimal("0.00")
    for b in bookings:
        b_dt = getattr(b, "settled_at", None) or getattr(b, "created_at", None)
        if b_dt is not None and (b_dt.month != month or b_dt.year != year):
            continue
        checkin_status = (getattr(b, "checkin_status", "") or "").upper()
        booking_status = (getattr(b, "status", "") or "").upper()
        if checkin_status in excluded_booking_statuses or booking_status in excluded_booking_statuses:
            continue
        confirmed_booked_hours = _q2(confirmed_booked_hours + _booking_duration_hours(b))
        if getattr(b, "settled_at", None) is not None:
            settled_amt = _q2(getattr(b, "settled_amount", None) or getattr(b, "balance_due", Decimal("0.00")) or Decimal("0.00"))
            settlement_total = _q2(settlement_total + settled_amt)

    hours_platform_fee = _q2(confirmed_booked_hours * PLATFORM_FEE_PER_HOUR_DEC)
    platform_fee = _q2(max(escrow_platform_fee, hours_platform_fee))

    gross_revenue = _q2(advances_total + settlement_total)

    raw_expenses = _read_expenses(turf_id)
    total_expenses = Decimal("0.00")
    for item in raw_expenses:
        if item.get("approval_status") != "APPROVED":
            continue
        try:
            exp_date = date.fromisoformat(item["expense_date"])
        except (KeyError, ValueError):
            continue
        if exp_date.month == month and exp_date.year == year:
            total_expenses = _q2(total_expenses + _q2(item.get("amount", 0.0)))

    total_expenses = _q2(total_expenses)
    net_profit = _q2(gross_revenue - total_expenses - platform_fee)

    partner_configs = _read_partners(turf_id, year=year, month=month)
    temp_shares = []
    for p in partner_configs:
        name = str(p.get("partner_name") or p.get("name") or "Partner")
        pct = _q2(p.get("ownership_pct") if p.get("ownership_pct") is not None else p.get("equity_pct", 0.0))
        holding_cash = _q2(p.get("holding_cash", 0.0))
        rev_share = _q2((gross_revenue * pct) / Decimal("100.00"))
        exp_share = _q2((total_expenses * pct) / Decimal("100.00"))
        fee_share = _q2((platform_fee * pct) / Decimal("100.00"))
        share = _q2((net_profit * pct) / Decimal("100.00"))
        temp_shares.append({
            "partner_name": name,
            "ownership_pct": pct,
            "revenue_share": rev_share,
            "expense_share": exp_share,
            "fee_share": fee_share,
            "profit_share": share,
            "current_holding_cash": holding_cash,
        })

    if temp_shares:
        total_profit_allocated = _q2(sum((item["profit_share"] for item in temp_shares), Decimal("0.00")))
        remainder_profit = _q2(net_profit - total_profit_allocated)
        if remainder_profit != Decimal("0.00"):
            temp_shares[0]["profit_share"] = _q2(temp_shares[0]["profit_share"] + remainder_profit)

        total_rev_allocated = _q2(sum((item["revenue_share"] for item in temp_shares), Decimal("0.00")))
        remainder_rev = _q2(gross_revenue - total_rev_allocated)
        if remainder_rev != Decimal("0.00"):
            temp_shares[0]["revenue_share"] = _q2(temp_shares[0]["revenue_share"] + remainder_rev)

        total_exp_allocated = _q2(sum((item["expense_share"] for item in temp_shares), Decimal("0.00")))
        remainder_exp = _q2(total_expenses - total_exp_allocated)
        if remainder_exp != Decimal("0.00"):
            temp_shares[0]["expense_share"] = _q2(temp_shares[0]["expense_share"] + remainder_exp)

        total_fee_allocated = _q2(sum((item["fee_share"] for item in temp_shares), Decimal("0.00")))
        remainder_fee = _q2(platform_fee - total_fee_allocated)
        if remainder_fee != Decimal("0.00"):
            temp_shares[0]["fee_share"] = _q2(temp_shares[0]["fee_share"] + remainder_fee)

    partners: List[PartnerShare] = []
    for item in temp_shares:
        net_due = _q2(item["profit_share"] - item["current_holding_cash"])
        partners.append(
            PartnerShare(
                partner_name=item["partner_name"],
                ownership_pct=float(item["ownership_pct"]),
                revenue_share=float(item["revenue_share"]),
                expense_share=float(item["expense_share"]),
                fee_share=float(item["fee_share"]),
                profit_share=float(item["profit_share"]),
                current_holding_cash=float(item["current_holding_cash"]),
                net_settlement_due=float(net_due),
            )
        )

    return PartnerProfitResponse(
        turf_id=str(turf_id),
        month=month,
        year=year,
        gross_revenue=float(gross_revenue),
        total_expenses=float(total_expenses),
        platform_fee=float(platform_fee),
        platform_fee_cap=None,
        net_profit=float(net_profit),
        partners=partners,
    )


@router.get("/reports", response_model=DateRangeReportResponse)
async def get_date_range_analytics_report(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    start_date: Optional[date] = Query(default=None, description="Start date YYYY-MM-DD"),
    end_date: Optional[date] = Query(default=None, description="End date YYYY-MM-DD"),
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER")),
):
    """Generates date-range analytics: ground-wise revenue, Cash vs Online split, and staff collection performance."""
    turf_id = coerce_uuid(resolve_tenant_scope(current_user, turf_id))
    today = date.today()
    s_date = start_date or today.replace(day=1)
    e_date = end_date or today

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    ground_stats: Dict[str, Dict[str, Any]] = {
        "MCGA": {"count": 0, "hours": 0.0, "revenue": Decimal("0.00")},
        "MCGB": {"count": 0, "hours": 0.0, "revenue": Decimal("0.00")},
        "MCGC": {"count": 0, "hours": 0.0, "revenue": Decimal("0.00")},
    }

    cash_collected = Decimal("0.00")
    online_collected = Decimal("0.00")
    total_bookings = 0

    for b in bookings:
        b_dt = getattr(b, "settled_at", None) or getattr(b, "created_at", None)
        if b_dt is not None:
            b_d = b_dt.date()
            if b_d < s_date or b_d > e_date:
                continue

        checkin_status = (getattr(b, "checkin_status", "") or "").upper()
        booking_status = (getattr(b, "status", "") or "").upper()
        if checkin_status in ("CANCELLED", "FORFEITED", "NO_SHOW", "NO_SHOW_RELEASED") or booking_status in ("CANCELLED", "FORFEITED", "NO_SHOW", "NO_SHOW_RELEASED"):
            continue

        meta = _BOOKING_EXT_METADATA.get(str(b.id), {})
        b_ground = (meta.get("ground_id") or getattr(b, "ground_id", None) or "MCGA").upper()
        if b_ground not in ground_stats:
            ground_stats[b_ground] = {"count": 0, "hours": 0.0, "revenue": Decimal("0.00")}

        adv = _q2(b.advance_paid)
        due = _q2(b.balance_due)
        mode = (b.payment_mode or "UPI_SOUNDBOX").upper()
        is_settled = getattr(b, "settled_at", None) is not None and checkin_status not in ("CANCELLED", "FORFEITED")

        if is_settled:
            settled_val = _q2(getattr(b, "settled_amount", None) or due)
            total_amt = _q2(meta.get("total_amount", getattr(b, "total_amount", None) or (adv + settled_val)))
            if mode == "CASH":
                cash_collected += settled_val
                online_collected += adv
            elif mode == "SPLIT":
                split_c = _q2(getattr(b, "cash_amount", None) or Decimal("0.00"))
                split_u = _q2(getattr(b, "upi_amount", None) or Decimal("0.00"))
                if (split_c + split_u) > Decimal("0.00"):
                    cash_collected += split_c
                    online_collected += split_u
                else:
                    online_collected += adv + settled_val
            else:
                online_collected += adv + settled_val
        else:
            total_amt = _q2(meta.get("total_amount", getattr(b, "total_amount", None) or (adv + due)))
            if mode == "CASH":
                cash_collected += adv
            elif mode == "SPLIT":
                cash_collected += _q2(getattr(b, "cash_amount", None) or Decimal("0.00"))
                online_collected += _q2(getattr(b, "upi_amount", None) or Decimal("0.00"))
            else:
                online_collected += adv

        b_hours = _booking_duration_hours(b)
        if b_hours <= Decimal("0.00"):
            b_hours = Decimal("1.00")

        ground_stats[b_ground]["count"] += 1
        ground_stats[b_ground]["hours"] += float(b_hours)
        ground_stats[b_ground]["revenue"] = _q2(ground_stats[b_ground]["revenue"] + total_amt)
        total_bookings += 1

    total_revenue = _q2(sum((g["revenue"] for g in ground_stats.values()), Decimal("0.00")))
    total_hours = round(sum(g["hours"] for g in ground_stats.values()), 1)
    platform_fee_total = _q2(Decimal(str(total_hours)) * PLATFORM_FEE_PER_HOUR_DEC)

    ground_labels = {
        "MCGA": "Ground MCGA (7v7 Turf A)",
        "MCGB": "Ground MCGB (5v5 Turf B)",
        "MCGC": "Ground MCGC (Box Cricket)",
        "FULL_7S": "7s/9s Full Ground",
    }

    ordered_gids = ["MCGA", "MCGB", "MCGC"] + [k for k in ground_stats.keys() if k not in ("MCGA", "MCGB", "MCGC")]
    ground_breakdown: List[GroundReportRow] = []
    for gid in ordered_gids:
        st = ground_stats[gid]
        rev = _q2(st["revenue"])
        g_hrs = round(st["hours"], 1)
        g_fee = _q2(Decimal(str(g_hrs)) * PLATFORM_FEE_PER_HOUR_DEC)
        pct = float(_q2((rev / total_revenue) * Decimal("100.00"))) if total_revenue > Decimal("0.00") else 0.0
        ground_breakdown.append(
            GroundReportRow(
                ground_id=gid,
                ground_name=ground_labels.get(gid, gid),
                bookings_count=int(st["count"]),
                hours_booked=g_hrs,
                revenue=float(rev),
                platform_fee=float(g_fee),
                share_pct=round(pct, 1),
            )
        )

    raw_expenses = _read_expenses(turf_id)
    total_expenses = Decimal("0.00")
    for item in raw_expenses:
        if item.get("approval_status", "APPROVED") == "REJECTED":
            continue
        try:
            exp_date = date.fromisoformat(item["expense_date"])
        except (KeyError, ValueError):
            continue
        if s_date <= exp_date <= e_date:
            total_expenses += _q2(item.get("amount", 0.0))

    total_expenses = _q2(total_expenses)
    combined_collected = _q2(cash_collected + online_collected)
    cash_pct = round(float(_q2((cash_collected / combined_collected) * Decimal("100.00"))), 1) if combined_collected > Decimal("0.00") else 0.0
    online_pct = round(100.0 - cash_pct, 1) if combined_collected > Decimal("0.00") else 0.0

    holdings = _read_staff_holdings(turf_id)
    staff_performance: List[StaffCollectionReportRow] = []
    for idx, h in enumerate(holdings):
        s_cash = _q2(h.get("cash_in_hand", 0.0))
        staff_performance.append(
            StaffCollectionReportRow(
                staff_name=h.get("staff_name", f"Staff {idx+1}"),
                role=h.get("role", "Caretaker"),
                bookings_handled=total_bookings // max(1, len(holdings)),
                cash_collected=float(s_cash),
                online_collected=float(_q2(online_collected / Decimal(max(1, len(holdings))))),
                expenses_paid_cash=float(_q2(total_expenses / Decimal(max(1, len(holdings))))),
                net_cash_holding=float(s_cash),
            )
        )

    return DateRangeReportResponse(
        turf_id=str(turf_id),
        start_date=s_date.isoformat(),
        end_date=e_date.isoformat(),
        total_revenue=float(total_revenue),
        total_bookings=total_bookings,
        total_hours=total_hours,
        platform_fee_total=float(platform_fee_total),
        cash_collected=float(_q2(cash_collected)),
        online_collected=float(_q2(online_collected)),
        cash_pct=cash_pct,
        online_pct=online_pct,
        total_expenses=float(total_expenses),
        net_operating_income=float(_q2(total_revenue - total_expenses - platform_fee_total)),
        ground_breakdown=ground_breakdown,
        staff_performance=staff_performance,
    )


# ==========================================
# Ground Management Endpoints (Single Source of Truth)
# ==========================================

class GroundResponse(BaseModel):
    id: str
    code: str
    name: str
    sport_type: str
    format_label: str
    open_time: str
    close_time: str
    slot_duration_minutes: int
    day_rate: float
    prime_rate: float
    linked_ground_codes: List[str]
    is_active: bool
    is_24_hours: bool = False
    facilities: List[str] = Field(default_factory=list)
    weekend_surge_pct: float = 0.0


class GroundCreateRequest(BaseModel):
    id: Optional[str] = None
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=100)
    sport_type: str = Field(default="Football", max_length=50)
    format_label: Optional[str] = Field(default=None, max_length=100)
    open_time: str = Field(default="06:00")
    close_time: str = Field(default="02:00")
    slot_duration_minutes: int = Field(default=60, ge=15, le=240)
    day_rate: float = Field(..., ge=0.0)
    prime_rate: float = Field(..., ge=0.0)
    linked_ground_codes: Optional[List[str]] = None
    is_active: bool = True
    is_24_hours: bool = False
    facilities: Optional[List[str]] = None
    weekend_surge_pct: Optional[float] = 0.0


class GroundUpdateRequest(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    sport_type: Optional[str] = None
    format_label: Optional[str] = None
    open_time: Optional[str] = None
    close_time: Optional[str] = None
    slot_duration_minutes: Optional[int] = None
    day_rate: Optional[float] = None
    prime_rate: Optional[float] = None
    linked_ground_codes: Optional[List[str]] = None
    is_active: Optional[bool] = None
    is_24_hours: Optional[bool] = None
    facilities: Optional[List[str]] = None
    weekend_surge_pct: Optional[float] = None


@router.get("/grounds", response_model=List[GroundResponse])
async def list_admin_grounds(
    active_only: bool = Query(default=False, description="Filter only active grounds"),
    _user = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Returns list of ground configurations from the shared ground registry."""
    grounds = ground_registry.get_active_grounds() if active_only else ground_registry.get_all_grounds()
    return [GroundResponse(**g.to_dict()) for g in grounds]


@router.post("/grounds", response_model=GroundResponse, status_code=status.HTTP_201_CREATED)
async def create_admin_ground(
    payload: GroundCreateRequest,
    _user = Depends(require_roles("OWNER")),
):
    """Creates a new ground configuration in the shared ground registry."""
    data = payload.model_dump(exclude_unset=True)
    if not data.get("format_label"):
        data["format_label"] = data["name"]
    ground = ground_registry.create_ground(data)
    return GroundResponse(**ground.to_dict())


@router.put("/grounds/{ground_id}", response_model=GroundResponse)
async def update_admin_ground(
    ground_id: str,
    payload: GroundUpdateRequest,
    _user = Depends(require_roles("OWNER")),
):
    """Updates an existing ground configuration in the shared ground registry."""
    updates = payload.model_dump(exclude_unset=True)
    try:
        ground = ground_registry.update_ground(ground_id, updates)
        return GroundResponse(**ground.to_dict())
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Ground '{ground_id}' not found")


@router.delete("/grounds/{ground_id}")
async def delete_admin_ground(
    ground_id: str,
    _user = Depends(require_roles("OWNER")),
):
    """Deactivates a ground in the shared ground registry."""
    success = ground_registry.delete_ground(ground_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Ground '{ground_id}' not found")
    return {"status": "success", "message": f"Ground '{ground_id}' deactivated", "id": ground_id}


# ==========================================
# Staff & User Management Endpoints (OWNER Only)
# ==========================================

@router.get("/users", response_model=List[StaffUserPublic])
async def list_users(
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Lists all staff accounts scoped to the caller's tenant (or all for SUPER_ADMIN)."""
    all_users = list_staff_public()
    if (current_user.role or "").upper() != "SUPER_ADMIN":
        return [
            u for u in all_users
            if getattr(u, "customer_id", None) == current_user.customer_id
            and (getattr(u, "role", "") or "").upper() != "SUPER_ADMIN"
        ]
    return all_users


@router.post("/users", response_model=StaffUserPublic, status_code=status.HTTP_201_CREATED)
async def create_or_update_user(
    payload: StaffUserUpsertRequest,
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Creates or updates a staff user account (OWNER only) with strict tenant & role isolation."""
    caller_role = (current_user.role or "").upper()
    payload_data = payload.model_dump(exclude_none=True)

    if caller_role != "SUPER_ADMIN":
        if (payload.role or "").upper() == "SUPER_ADMIN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Privilege escalation denied: Only SUPER_ADMIN can assign SUPER_ADMIN role.",
            )
        req_customer_id = payload_data.get("customer_id")
        if req_customer_id and str(req_customer_id) != str(current_user.customer_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant user creation or modification is forbidden.",
            )
        payload_data["customer_id"] = current_user.customer_id

        req_turf_id = payload_data.get("turf_id")
        if req_turf_id and str(req_turf_id).strip().lower() != str(current_user.turf_id).strip().lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant turf assignment is forbidden.",
            )
        payload_data["turf_id"] = current_user.turf_id

        payload_clean = _clean_mobile(payload.mobile)
        for existing in list_staff_public():
            existing_clean = _clean_mobile(existing.mobile)
            if (payload.id and existing.id == payload.id) or (existing_clean and existing_clean == payload_clean):
                if (existing.role or "").upper() == "SUPER_ADMIN":
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Cannot modify a SUPER_ADMIN account.",
                    )
                if getattr(existing, "customer_id", None) != current_user.customer_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Cross-tenant user modification is forbidden.",
                    )
                if existing.turf_id and str(existing.turf_id).strip().lower() != str(current_user.turf_id).strip().lower():
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Cross-tenant user modification is forbidden.",
                    )

    try:
        record = upsert_staff_user(payload_data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return StaffUserPublic(
        id=record["id"],
        name=record["name"],
        mobile=record["mobile"],
        role=record["role"],
        customer_id=record.get("customer_id", current_user.customer_id),
        turf_id=record.get("turf_id", current_user.turf_id),
        assigned_grounds=record.get("assigned_grounds", []),
        permissions=record.get("permissions", {}),
        status=record.get("status", "Active"),
        last_active=record.get("last_active", "Just now"),
    )


@router.delete("/users/{user_id}")
async def remove_user(
    user_id: str,
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Deletes a staff user account (OWNER only) with tenant isolation."""
    if (current_user.role or "").upper() != "SUPER_ADMIN":
        target = next((u for u in list_staff_public() if u.id == user_id), None)
        if target:
            if (target.role or "").upper() == "SUPER_ADMIN":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot delete a SUPER_ADMIN account.",
                )
            if getattr(target, "customer_id", None) != current_user.customer_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cross-tenant user deletion is forbidden.",
                )

    success = delete_staff_user(user_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found")
    return {"status": "success", "message": f"User '{user_id}' removed"}


# ==========================================
# Partners & System Settings Endpoints (OWNER Only)
# ==========================================

@router.get("/partners")
async def list_partners(
    turf_id: Optional[uuid.UUID] = Query(default=None, description="Target Turf UUID"),
    month: Optional[int] = Query(default=None, ge=1, le=12, description="Effective month (1-12)"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100, description="Effective year"),
    _user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Returns partner configurations for the specified turf and period (OWNER only)."""
    target_turf_id = coerce_uuid(resolve_tenant_scope(_user, turf_id))
    return _read_partners(target_turf_id, year=year, month=month)


@router.post("/partners")
async def update_partners(
    payload: Union[List[PartnerAllocationItem], Dict[str, Any]] = Body(...),
    turf_id: Optional[uuid.UUID] = Query(default=None, description="Target Turf UUID"),
    month: Optional[int] = Query(default=None, ge=1, le=12, description="Effective month (1-12)"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100, description="Effective year"),
    _user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Validates and updates partner configurations in per-turf storage (OWNER only)."""
    requested_turf = turf_id
    eff_month = month
    eff_year = year
    net_distributable = None

    if isinstance(payload, dict) and payload.get("turf_id"):
        requested_turf = coerce_uuid(payload["turf_id"])

    target_turf_id = coerce_uuid(resolve_tenant_scope(_user, requested_turf))

    if isinstance(payload, dict):
        eff_month = eff_month or payload.get("effective_month") or payload.get("month")
        eff_year = eff_year or payload.get("effective_year") or payload.get("year")
        net_distributable = payload.get("net_distributable")
        raw_items = payload.get("allocations") or payload.get("partners") or []
        items = []
        for r_item in raw_items:
            p_name = r_item.get("partner_name") or r_item.get("partner") or r_item.get("name")
            p_pct = r_item.get("ownership_pct") or r_item.get("share_pct") or r_item.get("equity_pct")
            p_cash = r_item.get("holding_cash", 0.0)
            p_status = r_item.get("status", "Active")
            items.append(PartnerAllocationItem(
                partner_name=p_name or "",
                ownership_pct=Decimal(str(p_pct or 0)),
                holding_cash=Decimal(str(p_cash or 0)),
                status=p_status,
            ))
    else:
        items = payload

    if not items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one partner must be configured.",
        )

    seen_names = set()
    total_pct = Decimal("0.00")
    normalized_partners: List[dict] = []

    for idx, item in enumerate(items):
        clean_name = item.partner_name.strip()
        if not clean_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Partner name cannot be blank.",
            )
        lower_name = clean_name.lower()
        if lower_name in seen_names:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Duplicate partner name detected: '{clean_name}'",
            )
        seen_names.add(lower_name)

        pct = _q2(item.ownership_pct)
        if pct <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Partner '{clean_name}' ownership percentage must be positive.",
            )
        total_pct = _q2(total_pct + pct)
        holding_cash = _q2(item.holding_cash)

        normalized_partners.append({
            "id": item.id or f"p-{idx + 1}",
            "partner_name": clean_name,
            "name": clean_name,
            "ownership_pct": float(pct),
            "equity_pct": float(pct),
            "holding_cash": float(holding_cash),
            "status": item.status or "Active",
        })

    if total_pct != Decimal("100.00"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Total ownership percentage must sum to 100%, got {total_pct}%",
        )

    _write_partners(target_turf_id, normalized_partners, year=eff_year, month=eff_month)

    allocations_out = [
        {
            "partner": p["partner_name"],
            "share_pct": p["ownership_pct"],
            "payout": round(float(net_distributable) * p["ownership_pct"] / 100.0, 2) if net_distributable is not None else 0.0,
            "status": p.get("status", "Active"),
        }
        for p in normalized_partners
    ]

    return {
        "status": "success",
        "turf_id": str(target_turf_id),
        "effective_month": eff_month,
        "effective_year": eff_year,
        "partners": normalized_partners,
        "allocations": allocations_out,
    }


@router.get("/settings")
async def get_system_settings(
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Returns facility system settings (OWNER only), synced with Turf.advance_per_hour."""
    from backend.app.models.turf import Turf

    turf_id = coerce_uuid(resolve_tenant_scope(current_user, None))
    db_advance = 100.0
    turf = await session.get(Turf, turf_id)
    if turf and getattr(turf, "advance_per_hour", None) is not None:
        db_advance = float(turf.advance_per_hour)

    defaults = {
        "turf_name": turf.name if turf else "GreenPlay Sports Arena",
        "brandName": turf.name if turf else "GreenPlay Sports Arena",
        "primary_phone": "+91 89210 75089",
        "upi_id": "8921075089@upi",
        "upiMerchantVpa": "8921075089@upi",
        "currency": "INR",
        "auto_hold_duration_minutes": 5,
        "holdTtlSeconds": 300,
        "operating_hours": "06:00 - 02:00",
        "whatsapp_bot_enabled": True,
        "advance_per_hour": db_advance,
        "linearMicroAdvancePerHour": int(round(db_advance)),
    }
    settings_file = DATA_DIR / "facility_settings.json"
    if settings_file.exists():
        try:
            stored = json.loads(settings_file.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                # Strip any legacy Meta internal identifiers before returning to client
                stored.pop("metaPhoneNumberId", None)
                stored.pop("metaWabaId", None)
                defaults.update(stored)
                if turf and getattr(turf, "advance_per_hour", None) is not None:
                    defaults["advance_per_hour"] = db_advance
                    defaults["linearMicroAdvancePerHour"] = int(round(db_advance))
        except Exception:
            pass
    return defaults


class FacilitySettingsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turf_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    brandName: Optional[str] = Field(default=None, min_length=1, max_length=100)
    address: Optional[str] = Field(default=None, max_length=500)
    mapsUrl: Optional[str] = Field(default=None, max_length=500)
    gstin: Optional[str] = Field(default=None, max_length=32)
    primary_phone: Optional[str] = Field(default="+91 89210 75089", min_length=7, max_length=20)
    upi_id: Optional[str] = Field(default=None, min_length=3, max_length=100)
    upiMerchantVpa: Optional[str] = Field(default=None, min_length=3, max_length=100)
    currency: Optional[str] = Field(default="INR", max_length=10)
    auto_hold_duration_minutes: Optional[int] = Field(default=5, ge=1, le=60)
    holdTtlSeconds: Optional[int] = Field(default=300, ge=60, le=3600)
    operating_hours: Optional[str] = Field(default="06:00 - 02:00")
    whatsapp_bot_enabled: Optional[bool] = True
    advance_per_hour: Optional[float] = Field(default=None, ge=0.0, le=50000.0)
    linearMicroAdvancePerHour: Optional[float] = Field(default=None, ge=0.0, le=50000.0)
    linear_micro_advance: Optional[float] = Field(default=None, ge=0.0, le=50000.0)
    overdueAlertMins: Optional[int] = Field(default=5, ge=1, le=60)
    autoReleaseNoShowMins: Optional[int] = Field(default=10, ge=2, le=120)
    enableWaitlistBroadcast: Optional[bool] = True


@router.post("/settings")
async def update_system_settings(
    payload: FacilitySettingsRequest,
    session: AsyncSession = Depends(get_db),
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Updates facility system settings (OWNER only) and persists advance_per_hour to Turf DB row."""
    from backend.app.models.turf import Turf

    settings_file = DATA_DIR / "facility_settings.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    existing: Dict[str, Any] = {}
    if settings_file.exists():
        try:
            loaded = json.loads(settings_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            pass

    payload_dict = payload.model_dump(exclude_none=True)
    merged = {**existing, **payload_dict}
    merged.pop("metaPhoneNumberId", None)
    merged.pop("metaWabaId", None)

    resolved_name = payload.turf_name or payload.brandName or merged.get("turf_name") or "GreenPlay Sports Arena"
    resolved_upi = payload.upi_id or payload.upiMerchantVpa or merged.get("upi_id") or "8921075089@upi"
    resolved_adv = (
        payload.advance_per_hour
        if payload.advance_per_hour is not None
        else (
            payload.linearMicroAdvancePerHour
            if payload.linearMicroAdvancePerHour is not None
            else (
                payload.linear_micro_advance
                if payload.linear_micro_advance is not None
                else float(merged.get("advance_per_hour", 100.0))
            )
        )
    )

    merged["turf_name"] = resolved_name
    merged["brandName"] = resolved_name
    merged["upi_id"] = resolved_upi
    merged["upiMerchantVpa"] = resolved_upi
    merged["advance_per_hour"] = float(resolved_adv)
    merged["linearMicroAdvancePerHour"] = int(round(float(resolved_adv)))

    turf_id = coerce_uuid(resolve_tenant_scope(current_user, None))
    turf = await session.get(Turf, turf_id)
    if turf:
        turf.advance_per_hour = _q2(resolved_adv)
        if resolved_name:
            turf.name = resolved_name
        await session.commit()

    settings_file.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return {"status": "success", "settings": merged}


# ==========================================
# Handover Endpoint Aliases
# ==========================================

@staff_router.post("/handovers", status_code=status.HTTP_201_CREATED)
async def post_handover_alias(
    payload: HandoverRequestCreate,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Submits a cash handover request (OWNER, MANAGER, CARETAKER)."""
    return await create_cash_handover_request(payload, current_user=current_user)


@router.post("/handovers/{handover_id}/approve")
async def approve_handover_alias(
    handover_id: str,
    payload: Optional[dict] = None,
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Approves a pending cash handover (OWNER only)."""
    turf_id = coerce_uuid(payload.get("turf_id")) if payload and "turf_id" in payload else DEFAULT_TURF_ID
    action_payload = HandoverActionRequest(turf_id=turf_id, action="APPROVE", acted_by=current_user.name)
    return await act_on_cash_handover(handover_id=handover_id, payload=action_payload, _user=current_user)


@router.post("/handovers/{handover_id}/reject")
async def reject_handover_alias(
    handover_id: str,
    payload: Optional[dict] = None,
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Rejects a pending cash handover (OWNER only)."""
    turf_id = coerce_uuid(payload.get("turf_id")) if payload and "turf_id" in payload else DEFAULT_TURF_ID
    action_payload = HandoverActionRequest(turf_id=turf_id, action="REJECT", acted_by=current_user.name)
    return await act_on_cash_handover(handover_id=handover_id, payload=action_payload, _user=current_user)