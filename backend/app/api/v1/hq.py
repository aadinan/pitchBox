"""PitchBox HQ Super Admin API Router.

Provides tenant management, atomic onboarding, subscription status updates,
cross-tenant revenue aggregation, channel-attributed analytics (WHATSAPP,
WEB_PORTAL, WALK_IN, CRM), venue drill-down diagnostics, per-tenant config
controls, and monthly billing CSV exports strictly guarded by SUPER_ADMIN role.
"""
import calendar
import csv
import io
import secrets
import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.core.security import encrypt_waba_token
from backend.app.models.base import BookingChannel, PaymentMode, PaymentStatus, VoucherStatus
from backend.app.models.booking import Booking
from backend.app.models.booking_event import BookingEvent
from backend.app.models.customer import Customer
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
from backend.app.models.payment import Payment
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf
from backend.app.models.voucher import CreditVoucher
from backend.app.services.auth_service import (
    get_staff_by_mobile,
    require_roles,
    update_staff_status_by_customer_id,
    upsert_staff_user,
)
from backend.app.services.event_logger import normalize_booking_ref

router = APIRouter(dependencies=[Depends(require_roles("SUPER_ADMIN"))])

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    from datetime import timezone as _dt_timezone

    IST = _dt_timezone(timedelta(hours=5, minutes=30), name="IST")
PLATFORM_FEE_PER_HOUR_DEC = Decimal("20.00")
GST_RATE_DEC = Decimal("0.18")
GST_RATE_PCT = 18.0
CANONICAL_CHANNELS: tuple[str, ...] = (
    BookingChannel.WHATSAPP.value,
    BookingChannel.WEB_PORTAL.value,
    BookingChannel.WALK_IN.value,
    BookingChannel.CRM.value,
)
ONLINE_CHANNELS: frozenset[str] = frozenset({
    BookingChannel.WHATSAPP.value,
    BookingChannel.WEB_PORTAL.value,
})
ONLINE_PAYMENT_MODES: frozenset[str] = frozenset({
    PaymentMode.UPI_ADVANCE.value,
    PaymentMode.UPI_FULL.value,
})
EXCLUDED_BOOKING_STATUSES: frozenset[str] = frozenset({
    "HELD",
    "CANCELLED",
    "FORFEITED",
    "NO_SHOW",
    "NO_SHOW_RELEASED",
})
EXCLUDED_SLOT_STATUSES: frozenset[str] = frozenset({
    "AVAILABLE",
    "HELD",
    "CANCELLED",
    "FORFEITED",
    "NO_SHOW_RELEASED",
})


# ============================================================================
# Pydantic Schemas
# ============================================================================


class TurfSummary(BaseModel):
    id: str
    name: str
    phone: str
    whatsapp_phone_number_id: str | None = None
    waba_token_configured: bool = False
    is_demo: bool = False


class TenantSummaryResponse(BaseModel):
    customer_id: str
    name: str
    subscription_status: str
    is_demo: bool
    is_active: bool
    cashfree_vendor_id: str | None = None
    whatsapp_phone_number_id: str | None = None
    waba_token_configured: bool = False
    turfs: list[TurfSummary] = Field(default_factory=list)


class TenantOnboardRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    turf_name: str | None = None
    phone: str | None = None
    owner_name: str | None = None
    owner_mobile: str = Field(..., min_length=7, max_length=20)
    hourly_rate_standard: float = 800.0
    hourly_rate_prime: float = 1200.0
    cashfree_vendor_id: str | None = None
    whatsapp_phone_number_id: str | None = None


class TenantOnboardResponse(BaseModel):
    customer_id: str
    turf_id: str
    owner_user_id: str
    one_time_password: str
    must_reset_password: bool = True
    is_demo: bool = False


class TenantStatusUpdateRequest(BaseModel):
    subscription_status: str | None = None
    is_active: bool | None = None


class TenantStatusUpdateResponse(BaseModel):
    customer_id: str
    subscription_status: str
    is_active: bool


class TenantIntegrationsUpdateRequest(BaseModel):
    whatsapp_phone_number_id: str | None = None
    waba_access_token: str | None = None
    cashfree_vendor_id: str | None = None


class TenantIntegrationsUpdateResponse(BaseModel):
    customer_id: str
    turf_id: str | None = None
    whatsapp_phone_number_id: str | None = None
    cashfree_vendor_id: str | None = None
    waba_token_configured: bool = False


class VenueRevenueSummary(BaseModel):
    turf_id: str
    customer_id: str
    name: str
    is_demo: bool
    booked_hours: float
    gross_gmv: float
    platform_fee_earned: float
    owner_payout_total: float
    easy_split_status: str


class HQRevenueSummaryResponse(BaseModel):
    total_gmv: float
    total_platform_fees: float
    total_booked_hours: float
    total_owner_payout: float
    venues: list[VenueRevenueSummary] = Field(default_factory=list)


# ============================================================================
# Endpoints
# ============================================================================


@router.get("/tenants", response_model=list[TenantSummaryResponse])
async def list_tenants(
    include_demo: bool = Query(True, description="Include demo tenants in list"),
    db: AsyncSession = Depends(get_db),
) -> list[TenantSummaryResponse]:
    """List all customer tenants and their associated turfs."""
    stmt = (
        select(Customer)
        .options(selectinload(Customer.turfs))
        .order_by(Customer.created_at.desc())
    )
    if not include_demo:
        stmt = stmt.where(Customer.is_demo.is_(False))

    result = await db.execute(stmt)
    customers = result.scalars().all()

    response: list[TenantSummaryResponse] = []
    for cust in customers:
        turf_items: list[TurfSummary] = []
        primary_wa_id: str | None = None
        any_waba_configured = False

        for t in cust.turfs or []:
            if not include_demo and t.is_demo:
                continue
            if primary_wa_id is None and t.whatsapp_phone_number_id:
                primary_wa_id = t.whatsapp_phone_number_id
            turf_waba_configured = bool(getattr(t, "waba_access_token_enc", None))
            if turf_waba_configured:
                any_waba_configured = True
            turf_items.append(
                TurfSummary(
                    id=str(t.id),
                    name=t.name,
                    phone=t.phone,
                    whatsapp_phone_number_id=t.whatsapp_phone_number_id,
                    waba_token_configured=turf_waba_configured,
                    is_demo=bool(t.is_demo),
                )
            )

        response.append(
            TenantSummaryResponse(
                customer_id=cust.id,
                name=cust.name,
                subscription_status=cust.subscription_status,
                is_demo=bool(cust.is_demo),
                is_active=bool(cust.is_active),
                cashfree_vendor_id=cust.cashfree_vendor_id,
                whatsapp_phone_number_id=primary_wa_id,
                waba_token_configured=any_waba_configured,
                turfs=turf_items,
            )
        )

    return response


