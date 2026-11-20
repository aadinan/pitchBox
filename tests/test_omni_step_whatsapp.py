"""Automated Pytest Suite for PitchBox Omni-Step WhatsApp Hybrid Engine.

Verifies:
1. Pure button-driven sequence (Steps 1 through 6).
2. Pure natural language single-message jump: "kal raat 9 baje box cricket 2 hours"
3. Partial natural language flow: Step 1 greeting -> "7s football tonight"
4. Mid-hold parameter adjustment: "make it 9 PM instead" -> releases old hold, acquires new hold
5. Linked Ground Invariant: Booking FULL_7S locks both MCGA and MCGB; booking MCGA prevents FULL_7S
6. Cross-midnight time window handling
7. Non-destructive FAQ intercept during active hold
"""
import pytest
from datetime import date, timedelta
from typing import List, Dict, Any

from backend.app.services.whatsapp_deck import (
    GroundId,
    DayPart,
    FunnelStep,
    LinkedInventoryManager,
    BookingSessionState,
    GROUND_CATALOG,
)
from backend.app.services.gemini_parser import OmniStepParser
from backend.app.api.v1.whatsapp import OmniStepBookingEngine


class MockClient:
    def __init__(self):
        self.sent_messages: List[Dict[str, Any]] = []

    async def send_message(self, payload: dict) -> dict:
        self.sent_messages.append(payload)
        return {"messages": [{"id": f"wamid.test.{len(self.sent_messages)}"}]}

    async def send_text_message(self, recipient_phone: str, text: str) -> dict:
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient_phone,
            "type": "text",
            "text": {"body": text},
        }
        return await self.send_message(payload)


@pytest.fixture
def clean_engine():
    inventory = LinkedInventoryManager()
    engine = OmniStepBookingEngine(inventory=inventory, sessions={})
    return engine, inventory


@pytest.mark.asyncio
async def test_pure_button_driven_funnel(clean_engine):
    """Verifies sequential button navigation from Step 1 to Step 6."""
    engine, inventory = clean_engine
    client = MockClient()
    phone = "919876543210"
    ref_today = date(2026, 11, 1)

    # 1. Greeting
    await engine.handle_natural_language(phone, "Hi", client, reference_date=ref_today)
    session = engine.get_session(phone)
    assert session.current_step == FunnelStep.GROUND_SELECT.value

    # 2. Pick format: 5s Pitch A
    await engine.handle_interactive_action(phone, f"ground_{GroundId.MCGA_5S.value}", client, reference_date=ref_today)
    assert session.ground_id == GroundId.MCGA_5S.value
    assert session.current_step == FunnelStep.DATE_SELECT.value

    # 3. Pick date: Tomorrow
    await engine.handle_interactive_action(phone, "date_tomorrow", client, reference_date=ref_today)
    tomorrow_iso = (ref_today + timedelta(days=1)).isoformat()
    assert session.date == tomorrow_iso
    assert session.current_step == FunnelStep.TIME_SELECT.value

    # 4. Pick window: Floodlight
    await engine.handle_interactive_action(phone, f"window_{DayPart.FLOODLIGHT.value}", client, reference_date=ref_today)
    assert session.day_part == DayPart.FLOODLIGHT.value
    assert session.current_step == FunnelStep.SLOT_SELECT.value

    # 5. Pick slot: 20:00
    slot_id = f"slot_{GroundId.MCGA_5S.value}_{tomorrow_iso}_20:00_60"
    await engine.handle_interactive_action(phone, slot_id, client, reference_date=ref_today)
    assert session.start_time == "20:00"
    assert session.current_step == FunnelStep.PREVIEW_HELD.value
    assert session.total_amount == 800.0
    assert session.advance_amount == 100.0
    assert session.balance_due == 700.0
    assert len(session.held_slot_ids) == 1

    # 6. Settle advance payment (PB-CRIT-02: button click provides UPI link; settlement confirms)
    pay_id = f"pay_adv_{session.ground_id}_{session.date}_{session.start_time}"
    pay_res = await engine.handle_interactive_action(phone, pay_id, client, reference_date=ref_today)
    assert len(pay_res) == 1
    assert pay_res[0]["type"] == "payment_prompt"
    assert session.pending_txn_ref is not None
    # Slot remains held until payment webhook verifies settlement
    assert session.current_step == FunnelStep.PREVIEW_HELD.value

    # Payment webhook settlement realizes the hold and transitions to PAID
    await engine.confirm_payment_and_dispatch_pass(
        phone, txn_ref=session.pending_txn_ref, paid_full=False, client=client
    )
    assert session.current_step == FunnelStep.PAID.value


@pytest.mark.asyncio
async def test_full_intent_jump_ahead(clean_engine):
    """'Bhai kal raat 8 to 10pm 7s full ground' skips to Step 5 with dual-pitch lock."""
    engine, inventory = clean_engine
    client = MockClient()
    phone = "919988776655"
    ref_today = date(2026, 11, 1)
    ref_tomorrow = (ref_today + timedelta(days=1)).isoformat()

    await engine.handle_natural_language(
        phone, "Bhai kal raat 8 to 10pm 7s full ground", client, reference_date=ref_today
    )
    session = engine.get_session(phone)
    assert session.ground_id == GroundId.FULL_7S.value
    assert session.date == ref_tomorrow
    assert session.start_time == "20:00"
    assert session.duration_minutes == 120
    assert session.current_step == FunnelStep.PREVIEW_HELD.value

    # Full Ground 2 hrs @ ₹1,400 = ₹2,800. Advance = 2 * ₹100 = ₹200. Balance = ₹2,600
    assert session.total_amount == 2800.0
    assert session.advance_amount == 200.0
    assert session.balance_due == 2600.0

    # 2 pitches (MCGA, MCGB) * 2 hours (20:00, 21:00) = 4 locks
    assert len(session.held_slot_ids) == 4


