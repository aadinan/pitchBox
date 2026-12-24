"""Integration tests for BoxMyPitch HQ Super-Admin Channel Analytics & Controls."""
import csv
import io
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.main import app
from backend.app.models.base import BookingChannel, PaymentMode, PaymentStatus, SlotStatus, VoucherStatus
from backend.app.models.booking import Booking
from backend.app.models.customer import Customer
from backend.app.models.payment import Payment
from backend.app.models.pitch import Pitch
from backend.app.models.slot import Slot
from backend.app.models.turf import Turf
from backend.app.models.voucher import CreditVoucher
from backend.app.services.auth_service import create_access_token


def _make_auth_header(role: str, sub: str | None = None) -> dict[str, str]:
    role_map = {
        "SUPER_ADMIN": ("usr-super-001", "9000000000"),
        "OWNER": ("usr-owner-001", "9999999999"),
        "MANAGER": ("usr-manager-001", "8888888888"),
        "CARETAKER": ("usr-caretaker-001", "7777777777"),
    }
    default_sub, mobile = role_map.get(role.upper(), ("usr-hq-test", "9999999999"))
    token = create_access_token(
        {
            "sub": sub or default_sub,
            "mobile": mobile,
            "role": role,
            "name": f"Test {role}",
            "customer_id": "cust_hq_alpha",
            "is_demo": False,
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture(scope="function")
async def hq_seeded_data(db_session: AsyncSession):
    """Seeds 2 live venues + 1 demo venue with multi-channel bookings, payments & vouchers."""
    now = datetime.now(UTC)

    # Customers
    c_alpha = Customer(
        id="cust_hq_alpha",
        name="Greenfield Sports",
        subscription_status="ACTIVE",
        cashfree_vendor_id="CF_VENDOR_ALPHA",
        is_demo=False,
        is_active=True,
    )
    c_beta = Customer(
        id="cust_hq_beta",
        name="Metro Turf Co",
        subscription_status="TRIAL",
        is_demo=False,
        is_active=True,
    )
    c_demo = Customer(
        id="cust_hq_demo",
        name="Demo Arena Org",
        subscription_status="ACTIVE",
        is_demo=True,
        is_active=True,
    )
    db_session.add_all([c_alpha, c_beta, c_demo])
    await db_session.flush()

    # Turfs
    t_alpha = Turf(
        id=uuid.uuid4(),
        customer_id=c_alpha.id,
        name="Greenfield Arena",
        phone="9876500001",
        city="Kochi",
        area="Kakkanad",
        hourly_rate_standard=1000.00,
        hourly_rate_prime=1400.00,
        advance_per_hour=100.00,
        slug="greenfield-arena",
        is_demo=False,
    )
    t_beta = Turf(
        id=uuid.uuid4(),
        customer_id=c_beta.id,
        name="Metro Kickoff",
        phone="9876500002",
        city="Bengaluru",
        area="Indiranagar",
        hourly_rate_standard=1200.00,
        hourly_rate_prime=1600.00,
        advance_per_hour=150.00,
        slug="metro-kickoff",
        is_demo=False,
    )
    t_demo = Turf(
        id=uuid.uuid4(),
        customer_id=c_demo.id,
        name="Demo Turf",
        phone="9876500003",
        city="Chennai",
        is_demo=True,
    )
    db_session.add_all([t_alpha, t_beta, t_demo])
    await db_session.flush()

    # Pitches
    p_a1 = Pitch(
        id=uuid.uuid4(),
        customer_id=c_alpha.id,
        turf_id=t_alpha.id,
        name="Pitch A (7s)",
        sport="football",
        pitch_type="7s",
    )
    p_a2 = Pitch(
        id=uuid.uuid4(),
        customer_id=c_alpha.id,
        turf_id=t_alpha.id,
        name="Box Cricket 1",
        sport="cricket",
        pitch_type="box",
    )
    p_b1 = Pitch(
        id=uuid.uuid4(),
        customer_id=c_beta.id,
        turf_id=t_beta.id,
        name="5s Court 1",
        sport="football",
        pitch_type="5s",
    )
    p_d1 = Pitch(
        id=uuid.uuid4(),
        customer_id=c_demo.id,
        turf_id=t_demo.id,
        name="Demo Pitch",
        sport="football",
        pitch_type="7s",
    )
    db_session.add_all([p_a1, p_a2, p_b1, p_d1])
    await db_session.flush()

    async def add_booking(
        turf: Turf,
        pitch: Pitch,
        ref: str,
        channel: str,
        duration_minutes: int,
        total: str,
        advance: str,
        slot_status: str = SlotStatus.BOOKED.value,
        checkin_status: str = "PENDING",
        created_at: datetime | None = None,
        online_payment_amount: str | None = None,
        customer_name: str = "Squad Captain",
    ) -> Booking:
        ts = created_at or now
        slot = Slot(
            id=uuid.uuid4(),
            turf_id=turf.id,
            pitch_id=pitch.id,
            start_time=ts + timedelta(hours=2),
            end_time=ts + timedelta(hours=2, minutes=duration_minutes),
            status=slot_status,
            price=Decimal(total),
        )
        db_session.add(slot)
        await db_session.flush()

        booking = Booking(
            id=uuid.uuid4(),
            customer_id=turf.customer_id,
            booking_ref=ref,
            turf_id=turf.id,
            pitch_id=pitch.id,
            slot_id=slot.id,
            customer_phone="9876543210",
            customer_name=customer_name,
            duration_minutes=duration_minutes,
            total_amount=Decimal(total),
            advance_paid=Decimal(advance),
            balance_due=Decimal(total) - Decimal(advance),
            booking_channel=channel,
            checkin_status=checkin_status,
            created_at=ts,
        )
        db_session.add(booking)
        await db_session.flush()

        if online_payment_amount is not None:
            payment = Payment(
                id=uuid.uuid4(),
                customer_id=turf.customer_id,
                turf_id=turf.id,
                booking_id=booking.id,
                amount=Decimal(online_payment_amount),
                payment_mode=PaymentMode.UPI_ADVANCE.value,
                transaction_id=f"cf_{uuid.uuid4().hex[:10]}",
                status=PaymentStatus.COMPLETED.value,
            )
            db_session.add(payment)
            await db_session.flush()
        return booking

    # Alpha Turf confirmed bookings (today):
    # - 2 WHATSAPP bookings: 2 hrs + 1 hr = 3 hrs, GMV = 2000 + 1000 = 3000, Online Adv = 200 + 100 = 300
    await add_booking(
        t_alpha, p_a1, "PB-WA1", BookingChannel.WHATSAPP.value, 120, "2000.00", "200.00",
        online_payment_amount="200.00", created_at=now - timedelta(hours=1),
    )
    await add_booking(
        t_alpha, p_a2, "PB-WA2", BookingChannel.WHATSAPP.value, 60, "1000.00", "100.00",
        online_payment_amount="100.00", created_at=now - timedelta(minutes=30),
    )
    # - 1 WEB_PORTAL booking: 1.5 hrs, GMV = 1500, Online Adv = 150
    await add_booking(
        t_alpha, p_a1, "PB-WB1", BookingChannel.WEB_PORTAL.value, 90, "1500.00", "150.00",
        online_payment_amount="150.00", created_at=now - timedelta(minutes=20),
    )
    # - 1 WALK_IN booking: 1 hr, GMV = 1000, collected offline -> online advance = 0
    await add_booking(
        t_alpha, p_a2, "PB-WI1", BookingChannel.WALK_IN.value, 60, "1000.00", "500.00",
        created_at=now - timedelta(minutes=10),
    )
    # - 1 CRM booking (older: 10 days ago, outside 'today' & '7d'?, inside '30d'): 2 hrs, GMV = 2000, online adv = 0
    await add_booking(
        t_alpha, p_a1, "PB-CR1", BookingChannel.CRM.value, 120, "2000.00", "0.00",
        created_at=now - timedelta(days=10),
    )
    # - 1 CANCELLED booking (MUST BE EXCLUDED)
    await add_booking(
        t_alpha, p_a1, "PB-CN1", BookingChannel.WHATSAPP.value, 120, "2000.00", "200.00",
        slot_status=SlotStatus.CANCELLED.value, checkin_status="CANCELLED",
        created_at=now - timedelta(minutes=5),
    )
    # - 1 HELD booking (MUST BE EXCLUDED)
    await add_booking(
        t_alpha, p_a1, "PB-HL1", BookingChannel.WEB_PORTAL.value, 60, "1000.00", "100.00",
        slot_status=SlotStatus.HELD.value,
        created_at=now - timedelta(minutes=2),
    )

    # Beta Turf confirmed bookings (today):
    # - 1 WHATSAPP: 1 hr, GMV = 1200, Online Adv = 150
    await add_booking(
        t_beta, p_b1, "PB-B-WA1", BookingChannel.WHATSAPP.value, 60, "1200.00", "150.00",
        created_at=now - timedelta(minutes=15),
    )
    # - 1 WALK_IN: 2 hrs, GMV = 2400, Online Adv = 0
    await add_booking(
        t_beta, p_b1, "PB-B-WI1", BookingChannel.WALK_IN.value, 120, "2400.00", "2400.00",
        created_at=now - timedelta(minutes=8),
    )

    # Demo Turf booking (excluded when include_demo=False)
    await add_booking(
        t_demo, p_d1, "PB-DM1", BookingChannel.WHATSAPP.value, 60, "800.00", "100.00",
        created_at=now - timedelta(minutes=5),
    )

    # Active & expired vouchers for Alpha
    db_session.add_all([
        CreditVoucher(
            id=uuid.uuid4(),
            turf_id=t_alpha.id,
            customer_phone="9876543210",
            code="VCH-LIVE-1",
            amount=Decimal("100.00"),
            status=VoucherStatus.ACTIVE.value,
            expires_at=now + timedelta(days=20),
        ),
        CreditVoucher(
            id=uuid.uuid4(),
            turf_id=t_alpha.id,
            customer_phone="9876543211",
            code="VCH-EXP-1",
            amount=Decimal("80.00"),
            status=VoucherStatus.ACTIVE.value,
            expires_at=now - timedelta(days=2),
        ),
    ])

    await db_session.commit()
    return {
        "alpha": t_alpha,
        "beta": t_beta,
        "demo": t_demo,
        "p_a1": p_a1,
        "p_a2": p_a2,
    }


@pytest_asyncio.fixture(scope="function")
async def hq_client(db_session: AsyncSession):
    """AsyncClient authenticated as SUPER_ADMIN."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers=_make_auth_header("SUPER_ADMIN"),
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_hq_analytics_strict_super_admin_rbac(db_session: AsyncSession):
    """Non-SUPER_ADMIN roles must be rejected with 403 and unauthenticated with 401."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            r_unauth = await ac.get("/api/v1/hq/analytics/overview")
            assert r_unauth.status_code == 401

            for role in ("OWNER", "MANAGER", "CARETAKER"):
                r = await ac.get(
                    "/api/v1/hq/analytics/overview",
                    headers=_make_auth_header(role),
                )
                assert r.status_code == 403, f"Expected 403 for {role}, got {r.status_code}"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_hq_analytics_channel_aggregation_and_fees(hq_client: AsyncClient, hq_seeded_data):
    """Verifies exact per-venue and global channel counts, hours, GMV, advances, and ₹20/hr + 18% GST."""
    resp = await hq_client.get("/api/v1/hq/analytics/overview?preset=30d&include_demo=false")
    assert resp.status_code == 200
    data = resp.json()

    kpis = data["kpis"]
    assert kpis["total_venues"] == 2
    assert kpis["active_venues"] == 2
    assert kpis["trial_venues"] == 1
    assert kpis["suspended_venues"] == 0

    # Global confirmed totals (demo, cancelled, held excluded):
    # Alpha: WA(2, 3h, 3000, adv 300) + WEB(1, 1.5h, 1500, adv 150) + WI(1, 1h, 1000, adv 0) + CRM(1, 2h, 2000, adv 0)
    # Beta:  WA(1, 1h, 1200, adv 150) + WI(1, 2h, 2400, adv 0)
    # Total: 7 bookings, 10.5 hours, GMV 11100, online advances 600
    assert kpis["total_confirmed_bookings"] == 7
    assert kpis["total_booked_hours"] == pytest.approx(10.5, abs=0.01)
    assert kpis["total_gmv"] == pytest.approx(11100.0, abs=0.01)
    assert kpis["total_online_advances"] == pytest.approx(600.0, abs=0.01)

    # Platform Fee: 10.5 hrs * ₹20 = ₹210.00 base + 18% GST (₹37.80) = ₹247.80
    assert kpis["platform_fee_base"] == pytest.approx(210.0, abs=0.01)
    assert kpis["platform_fee_gst"] == pytest.approx(37.8, abs=0.01)
    assert kpis["platform_fee_total"] == pytest.approx(247.8, abs=0.01)

    # Channel splits
    wa = kpis["channels"]["WHATSAPP"]
    assert wa["bookings"] == 3
    assert wa["hours"] == pytest.approx(4.0, abs=0.01)
    assert wa["platform_fee_base"] == pytest.approx(80.0, abs=0.01)
    assert wa["platform_fee_total"] == pytest.approx(94.4, abs=0.01)

    web = kpis["channels"]["WEB_PORTAL"]
    assert web["bookings"] == 1
    assert web["hours"] == pytest.approx(1.5, abs=0.01)
    assert web["platform_fee_base"] == pytest.approx(30.0, abs=0.01)

    wi_crm = kpis["walk_in_pos_crm"]
    assert wi_crm["bookings"] == 3
    assert wi_crm["hours"] == pytest.approx(5.0, abs=0.01)
    assert wi_crm["platform_fee_base"] == pytest.approx(100.0, abs=0.01)

    # Per-venue verification
    venues_by_id = {v["turf_id"]: v for v in data["venues"]}
    alpha = venues_by_id[str(hq_seeded_data["alpha"].id)]
    assert alpha["city"] == "Kochi"
    assert alpha["whatsapp_bookings"] == 2
    assert alpha["whatsapp_hours"] == pytest.approx(3.0, abs=0.01)
    assert alpha["whatsapp_revenue"] == pytest.approx(3000.0, abs=0.01)
    assert alpha["whatsapp_adoption_pct"] == pytest.approx(40.0, abs=0.1)  # 2 / 5 = 40%
    assert alpha["web_portal_bookings"] == 1
    assert alpha["walk_in_bookings"] == 1
    assert alpha["crm_bookings"] == 1
    assert alpha["walk_in_crm_bookings"] == 2
    assert alpha["total_bookings"] == 5
    assert alpha["total_booked_hours"] == pytest.approx(7.5, abs=0.01)
    assert alpha["gross_revenue"] == pytest.approx(7500.0, abs=0.01)
    assert alpha["online_advance_collected"] == pytest.approx(450.0, abs=0.01)
    # Alpha fee: 7.5 * 20 = 150.00 + 27.00 GST = 177.00; Net payout = 450 - 177 = 273.00
    assert alpha["platform_fee_base"] == pytest.approx(150.0, abs=0.01)
    assert alpha["platform_fee_gst"] == pytest.approx(27.0, abs=0.01)
    assert alpha["platform_fee_total"] == pytest.approx(177.0, abs=0.01)
    assert alpha["net_partner_payout"] == pytest.approx(273.0, abs=0.01)
    assert alpha["active_pitches_count"] == 2
    assert alpha["last_whatsapp_booking_at"] is not None

    beta = venues_by_id[str(hq_seeded_data["beta"].id)]
    assert beta["status"] == "TRIAL"
    assert beta["whatsapp_bookings"] == 1
    assert beta["walk_in_bookings"] == 1
    assert beta["total_booked_hours"] == pytest.approx(3.0, abs=0.01)
    # Beta fee: 3 * 20 = 60 + 10.80 GST = 70.80; Online adv 150 - 70.80 = 79.20
    assert beta["platform_fee_total"] == pytest.approx(70.8, abs=0.01)
    assert beta["net_partner_payout"] == pytest.approx(79.2, abs=0.01)

    # Demo toggle includes demo turf
    r_demo = await hq_client.get("/api/v1/hq/analytics/overview?preset=30d&include_demo=true")
    assert r_demo.status_code == 200
    assert r_demo.json()["kpis"]["total_venues"] == 3
    assert r_demo.json()["kpis"]["total_confirmed_bookings"] == 8


@pytest.mark.asyncio
async def test_hq_analytics_date_presets_and_validation(hq_client: AsyncClient, hq_seeded_data):
    """'today' excludes the 10-day-old CRM booking; invalid custom ranges return 422."""
    r_today = await hq_client.get("/api/v1/hq/analytics/overview?preset=today&include_demo=false")
    assert r_today.status_code == 200
    assert r_today.json()["kpis"]["total_confirmed_bookings"] == 6
    assert r_today.json()["kpis"]["channels"]["CRM"]["bookings"] == 0

    r_bad = await hq_client.get(
        "/api/v1/hq/analytics/overview?preset=custom&start_date=2026-12-20&end_date=2026-12-10"
    )
    assert r_bad.status_code == 422


@pytest.mark.asyncio
async def test_hq_venue_drilldown_config_and_billing_csv(hq_client: AsyncClient, hq_seeded_data):
    """Verifies drill-down drawer API, per-tenant advance/rate PATCH, and monthly billing CSV."""
    alpha_id = str(hq_seeded_data["alpha"].id)

    # 1. Drill-down detail
    r_detail = await hq_client.get(f"/api/v1/hq/venues/{alpha_id}/detail?preset=30d")
    assert r_detail.status_code == 200
    detail = r_detail.json()
    assert len(detail["pitches"]) == 2
    assert detail["active_vouchers_count"] == 1
    assert detail["active_vouchers_value"] == pytest.approx(100.0, abs=0.01)
    assert detail["config"]["advance_per_hour"] == pytest.approx(100.0, abs=0.01)
    assert len(detail["recent_bookings"]) <= 10
    assert len(detail["recent_bookings"]) == 7  # 5 confirmed + 1 cancelled + 1 held

    # 2. Update per-tenant advance/rates
    r_cfg = await hq_client.patch(
        f"/api/v1/hq/venues/{alpha_id}/config",
        json={
            "advance_per_hour": 200,
            "hourly_rate_standard": 1100,
            "hourly_rate_prime": 1500,
        },
    )
    assert r_cfg.status_code == 200
    cfg = r_cfg.json()
    assert cfg["advance_per_hour"] == pytest.approx(200.0, abs=0.01)
    assert cfg["hourly_rate_standard"] == pytest.approx(1100.0, abs=0.01)
    assert cfg["hourly_rate_prime"] == pytest.approx(1500.0, abs=0.01)

    # 3. Monthly billing CSV export
    now = datetime.now(UTC)
    r_csv = await hq_client.get(
        f"/api/v1/hq/venues/{alpha_id}/billing-csv?year={now.year}&month={now.month}"
    )
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.headers["content-type"]
    rows = list(csv.reader(io.StringIO(r_csv.text)))
    assert rows[0][0] == "BookingRef"
    assert rows[-1][0] == "TOTAL"
    # Alpha confirmed hours in current month/30d = 7.50 -> base 150.00, GST 27.00, total 177.00
    if now.day >= 11:
        assert rows[-1][4] == "7.50"
        assert rows[-1][7] == "150.00"
        assert rows[-1][8] == "27.00"
        assert rows[-1][9] == "177.00"