@router.post(
    "/tenants",
    response_model=TenantOnboardResponse,
    status_code=status.HTTP_201_CREATED,
)
async def onboard_tenant(
    payload: TenantOnboardRequest,
    db: AsyncSession = Depends(get_db),
) -> TenantOnboardResponse:
    """Onboard a new Customer Tenant, default Turf, 3 Pitches, TurfBalance, and Owner Staff account."""
    existing_staff = get_staff_by_mobile(payload.owner_mobile)
    if existing_staff:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Owner mobile number is already registered",
        )

    customer_id = f"cust_{uuid.uuid4().hex[:12]}"
    turf_id = uuid.uuid4()
    owner_user_id = f"usr-{int(datetime.now(UTC).timestamp())}-{uuid.uuid4().hex[:4]}"
    one_time_password = secrets.token_urlsafe(8)

    turf_name = (payload.turf_name or payload.name)[:100]
    phone = (payload.phone or payload.owner_mobile)[:20]
    owner_name = payload.owner_name or f"{payload.name} Owner"

    # 1. Create Customer
    customer = Customer(
        id=customer_id,
        name=payload.name,
        subscription_status="TRIAL",
        cashfree_vendor_id=payload.cashfree_vendor_id,
        owner_user_id=owner_user_id,
        is_demo=False,
        is_active=True,
    )
    db.add(customer)

    # 2. Create Turf
    turf = Turf(
        id=turf_id,
        customer_id=customer_id,
        name=turf_name,
        phone=phone,
        hourly_rate_standard=payload.hourly_rate_standard,
        hourly_rate_prime=payload.hourly_rate_prime,
        is_demo=False,
        whatsapp_phone_number_id=payload.whatsapp_phone_number_id,
    )
    db.add(turf)

    # 3. Create 3 Default Pitches (Note: Pitch has NO hourly_rate attribute)
    default_pitches = [
        Pitch(
            id=uuid.uuid4(),
            customer_id=customer_id,
            turf_id=turf_id,
            name="5s Pitch A",
            sport="cricket_football",
            pitch_type="5s",
        ),
        Pitch(
            id=uuid.uuid4(),
            customer_id=customer_id,
            turf_id=turf_id,
            name="5s Pitch B",
            sport="cricket_football",
            pitch_type="5s",
        ),
        Pitch(
            id=uuid.uuid4(),
            customer_id=customer_id,
            turf_id=turf_id,
            name="Full 7s",
            sport="football",
            pitch_type="7s",
        ),
    ]
    db.add_all(default_pitches)

    # 4. Create TurfBalance
    turf_balance = TurfBalance(
        id=uuid.uuid4(),
        customer_id=customer_id,
        turf_id=turf_id,
        balance=Decimal("0.00"),
        platform_dues=Decimal("0.00"),
        platform_revenue=Decimal("0.00"),
        total_withdrawn=Decimal("0.00"),
    )
    db.add(turf_balance)

    await db.commit()

    # 5. Provision Owner Staff User
    owner_user_data = {
        "id": owner_user_id,
        "name": owner_name,
        "mobile": payload.owner_mobile,
        "role": "OWNER",
        "customer_id": customer_id,
        "turf_id": str(turf_id),
        "is_demo": False,
        "must_reset_password": True,
        "password": one_time_password,
        "status": "Active",
        "assigned_grounds": ["*"],
        "permissions": {
            "checkIn": True,
            "settleBalance": True,
            "approvePayments": True,
            "viewFinance": True,
        },
    }
    upsert_staff_user(owner_user_data)

    return TenantOnboardResponse(
        customer_id=customer_id,
        turf_id=str(turf_id),
        owner_user_id=owner_user_id,
        one_time_password=one_time_password,
        must_reset_password=True,
        is_demo=False,
    )


@router.patch(
    "/tenants/{customer_id}/status",
    response_model=TenantStatusUpdateResponse,
)
async def update_tenant_status(
    customer_id: str,
    payload: TenantStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
) -> TenantStatusUpdateResponse:
    """Update a tenant's subscription status and active flag, syncing staff login status."""
    customer = await db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found",
        )

    if payload.subscription_status is not None:
        customer.subscription_status = payload.subscription_status

    if payload.is_active is not None:
        customer.is_active = payload.is_active

    customer.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(customer)

    is_suspended = (
        not bool(customer.is_active)
        or str(customer.subscription_status).upper() == "SUSPENDED"
    )
    target_staff_status = "Suspended" if is_suspended else "Active"
    update_staff_status_by_customer_id(customer_id, target_staff_status)

    return TenantStatusUpdateResponse(
        customer_id=customer.id,
        subscription_status=customer.subscription_status,
        is_active=bool(customer.is_active),
    )


@router.patch(
    "/tenants/{customer_id}/integrations",
    response_model=TenantIntegrationsUpdateResponse,
)
async def update_tenant_integrations(
    customer_id: str,
    payload: TenantIntegrationsUpdateRequest,
    db: AsyncSession = Depends(get_db),
) -> TenantIntegrationsUpdateResponse:
    """Configure per-tenant WhatsApp Cloud API credentials and Cashfree Easy Split vendor ID."""
    customer = await db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found",
        )

    turf_stmt = (
        select(Turf)
        .where(Turf.customer_id == customer_id)
        .order_by(Turf.created_at.asc())
    )
    turf = (await db.execute(turf_stmt)).scalars().first()

    if turf is None and (
        payload.whatsapp_phone_number_id is not None
        or payload.waba_access_token is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No turf found for customer '{customer_id}'",
        )

    if payload.cashfree_vendor_id is not None:
        cleaned_vendor_id = payload.cashfree_vendor_id.strip()
        customer.cashfree_vendor_id = cleaned_vendor_id or None

    if turf is not None:
        if payload.whatsapp_phone_number_id is not None:
            cleaned_wa_id = payload.whatsapp_phone_number_id.strip()
            turf.whatsapp_phone_number_id = cleaned_wa_id or None

        if payload.waba_access_token is not None:
            cleaned_token = payload.waba_access_token.strip()
            if cleaned_token:
                turf.waba_access_token_enc = encrypt_waba_token(cleaned_token)
            else:
                turf.waba_access_token_enc = None

        if hasattr(turf, "updated_at"):
            turf.updated_at = datetime.now(UTC)

    customer.updated_at = datetime.now(UTC)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="WhatsApp phone_number_id or Cashfree vendor_id is already assigned to another tenant",
        ) from exc

    await db.refresh(customer)
    if turf is not None:
        await db.refresh(turf)

    return TenantIntegrationsUpdateResponse(
        customer_id=customer.id,
        turf_id=str(turf.id) if turf is not None else None,
        whatsapp_phone_number_id=turf.whatsapp_phone_number_id if turf is not None else None,
        cashfree_vendor_id=customer.cashfree_vendor_id,
        waba_token_configured=bool(turf is not None and getattr(turf, "waba_access_token_enc", None)),
    )


@router.get("/revenue-summary", response_model=HQRevenueSummaryResponse)
async def get_revenue_summary(
    include_demo: bool = Query(False, description="Include demo venues in revenue summary"),
    db: AsyncSession = Depends(get_db),
) -> HQRevenueSummaryResponse:
    """Aggregate platform GMV, platform fees, booked hours, and owner payouts across venues."""
    turf_stmt = (
        select(Turf, Customer)
        .join(Customer, Turf.customer_id == Customer.id)
        .order_by(Turf.created_at.asc())
    )
    if not include_demo:
        turf_stmt = turf_stmt.where(
            Turf.is_demo.is_(False),
            Customer.is_demo.is_(False),
        )

    turf_rows = (await db.execute(turf_stmt)).all()

    ledger_cols = [
        TurfEscrowLedger.turf_id,
        func.coalesce(func.sum(TurfEscrowLedger.total_collected), 0).label("gmv"),
        func.coalesce(func.sum(TurfEscrowLedger.platform_fee), 0).label("fees"),
        func.coalesce(func.sum(TurfEscrowLedger.turf_owner_share), 0).label("owner_share"),
    ]
    has_ledger_hours = False
    if hasattr(TurfEscrowLedger, "booked_hours"):
        ledger_cols.append(
            func.coalesce(func.sum(TurfEscrowLedger.booked_hours), 0).label("booked_hours")
        )
        has_ledger_hours = True
    elif hasattr(TurfEscrowLedger, "hours"):
        ledger_cols.append(
            func.coalesce(func.sum(TurfEscrowLedger.hours), 0).label("booked_hours")
        )
        has_ledger_hours = True

    ledger_stmt = select(*ledger_cols).group_by(TurfEscrowLedger.turf_id)
    ledger_rows = (await db.execute(ledger_stmt)).all()
    ledger_map: dict[str, tuple[float, float, float, float]] = {
        str(row.turf_id): (
            float(row.gmv or 0.0),
            float(row.fees or 0.0),
            float(row.owner_share or 0.0),
            float(row.booked_hours or 0.0) if has_ledger_hours else 0.0,
        )
        for row in ledger_rows
    }

    balance_stmt = select(
        TurfBalance.turf_id,
        func.coalesce(TurfBalance.platform_revenue, 0).label("platform_revenue"),
        func.coalesce(TurfBalance.balance, 0).label("balance"),
    )
    balance_rows = (await db.execute(balance_stmt)).all()
    balance_map: dict[str, tuple[float, float]] = {
        str(row.turf_id): (
            float(row.platform_revenue or 0.0),
            float(row.balance or 0.0),
        )
        for row in balance_rows
    }

    total_gmv: float = 0.0
    total_platform_fees: float = 0.0
    total_booked_hours: float = 0.0
    total_owner_payout: float = 0.0
    venues: list[VenueRevenueSummary] = []

    for turf, cust in turf_rows:
        gmv, ledger_fees, ledger_owner_share, ledger_hours = ledger_map.get(
            str(turf.id), (0.0, 0.0, 0.0, 0.0)
        )
        balance_fees, balance_owner = balance_map.get(str(turf.id), (0.0, 0.0))

        platform_fee_earned = max(ledger_fees, balance_fees)
        owner_payout_total = max(ledger_owner_share, balance_owner)
        booked_hours = (
            ledger_hours
            if ledger_hours > 0.0
            else (platform_fee_earned / 20.0 if platform_fee_earned > 0.0 else 0.0)
        )
        easy_split_status = (
            "ACTIVE"
            if (cust.cashfree_vendor_id and cust.cashfree_vendor_id.strip())
            else "NOT_CONFIGURED"
        )

        total_gmv += gmv
        total_platform_fees += platform_fee_earned
        total_booked_hours += booked_hours
        total_owner_payout += owner_payout_total

        venues.append(
            VenueRevenueSummary(
                turf_id=str(turf.id),
                customer_id=cust.id,
                name=turf.name,
                is_demo=bool(turf.is_demo or cust.is_demo),
                booked_hours=round(booked_hours, 2),
                gross_gmv=round(gmv, 2),
                platform_fee_earned=round(platform_fee_earned, 2),
                owner_payout_total=round(owner_payout_total, 2),
                easy_split_status=easy_split_status,
            )
        )

    return HQRevenueSummaryResponse(
        total_gmv=round(total_gmv, 2),
        total_platform_fees=round(total_platform_fees, 2),
        total_booked_hours=round(total_booked_hours, 2),
        total_owner_payout=round(total_owner_payout, 2),
        venues=venues,
    )