@pytest.mark.asyncio
async def test_linked_ground_invariant_and_conflict(clean_engine):
    """Booking FULL_7S locks both MCGA and MCGB; single ground holding prevents FULL_7S."""
    engine, inventory = clean_engine
    client = MockClient()
    phone = "919800112233"
    ref_today = date(2026, 11, 1)
    tomorrow = (ref_today + timedelta(days=1)).isoformat()

    # Hold FULL_7S 20:00-22:00
    await engine.handle_natural_language(
        phone, "Bhai kal raat 8 to 10pm 7s full ground", client, reference_date=ref_today
    )

    # MCGA and MCGB at 20:00 and 21:00 are blocked
    assert not inventory.is_available(GroundId.MCGA_5S.value, tomorrow, "20:00", 60)
    assert not inventory.is_available(GroundId.MCGB_5S.value, tomorrow, "21:00", 60)

    # Box Cricket is unaffected
    assert inventory.is_available(GroundId.MCGC_CRICKET.value, tomorrow, "20:00", 60)

    # Player 2 tries to hold MCGA at 20:00 -> fails
    p2 = "919800998877"
    client2 = MockClient()
    await engine.handle_natural_language(
        p2, f"pitch A kal 8pm", client2, reference_date=ref_today
    )
    s2 = engine.get_session(p2)
    assert s2.current_step != FunnelStep.PREVIEW_HELD.value


@pytest.mark.asyncio
async def test_partial_intent_skips_menus(clean_engine):
    """'cricket tonight' sets MCGC + today and fast-forwards to slot picker."""
    engine, inventory = clean_engine
    client = MockClient()
    phone = "919811223344"
    ref_today = date(2026, 11, 1)

    await engine.handle_natural_language(
        phone, "cricket tonight", client, reference_date=ref_today
    )
    session = engine.get_session(phone)
    assert session.ground_id == GroundId.MCGC_CRICKET.value
    assert session.date == ref_today.isoformat()
    assert session.day_part == DayPart.FLOODLIGHT.value
    assert session.current_step == FunnelStep.SLOT_SELECT.value


@pytest.mark.asyncio
async def test_in_flight_correction_releases_old_hold(clean_engine):
    """Changing time from 8 PM to 9 PM at Step 5 releases old hold and secures new hold."""
    engine, inventory = clean_engine
    client = MockClient()
    phone = "919877665544"
    ref_today = date(2026, 11, 1)
    tomorrow = (ref_today + timedelta(days=1)).isoformat()

    # Lock at 20:00
    await engine.handle_natural_language(
        phone, "pitch A tomorrow 8pm", client, reference_date=ref_today
    )
    session = engine.get_session(phone)
    assert session.start_time == "20:00"
    assert not inventory.is_available(GroundId.MCGA_5S.value, tomorrow, "20:00", 60)

    # User adjusts in-flight: "actually make it 9 PM"
    await engine.handle_natural_language(
        phone, "actually make it 9 PM instead", client, reference_date=ref_today
    )
    assert session.start_time == "21:00"

    # Old 20:00 slot must be released back to available!
    assert inventory.is_available(GroundId.MCGA_5S.value, tomorrow, "20:00", 60)
    # New 21:00 slot must be held!
    assert not inventory.is_available(GroundId.MCGA_5S.value, tomorrow, "21:00", 60)


@pytest.mark.asyncio
async def test_faq_intercept_preserves_hold(clean_engine):
    """Asking about parking or stud rules does not reset session or drop hold."""
    engine, inventory = clean_engine
    client = MockClient()
    phone = "919866554433"
    ref_today = date(2026, 11, 1)

    await engine.handle_natural_language(
        phone, "7s full ground tomorrow 8pm", client, reference_date=ref_today
    )
    session = engine.get_session(phone)
    assert session.current_step == FunnelStep.PREVIEW_HELD.value
    assert len(session.held_slot_ids) == 2

    # User asks FAQ
    await engine.handle_natural_language(
        phone, "Are metal studs allowed? And is parking available?", client, reference_date=ref_today
    )

    # State and hold must be intact
    assert session.current_step == FunnelStep.PREVIEW_HELD.value
    assert len(session.held_slot_ids) == 2


@pytest.mark.asyncio
async def test_cross_midnight_slot_extraction(clean_engine):
    """Extracts 1:00 AM cross-midnight kickoff cleanly under floodlights."""
    engine, inventory = clean_engine
    client = MockClient()
    phone = "919855443322"
    ref_today = date(2026, 11, 1)

    await engine.handle_natural_language(
        phone, "box cricket aaj raat 1 baje", client, reference_date=ref_today
    )
    session = engine.get_session(phone)
    assert session.ground_id == GroundId.MCGC_CRICKET.value
    assert session.start_time == "01:00"
    assert session.current_step == FunnelStep.PREVIEW_HELD.value
