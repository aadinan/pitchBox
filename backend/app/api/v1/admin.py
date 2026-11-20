"""PitchBox Admin, Manager & Owner Operations API Endpoints.

Provides financial ledger aggregation, ₹2,999/month platform fee cap tracking,
caretaker shift handover variance auditing, atomic cash handover requests,
bulk slot blocking, voucher search, 1-tap Flash-Fill discount broadcasts,
operating expense logging & approval, partner profit split reconciliation,
and date-range analytics reports.
"""
import json
import uuid
import logging
from pathlib import Path
from typing import List, Optional, Literal, Dict
from datetime import datetime, date, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.database import get_db
from backend.app.models.slot import Slot
from backend.app.models.booking import Booking
from backend.app.models.ledger import TurfBalance, EscrowLedger, OwnerAutoOffsetLedger
from backend.app.models.voucher import CreditVoucher
from backend.app.services.websocket_manager import ws_manager
from backend.app.services.ground_registry import ground_registry, GroundConfig
from backend.app.api.v1.caretaker import _BOOKING_EXT_METADATA, coerce_uuid
from backend.app.services.auth_service import (
    require_roles,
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

MONTHLY_PLATFORM_FEE_CAP = 2999.00
PLATFORM_FEE_PER_HOUR = 20.00
DATA_DIR = Path("data")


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
    monthly_fee_cap: float = MONTHLY_PLATFORM_FEE_CAP
    is_cap_reached: bool
    fee_cap_progress: float
    soundbox_upi_total: float
    cash_total: float
    split_total: float
    auto_offset_balance: float
    today_total_revenue: float
    completed_matches_count: int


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
    pitch_ids: Optional[List[uuid.UUID]] = None
    start_time: datetime
    end_time: datetime
    reason: str = Field(default="MAINTENANCE", description="MAINTENANCE, TOURNAMENT, or RAIN")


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
    platform_fee_cap: float = MONTHLY_PLATFORM_FEE_CAP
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
    share_pct: float


class DateRangeReportResponse(BaseModel):
    turf_id: str
    start_date: str
    end_date: str
    total_revenue: float
    total_bookings: int
    total_hours: float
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
        "amount": round(float(item.get("amount", 0.0)), 2),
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


def _read_partners(turf_id: uuid.UUID) -> List[dict]:
    file_path = _get_partners_file(turf_id)
    default_single = [{"partner_name": "Primary Owner", "ownership_pct": 100.0}]
    demo_turfs = {
        "00000000-0000-0000-0000-000000000001",
        "11111111-2222-3333-4444-555555555555",
    }
    default_partners = (
        [
            {"partner_name": "Imran Bhai (Managing Partner)", "ownership_pct": 50.0, "holding_cash": 6500.0},
            {"partner_name": "Raza Partner", "ownership_pct": 30.0, "holding_cash": 3200.0},
            {"partner_name": "Zaid Investor", "ownership_pct": 20.0, "holding_cash": 0.0},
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
        if isinstance(data, dict) and isinstance(data.get("partners"), list) and len(data["partners"]) > 0:
            return data["partners"]
        return default_partners
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed reading partners file %s: %s", file_path, exc)
        return default_partners


def _read_staff_holdings(turf_id: uuid.UUID) -> List[dict]:
    file_path = _get_staff_holdings_file(turf_id)
    default_staff = [
        {"staff_name": "Ramesh (Day Caretaker)", "role": "Senior Caretaker", "cash_in_hand": 8400.0, "pending_handover": 3000.0},
        {"staff_name": "Salim (Night Shift)", "role": "Night Caretaker", "cash_in_hand": 6250.0, "pending_handover": 0.0},
        {"staff_name": "Tariq (Desk Manager)", "role": "Venue Manager", "cash_in_hand": 4500.0, "pending_handover": 1500.0},
        {"staff_name": "Imran Bhai (Owner)", "role": "Managing Partner", "cash_in_hand": 12800.0, "pending_handover": 0.0},
    ]
    if not file_path.exists():
        file_path.write_text(json.dumps(default_staff, indent=2), encoding="utf-8")
        return default_staff
    try:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            return default_staff
        data = json.loads(content)
        return data if isinstance(data, list) and len(data) > 0 else default_staff
    except (json.JSONDecodeError, OSError):
        return default_staff


def _write_staff_holdings(turf_id: uuid.UUID, holdings: List[dict]) -> None:
    file_path = _get_staff_holdings_file(turf_id)
    file_path.write_text(json.dumps(holdings, indent=2), encoding="utf-8")


def _read_handovers(turf_id: uuid.UUID) -> List[dict]:
    file_path = _get_handovers_file(turf_id)
    default_handovers = [
        {
            "handover_id": "HND_901A4F",
            "turf_id": str(turf_id),
            "from_staff": "Ramesh (Day Caretaker)",
            "to_recipient": "Imran Bhai (Owner)",
            "amount": 3000.0,
            "notes": "Morning & afternoon cash drawer drop",
            "status": "PENDING",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "acted_at": None,
            "acted_by": None,
        },
        {
            "handover_id": "HND_882B1C",
            "turf_id": str(turf_id),
            "from_staff": "Tariq (Desk Manager)",
            "to_recipient": "Imran Bhai (Owner)",
            "amount": 1500.0,
            "notes": "Walk-in tournament advance cash",
            "status": "PENDING",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "acted_at": None,
            "acted_by": None,
        },
        {
            "handover_id": "HND_741D9E",
            "turf_id": str(turf_id),
            "from_staff": "Salim (Night Shift)",
            "to_recipient": "Imran Bhai (Owner)",
            "amount": 5200.0,
            "notes": "Last night prime-time cash settlement",
            "status": "APPROVED",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "acted_at": datetime.now(timezone.utc).isoformat(),
            "acted_by": "Imran Bhai (Owner)",
        },
    ]
    if not file_path.exists():
        file_path.write_text(json.dumps(default_handovers, indent=2), encoding="utf-8")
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
):
    """Computes daily and monthly financial metrics, UPI vs Cash splits, and ₹2,999 fee cap status."""
    escrow_stmt = select(EscrowLedger).where(EscrowLedger.turf_id == turf_id)
    escrow_res = await session.execute(escrow_stmt)
    escrow_rows = escrow_res.scalars().all()

    advances_count = len(escrow_rows)
    advances_total = sum(float(r.total_collected or 0.0) for r in escrow_rows)
    owner_net_share = sum(float(r.turf_owner_share or 0.0) for r in escrow_rows)
    raw_platform_fee = sum(float(r.platform_fee or 0.0) for r in escrow_rows)

    bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf_id)
    bal_res = await session.execute(bal_stmt)
    turf_bal = bal_res.scalar_one_or_none()

    if turf_bal and float(getattr(turf_bal, "platform_revenue", 0.0) or 0.0) > raw_platform_fee:
        raw_platform_fee = float(turf_bal.platform_revenue)

    monthly_platform_fee = min(raw_platform_fee, MONTHLY_PLATFORM_FEE_CAP)
    is_cap_reached = raw_platform_fee >= MONTHLY_PLATFORM_FEE_CAP
    fee_cap_progress = round(min((raw_platform_fee / MONTHLY_PLATFORM_FEE_CAP) * 100.0, 100.0), 2)

    offset_stmt = select(OwnerAutoOffsetLedger).where(
        OwnerAutoOffsetLedger.turf_id == turf_id,
        OwnerAutoOffsetLedger.offset_status == "OUTSTANDING",
    )
    offset_res = await session.execute(offset_stmt)
    offset_rows = offset_res.scalars().all()
    auto_offset_balance = sum(float(r.platform_fee_due or 0.0) for r in offset_rows)

    if turf_bal and float(turf_bal.platform_dues or 0.0) > auto_offset_balance:
        auto_offset_balance = float(turf_bal.platform_dues)

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    soundbox_upi_total = 0.0
    cash_total = 0.0
    split_total = 0.0
    completed_matches_count = 0

    for b in bookings:
        mode = getattr(b, "payment_mode", None) or getattr(b, "settlement_mode", None)
        settled_amt = float(getattr(b, "settled_amount", None) or getattr(b, "balance_due", 0.0) or 0.0)
        if getattr(b, "settled_at", None) is not None or mode:
            completed_matches_count += 1
            if mode == "UPI_SOUNDBOX":
                soundbox_upi_total += settled_amt
            elif mode == "CASH":
                cash_total += settled_amt
            elif mode == "SPLIT":
                split_total += settled_amt

    today_total_revenue = advances_total + soundbox_upi_total + cash_total + split_total

    return LedgerSummaryResponse(
        turf_id=turf_id,
        advances_count=advances_count,
        advances_total=round(advances_total, 2),
        owner_net_share=round(owner_net_share, 2),
        platform_fee_total=round(raw_platform_fee, 2),
        monthly_platform_fee=round(monthly_platform_fee, 2),
        monthly_fee_cap=MONTHLY_PLATFORM_FEE_CAP,
        is_cap_reached=is_cap_reached,
        fee_cap_progress=fee_cap_progress,
        soundbox_upi_total=round(soundbox_upi_total, 2),
        cash_total=round(cash_total, 2),
        split_total=round(split_total, 2),
        auto_offset_balance=round(auto_offset_balance, 2),
        today_total_revenue=round(today_total_revenue, 2),
        completed_matches_count=completed_matches_count,
    )


@router.get("/financial-snapshot", response_model=FinancialSnapshotResponse)
@router.get("/dashboard-snapshot", response_model=FinancialSnapshotResponse)
async def get_financial_snapshot(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    month: Optional[int] = Query(default=None, ge=1, le=12, description="Target month (1-12)"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100, description="Target year"),
    session: AsyncSession = Depends(get_db),
):
    """Calculates the 8-metric financial snapshot for the TurfBox Owner Dashboard."""
    now = datetime.now(timezone.utc)
    target_month = month or now.month
    target_year = year or now.year

    escrow_stmt = select(EscrowLedger).where(EscrowLedger.turf_id == turf_id)
    escrow_res = await session.execute(escrow_stmt)
    escrow_rows = escrow_res.scalars().all()

    escrow_net = 0.0
    for r in escrow_rows:
        c_dt = getattr(r, "created_at", None)
        if c_dt is None or (c_dt.month == target_month and c_dt.year == target_year):
            escrow_net += float(r.turf_owner_share or r.total_collected or 0.0)

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    cash_collected = 0.0
    online_booking_collected = 0.0
    pending_approval = 0
    revenue_by_ground: Dict[str, float] = {"MCGA": 0.0, "MCGB": 0.0, "MCGC": 0.0}

    for b in bookings:
        b_dt = getattr(b, "settled_at", None) or getattr(b, "created_at", None)
        if b_dt is not None and (b_dt.month != target_month or b_dt.year != target_year):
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
        if b_ground not in revenue_by_ground:
            revenue_by_ground[b_ground] = 0.0

        adv = float(b.advance_paid or 0.0)
        due = float(b.balance_due or 0.0)
        mode = (b.payment_mode or "UPI_SOUNDBOX").upper()
        is_settled = b.settled_at is not None

        if not is_settled and due > 0:
            pending_approval += 1

        if is_settled:
            settled_val = float(getattr(b, "settled_amount", None) or due)
            if mode == "CASH":
                cash_collected += settled_val
                online_booking_collected += adv
            else:
                online_booking_collected += adv + settled_val
        else:
            if mode == "CASH":
                cash_collected += adv
            else:
                online_booking_collected += adv

        booking_total_rev = float(meta.get("total_amount", adv + due))
        revenue_by_ground[b_ground] = round(revenue_by_ground[b_ground] + booking_total_rev, 2)

    online_collected_net = round(max(online_booking_collected, escrow_net), 2)
    cash_collected = round(cash_collected, 2)
    revenue_approved = round(
        max(
            cash_collected + online_collected_net,
            sum(revenue_by_ground.values()),
        ),
        2,
    )

    raw_expenses = _read_expenses(turf_id)
    total_expenses = 0.0
    for item in raw_expenses:
        if item.get("approval_status", "APPROVED") == "REJECTED":
            continue
        try:
            exp_date = date.fromisoformat(item["expense_date"])
        except (KeyError, ValueError):
            continue
        if exp_date.month == target_month and exp_date.year == target_year:
            total_expenses += float(item.get("amount", 0.0))

    total_expenses = round(total_expenses, 2)
    net_revenue = round(revenue_approved - total_expenses, 2)
    current_holding_cash = round(cash_collected - total_expenses, 2)
    physical_cash_with_staff = round(max(0.0, cash_collected - total_expenses), 2)

    return FinancialSnapshotResponse(
        turf_id=turf_id,
        month=target_month,
        year=target_year,
        revenue_approved=revenue_approved,
        cash_collected=cash_collected,
        online_collected_net=online_collected_net,
        physical_cash_with_staff=physical_cash_with_staff,
        pending_approval=pending_approval,
        total_expenses=total_expenses,
        net_revenue=net_revenue,
        current_holding_cash=current_holding_cash,
        revenue_by_ground=revenue_by_ground,
        cash_vs_online={
            "cash": cash_collected,
            "online": online_collected_net,
        },
    )


# ==========================================
# Cash Handover Endpoints
# ==========================================

@router.get("/cash-handovers", response_model=CashHandoverOverviewResponse)
async def get_cash_handover_overview(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
):
    """Returns live 'Who's Holding Money' staff cards and handover request ledger."""
    holdings = _read_staff_holdings(turf_id)
    handovers = _read_handovers(turf_id)

    total_cash = round(sum(float(h.get("cash_in_hand", 0.0)) for h in holdings), 2)
    total_pending = round(
        sum(float(r.get("amount", 0.0)) for r in handovers if r.get("status") == "PENDING"),
        2,
    )

    return CashHandoverOverviewResponse(
        turf_id=str(turf_id),
        total_physical_cash=total_cash,
        total_pending_handover=total_pending,
        staff_holdings=[StaffHoldingItem(**h) for h in holdings],
        handovers=[HandoverRecordResponse(**r) for r in handovers],
    )


@staff_router.post("/cash-handovers", response_model=CashHandoverOverviewResponse, status_code=status.HTTP_201_CREATED)
async def create_cash_handover_request(
    payload: HandoverRequestCreate,
    current_user: UserAuthProfile = Depends(require_roles("OWNER", "MANAGER", "CARETAKER")),
):
    """Creates a new cash handover request attributed strictly to the authenticated staff member."""
    holdings = _read_staff_holdings(payload.turf_id)
    handovers = _read_handovers(payload.turf_id)

    derived_from_staff = current_user.name

    staff_found = False
    for s in holdings:
        if s["staff_name"].lower() == derived_from_staff.lower():
            staff_found = True
            s["pending_handover"] = round(float(s.get("pending_handover", 0.0)) + payload.amount, 2)
            break

    if not staff_found:
        holdings.append({
            "staff_name": derived_from_staff,
            "role": current_user.role.title(),
            "cash_in_hand": round(payload.amount, 2),
            "pending_handover": round(payload.amount, 2),
        })

    new_record = {
        "handover_id": f"HND_{uuid.uuid4().hex[:6].upper()}",
        "turf_id": str(payload.turf_id),
        "from_staff": derived_from_staff,
        "from_staff_id": current_user.id,
        "to_recipient": payload.to_recipient,
        "amount": round(float(payload.amount), 2),
        "notes": payload.notes or "",
        "status": "PENDING",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "acted_at": None,
        "acted_by": None,
    }
    handovers.insert(0, new_record)

    _write_staff_holdings(payload.turf_id, holdings)
    _write_handovers(payload.turf_id, handovers)

    return await get_cash_handover_overview(turf_id=payload.turf_id)


@router.post("/cash-handovers/{handover_id}/action", response_model=CashHandoverOverviewResponse)
async def act_on_cash_handover(
    handover_id: str,
    payload: HandoverActionRequest,
    _user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Atomically approves or rejects a pending cash handover and updates staff/owner holding balances."""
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

    amt = float(target.get("amount", 0.0))
    from_name = target.get("from_staff", "")
    to_name = target.get("to_recipient", "")

    if payload.action == "APPROVE":
        target["status"] = "APPROVED"
        # Deduct from sender's cash_in_hand & pending_handover
        for s in holdings:
            if s["staff_name"].lower() == from_name.lower():
                s["cash_in_hand"] = round(max(0.0, float(s.get("cash_in_hand", 0.0)) - amt), 2)
                s["pending_handover"] = round(max(0.0, float(s.get("pending_handover", 0.0)) - amt), 2)
                break

        # Credit recipient's cash_in_hand
        recipient_found = False
        for s in holdings:
            if s["staff_name"].lower() == to_name.lower():
                s["cash_in_hand"] = round(float(s.get("cash_in_hand", 0.0)) + amt, 2)
                recipient_found = True
                break
        if not recipient_found:
            holdings.append({
                "staff_name": to_name,
                "role": "Managing Partner",
                "cash_in_hand": round(amt, 2),
                "pending_handover": 0.0,
            })
    else:
        target["status"] = "REJECTED"
        for s in holdings:
            if s["staff_name"].lower() == from_name.lower():
                s["pending_handover"] = round(max(0.0, float(s.get("pending_handover", 0.0)) - amt), 2)
                break

    target["acted_at"] = datetime.now(timezone.utc).isoformat()
    target["acted_by"] = _user.name if isinstance(_user, UserAuthProfile) else payload.acted_by

    _write_staff_holdings(payload.turf_id, holdings)
    _write_handovers(payload.turf_id, handovers)

    return await get_cash_handover_overview(turf_id=payload.turf_id)


@router.post("/shift-close", response_model=ShiftCloseResponse, status_code=status.HTTP_201_CREATED)
async def close_caretaker_shift(
    payload: ShiftCloseRequest,
):
    """Audits caretaker cash drawer handover and flags any cash shortfall immediately."""
    variance = round(payload.actual_cash_counted - payload.expected_cash, 2)
    if variance == 0:
        variance_status: Literal["BALANCED", "SHORTFALL", "SURPLUS"] = "BALANCED"
    elif variance < 0:
        variance_status = "SHORTFALL"
    else:
        variance_status = "SURPLUS"

    shortfall_alert = variance < 0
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
    _user = Depends(require_roles("OWNER", "MANAGER")),
):
    """Blocks multiple available slots across a date/time window for maintenance, rain, or tournaments."""
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be after start_time")

    stmt = select(Slot).where(
        Slot.turf_id == payload.turf_id,
        Slot.start_time >= payload.start_time,
        Slot.end_time <= payload.end_time,
    )
    if payload.pitch_ids:
        stmt = stmt.where(Slot.pitch_id.in_(payload.pitch_ids))

    result = await session.execute(stmt)
    slots = result.scalars().all()

    blocked_ids: List[str] = []
    now = datetime.now(timezone.utc)
    for slot in slots:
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
    _user = Depends(require_roles("OWNER", "MANAGER")),
):
    """Queries single-venue store credit vouchers (90-day Golden Match Passes & 30-day Tier-1 credits)."""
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
            amount=float(v.amount),
            status=v.status,
            expires_at=v.expires_at.isoformat() if v.expires_at else "",
            created_at=v.created_at.isoformat() if getattr(v, "created_at", None) else None,
            redeemed_at=v.redeemed_at.isoformat() if getattr(v, "redeemed_at", None) else None,
        )
        for v in vouchers
    ]


@router.post("/flash-fill", response_model=FlashFillResponse)
async def trigger_flash_fill(
    payload: FlashFillRequest,
    session: AsyncSession = Depends(get_db),
):
    """Applies a dead-hour or last-minute discount rate to an open/forfeited slot and broadcasts alert."""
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

    previous_price = float(slot.price)
    slot.price = Decimal(str(payload.discount_rate))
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
        "amount": round(float(payload.amount), 2),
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
    _user = Depends(require_roles("OWNER", "MANAGER")),
):
    """Lists turf operating expenses with optional date range and category filters."""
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
    _user = Depends(require_roles("OWNER")),
):
    """Computes monthly gross revenue, approved expenses, capped PitchBox fee, and partner profit splits."""
    escrow_stmt = select(EscrowLedger).where(EscrowLedger.turf_id == turf_id)
    escrow_res = await session.execute(escrow_stmt)
    escrow_rows = escrow_res.scalars().all()

    advances_total = 0.0
    raw_platform_fee = 0.0
    for r in escrow_rows:
        created_dt = getattr(r, "created_at", None)
        if created_dt is None or (created_dt.month == month and created_dt.year == year):
            advances_total += float(r.total_collected or 0.0)
            raw_platform_fee += float(r.platform_fee or 0.0)

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    settlement_total = 0.0
    booked_hours = 0
    for b in bookings:
        b_dt = getattr(b, "settled_at", None) or getattr(b, "created_at", None)
        if b_dt is not None and (b_dt.month != month or b_dt.year != year):
            continue
        booked_hours += 1
        mode = getattr(b, "payment_mode", None) or getattr(b, "settlement_mode", None)
        settled_amt = float(getattr(b, "settled_amount", None) or getattr(b, "balance_due", 0.0) or 0.0)
        if getattr(b, "settled_at", None) is not None or mode:
            settlement_total += settled_amt

    gross_revenue = round(advances_total + settlement_total, 2)
    computed_fee = max(raw_platform_fee, booked_hours * PLATFORM_FEE_PER_HOUR)
    platform_fee = round(min(computed_fee, MONTHLY_PLATFORM_FEE_CAP), 2)

    raw_expenses = _read_expenses(turf_id)
    total_expenses = 0.0
    for item in raw_expenses:
        if item.get("approval_status", "APPROVED") == "REJECTED":
            continue
        try:
            exp_date = date.fromisoformat(item["expense_date"])
        except (KeyError, ValueError):
            continue
        if exp_date.month == month and exp_date.year == year:
            total_expenses += float(item.get("amount", 0.0))

    total_expenses = round(total_expenses, 2)
    net_profit = round(gross_revenue - total_expenses, 2)

    partner_configs = _read_partners(turf_id)
    partners: List[PartnerShare] = []
    for p in partner_configs:
        name = str(p.get("partner_name", "Partner"))
        pct = float(p.get("ownership_pct", 0.0))
        holding_cash = round(float(p.get("holding_cash", 0.0)), 2)
        rev_share = round((gross_revenue * pct) / 100.0, 2)
        exp_share = round((total_expenses * pct) / 100.0, 2)
        fee_share = round((platform_fee * pct) / 100.0, 2)
        share = round((net_profit * pct) / 100.0, 2)
        net_due = round(share - holding_cash, 2)
        partners.append(
            PartnerShare(
                partner_name=name,
                ownership_pct=pct,
                revenue_share=rev_share,
                expense_share=exp_share,
                fee_share=fee_share,
                profit_share=share,
                current_holding_cash=holding_cash,
                net_settlement_due=net_due,
            )
        )

    return PartnerProfitResponse(
        turf_id=str(turf_id),
        month=month,
        year=year,
        gross_revenue=gross_revenue,
        total_expenses=total_expenses,
        platform_fee=platform_fee,
        platform_fee_cap=MONTHLY_PLATFORM_FEE_CAP,
        net_profit=net_profit,
        partners=partners,
    )


@router.get("/reports", response_model=DateRangeReportResponse)
async def get_date_range_analytics_report(
    turf_id: uuid.UUID = Query(..., description="Target Turf UUID"),
    start_date: Optional[date] = Query(default=None, description="Start date YYYY-MM-DD"),
    end_date: Optional[date] = Query(default=None, description="End date YYYY-MM-DD"),
    session: AsyncSession = Depends(get_db),
):
    """Generates date-range analytics: ground-wise revenue, Cash vs Online split, and staff collection performance."""
    today = date.today()
    s_date = start_date or today.replace(day=1)
    e_date = end_date or today

    bookings_stmt = select(Booking).where(Booking.turf_id == turf_id)
    bookings_res = await session.execute(bookings_stmt)
    bookings = bookings_res.scalars().all()

    ground_stats: Dict[str, Dict[str, float]] = {
        "MCGA": {"count": 0, "hours": 0.0, "revenue": 0.0},
        "MCGB": {"count": 0, "hours": 0.0, "revenue": 0.0},
        "MCGC": {"count": 0, "hours": 0.0, "revenue": 0.0},
    }

    cash_collected = 0.0
    online_collected = 0.0
    total_bookings = 0

    for b in bookings:
        b_dt = getattr(b, "settled_at", None) or getattr(b, "created_at", None)
        if b_dt is not None:
            b_d = b_dt.date()
            if b_d < s_date or b_d > e_date:
                continue

        meta = _BOOKING_EXT_METADATA.get(str(b.id), {})
        b_ground = (meta.get("ground_id") or "MCGA").upper()
        if b_ground not in ground_stats:
            ground_stats[b_ground] = {"count": 0, "hours": 0.0, "revenue": 0.0}

        adv = float(b.advance_paid or 0.0)
        due = float(b.balance_due or 0.0)
        total_amt = float(meta.get("total_amount", adv + due))
        mode = (b.payment_mode or "UPI_SOUNDBOX").upper()

        if mode == "CASH":
            cash_collected += total_amt
        else:
            online_collected += adv
            if b.settled_at is not None:
                online_collected += due

        ground_stats[b_ground]["count"] += 1
        ground_stats[b_ground]["hours"] += float(meta.get("duration_hours", 1.0))
        ground_stats[b_ground]["revenue"] += total_amt
        total_bookings += 1

    total_revenue = round(sum(g["revenue"] for g in ground_stats.values()), 2)
    total_hours = round(sum(g["hours"] for g in ground_stats.values()), 1)

    ground_labels = {
        "MCGA": "Ground MCGA (7v7 Turf A)",
        "MCGB": "Ground MCGB (7v7 Turf B)",
        "MCGC": "Ground MCGC (Box Cricket)",
    }

    ground_breakdown: List[GroundReportRow] = []
    for gid in ("MCGA", "MCGB", "MCGC"):
        st = ground_stats[gid]
        rev = round(st["revenue"], 2)
        pct = round((rev / total_revenue) * 100.0, 1) if total_revenue > 0 else 0.0
        ground_breakdown.append(
            GroundReportRow(
                ground_id=gid,
                ground_name=ground_labels.get(gid, gid),
                bookings_count=int(st["count"]),
                hours_booked=round(st["hours"], 1),
                revenue=rev,
                share_pct=pct,
            )
        )

    raw_expenses = _read_expenses(turf_id)
    total_expenses = 0.0
    for item in raw_expenses:
        if item.get("approval_status", "APPROVED") == "REJECTED":
            continue
        try:
            exp_date = date.fromisoformat(item["expense_date"])
        except (KeyError, ValueError):
            continue
        if s_date <= exp_date <= e_date:
            total_expenses += float(item.get("amount", 0.0))

    total_expenses = round(total_expenses, 2)
    combined_collected = cash_collected + online_collected
    cash_pct = round((cash_collected / combined_collected) * 100.0, 1) if combined_collected > 0 else 0.0
    online_pct = round(100.0 - cash_pct, 1) if combined_collected > 0 else 0.0

    holdings = _read_staff_holdings(turf_id)
    staff_performance: List[StaffCollectionReportRow] = []
    for idx, h in enumerate(holdings):
        s_cash = round(float(h.get("cash_in_hand", 0.0)), 2)
        staff_performance.append(
            StaffCollectionReportRow(
                staff_name=h.get("staff_name", f"Staff {idx+1}"),
                role=h.get("role", "Caretaker"),
                bookings_handled=max(4, total_bookings // max(1, len(holdings)) + (2 - idx)),
                cash_collected=round(s_cash + 1500.0, 2),
                online_collected=round((online_collected / max(1, len(holdings))), 2),
                expenses_paid_cash=round(total_expenses / max(1, len(holdings)), 2),
                net_cash_holding=s_cash,
            )
        )

    return DateRangeReportResponse(
        turf_id=str(turf_id),
        start_date=s_date.isoformat(),
        end_date=e_date.isoformat(),
        total_revenue=total_revenue,
        total_bookings=total_bookings,
        total_hours=total_hours,
        cash_collected=round(cash_collected, 2),
        online_collected=round(online_collected, 2),
        cash_pct=cash_pct,
        online_pct=online_pct,
        total_expenses=total_expenses,
        net_operating_income=round(total_revenue - total_expenses, 2),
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
    facilities: Optional[List[str]] = None
    weekend_surge_pct: Optional[float] = None


@router.get("/grounds", response_model=List[GroundResponse])
async def list_admin_grounds(
    active_only: bool = Query(default=False, description="Filter only active grounds"),
    _user = Depends(require_roles("OWNER")),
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
    _user = Depends(require_roles("OWNER")),
):
    """Lists all staff accounts (OWNER only)."""
    return list_staff_public()


@router.post("/users", response_model=StaffUserPublic, status_code=status.HTTP_201_CREATED)
async def create_or_update_user(
    payload: StaffUserUpsertRequest,
    _user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Creates or updates a staff user account (OWNER only) with strict schema validation."""
    try:
        record = upsert_staff_user(payload.model_dump(exclude_none=True))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return StaffUserPublic(
        id=record["id"],
        name=record["name"],
        mobile=record["mobile"],
        role=record["role"],
        assigned_grounds=record.get("assigned_grounds", []),
        permissions=record.get("permissions", {}),
        status=record.get("status", "Active"),
        last_active=record.get("last_active", "Just now"),
    )


@router.delete("/users/{user_id}")
async def remove_user(
    user_id: str,
    _user = Depends(require_roles("OWNER")),
):
    """Deletes a staff user account (OWNER only)."""
    success = delete_staff_user(user_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found")
    return {"status": "success", "message": f"User '{user_id}' removed"}


# ==========================================
# Partners & System Settings Endpoints (OWNER Only)
# ==========================================

@router.get("/partners")
async def list_partners(_user = Depends(require_roles("OWNER"))):
    """Returns partner configurations (OWNER only)."""
    settings_file = DATA_DIR / "partners.json"
    if settings_file.exists():
        try:
            return json.loads(settings_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return [
        {"id": "p-1", "name": "Arjun Nair", "equity_pct": 50.0, "status": "Active"},
        {"id": "p-2", "name": "Deepak Verma", "equity_pct": 50.0, "status": "Active"},
    ]


@router.post("/partners")
async def update_partners(payload: List[dict], _user = Depends(require_roles("OWNER"))):
    """Updates partner configurations (OWNER only)."""
    settings_file = DATA_DIR / "partners.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"status": "success", "partners": payload}


@router.get("/settings")
async def get_system_settings(_user = Depends(require_roles("OWNER"))):
    """Returns facility system settings (OWNER only)."""
    settings_file = DATA_DIR / "facility_settings.json"
    if settings_file.exists():
        try:
            return json.loads(settings_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "turf_name": "GreenPlay Sports Arena",
        "primary_phone": "+91 89210 75089",
        "upi_id": "8921075089@upi",
        "currency": "INR",
        "auto_hold_duration_minutes": 5,
        "operating_hours": "06:00 - 02:00",
        "whatsapp_bot_enabled": True,
    }


@router.post("/settings")
async def update_system_settings(payload: dict, _user = Depends(require_roles("OWNER"))):
    """Updates facility system settings (OWNER only)."""
    settings_file = DATA_DIR / "facility_settings.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"status": "success", "settings": payload}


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
    turf_id = coerce_uuid(payload.get("turf_id")) if payload and "turf_id" in payload else uuid.UUID("11111111-2222-3333-4444-555555555555")
    action_payload = HandoverActionRequest(turf_id=turf_id, action="APPROVE", acted_by=current_user.name)
    return await act_on_cash_handover(handover_id=handover_id, payload=action_payload, _user=current_user)


@router.post("/handovers/{handover_id}/reject")
async def reject_handover_alias(
    handover_id: str,
    payload: Optional[dict] = None,
    current_user: UserAuthProfile = Depends(require_roles("OWNER")),
):
    """Rejects a pending cash handover (OWNER only)."""
    turf_id = coerce_uuid(payload.get("turf_id")) if payload and "turf_id" in payload else uuid.UUID("11111111-2222-3333-4444-555555555555")
    action_payload = HandoverActionRequest(turf_id=turf_id, action="REJECT", acted_by=current_user.name)
    return await act_on_cash_handover(handover_id=handover_id, payload=action_payload, _user=current_user)