# ============================================================================
# Booking Observability: Trace, Funnel Analytics & Error Feed (Phase 2)
# ============================================================================


class BookingEventResponse(BaseModel):
    id: int
    customer_id: str | None = None
    turf_id: str | None = None
    turf_name: str | None = None
    is_demo: bool = False
    booking_ref: str
    booking_id: str | None = None
    channel: str
    stage: str
    status: str
    error_code: str | None = None
    latency_ms: int | None = None
    payload_json: dict | None = None
    created_at: str


class BookingTraceResponse(BaseModel):
    booking_ref: str
    events: list[BookingEventResponse] = Field(default_factory=list)


class FunnelVenueMetrics(BaseModel):
    turf_id: str
    turf_name: str
    customer_id: str | None = None
    is_demo: bool = False
    slot_held: int = 0
    payment_link_created: int = 0
    booking_confirmed: int = 0
    checked_in: int = 0
    settled: int = 0
    hold_expired: int = 0
    hold_to_link_pct: float = 0.0
    link_to_paid_pct: float = 0.0
    hold_to_paid_pct: float = 0.0
    paid_to_checkin_pct: float = 0.0
    checkin_to_settled_pct: float = 0.0
    hold_dropoff_pct: float = 0.0


class FunnelAnalyticsResponse(BaseModel):
    days: int
    include_demo: bool
    totals: FunnelVenueMetrics
    venues: list[FunnelVenueMetrics] = Field(default_factory=list)


class ErrorFeedResponse(BaseModel):
    hours: int
    include_demo: bool
    total_count: int
    errors: list[BookingEventResponse] = Field(default_factory=list)


def _pct(num: int, den: int) -> float:
    if den <= 0:
        return 0.0
    return round(min(100.0, (num / den) * 100.0), 1)


def _to_event_response(ev: BookingEvent, turf_names: dict[str, str]) -> BookingEventResponse:
    tid_str = str(ev.turf_id) if ev.turf_id else None
    return BookingEventResponse(
        id=int(ev.id),
        customer_id=ev.customer_id,
        turf_id=tid_str,
        turf_name=turf_names.get(tid_str) if tid_str else None,
        is_demo=bool(ev.is_demo),
        booking_ref=ev.booking_ref,
        booking_id=str(ev.booking_id) if ev.booking_id else None,
        channel=ev.channel,
        stage=ev.stage,
        status=ev.status,
        error_code=ev.error_code,
        latency_ms=ev.latency_ms,
        payload_json=ev.payload_json,
        created_at=ev.created_at.isoformat() if ev.created_at else "",
    )


async def _load_turf_map(db: AsyncSession) -> dict[str, tuple[str, str | None, bool]]:
    rows = (
        await db.execute(select(Turf.id, Turf.name, Turf.customer_id, Turf.is_demo))
    ).all()
    return {
        str(r.id): (r.name, r.customer_id, bool(r.is_demo))
        for r in rows
    }


@router.get("/events/trace/{booking_ref}", response_model=BookingTraceResponse)
async def get_booking_event_trace(
    booking_ref: str,
    db: AsyncSession = Depends(get_db),
):
    """Returns ordered chronological event timeline for a single booking_ref."""
    norm_ref = normalize_booking_ref(booking_ref)
    stmt = (
        select(BookingEvent)
        .where(BookingEvent.booking_ref.in_([norm_ref, f"#{norm_ref}"]))
        .order_by(BookingEvent.created_at.asc(), BookingEvent.id.asc())
    )
    events = list((await db.execute(stmt)).scalars().all())
    turf_map = await _load_turf_map(db)
    turf_names = {k: v[0] for k, v in turf_map.items()}

    return BookingTraceResponse(
        booking_ref=norm_ref,
        events=[_to_event_response(ev, turf_names) for ev in events],
    )


@router.get("/events/funnel", response_model=FunnelAnalyticsResponse)
async def get_booking_funnel_analytics(
    turf_id: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    include_demo: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
):
    """Returns per-turf funnel counts and conversion/drop-off rates across booking stages."""
    cutoff = datetime.now(UTC) - timedelta(days=days)
    turf_map = await _load_turf_map(db)

    stmt = select(BookingEvent).where(BookingEvent.created_at >= cutoff)
    if not include_demo:
        stmt = stmt.where(BookingEvent.is_demo.is_(False))
    if turf_id:
        try:
            turf_uuid = uuid.UUID(turf_id.strip())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid turf_id UUID",
            )
        stmt = stmt.where(BookingEvent.turf_id == turf_uuid)

    events = list((await db.execute(stmt)).scalars().all())

    # Aggregate unique booking_refs per (turf_id, bucket) so retries don't skew conversion %
    per_turf_sets: dict[str, dict[str, set[str]]] = {}
    for tid_str, (_, _, t_is_demo) in turf_map.items():
        if turf_id and tid_str != str(uuid.UUID(turf_id.strip())):
            continue
        if not include_demo and t_is_demo:
            continue
        per_turf_sets[tid_str] = {
            "SLOT_HELD": set(),
            "PAYMENT_LINK_CREATED": set(),
            "BOOKING_CONFIRMED": set(),
            "CHECKED_IN": set(),
            "SETTLED": set(),
            "HOLD_EXPIRED": set(),
        }

    for ev in events:
        tid_str = str(ev.turf_id) if ev.turf_id else "unassigned"
        if tid_str not in per_turf_sets:
            per_turf_sets[tid_str] = {
                "SLOT_HELD": set(),
                "PAYMENT_LINK_CREATED": set(),
                "BOOKING_CONFIRMED": set(),
                "CHECKED_IN": set(),
                "SETTLED": set(),
                "HOLD_EXPIRED": set(),
            }
        bucket = per_turf_sets[tid_str]
        ref_key = ev.booking_ref
        if ev.stage == "SLOT_HELD" and ev.status == "OK":
            bucket["SLOT_HELD"].add(ref_key)
        elif ev.stage == "PAYMENT_LINK_CREATED" and ev.status == "OK":
            bucket["PAYMENT_LINK_CREATED"].add(ref_key)
        elif ev.stage == "BOOKING_CONFIRMED" and ev.status == "OK":
            bucket["BOOKING_CONFIRMED"].add(ref_key)
        elif ev.stage == "CHECKED_IN" and ev.status == "OK":
            bucket["CHECKED_IN"].add(ref_key)
        elif ev.stage == "SETTLED" and ev.status == "OK":
            bucket["SETTLED"].add(ref_key)
        elif ev.stage == "HOLD_EXPIRED":
            bucket["HOLD_EXPIRED"].add(ref_key)

    def _build_metrics(tid_key: str, buckets: dict[str, set[str]]) -> FunnelVenueMetrics:
        t_name, cust_id, t_demo = turf_map.get(tid_key, (tid_key, None, False))
        held = len(buckets["SLOT_HELD"])
        link = len(buckets["PAYMENT_LINK_CREATED"])
        paid = len(buckets["BOOKING_CONFIRMED"])
        checkin = len(buckets["CHECKED_IN"])
        settled = len(buckets["SETTLED"])
        expired = len(buckets["HOLD_EXPIRED"])
        return FunnelVenueMetrics(
            turf_id=tid_key,
            turf_name=t_name,
            customer_id=cust_id,
            is_demo=t_demo,
            slot_held=held,
            payment_link_created=link,
            booking_confirmed=paid,
            checked_in=checkin,
            settled=settled,
            hold_expired=expired,
            hold_to_link_pct=_pct(link, held),
            link_to_paid_pct=_pct(paid, link),
            hold_to_paid_pct=_pct(paid, held),
            paid_to_checkin_pct=_pct(checkin, paid),
            checkin_to_settled_pct=_pct(settled, checkin),
            hold_dropoff_pct=_pct(expired, held),
        )

    venues = [_build_metrics(tid_key, buckets) for tid_key, buckets in per_turf_sets.items()]
    venues.sort(key=lambda v: (v.slot_held, v.booking_confirmed, v.turf_name), reverse=True)

    tot_held = sum(v.slot_held for v in venues)
    tot_link = sum(v.payment_link_created for v in venues)
    tot_paid = sum(v.booking_confirmed for v in venues)
    tot_checkin = sum(v.checked_in for v in venues)
    tot_settled = sum(v.settled for v in venues)
    tot_expired = sum(v.hold_expired for v in venues)

    totals = FunnelVenueMetrics(
        turf_id="ALL",
        turf_name="All Venues" if include_demo else "All Live Venues",
        customer_id=None,
        is_demo=False,
        slot_held=tot_held,
        payment_link_created=tot_link,
        booking_confirmed=tot_paid,
        checked_in=tot_checkin,
        settled=tot_settled,
        hold_expired=tot_expired,
        hold_to_link_pct=_pct(tot_link, tot_held),
        link_to_paid_pct=_pct(tot_paid, tot_link),
        hold_to_paid_pct=_pct(tot_paid, tot_held),
        paid_to_checkin_pct=_pct(tot_checkin, tot_paid),
        checkin_to_settled_pct=_pct(tot_settled, tot_checkin),
        hold_dropoff_pct=_pct(tot_expired, tot_held),
    )

    return FunnelAnalyticsResponse(
        days=days,
        include_demo=include_demo,
        totals=totals,
        venues=venues,
    )


