"""Wave 3 Audit Hardening Tests — WhatsApp Booking Engine, Inventory Locking & Monday Audit Cron."""
import importlib
import importlib.util
import inspect
import uuid
from datetime import date as dt_date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.app.api.v1.whatsapp import (
    OmniStepBookingEngine,
    _PROCESSED_MSG_IDS,
    _is_duplicate_message,
)
from backend.app.services.whatsapp_deck import (
    BookingSessionState,
    DayPart,
    FunnelStep,
    LinkedInventoryManager,
)


class FakeWhatsAppClient:
    """In-memory mock WhatsAppClient recording outbound interactive decks, texts, and images."""

    def __init__(self) -> None:
        self.sent_messages: List[dict] = []
        self.sent_texts: List[Tuple[str, str]] = []
        self.sent_images: List[Tuple[str, str, str]] = []

    async def send_message(self, payload: dict) -> dict:
        self.sent_messages.append(payload)
        return {"status": "mock_sent", "payload": payload}

    async def send_text_message(self, recipient_phone: str, text: str) -> dict:
        self.sent_texts.append((recipient_phone, text))
        return {"status": "mock_sent", "to": recipient_phone, "text": text}

    async def send_image_message(
        self, recipient_phone: str, image_url: str, caption: str = ""
    ) -> dict:
        self.sent_images.append((recipient_phone, image_url, caption))
        return {"status": "mock_sent", "to": recipient_phone, "image_url": image_url}


def _make_extracted(
    *,
    intent_type: str = "BOOKING",
    faq_topic: Optional[str] = None,
    ground_id: Optional[str] = None,
    date: Optional[str] = None,
    day_part: Optional[str] = None,
    start_time: Optional[str] = None,
    duration_minutes: Optional[int] = None,
    is_modification: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        intent_type=intent_type,
        faq_topic=faq_topic,
        ground_id=ground_id,
        date=date,
        day_part=day_part,
        start_time=start_time,
        duration_minutes=duration_minutes,
        is_modification=is_modification,
    )


def _build_engine(
    parsed_result: Optional[SimpleNamespace] = None,
) -> Tuple[OmniStepBookingEngine, LinkedInventoryManager, Dict[str, BookingSessionState], MagicMock]:
    inventory = LinkedInventoryManager()
    sessions: Dict[str, BookingSessionState] = {}
    parser = MagicMock()
    parser.parse_message_async = AsyncMock(return_value=parsed_result or _make_extracted())
    engine = OmniStepBookingEngine(inventory=inventory, parser=parser, sessions=sessions)
    engine._sync_db_slots_to_inventory = AsyncMock(return_value=None)
    return engine, inventory, sessions, parser


