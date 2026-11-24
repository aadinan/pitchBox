"""PitchBox HQ Super Admin API Router.

Provides tenant management, atomic onboarding, subscription status updates,
and cross-tenant revenue aggregation strictly guarded by SUPER_ADMIN role.
"""
import secrets
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.core.security import encrypt_waba_token
from backend.app.models.customer import Customer
from backend.app.models.ledger import TurfBalance, TurfEscrowLedger
from backend.app.models.pitch import Pitch
from backend.app.models.turf import Turf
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