@router.get("/events/errors", response_model=ErrorFeedResponse)
async def get_recent_error_events(
    hours: int = Query(default=24, ge=1, le=720),
    include_demo: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Returns recent FAILED booking pipeline events for HQ alerting."""
    cutoff = datetime.now(UTC) - timedelta(hours=hours)
    stmt = select(BookingEvent).where(
        BookingEvent.status == "FAILED",
        BookingEvent.created_at >= cutoff,
    )
    if not include_demo:
        stmt = stmt.where(BookingEvent.is_demo.is_(False))
    stmt = stmt.order_by(BookingEvent.created_at.desc(), BookingEvent.id.desc()).limit(limit)

    events = list((await db.execute(stmt)).scalars().all())
    turf_map = await _load_turf_map(db)
    turf_names = {k: v[0] for k, v in turf_map.items()}

    return ErrorFeedResponse(
        hours=hours,
        include_demo=include_demo,
        total_count=len(events),
        errors=[_to_event_response(ev, turf_names) for ev in events],
    )


# ============================================================================
# HQ Multi-Tenant Channel Analytics, Venue Drill-Down & Admin Controls
# ============================================================================


class DateRangeInfo(BaseModel):
    preset: str
    start_date: str
    end_date: str
    start_utc: str
    end_utc: str


class FeeConfigInfo(BaseModel):
    platform_fee_per_hour: float = 20.0
    gst_rate_pct: float = 18.0


class ChannelMetrics(BaseModel):
    bookings: int = 0
    hours: float = 0.0
    pct_bookings: float = 0.0
    pct_hours: float = 0.0
    gmv: float = 0.0
    online_advances: float = 0.0
    platform_fee_base: float = 0.0
    platform_fee_gst: float = 0.0
    platform_fee_total: float = 0.0


class HQGlobalKPIs(BaseModel):
    active_venues: int = 0
    trial_venues: int = 0
    suspended_venues: int = 0
    paused_venues: int = 0
    total_venues: int = 0
    total_confirmed_bookings: int = 0
    total_booked_hours: float = 0.0
    total_gmv: float = 0.0
    total_online_advances: float = 0.0
    platform_fee_base: float = 0.0
    platform_fee_gst: float = 0.0
    platform_fee_total: float = 0.0
    total_net_partner_payout: float = 0.0
    total_net_venue_earnings: float = 0.0
    channels: dict[str, ChannelMetrics] = Field(default_factory=dict)
    walk_in_pos_crm: ChannelMetrics = Field(default_factory=ChannelMetrics)


class VenueAnalyticsRow(BaseModel):
    turf_id: str
    customer_id: str
    name: str
    city: str | None = None
    area: str | None = None
    status: str
    is_active: bool
    is_demo: bool
    advance_per_hour: float
    hourly_rate_standard: float
    hourly_rate_prime: float
    active_pitches_count: int = 0
    last_whatsapp_booking_at: str | None = None
    whatsapp_bookings: int = 0
    whatsapp_hours: float = 0.0
    whatsapp_revenue: float = 0.0
    whatsapp_adoption_pct: float = 0.0
    web_portal_bookings: int = 0
    web_portal_hours: float = 0.0
    web_portal_revenue: float = 0.0
    walk_in_bookings: int = 0
    walk_in_hours: float = 0.0
    walk_in_revenue: float = 0.0
    crm_bookings: int = 0
    crm_hours: float = 0.0
    crm_revenue: float = 0.0
    walk_in_crm_bookings: int = 0
    walk_in_crm_hours: float = 0.0
    walk_in_crm_revenue: float = 0.0
    total_bookings: int = 0
    total_booked_hours: float = 0.0
    gross_revenue: float = 0.0
    online_advance_collected: float = 0.0
    platform_fee_base: float = 0.0
    platform_fee_gst: float = 0.0
    platform_fee_total: float = 0.0
    net_partner_payout: float = 0.0
    net_venue_earnings: float = 0.0
    easy_split_status: str = "NOT_CONFIGURED"
    whatsapp_phone_number_id: str | None = None
    waba_token_configured: bool = False
    cashfree_vendor_id: str | None = None


class HQAnalyticsOverviewResponse(BaseModel):
    date_range: DateRangeInfo
    include_demo: bool
    fee_config: FeeConfigInfo
    kpis: HQGlobalKPIs
    venues: list[VenueAnalyticsRow] = Field(default_factory=list)


class PitchBreakdownItem(BaseModel):
    pitch_id: str
    name: str
    sport: str
    pitch_type: str
    total_bookings: int = 0
    booked_hours: float = 0.0
    gross_revenue: float = 0.0
    whatsapp_bookings: int = 0
    web_portal_bookings: int = 0
    walk_in_bookings: int = 0
    crm_bookings: int = 0


class RecentBookingItem(BaseModel):
    booking_id: str
    booking_ref: str
    customer_name: str
    customer_phone_masked: str
    pitch_name: str
    booking_channel: str
    duration_hours: float
    total_amount: float
    advance_paid: float
    balance_due: float
    checkin_status: str
    slot_start_time: str | None = None
    created_at: str


class VenueConfigInfo(BaseModel):
    turf_id: str
    advance_per_hour: float
    hourly_rate_standard: float
    hourly_rate_prime: float
    platform_fee_per_hour: float = 20.0
    gst_rate_pct: float = 18.0


class VenueDrilldownResponse(BaseModel):
    date_range: DateRangeInfo
    venue: VenueAnalyticsRow
    pitches: list[PitchBreakdownItem] = Field(default_factory=list)
    channel_split: dict[str, ChannelMetrics] = Field(default_factory=dict)
    recent_bookings: list[RecentBookingItem] = Field(default_factory=list)
    active_vouchers_count: int = 0
    active_vouchers_value: float = 0.0
    config: VenueConfigInfo


class VenueConfigUpdateRequest(BaseModel):
    advance_per_hour: float | None = Field(default=None, ge=0, le=50000)
    hourly_rate_standard: float | None = Field(default=None, gt=0, le=100000)
    hourly_rate_prime: float | None = Field(default=None, gt=0, le=100000)


class VenueConfigUpdateResponse(BaseModel):
    turf_id: str
    customer_id: str
    name: str
    advance_per_hour: float
    hourly_rate_standard: float
    hourly_rate_prime: float
    platform_fee_per_hour: float = 20.0
    gst_rate_pct: float = 18.0
    updated_at: str


# ============================================================================
# Analytics Helpers (Strict IST Date Windows & Decimal Accounting)
# ============================================================================


def _q2(val: object) -> Decimal:
    if val is None:
        return Decimal("0.00")
    if isinstance(val, Decimal):
        return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0.00")


def _calc_fee_parts(hours: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    base = _q2(hours * PLATFORM_FEE_PER_HOUR_DEC)
    gst = _q2(base * GST_RATE_DEC)
    total = _q2(base + gst)
    return base, gst, total


def _normalize_channel(raw: str | None) -> str:
    cleaned = (raw or "").strip().upper()
    if cleaned in CANONICAL_CHANNELS:
        return cleaned
    return BookingChannel.CRM.value


def _normalize_venue_status(customer: Customer) -> str:
    if not bool(customer.is_active):
        return "SUSPENDED"
    raw = (customer.subscription_status or "TRIAL").strip().upper()
    if raw in ("ACTIVE", "TRIAL", "SUSPENDED", "PAUSED"):
        return raw
    return raw


def _booking_duration_hours(booking: Booking) -> Decimal:
    dur_mins = getattr(booking, "duration_minutes", None)
    if isinstance(dur_mins, (int, float, Decimal)) and not isinstance(dur_mins, bool) and dur_mins > 0:
        return _q2(Decimal(str(dur_mins)) / Decimal("60"))
    return Decimal("1.00")


def _is_confirmed_booking(booking: Booking, slot: Slot | None) -> bool:
    checkin = (getattr(booking, "checkin_status", "") or "").strip().upper()
    if checkin in EXCLUDED_BOOKING_STATUSES:
        return False
    if slot is not None:
        s_status = (getattr(slot, "status", "") or "").strip().upper()
        if s_status in EXCLUDED_SLOT_STATUSES:
            return False
    return True


def _compute_online_advance(
    booking: Booking,
    channel: str,
    completed_online_payments_by_booking: dict[str, Decimal],
) -> Decimal:
    paid_online = completed_online_payments_by_booking.get(str(booking.id), Decimal("0.00"))
    if paid_online > Decimal("0.00"):
        return _q2(paid_online)
    if channel in ONLINE_CHANNELS:
        return _q2(booking.advance_paid)
    return Decimal("0.00")


def _mask_phone(phone: str | None) -> str:
    if not phone:
        return "—"
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) <= 4:
        return "••••"
    return f"{digits[:2]}••••{digits[-4:]}"


def _csv_safe(value: object) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _pct_float(num: float | Decimal, den: float | Decimal) -> float:
    den_f = float(den or 0)
    if den_f <= 0:
        return 0.0
    return round(min(100.0, (float(num or 0) / den_f) * 100.0), 1)


def _resolve_ist_date_range(
    preset: str,
    start_date_str: str | None,
    end_date_str: str | None,
) -> tuple[DateRangeInfo, datetime, datetime]:
    preset_norm = (preset or "30d").strip().lower()
    now_ist = datetime.now(IST)
    today_ist = now_ist.date()

    if preset_norm == "today":
        s_date, e_date = today_ist, today_ist
    elif preset_norm == "7d":
        s_date, e_date = today_ist - timedelta(days=6), today_ist
    elif preset_norm == "month":
        s_date, e_date = date(today_ist.year, today_ist.month, 1), today_ist
    elif preset_norm == "30d":
        s_date, e_date = today_ist - timedelta(days=29), today_ist
    elif preset_norm == "custom":
        if not start_date_str or not end_date_str:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Both start_date and end_date (YYYY-MM-DD) are required for custom range.",
            )
        try:
            s_date = date.fromisoformat(start_date_str.strip())
            e_date = date.fromisoformat(end_date_str.strip())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid date format. Use YYYY-MM-DD.",
            ) from exc
        if s_date > e_date:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="start_date must be on or before end_date.",
            )
        if (e_date - s_date).days > 366:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Custom range cannot exceed 366 days.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid preset. Allowed: today, 7d, month, 30d, custom.",
        )

    start_ist = datetime.combine(s_date, time.min, tzinfo=IST)
    end_ist = datetime.combine(e_date, time.max, tzinfo=IST)
    start_utc = start_ist.astimezone(UTC)
    end_utc = end_ist.astimezone(UTC)

    return (
        DateRangeInfo(
            preset=preset_norm,
            start_date=s_date.isoformat(),
            end_date=e_date.isoformat(),
            start_utc=start_utc.isoformat(),
            end_utc=end_utc.isoformat(),
        ),
        start_utc,
        end_utc,
    )


def _new_channel_acc() -> dict[str, dict[str, Decimal | int]]:
    return {
        ch: {
            "bookings": 0,
            "hours": Decimal("0.00"),
            "gmv": Decimal("0.00"),
            "online_advances": Decimal("0.00"),
        }
        for ch in CANONICAL_CHANNELS
    }


def _finalize_channel_metrics(
    acc: dict[str, dict[str, Decimal | int]],
    total_bookings: int,
    total_hours: Decimal,
) -> tuple[dict[str, ChannelMetrics], ChannelMetrics]:
    result: dict[str, ChannelMetrics] = {}
    for ch in CANONICAL_CHANNELS:
        raw = acc[ch]
        cnt = int(raw["bookings"])
        hrs = _q2(raw["hours"])
        gmv = _q2(raw["gmv"])
        adv = _q2(raw["online_advances"])
        fee_base, fee_gst, fee_total = _calc_fee_parts(hrs)
        result[ch] = ChannelMetrics(
            bookings=cnt,
            hours=float(hrs),
            pct_bookings=_pct_float(cnt, total_bookings),
            pct_hours=_pct_float(hrs, total_hours),
            gmv=float(gmv),
            online_advances=float(adv),
            platform_fee_base=float(fee_base),
            platform_fee_gst=float(fee_gst),
            platform_fee_total=float(fee_total),
        )

    w_cnt = int(acc["WALK_IN"]["bookings"]) + int(acc["CRM"]["bookings"])
    w_hrs = _q2(Decimal(str(acc["WALK_IN"]["hours"])) + Decimal(str(acc["CRM"]["hours"])))
    w_gmv = _q2(Decimal(str(acc["WALK_IN"]["gmv"])) + Decimal(str(acc["CRM"]["gmv"])))
    w_adv = _q2(
        Decimal(str(acc["WALK_IN"]["online_advances"]))
        + Decimal(str(acc["CRM"]["online_advances"]))
    )
    w_base, w_gst, w_total = _calc_fee_parts(w_hrs)
    walk_in_pos_crm = ChannelMetrics(
        bookings=w_cnt,
        hours=float(w_hrs),
        pct_bookings=_pct_float(w_cnt, total_bookings),
        pct_hours=_pct_float(w_hrs, total_hours),
        gmv=float(w_gmv),
        online_advances=float(w_adv),
        platform_fee_base=float(w_base),
        platform_fee_gst=float(w_gst),
        platform_fee_total=float(w_total),
    )
    return result, walk_in_pos_crm


def _build_venue_analytics_row(
    turf: Turf,
    cust: Customer,
    pitch_count: int,
    last_wa_ts: datetime | None,
    ch_acc: dict[str, dict[str, Decimal | int]],
) -> VenueAnalyticsRow:
    wa = ch_acc[BookingChannel.WHATSAPP.value]
    wb = ch_acc[BookingChannel.WEB_PORTAL.value]
    wi = ch_acc[BookingChannel.WALK_IN.value]
    cr = ch_acc[BookingChannel.CRM.value]

    wa_cnt, wb_cnt, wi_cnt, cr_cnt = (
        int(wa["bookings"]),
        int(wb["bookings"]),
        int(wi["bookings"]),
        int(cr["bookings"]),
    )
    wa_hrs = _q2(wa["hours"])
    wb_hrs = _q2(wb["hours"])
    wi_hrs = _q2(wi["hours"])
    cr_hrs = _q2(cr["hours"])

    wa_rev = _q2(wa["gmv"])
    wb_rev = _q2(wb["gmv"])
    wi_rev = _q2(wi["gmv"])
    cr_rev = _q2(cr["gmv"])

    total_cnt = wa_cnt + wb_cnt + wi_cnt + cr_cnt
    total_hrs = _q2(wa_hrs + wb_hrs + wi_hrs + cr_hrs)
    total_gmv = _q2(wa_rev + wb_rev + wi_rev + cr_rev)
    total_online_adv = _q2(
        Decimal(str(wa["online_advances"]))
        + Decimal(str(wb["online_advances"]))
        + Decimal(str(wi["online_advances"]))
        + Decimal(str(cr["online_advances"]))
    )

    fee_base, fee_gst, fee_total = _calc_fee_parts(total_hrs)
    net_partner_payout = _q2(total_online_adv - fee_total)
    net_venue_earnings = _q2(total_gmv - fee_total)
    easy_split_status = (
        "ACTIVE"
        if (cust.cashfree_vendor_id and cust.cashfree_vendor_id.strip())
        else "NOT_CONFIGURED"
    )

    return VenueAnalyticsRow(
        turf_id=str(turf.id),
        customer_id=cust.id,
        name=turf.name,
        city=turf.city,
        area=turf.area,
        status=_normalize_venue_status(cust),
        is_active=bool(cust.is_active),
        is_demo=bool(turf.is_demo or cust.is_demo),
        advance_per_hour=float(_q2(getattr(turf, "advance_per_hour", 100.00))),
        hourly_rate_standard=float(_q2(getattr(turf, "hourly_rate_standard", 800.00))),
        hourly_rate_prime=float(_q2(getattr(turf, "hourly_rate_prime", 1200.00))),
        active_pitches_count=pitch_count,
        last_whatsapp_booking_at=last_wa_ts.astimezone(IST).isoformat() if last_wa_ts else None,
        whatsapp_bookings=wa_cnt,
        whatsapp_hours=float(wa_hrs),
        whatsapp_revenue=float(wa_rev),
        whatsapp_adoption_pct=_pct_float(wa_cnt, total_cnt),
        web_portal_bookings=wb_cnt,
        web_portal_hours=float(wb_hrs),
        web_portal_revenue=float(wb_rev),
        walk_in_bookings=wi_cnt,
        walk_in_hours=float(wi_hrs),
        walk_in_revenue=float(wi_rev),
        crm_bookings=cr_cnt,
        crm_hours=float(cr_hrs),
        crm_revenue=float(cr_rev),
        walk_in_crm_bookings=wi_cnt + cr_cnt,
        walk_in_crm_hours=float(_q2(wi_hrs + cr_hrs)),
        walk_in_crm_revenue=float(_q2(wi_rev + cr_rev)),
        total_bookings=total_cnt,
        total_booked_hours=float(total_hrs),
        gross_revenue=float(total_gmv),
        online_advance_collected=float(total_online_adv),
        platform_fee_base=float(fee_base),
        platform_fee_gst=float(fee_gst),
        platform_fee_total=float(fee_total),
        net_partner_payout=float(net_partner_payout),
        net_venue_earnings=float(net_venue_earnings),
        easy_split_status=easy_split_status,
        whatsapp_phone_number_id=turf.whatsapp_phone_number_id,
        waba_token_configured=bool(getattr(turf, "waba_access_token_enc", None)),
        cashfree_vendor_id=cust.cashfree_vendor_id,
    )


async def _load_online_payments_map(
    db: AsyncSession,
    booking_ids: list[uuid.UUID],
) -> dict[str, Decimal]:
    if not booking_ids:
        return {}
    stmt = select(Payment).where(
        Payment.booking_id.in_(booking_ids),
        Payment.status == PaymentStatus.COMPLETED.value,
        Payment.payment_mode.in_(list(ONLINE_PAYMENT_MODES)),
    )
    rows = (await db.execute(stmt)).scalars().all()
    payments_map: dict[str, Decimal] = {}
    for p in rows:
        if p.booking_id is None:
            continue
        key = str(p.booking_id)
        payments_map[key] = _q2(payments_map.get(key, Decimal("0.00")) + _q2(p.amount))
    return payments_map


@router.get("/analytics/overview", response_model=HQAnalyticsOverviewResponse)
async def get_hq_analytics_overview(
    preset: str = Query(default="30d", description="today, 7d, month, 30d, or custom"),
    start_date: str | None = Query(default=None, description="YYYY-MM-DD (required for custom)"),
    end_date: str | None = Query(default=None, description="YYYY-MM-DD (required for custom)"),
    include_demo: bool = Query(default=False, description="Include demo venues in aggregation"),
    db: AsyncSession = Depends(get_db),
) -> HQAnalyticsOverviewResponse:
    """Super-Admin HQ overview aggregating confirmed bookings by canonical channel and venue."""
    date_info, start_utc, end_utc = _resolve_ist_date_range(preset, start_date, end_date)

    turf_stmt = (
        select(Turf, Customer)
        .join(Customer, Turf.customer_id == Customer.id)
        .order_by(Turf.created_at.asc())
    )
    if not include_demo:
        turf_stmt = turf_stmt.where(
            Turf.is_demo.is_(False),
            Customer.is_demo.is_(False),
        )
    turf_rows = (await db.execute(turf_stmt)).all()
    turf_ids = [t.id for t, _ in turf_rows]

    pitch_counts: dict[str, int] = {}
    last_wa_map: dict[str, datetime] = {}
    per_turf_acc: dict[str, dict[str, dict[str, Decimal | int]]] = {
        str(tid): _new_channel_acc() for tid in turf_ids
    }
    global_acc = _new_channel_acc()

    if turf_ids:
        p_rows = (
            await db.execute(
                select(Pitch.turf_id, func.count(Pitch.id).label("cnt"))
                .where(Pitch.turf_id.in_(turf_ids))
                .group_by(Pitch.turf_id)
            )
        ).all()
        pitch_counts = {str(r.turf_id): int(r.cnt or 0) for r in p_rows}

        # All-time latest confirmed WhatsApp booking timestamp per turf for Bot Health
        wa_ts_rows = (
            await db.execute(
                select(Booking.turf_id, Booking.checkin_status, Booking.created_at, Slot.status)
                .outerjoin(Slot, Booking.slot_id == Slot.id)
                .where(
                    Booking.turf_id.in_(turf_ids),
                    Booking.booking_channel == BookingChannel.WHATSAPP.value,
                )
            )
        ).all()
        for t_id, checkin_st, created_dt, slot_st in wa_ts_rows:
            if (checkin_st or "").strip().upper() in EXCLUDED_BOOKING_STATUSES:
                continue
            if slot_st and slot_st.strip().upper() in EXCLUDED_SLOT_STATUSES:
                continue
            if created_dt is None:
                continue
            key = str(t_id)
            existing = last_wa_map.get(key)
            if existing is None or created_dt > existing:
                last_wa_map[key] = created_dt

        # Bookings within the requested IST window
        b_rows = (
            await db.execute(
                select(Booking, Slot)
                .outerjoin(Slot, Booking.slot_id == Slot.id)
                .where(
                    Booking.turf_id.in_(turf_ids),
                    Booking.created_at >= start_utc,
                    Booking.created_at <= end_utc,
                )
            )
        ).all()

        confirmed_rows: list[tuple[Booking, str, Decimal, Decimal]] = []
        confirmed_ids: list[uuid.UUID] = []
        for booking, slot in b_rows:
            if not _is_confirmed_booking(booking, slot):
                continue
            channel = _normalize_channel(booking.booking_channel)
            hours = _booking_duration_hours(booking)
            gmv = _q2(booking.total_amount)
            confirmed_rows.append((booking, channel, hours, gmv))
            confirmed_ids.append(booking.id)

        online_payments_map = await _load_online_payments_map(db, confirmed_ids)

        for booking, channel, hours, gmv in confirmed_rows:
            tid_key = str(booking.turf_id)
            online_adv = _compute_online_advance(booking, channel, online_payments_map)
            for target_acc in (per_turf_acc[tid_key], global_acc):
                bucket = target_acc[channel]
                bucket["bookings"] = int(bucket["bookings"]) + 1
                bucket["hours"] = _q2(Decimal(str(bucket["hours"])) + hours)
                bucket["gmv"] = _q2(Decimal(str(bucket["gmv"])) + gmv)
                bucket["online_advances"] = _q2(
                    Decimal(str(bucket["online_advances"])) + online_adv
                )

    venues: list[VenueAnalyticsRow] = []
    active_venues = 0
    trial_venues = 0
    suspended_venues = 0
    paused_venues = 0

    for turf, cust in turf_rows:
        row = _build_venue_analytics_row(
            turf=turf,
            cust=cust,
            pitch_count=pitch_counts.get(str(turf.id), 0),
            last_wa_ts=last_wa_map.get(str(turf.id)),
            ch_acc=per_turf_acc[str(turf.id)],
        )
        venues.append(row)
        if row.status == "SUSPENDED":
            suspended_venues += 1
        elif row.status == "PAUSED":
            paused_venues += 1
        elif row.status == "TRIAL":
            trial_venues += 1
            active_venues += 1
        else:
            active_venues += 1

    total_confirmed = sum(int(global_acc[ch]["bookings"]) for ch in CANONICAL_CHANNELS)
    total_hours = _q2(
        sum((Decimal(str(global_acc[ch]["hours"])) for ch in CANONICAL_CHANNELS), Decimal("0.00"))
    )
    total_gmv = _q2(
        sum((Decimal(str(global_acc[ch]["gmv"])) for ch in CANONICAL_CHANNELS), Decimal("0.00"))
    )
    total_online_adv = _q2(
        sum(
            (Decimal(str(global_acc[ch]["online_advances"])) for ch in CANONICAL_CHANNELS),
            Decimal("0.00"),
        )
    )
    fee_base, fee_gst, fee_total = _calc_fee_parts(total_hours)
    channels_metrics, walk_in_pos_crm = _finalize_channel_metrics(
        global_acc, total_confirmed, total_hours
    )

    kpis = HQGlobalKPIs(
        active_venues=active_venues,
        trial_venues=trial_venues,
        suspended_venues=suspended_venues,
        paused_venues=paused_venues,
        total_venues=len(venues),
        total_confirmed_bookings=total_confirmed,
        total_booked_hours=float(total_hours),
        total_gmv=float(total_gmv),
        total_online_advances=float(total_online_adv),
        platform_fee_base=float(fee_base),
        platform_fee_gst=float(fee_gst),
        platform_fee_total=float(fee_total),
        total_net_partner_payout=float(_q2(total_online_adv - fee_total)),
        total_net_venue_earnings=float(_q2(total_gmv - fee_total)),
        channels=channels_metrics,
        walk_in_pos_crm=walk_in_pos_crm,
    )

    return HQAnalyticsOverviewResponse(
        date_range=date_info,
        include_demo=include_demo,
        fee_config=FeeConfigInfo(
            platform_fee_per_hour=float(PLATFORM_FEE_PER_HOUR_DEC),
            gst_rate_pct=GST_RATE_PCT,
        ),
        kpis=kpis,
        venues=venues,
    )


@router.get("/venues/{turf_id}/detail", response_model=VenueDrilldownResponse)
async def get_venue_drilldown_detail(
    turf_id: str,
    preset: str = Query(default="30d"),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> VenueDrilldownResponse:
    """Returns pitch-wise breakdown, channel split, recent 10 bookings, active vouchers, and fee config."""
    try:
        turf_uuid = uuid.UUID(turf_id.strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid turf_id UUID",
        ) from exc

    row = (
        await db.execute(
            select(Turf, Customer)
            .join(Customer, Turf.customer_id == Customer.id)
            .where(Turf.id == turf_uuid)
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{turf_id}' not found",
        )
    turf, cust = row
    date_info, start_utc, end_utc = _resolve_ist_date_range(preset, start_date, end_date)

    pitches = list(
        (
            await db.execute(
                select(Pitch).where(Pitch.turf_id == turf_uuid).order_by(Pitch.name.asc())
            )
        )
        .scalars()
        .all()
    )
    pitch_map: dict[str, Pitch] = {str(p.id): p for p in pitches}

    # Range bookings for aggregation
    b_rows = (
        await db.execute(
            select(Booking, Slot)
            .outerjoin(Slot, Booking.slot_id == Slot.id)
            .where(
                Booking.turf_id == turf_uuid,
                Booking.created_at >= start_utc,
                Booking.created_at <= end_utc,
            )
        )
    ).all()

    ch_acc = _new_channel_acc()
    pitch_acc: dict[str, dict[str, Decimal | int]] = {
        str(p.id): {
            "total_bookings": 0,
            "booked_hours": Decimal("0.00"),
            "gross_revenue": Decimal("0.00"),
            "whatsapp_bookings": 0,
            "web_portal_bookings": 0,
            "walk_in_bookings": 0,
            "crm_bookings": 0,
        }
        for p in pitches
    }

    confirmed_items: list[tuple[Booking, str, Decimal, Decimal]] = []
    confirmed_ids: list[uuid.UUID] = []
    for booking, slot in b_rows:
        if not _is_confirmed_booking(booking, slot):
            continue
        channel = _normalize_channel(booking.booking_channel)
        hours = _booking_duration_hours(booking)
        gmv = _q2(booking.total_amount)
        confirmed_items.append((booking, channel, hours, gmv))
        confirmed_ids.append(booking.id)

    online_payments_map = await _load_online_payments_map(db, confirmed_ids)

    for booking, channel, hours, gmv in confirmed_items:
        online_adv = _compute_online_advance(booking, channel, online_payments_map)
        bucket = ch_acc[channel]
        bucket["bookings"] = int(bucket["bookings"]) + 1
        bucket["hours"] = _q2(Decimal(str(bucket["hours"])) + hours)
        bucket["gmv"] = _q2(Decimal(str(bucket["gmv"])) + gmv)
        bucket["online_advances"] = _q2(Decimal(str(bucket["online_advances"])) + online_adv)

        pid_key = str(booking.pitch_id)
        if pid_key in pitch_acc:
            pa = pitch_acc[pid_key]
            pa["total_bookings"] = int(pa["total_bookings"]) + 1
            pa["booked_hours"] = _q2(Decimal(str(pa["booked_hours"])) + hours)
            pa["gross_revenue"] = _q2(Decimal(str(pa["gross_revenue"])) + gmv)
            ch_key = f"{channel.lower()}_bookings"
            if ch_key in pa:
                pa[ch_key] = int(pa[ch_key]) + 1

    # Recent 10 bookings (all-time latest for operational context)
    recent_rows = (
        await db.execute(
            select(Booking, Slot)
            .outerjoin(Slot, Booking.slot_id == Slot.id)
            .where(Booking.turf_id == turf_uuid)
            .order_by(Booking.created_at.desc())
            .limit(10)
        )
    ).all()
    recent_bookings: list[RecentBookingItem] = []
    for booking, slot in recent_rows:
        pitch_obj = pitch_map.get(str(booking.pitch_id))
        recent_bookings.append(
            RecentBookingItem(
                booking_id=str(booking.id),
                booking_ref=booking.booking_ref,
                customer_name=booking.customer_name or "Walk-In Captain",
                customer_phone_masked=_mask_phone(booking.customer_phone),
                pitch_name=pitch_obj.name if pitch_obj else "Pitch",
                booking_channel=_normalize_channel(booking.booking_channel),
                duration_hours=float(_booking_duration_hours(booking)),
                total_amount=float(_q2(booking.total_amount)),
                advance_paid=float(_q2(booking.advance_paid)),
                balance_due=float(_q2(booking.balance_due)),
                checkin_status=(booking.checkin_status or "PENDING").upper(),
                slot_start_time=(
                    slot.start_time.astimezone(IST).isoformat()
                    if slot and slot.start_time
                    else None
                ),
                created_at=(
                    booking.created_at.astimezone(IST).isoformat()
                    if booking.created_at
                    else ""
                ),
            )
        )

    # All-time latest confirmed WhatsApp booking timestamp
    last_wa_ts: datetime | None = None
    wa_rows = (
        await db.execute(
            select(Booking.checkin_status, Booking.created_at, Slot.status)
            .outerjoin(Slot, Booking.slot_id == Slot.id)
            .where(
                Booking.turf_id == turf_uuid,
                Booking.booking_channel == BookingChannel.WHATSAPP.value,
            )
        )
    ).all()
    for checkin_st, created_dt, slot_st in wa_rows:
        if (checkin_st or "").strip().upper() in EXCLUDED_BOOKING_STATUSES:
            continue
        if slot_st and slot_st.strip().upper() in EXCLUDED_SLOT_STATUSES:
            continue
        if created_dt and (last_wa_ts is None or created_dt > last_wa_ts):
            last_wa_ts = created_dt

    # Active vouchers (check expiry in Python for SQLite/Postgres TZ consistency)
    now_utc = datetime.now(UTC)
    voucher_rows = (
        await db.execute(
            select(CreditVoucher).where(
                CreditVoucher.turf_id == turf_uuid,
                CreditVoucher.status == VoucherStatus.ACTIVE.value,
            )
        )
    ).scalars().all()
    active_vouchers = [
        v for v in voucher_rows if v.expires_at is None or v.expires_at > now_utc
    ]
    active_vouchers_value = _q2(
        sum((_q2(v.amount) for v in active_vouchers), Decimal("0.00"))
    )

    venue_row = _build_venue_analytics_row(
        turf=turf,
        cust=cust,
        pitch_count=len(pitches),
        last_wa_ts=last_wa_ts,
        ch_acc=ch_acc,
    )
    channel_split, _ = _finalize_channel_metrics(
        ch_acc,
        venue_row.total_bookings,
        Decimal(str(venue_row.total_booked_hours)),
    )
    pitch_items = [
        PitchBreakdownItem(
            pitch_id=str(p.id),
            name=p.name,
            sport=p.sport,
            pitch_type=p.pitch_type,
            total_bookings=int(pitch_acc[str(p.id)]["total_bookings"]),
            booked_hours=float(_q2(pitch_acc[str(p.id)]["booked_hours"])),
            gross_revenue=float(_q2(pitch_acc[str(p.id)]["gross_revenue"])),
            whatsapp_bookings=int(pitch_acc[str(p.id)]["whatsapp_bookings"]),
            web_portal_bookings=int(pitch_acc[str(p.id)]["web_portal_bookings"]),
            walk_in_bookings=int(pitch_acc[str(p.id)]["walk_in_bookings"]),
            crm_bookings=int(pitch_acc[str(p.id)]["crm_bookings"]),
        )
        for p in pitches
    ]

    return VenueDrilldownResponse(
        date_range=date_info,
        venue=venue_row,
        pitches=pitch_items,
        channel_split=channel_split,
        recent_bookings=recent_bookings,
        active_vouchers_count=len(active_vouchers),
        active_vouchers_value=float(active_vouchers_value),
        config=VenueConfigInfo(
            turf_id=str(turf.id),
            advance_per_hour=float(_q2(getattr(turf, "advance_per_hour", 100.00))),
            hourly_rate_standard=float(_q2(getattr(turf, "hourly_rate_standard", 800.00))),
            hourly_rate_prime=float(_q2(getattr(turf, "hourly_rate_prime", 1200.00))),
            platform_fee_per_hour=float(PLATFORM_FEE_PER_HOUR_DEC),
            gst_rate_pct=GST_RATE_PCT,
        ),
    )


@router.patch("/venues/{turf_id}/config", response_model=VenueConfigUpdateResponse)
async def update_venue_config(
    turf_id: str,
    payload: VenueConfigUpdateRequest,
    db: AsyncSession = Depends(get_db),
) -> VenueConfigUpdateResponse:
    """Updates per-tenant advance_per_hour and hourly rate configuration."""
    try:
        turf_uuid = uuid.UUID(turf_id.strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid turf_id UUID",
        ) from exc

    turf = await db.get(Turf, turf_uuid)
    if turf is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{turf_id}' not found",
        )

    if payload.advance_per_hour is not None:
        turf.advance_per_hour = _q2(payload.advance_per_hour)
    if payload.hourly_rate_standard is not None:
        turf.hourly_rate_standard = _q2(payload.hourly_rate_standard)
    if payload.hourly_rate_prime is not None:
        turf.hourly_rate_prime = _q2(payload.hourly_rate_prime)

    turf.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(turf)

    return VenueConfigUpdateResponse(
        turf_id=str(turf.id),
        customer_id=turf.customer_id,
        name=turf.name,
        advance_per_hour=float(_q2(turf.advance_per_hour)),
        hourly_rate_standard=float(_q2(turf.hourly_rate_standard)),
        hourly_rate_prime=float(_q2(turf.hourly_rate_prime)),
        platform_fee_per_hour=float(PLATFORM_FEE_PER_HOUR_DEC),
        gst_rate_pct=GST_RATE_PCT,
        updated_at=turf.updated_at.astimezone(IST).isoformat(),
    )


@router.get("/venues/{turf_id}/billing-csv")
async def download_venue_monthly_billing_csv(
    turf_id: str,
    year: int | None = Query(default=None, ge=2020, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Exports a monthly GST-itemized billing CSV for a single venue."""
    try:
        turf_uuid = uuid.UUID(turf_id.strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid turf_id UUID",
        ) from exc

    turf = await db.get(Turf, turf_uuid)
    if turf is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{turf_id}' not found",
        )

    now_ist = datetime.now(IST)
    target_year = year or now_ist.year
    target_month = month or now_ist.month
    last_day = calendar.monthrange(target_year, target_month)[1]
    start_ist = datetime(target_year, target_month, 1, 0, 0, 0, tzinfo=IST)
    end_ist = datetime(target_year, target_month, last_day, 23, 59, 59, 999999, tzinfo=IST)
    start_utc = start_ist.astimezone(UTC)
    end_utc = end_ist.astimezone(UTC)

    pitches = list(
        (await db.execute(select(Pitch).where(Pitch.turf_id == turf_uuid))).scalars().all()
    )
    pitch_names = {str(p.id): p.name for p in pitches}

    rows = (
        await db.execute(
            select(Booking, Slot)
            .outerjoin(Slot, Booking.slot_id == Slot.id)
            .where(
                Booking.turf_id == turf_uuid,
                Booking.created_at >= start_utc,
                Booking.created_at <= end_utc,
            )
            .order_by(Booking.created_at.asc())
        )
    ).all()

    confirmed_ids = [b.id for b, s in rows if _is_confirmed_booking(b, s)]
    online_payments_map = await _load_online_payments_map(db, confirmed_ids)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "BookingRef",
        "DateIST",
        "Pitch",
        "Channel",
        "DurationHours",
        "GrossAmountINR",
        "OnlineAdvanceINR",
        "PlatformFeeBaseINR",
        "PlatformFeeGSTINR",
        "PlatformFeeTotalINR",
        "Status",
    ])

    tot_hrs = Decimal("0.00")
    tot_gross = Decimal("0.00")
    tot_adv = Decimal("0.00")
    tot_base = Decimal("0.00")
    tot_gst = Decimal("0.00")
    tot_fee = Decimal("0.00")

    for booking, slot in rows:
        if not _is_confirmed_booking(booking, slot):
            continue
        channel = _normalize_channel(booking.booking_channel)
        hours = _booking_duration_hours(booking)
        gross = _q2(booking.total_amount)
        adv = _compute_online_advance(booking, channel, online_payments_map)
        fee_base, fee_gst, fee_total = _calc_fee_parts(hours)
        date_ist = (
            booking.created_at.astimezone(IST).strftime("%Y-%m-%d %H:%M IST")
            if booking.created_at
            else ""
        )
        writer.writerow([
            _csv_safe(booking.booking_ref),
            _csv_safe(date_ist),
            _csv_safe(pitch_names.get(str(booking.pitch_id), "Pitch")),
            _csv_safe(channel),
            f"{hours:.2f}",
            f"{gross:.2f}",
            f"{adv:.2f}",
            f"{fee_base:.2f}",
            f"{fee_gst:.2f}",
            f"{fee_total:.2f}",
            _csv_safe((booking.checkin_status or "PENDING").upper()),
        ])
        tot_hrs = _q2(tot_hrs + hours)
        tot_gross = _q2(tot_gross + gross)
        tot_adv = _q2(tot_adv + adv)
        tot_base = _q2(tot_base + fee_base)
        tot_gst = _q2(tot_gst + fee_gst)
        tot_fee = _q2(tot_fee + fee_total)

    writer.writerow([
        "TOTAL",
        f"{target_year:04d}-{target_month:02d}",
        _csv_safe(turf.name),
        "ALL_CHANNELS",
        f"{tot_hrs:.2f}",
        f"{tot_gross:.2f}",
        f"{tot_adv:.2f}",
        f"{tot_base:.2f}",
        f"{tot_gst:.2f}",
        f"{tot_fee:.2f}",
        "SUMMARY",
    ])

    slug_part = (turf.slug or turf.name.lower().replace(" ", "-"))[:40]
    safe_slug = "".join(ch for ch in slug_part if ch.isalnum() or ch in ("-", "_")) or "venue"
    filename = f"boxmypitch-billing-{safe_slug}-{target_year:04d}-{target_month:02d}.csv"

    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
