"""PitchBox HQ Super Admin API Router.

Provides tenant management, atomic onboarding, subscription status updates,
and cross-tenant revenue aggregation strictly guarded by SUPER_ADMIN role.
"""
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.core.security import encrypt_waba_token
from backend.app.models.booking_event import BookingEvent
from backend.app.models.customer import Customer
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
from backend.app.models.pitch import Pitch
from backend.app.models.turf import Turf
from backend.app.services.event_logger import normalize_booking_ref
from backend.app.services.auth_service import (
    get_staff_by_mobile,
    require_roles,
    update_staff_status_by_customer_id,
    upsert_staff_user,
)

router = APIRouter(dependencies=[Depends(require_roles("SUPER_ADMIN"))])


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