def _import_monday_audit():
    candidate_modules = [
        "backend.app.workers.monday_audit",
        "backend.app.cron.monday_audit",
        "backend.app.scripts.monday_audit",
        "backend.app.tasks.monday_audit",
        "backend.app.services.monday_audit",
        "backend.scripts.monday_audit",
        "scripts.monday_audit",
        "monday_audit",
    ]
    for mod_name in candidate_modules:
        try:
            return importlib.import_module(mod_name)
        except ModuleNotFoundError as exc:
            if exc.name and mod_name.startswith(exc.name):
                continue
            raise

    repo_root = Path(__file__).resolve().parent.parent
    matches = list(repo_root.rglob("monday_audit.py"))
    assert matches, "Could not locate monday_audit.py in repository"
    spec = importlib.util.spec_from_file_location("monday_audit_loaded", matches[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_payment_button_returns_upi_and_does_not_prematurely_confirm():
    """Tapping pay_adv_* must dispatch UPI link + txn_ref while keeping hold HELD until settlement."""
    engine, inventory, _, _ = _build_engine()
    client = FakeWhatsAppClient()
    phone = "+919876543210"
    tomorrow = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()

    # Acquire active 5-minute hold on MCGA_5S for tomorrow 20:00
    ok, held_ids, expires_at = inventory.acquire_hold(
        ground_id="MCGA_5S",
        date_str=tomorrow,
        start_time_24="20:00",
        duration_minutes=60,
        customer_phone=phone,
        hold_minutes=5,
    )
    assert ok is True

    session = engine.get_session(phone)
    session.ground_id = "MCGA_5S"
    session.date = tomorrow
    session.start_time = "20:00"
    session.duration_minutes = 60
    session.held_slot_ids = held_ids
    session.hold_expires_at = expires_at
    session.current_step = FunnelStep.PREVIEW_HELD.value

    # Tap payment button
    item_id = f"pay_adv_MCGA_5S_{tomorrow}_20:00"
    result = await engine.handle_interactive_action(phone, item_id, client)

    # Verify response contains UPI link and txn_ref
    assert len(result) == 1
    assert result[0]["type"] == "payment_prompt"
    txn_ref = result[0]["txn_ref"]
    assert txn_ref.startswith("PBX")
    assert session.pending_txn_ref == txn_ref

    assert len(client.sent_texts) == 1
    recipient, pay_text = client.sent_texts[0]
    assert recipient == phone
    assert "upi://pay" in pay_text
    assert txn_ref in pay_text

    # Must NOT prematurely transition to PAID or BOOKED
    assert session.current_step == FunnelStep.PREVIEW_HELD.value
    assert session.current_step != FunnelStep.PAID.value
    lock = inventory._locks.get((tomorrow, "20:00", "MCGA"))
    assert lock is not None
    assert lock["status"] == "HELD"

    # Now simulate verified payment webhook calling confirm_payment_and_dispatch_pass
    with patch(
        "backend.app.api.v1.caretaker.record_whatsapp_booking_to_store",
        new_callable=AsyncMock,
    ):
        ticket_payload = await engine.confirm_payment_and_dispatch_pass(
            sender=phone,
            txn_ref=txn_ref,
            paid_full=False,
            client=client,
        )

    assert session.current_step == FunnelStep.PAID.value
    assert inventory._locks[(tomorrow, "20:00", "MCGA")]["status"] == "BOOKED"
    assert ticket_payload is not None
    assert len(client.sent_messages) == 1
    ticket_body = client.sent_messages[0]["text"]["body"]
    assert "MATCH PASS CONFIRMED" in ticket_body
    assert txn_ref in ticket_body


@pytest.mark.asyncio
async def test_payment_button_rejects_expired_hold():
    """Tapping pay_adv_* after the 5-min hold expires must warn user and re-prompt slot selection."""
    engine, inventory, _, _ = _build_engine()
    client = FakeWhatsAppClient()
    phone = "+919876543211"
    tomorrow = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()

    # Seed an expired hold in inventory
    expired_at = datetime.now(timezone.utc) - timedelta(minutes=2)
    inventory._locks[(tomorrow, "20:00", "MCGA")] = {
        "status": "HELD",
        "owner_phone": phone,
        "expires_at": expired_at,
        "lock_id": f"{tomorrow}_20:00_MCGA",
        "ground_id": "MCGA_5S",
    }

    session = engine.get_session(phone)
    session.ground_id = "MCGA_5S"
    session.date = tomorrow
    session.day_part = DayPart.FLOODLIGHT.value
    session.start_time = "20:00"
    session.duration_minutes = 60
    session.held_slot_ids = [f"{tomorrow}_20:00_MCGA"]
    session.hold_expires_at = expired_at
    session.current_step = FunnelStep.PREVIEW_HELD.value

    result = await engine.handle_interactive_action(
        phone, f"pay_adv_MCGA_5S_{tomorrow}_20:00", client
    )

    # Friendly expiration notice must be sent and NO UPI link issued
    assert len(client.sent_texts) >= 1
    expired_text = client.sent_texts[0][1]
    assert "Hold Expired" in expired_text
    assert "expired" in expired_text.lower()
    assert all("upi://pay" not in text for _, text in client.sent_texts)

    # Session hold cleared and re-selection interactive deck dispatched
    assert session.held_slot_ids == []
    assert session.hold_expires_at is None
    assert session.start_time is None
    assert session.current_step == FunnelStep.SLOT_SELECT.value
    assert len(result) >= 1
    assert len(client.sent_messages) >= 1
    assert client.sent_messages[-1]["type"] == "interactive"


def test_cross_midnight_date_rollover_locking():
    """A 2-hour booking starting at 23:00 must lock 23:00 on day D and 00:00 on day D+1."""
    inventory = LinkedInventoryManager()

    ok, held_ids, expires_at = inventory.acquire_hold(
        ground_id="MCGA_5S",
        date_str="2026-12-04",
        start_time_24="23:00",
        duration_minutes=120,
        customer_phone="+919000000001",
        hold_minutes=5,
    )

    assert ok is True
    assert expires_at is not None
    assert ("2026-12-04", "23:00", "MCGA") in inventory._locks
    assert ("2026-12-05", "00:00", "MCGA") in inventory._locks
    assert inventory._locks[("2026-12-04", "23:00", "MCGA")]["status"] == "HELD"
    assert inventory._locks[("2026-12-05", "00:00", "MCGA")]["status"] == "HELD"
    assert "2026-12-04_23:00_MCGA" in held_ids
    assert "2026-12-05_00:00_MCGA" in held_ids

    # FULL_7S requires both MCGA and MCGB, so holding FULL_7S at 2026-12-05 00:00 must fail
    ok_full, held_full, exp_full = inventory.acquire_hold(
        ground_id="FULL_7S",
        date_str="2026-12-05",
        start_time_24="00:00",
        duration_minutes=60,
        customer_phone="+919000000002",
        hold_minutes=5,
    )
    assert ok_full is False
    assert held_full == []
    assert exp_full is None

    # MCGB_5S remains unaffected at 2026-12-05 00:00
    assert inventory.is_available(
        "MCGB_5S", "2026-12-05", "00:00", duration_minutes=60, exclude_phone="+919000000002"
    ) is True


@pytest.mark.asyncio
async def test_repeat_customer_deadlock_auto_reset():
    """A customer whose previous session ended in PAID must auto-reset on a new booking message."""
    ref_date = dt_date(2026, 11, 10)
    tomorrow = (ref_date + timedelta(days=1)).isoformat()

    parsed = _make_extracted(
        intent_type="BOOKING",
        ground_id="MCGA_5S",
        date=tomorrow,
        start_time="20:00",
        duration_minutes=60,
    )
    engine, inventory, _, _ = _build_engine(parsed_result=parsed)
    client = FakeWhatsAppClient()
    phone = "+919876543212"

    # Seed completed PAID session from a prior booking
    old_session = engine.get_session(phone)
    old_session.ground_id = "FULL_7S"
    old_session.date = "2026-11-01"
    old_session.start_time = "19:00"
    old_session.booking_ref = "#OLD999"
    old_session.current_step = FunnelStep.PAID.value

    with patch(
        "backend.app.api.v1.caretaker.record_whatsapp_booking_to_store",
        new_callable=AsyncMock,
    ):
        outbound = await engine.handle_natural_language(
            sender=phone,
            text_body="bhai kal raat 8 baje 5s pitch A",
            client=client,
            reference_date=ref_date,
        )

    new_session = engine.get_session(phone)
    assert new_session is not old_session
    assert new_session.current_step == FunnelStep.PREVIEW_HELD.value
    assert new_session.ground_id == "MCGA_5S"
    assert new_session.date == tomorrow
    assert new_session.start_time == "20:00"
    assert new_session.booking_ref is None
    assert (tomorrow, "20:00", "MCGA") in inventory._locks
    assert inventory._locks[(tomorrow, "20:00", "MCGA")]["status"] == "HELD"
    assert len(outbound) == 1
    assert outbound[0]["type"] == "interactive"


def test_crm_cancellation_releases_inventory_lock():
    """Releasing a CRM lock by booking_ref cleanly removes all associated inventory buckets."""
    inventory = LinkedInventoryManager()
    booking_ref = "#PB-ABC123"

    inventory.register_external_lock(
        date_str="2026-12-10",
        start_time_24="19:00",
        duration_minutes=120,
        physical_unit="MCGA",
        status="BOOKED",
        booking_ref=booking_ref,
    )

    assert ("2026-12-10", "19:00", "MCGA") in inventory._locks
    assert ("2026-12-10", "20:00", "MCGA") in inventory._locks
    assert inventory.is_available("MCGA_5S", "2026-12-10", "19:00", duration_minutes=60) is False

    released_count = inventory.release_lock_by_ref(booking_ref)

    assert released_count == 2
    assert ("2026-12-10", "19:00", "MCGA") not in inventory._locks
    assert ("2026-12-10", "20:00", "MCGA") not in inventory._locks
    assert inventory.is_available("MCGA_5S", "2026-12-10", "19:00", duration_minutes=60) is True


def test_inbound_webhook_deduplication():
    """_is_duplicate_message returns False for new msg_ids and True for repeated msg_ids."""
    msg_id_1 = f"wamid.test_{uuid.uuid4().hex}"
    msg_id_2 = f"wamid.test_{uuid.uuid4().hex}"

    try:
        assert _is_duplicate_message(msg_id_1) is False
        assert _is_duplicate_message(msg_id_1) is True
        assert _is_duplicate_message(msg_id_2) is False
        assert _is_duplicate_message(msg_id_2) is True
        # Empty and placeholder IDs are never deduplicated
        assert _is_duplicate_message("") is False
        assert _is_duplicate_message("unknown_id") is False
    finally:
        _PROCESSED_MSG_IDS.pop(msg_id_1, None)
        _PROCESSED_MSG_IDS.pop(msg_id_2, None)


@pytest.mark.asyncio
async def test_extracted_params_validation():
    """AI-extracted duration must clamp to [60, 240] and invalid ground_id/date/closed hours must be rejected."""
    ref_date = dt_date(2026, 11, 10)
    valid_date = (ref_date + timedelta(days=1)).isoformat()

    with patch(
        "backend.app.api.v1.caretaker.record_whatsapp_booking_to_store",
        new_callable=AsyncMock,
    ):
        # 1. Duration lower-bound clamping: 30 mins -> 60 mins
        engine_low, _, _, _ = _build_engine(
            parsed_result=_make_extracted(
                ground_id="MCGA_5S",
                date=valid_date,
                start_time="20:00",
                duration_minutes=30,
            )
        )
        session_low = engine_low.get_session("+919111111111")
        session_low.duration_minutes = 120
        await engine_low.handle_natural_language(
            sender="+919111111111",
            text_body="half hour slot tomorrow 8pm 5s pitch A",
            client=FakeWhatsAppClient(),
            reference_date=ref_date,
        )
        assert session_low.duration_minutes == 60

        # 2. Duration upper-bound clamping: 300 mins -> 240 mins
        engine_high, _, _, _ = _build_engine(
            parsed_result=_make_extracted(
                ground_id="MCGA_5S",
                date=valid_date,
                start_time="18:00",
                duration_minutes=300,
            )
        )
        await engine_high.handle_natural_language(
            sender="+919111111112",
            text_body="5 hour tournament tomorrow 6pm 5s pitch A",
            client=FakeWhatsAppClient(),
            reference_date=ref_date,
        )
        assert engine_high.get_session("+919111111112").duration_minutes == 240

        # 3. Unknown ground_id is rejected
        engine_bad_ground, _, _, _ = _build_engine(
            parsed_result=_make_extracted(
                ground_id="INVALID_GROUND_99S",
                date=valid_date,
                start_time="20:00",
            )
        )
        await engine_bad_ground.handle_natural_language(
            sender="+919111111113",
            text_body="book invalid ground tomorrow 8pm",
            client=FakeWhatsAppClient(),
            reference_date=ref_date,
        )
        sess_bad_ground = engine_bad_ground.get_session("+919111111113")
        assert sess_bad_ground.ground_id is None
        assert sess_bad_ground.current_step == FunnelStep.GROUND_SELECT.value

        # 4. Out-of-range dates (past and >30 days future) are rejected
        past_date = (ref_date - timedelta(days=3)).isoformat()
        far_future_date = (ref_date + timedelta(days=45)).isoformat()
        for idx, bad_date in enumerate((past_date, far_future_date)):
            phone = f"+91911111112{idx}"
            engine_bad_date, _, _, _ = _build_engine(
                parsed_result=_make_extracted(
                    ground_id="MCGA_5S",
                    date=bad_date,
                    start_time="20:00",
                )
            )
            await engine_bad_date.handle_natural_language(
                sender=phone,
                text_body="book pitch A on invalid date at 8pm",
                client=FakeWhatsAppClient(),
                reference_date=ref_date,
            )
            sess_bad_date = engine_bad_date.get_session(phone)
            assert sess_bad_date.ground_id == "MCGA_5S"
            assert sess_bad_date.date is None
            assert sess_bad_date.current_step == FunnelStep.DATE_SELECT.value

        # 5. Closed operating hours (03:00) are rejected
        engine_closed, _, _, _ = _build_engine(
            parsed_result=_make_extracted(
                ground_id="MCGA_5S",
                date=valid_date,
                start_time="03:00",
            )
        )
        await engine_closed.handle_natural_language(
            sender="+919111111115",
            text_body="book pitch A tomorrow 3am",
            client=FakeWhatsAppClient(),
            reference_date=ref_date,
        )
        assert engine_closed.get_session("+919111111115").start_time is None


@pytest.mark.asyncio
async def test_monday_audit_queries_turf_without_is_active_error():
    """monday_audit imports cleanly, does not reference Turf.is_active, and runs select(Turf) cleanly."""
    monday_audit = _import_monday_audit()

    assert hasattr(monday_audit, "run_monday_audit")
    assert inspect.iscoroutinefunction(monday_audit.run_monday_audit)

    source = inspect.getsource(monday_audit.run_monday_audit)
    assert "Turf.is_active" not in source
    assert "is_active" not in source
    assert "select(Turf)" in source

    # Execute run_monday_audit with a mocked async session factory to verify runtime query construction
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []

    mock_session = AsyncMock()
    mock_session.execute = AsyncMock(return_value=mock_result)

    class _MockSessionCM:
        async def __aenter__(self):
            return mock_session

        async def __aexit__(self, exc_type, exc, tb):
            return False

    with patch.object(monday_audit, "async_session_factory", return_value=_MockSessionCM()):
        await monday_audit.run_monday_audit()

    mock_session.execute.assert_awaited_once()
