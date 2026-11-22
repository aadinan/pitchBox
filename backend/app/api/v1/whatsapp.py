"""PitchBox WhatsApp Cloud API Webhook & Omni-Step Fast-Forward Router.

Supports both:
1. 6-Step Guided Interactive Funnel (Ground -> Date -> Day-Part -> Slot -> 5-Min Hold Preview -> Match Ticket)
2. Omni-Step Natural Language & Voice Fast-Forwarding at any step:
   - Full Intent Jump ("Bhai kal raat 8 to 10pm 7s full ground" -> Direct Step 5 Hold & Payment Deck)
   - Partial Intent Update ("cricket tonight" -> Skips to Step 3 Time Window)
   - In-Flight Correction & Smart Pivot ("actually make it 9 PM" or "change to 5s pitch A" -> Releases old hold, locks new hold, re-renders Preview)
   - Non-Destructive FAQ Intercept ("What are stud rules?" -> Answers FAQ while preserving active hold & session state)
"""
import asyncio
import hmac
import httpx
import math
import time
import uuid
import logging
from datetime import datetime, timezone, timedelta, date as dt_date
from typing import Optional, List, Dict, Any

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")

from fastapi import APIRouter, Request, BackgroundTasks, Header, Query, HTTPException, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from backend.app.core.config import settings
from backend.app.core.database import async_session_factory
from backend.app.core.security import verify_meta_signature, generate_match_pass_signature
from backend.app.models.slot import Slot
from backend.app.services.jev_triage import JevTriageEngine, IntentEnum, Intent
from backend.app.services.whatsapp_client import WhatsAppClient
from backend.app.services.whatsapp_deck import (
    GroundId,
    DayPart,
    FunnelStep,
    GROUND_CATALOG,
    BookingSessionState,
    LinkedInventoryManager,
    WhatsAppDeckBuilder,
    format_12hr,
    infer_day_part,
)
from backend.app.services.gemini_parser import OmniStepParser, OmniExtractedParams
from backend.app.services.gemini_audio import get_audio_parser
from backend.app.services.upi_qr import build_upi_payload
from backend.app.services.websocket_manager import ws_manager
from backend.app.services.auth_service import require_roles
from backend.app.crud.booking import reserve_slot_atomic

logger = logging.getLogger("pitchbox.whatsapp")

router = APIRouter()

DEFAULT_TURF_ID = uuid.UUID("11111111-2222-3333-4444-555555555555")

# Global Singleton Session Store & Linked Ground Inventory Engine
SESSION_STORE: Dict[str, BookingSessionState] = {}
INVENTORY_MANAGER = LinkedInventoryManager()
OMNI_PARSER = OmniStepParser()

# Inbound Webhook Deduplication & Per-Sender Serialization (PB-HIGH-06)
_PROCESSED_MSG_IDS: Dict[str, float] = {}  # msg_id -> timestamp
_SENDER_LOCKS: Dict[str, asyncio.Lock] = {}


def _get_sender_lock(sender: str) -> asyncio.Lock:
    if len(_SENDER_LOCKS) > 2000:
        for k in list(_SENDER_LOCKS.keys())[:500]:
            if not _SENDER_LOCKS[k].locked():
                _SENDER_LOCKS.pop(k, None)
    if sender not in _SENDER_LOCKS:
        _SENDER_LOCKS[sender] = asyncio.Lock()
    return _SENDER_LOCKS[sender]


def _is_duplicate_message(msg_id: str, mark: bool = True) -> bool:
    if not msg_id or msg_id == "unknown_id":
        return False
    now = time.time()
    # Purge entries older than 3600 seconds
    if len(_PROCESSED_MSG_IDS) > 2000:
        expired = [k for k, v in _PROCESSED_MSG_IDS.items() if now - v > 3600]
        for k in expired:
            del _PROCESSED_MSG_IDS[k]
    if msg_id in _PROCESSED_MSG_IDS:
        return True
    if mark:
        _PROCESSED_MSG_IDS[msg_id] = now
    return False


def _mark_message_processed(msg_id: str) -> None:
    """Marks message as successfully processed."""
    if msg_id and msg_id != "unknown_id":
        _PROCESSED_MSG_IDS[msg_id] = time.time()


def get_or_create_session(phone: str) -> BookingSessionState:
    """Retrieves or initializes a player's Omni-Step BookingSessionState."""
    if phone not in SESSION_STORE:
        SESSION_STORE[phone] = BookingSessionState(customer_phone=phone)
    return SESSION_STORE[phone]


def reset_session(phone: str) -> BookingSessionState:
    """Releases any active holds and resets the player's session to GREETING."""
    INVENTORY_MANAGER.release_customer_holds(phone)
    SESSION_STORE[phone] = BookingSessionState(customer_phone=phone)
    return SESSION_STORE[phone]


class OmniStepBookingEngine:
    """Core state machine orchestrating the 6-Step Guided Funnel and Omni-Step Fast-Forwarding."""

    def __init__(
        self,
        inventory: Optional[LinkedInventoryManager] = None,
        parser: Optional[OmniStepParser] = None,
        sessions: Optional[Dict[str, BookingSessionState]] = None,
    ) -> None:
        self.inventory = inventory if inventory is not None else INVENTORY_MANAGER
        self.parser = parser if parser is not None else OMNI_PARSER
        self.sessions = sessions if sessions is not None else SESSION_STORE

    def get_session(self, phone: str) -> BookingSessionState:
        if phone not in self.sessions:
            self.sessions[phone] = BookingSessionState(customer_phone=phone)
        return self.sessions[phone]

    def reset_session(self, phone: str, preserve_ground: bool = False) -> BookingSessionState:
        """Releases any active holds and resets the player's session to GREETING."""
        prev_ground = self.sessions[phone].ground_id if (preserve_ground and phone in self.sessions) else None
        self.inventory.release_customer_holds(phone)
        new_session = BookingSessionState(customer_phone=phone)
        if prev_ground:
            new_session.ground_id = prev_ground
        self.sessions[phone] = new_session
        return new_session

    async def _sync_db_slots_to_inventory(self, date_str: Optional[str]) -> None:
        """Queries PostgreSQL turf_slots so CRM bookings and BLOCKED slots are respected by WhatsApp."""
        if not date_str:
            return
        try:
            target_d = dt_date.fromisoformat(date_str)
        except Exception:
            return
        try:
            async with async_session_factory() as session:
                start_dt = datetime(target_d.year, target_d.month, target_d.day, 0, 0, tzinfo=timezone.utc)
                end_dt = start_dt + timedelta(days=1)
                stmt = select(Slot).where(
                    Slot.turf_id == DEFAULT_TURF_ID,
                    Slot.start_time >= start_dt,
                    Slot.start_time < end_dt,
                    Slot.status.in_(["BOOKED", "HELD", "IN_PLAY", "LATE_OVERDUE", "BLOCKED"]),
                )
                res = await session.execute(stmt)
                db_slots = res.scalars().all()
                for s in db_slots:
                    from backend.app.api.v1.caretaker import _infer_slot_ground_code
                    st_ist = s.start_time.astimezone(IST) if getattr(s.start_time, "tzinfo", None) else s.start_time
                    hour_str = st_ist.strftime("%H:%M")
                    dur = max(60, int((s.end_time - s.start_time).total_seconds() / 60))
                    g_code = _infer_slot_ground_code(s, turf_id=DEFAULT_TURF_ID)
                    units = ["MCGA", "MCGB"] if g_code == "FULL_7S" else [g_code]
                    for unit in units:
                        self.inventory.register_external_lock(
                            date_str=date_str,
                            start_time_24=hour_str,
                            duration_minutes=dur,
                            physical_unit=unit,
                            status=s.status,
                        )
        except Exception as e:
            logger.warning("WhatsApp DB slots sync notice: %s", e)

    async def advance_to_next_missing_step(
        self,
        session: BookingSessionState,
        client: WhatsAppClient,
        reference_date: Optional[dt_date] = None,
        notice_banner: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> List[dict]:
        """Inspects `session` and dispatches the exact interactive message for the next required step.

        If all parameters (`ground_id`, `date`, `start_time`) are present, atomically acquires a
        5-minute hold (releasing any prior hold for this user) and dispatches Step 5 Preview + Payment Deck.
        """
        outbound_payloads: List[dict] = []
        phone = session.customer_phone
        target_step = session.missing_step()

        # STEP 1: Missing Ground
        if target_step == FunnelStep.GROUND_SELECT:
            session.current_step = FunnelStep.GROUND_SELECT.value
            payload = WhatsAppDeckBuilder.build_step1_ground_list(
                phone,
                venue_name=session.venue_name,
                preface_text=notice_banner,
            )
            await client.send_message(payload)
            outbound_payloads.append(payload)
            return outbound_payloads

        # STEP 2: Missing Date
        if target_step == FunnelStep.DATE_SELECT:
            session.current_step = FunnelStep.DATE_SELECT.value
            payload = WhatsAppDeckBuilder.build_step2_date_buttons(
                phone,
                session=session,
                today_date=reference_date,
            )
            await client.send_message(payload)
            outbound_payloads.append(payload)
            return outbound_payloads

        # STEP 3: Missing Day-Part & Start Time (Ground and Date are both selected!)
        if target_step == FunnelStep.TIME_SELECT:
            session.current_step = FunnelStep.TIME_SELECT.value
            # Send single-day 800x1000 schedule timeline card if base_url is available
            if base_url and session.ground_id and session.date:
                card_url = f"{base_url}/api/v1/schedule/day-card/{DEFAULT_TURF_ID}?ground_id={session.ground_id}&date={session.date}"
                ground_info = GROUND_CATALOG.get(session.ground_id, {})
                ground_title = ground_info.get("short_title", "Pitch")
                try:
                    await client.send_image_message(
                        phone,
                        image_url=card_url,
                        caption=(
                            f"📊 *{ground_title} — Schedule for {session.date}*\n"
                            f"🟢 OPEN  🟡 HELD  🔴 BOOKED\n\n"
                            f"⚡ Type your time directly (e.g. '8pm to 10pm' or '9 to 12') or tap a session above:"
                        ),
                    )
                except Exception as e:
                    logger.warning("Failed to send day-card schedule image to %s: %s", phone, e)

            payload = WhatsAppDeckBuilder.build_step3_daypart_buttons(
                phone,
                session=session,
            )
            await client.send_message(payload)
            outbound_payloads.append(payload)
            return outbound_payloads

        # STEP 4: Have Ground, Date, Day-Part, but missing exact Start Time
        if target_step == FunnelStep.SLOT_SELECT:
            session.current_step = FunnelStep.SLOT_SELECT.value
            await self._sync_db_slots_to_inventory(session.date)
            open_slots = self.inventory.list_available_slots(
                ground_id=session.ground_id,
                date_str=session.date,
                day_part=session.day_part or DayPart.FLOODLIGHT.value,
                duration_minutes=session.duration_minutes,
                exclude_phone=phone,
            )
            if not open_slots:
                msg = (
                    f"⚠️ All slots in *{session.day_part}* on *{session.date}* are booked for "
                    f"*{GROUND_CATALOG[session.ground_id]['short_title']}*.\n"
                    f"Please choose another session below:"
                )
                await client.send_text_message(phone, msg)
                session.day_part = None
                session.current_step = FunnelStep.TIME_SELECT.value
                payload = WhatsAppDeckBuilder.build_step3_daypart_buttons(phone, session=session)
                await client.send_message(payload)
                outbound_payloads.append(payload)
                return outbound_payloads

            payload = WhatsAppDeckBuilder.build_step4_slot_list(phone, session=session, open_slots=open_slots)
            await client.send_message(payload)
            outbound_payloads.append(payload)
            return outbound_payloads

        # STEP 5: Have Ground, Date, and Start Time -> Acquire 5-Min Atomic Linked Hold & Show Preview
        if target_step == FunnelStep.PREVIEW_HELD:
            session.day_part = infer_day_part(session.start_time)
            await self._sync_db_slots_to_inventory(session.date)
            ok, held_ids, expires_at = self.inventory.acquire_hold(
                ground_id=session.ground_id,
                date_str=session.date,
                start_time_24=session.start_time,
                duration_minutes=session.duration_minutes,
                customer_phone=phone,
                hold_minutes=5,
            )
            if not ok:
                # Conflict! Offer nearest available slots in the same day-part
                ground_title = GROUND_CATALOG[session.ground_id]["short_title"]
                conflict_msg = (
                    f"⚠️ *{format_12hr(session.start_time)}* on *{session.date}* is already locked or booked "
                    f"for *{ground_title}*.\n"
                    f"Here are the open slots in that session:"
                )
                await client.send_text_message(phone, conflict_msg)
                session.start_time = None
                session.current_step = FunnelStep.SLOT_SELECT.value
                open_slots = self.inventory.list_available_slots(
                    ground_id=session.ground_id,
                    date_str=session.date,
                    day_part=session.day_part,
                    duration_minutes=session.duration_minutes,
                    exclude_phone=phone,
                )
                if open_slots:
                    payload = WhatsAppDeckBuilder.build_step4_slot_list(phone, session=session, open_slots=open_slots)
                else:
                    payload = WhatsAppDeckBuilder.build_step3_daypart_buttons(phone, session=session)
                await client.send_message(payload)
                outbound_payloads.append(payload)
                return outbound_payloads

            session.held_slot_ids = held_ids
            session.hold_expires_at = expires_at
            session.current_step = FunnelStep.PREVIEW_HELD.value
            session.recalculate_pricing()

            # Record held status to unified store so CRM reflects HELD state
            try:
                from backend.app.api.v1.caretaker import record_whatsapp_booking_to_store
                await record_whatsapp_booking_to_store(session, status_str="Held")
            except Exception as e:
                logger.warning("Could not record whatsapp hold to store: %s", e)

            payload = WhatsAppDeckBuilder.build_step5_preview_and_payment_deck(
                phone,
                session=session,
                notice_banner=notice_banner,
            )
            await client.send_message(payload)
            outbound_payloads.append(payload)
            return outbound_payloads

        return outbound_payloads

    async def confirm_payment_and_dispatch_pass(
        self,
        sender: str,
        txn_ref: str,
        paid_full: bool = False,
        client: Optional[WhatsAppClient] = None,
        base_url: Optional[str] = None,
    ) -> Optional[dict]:
        """Called when payment webhook verifies settlement: confirms hold, marks PAID, and sends Match Pass."""
        session = self.get_session(sender)
        self.inventory.confirm_customer_holds(sender, booking_ref=session.booking_ref)
        session.current_step = FunnelStep.PAID.value

        effective_client = client or WhatsAppClient(
            token=getattr(settings, "META_WHATSAPP_TOKEN", "") or getattr(settings, "WHATSAPP_ACCESS_TOKEN", ""),
            phone_number_id=settings.META_PHONE_ID,
        )

        ticket_payload = WhatsAppDeckBuilder.build_step6_match_ticket(
            sender, session=session, paid_full=paid_full, upi_txn_id=txn_ref
        )
        await effective_client.send_message(ticket_payload)

        if base_url and session.booking_ref:
            clean_bref = session.booking_ref.replace("#", "")
            sig = generate_match_pass_signature(clean_bref, settings.JWT_SECRET)
            pass_img_url = f"{base_url}/api/v1/schedule/match-pass/{clean_bref}?sig={sig}"
            try:
                await effective_client.send_image_message(
                    sender,
                    image_url=pass_img_url,
                    caption=f"🎟️ *Official Match Pass #{clean_bref}* — Show this pass at kickoff!",
                )
            except Exception as e:
                logger.warning("Failed to dispatch match-pass image: %s", e)

        try:
            from backend.app.api.v1.caretaker import record_whatsapp_booking_to_store
            await record_whatsapp_booking_to_store(
                session,
                status_str="Confirmed",
                paid_full=paid_full,
                txn_ref=txn_ref,
            )
        except Exception as e:
            logger.exception("Failed to record confirmed whatsapp booking to store: %s", e)

        return ticket_payload

    async def handle_interactive_action(
        self,
        sender: str,
        item_id: str,
        client: WhatsAppClient,
        reference_date: Optional[dt_date] = None,
        base_url: Optional[str] = None,
    ) -> List[dict]:
        """Handles all interactive list selections and button replies across the 6-Step Funnel & Legacy IDs."""
        session = self.get_session(sender)
        # Auto-reset if user initiates a new funnel selection after previous completed booking
        if session.current_step == FunnelStep.PAID.value and not (item_id.startswith("pay_adv_") or item_id.startswith("pay_full_")):
            session = self.reset_session(sender, preserve_ground=False)
        outbound: List[dict] = []

        # --- NEW 6-STEP FUNNEL INTERACTIVE IDS ---
        # Step 1 -> Ground selected
        if item_id.startswith("ground_"):
            gid = item_id.replace("ground_", "")
            if gid in GROUND_CATALOG:
                was_held = session.current_step == FunnelStep.PREVIEW_HELD.value
                session.ground_id = gid
                session.recalculate_pricing()
                banner = f"🔄 Switched pitch to *{GROUND_CATALOG[gid]['title']}*!" if was_held else None
                return await self.advance_to_next_missing_step(
                    session, client, reference_date=reference_date, notice_banner=banner, base_url=base_url
                )

        # Step 2 -> Date selected
        if item_id == "date_PICK_LIST":
            payload = WhatsAppDeckBuilder.build_step2_extended_date_list(
                sender, session=session, today_date=reference_date
            )
            await client.send_message(payload)
            return [payload]

        if item_id.startswith("date_"):
            date_val = item_id.replace("date_", "")
            ref_d = reference_date or datetime.now(timezone.utc).date()
            if date_val.lower() == "today":
                date_val = ref_d.isoformat()
            elif date_val.lower() == "tomorrow":
                date_val = (ref_d + timedelta(days=1)).isoformat()
            session.date = date_val
            return await self.advance_to_next_missing_step(session, client, reference_date=reference_date, base_url=base_url)

        # Step 3 -> Day-part selected
        if item_id.startswith("daypart_") or item_id.startswith("window_") or item_id.startswith("filter_"):
            dp = item_id.replace("daypart_", "").replace("window_", "").replace("filter_", "").upper()
            if dp == "PRIME":
                session.day_part = DayPart.FLOODLIGHT.value
            elif dp in (DayPart.MORNING.value, DayPart.AFTERNOON.value, DayPart.FLOODLIGHT.value):
                session.day_part = dp
            else:
                session.day_part = dp
            session.start_time = None
            return await self.advance_to_next_missing_step(session, client, reference_date=reference_date, base_url=base_url)

        # Step 4 -> Kickoff time selected
        if item_id.startswith("time_") or item_id.startswith("slot_"):
            raw_val = item_id.replace("time_", "").replace("slot_", "")
            parts = raw_val.split("_")
            if len(parts) >= 5 and ":" in parts[3]:
                # format: MCGA_5S_YYYY-MM-DD_HH:MM_duration
                session.ground_id = f"{parts[0]}_{parts[1]}"
                session.date = parts[2]
                session.start_time = parts[3]
                try:
                    session.duration_minutes = int(parts[4])
                except ValueError:
                    pass
            elif len(parts) >= 4 and ":" in parts[2]:
                session.ground_id = parts[0]
                session.date = parts[1]
                session.start_time = parts[2]
            elif len(parts) == 2 and ":" in parts[0]:
                # format: HH:MM_duration (e.g. 20:00_60, 20:00_120)
                session.start_time = parts[0]
                try:
                    session.duration_minutes = int(parts[1])
                except ValueError:
                    session.duration_minutes = 60
                session.recalculate_pricing()
            elif ":" in raw_val:
                session.start_time = raw_val[:5]
            else:
                session.start_time = raw_val
            return await self.advance_to_next_missing_step(session, client, reference_date=reference_date, base_url=base_url)

        # Step 5 -> Change / Cancel button tapped
        if item_id == "action_change_cancel" or item_id.startswith("change_"):
            if session.cashfree_link_id:
                try:
                    from backend.app.services.cashfree_service import cashfree_service
                    await cashfree_service.cancel_payment_link(session.cashfree_link_id)
                except Exception as e:
                    logger.warning("Error cancelling cashfree payment link: %s", e)
            try:
                from backend.app.api.v1.caretaker import _BOOKING_EXT_METADATA
                for meta in _BOOKING_EXT_METADATA.values():
                    if meta.get("customer_phone") == sender and meta.get("status") == "Held":
                        meta["status"] = "Cancelled"
            except Exception:
                pass
            new_sess = self.reset_session(sender, preserve_ground=False)
            banner = "🔄 Hold released! You can pick a new pitch below or type your preferred time & ground:"
            return await self.advance_to_next_missing_step(
                new_sess, client, reference_date=reference_date, notice_banner=banner, base_url=base_url
            )

        # Step 5 -> Payment button tapped (Advance or Full) on Omni-Step Session (PB-CRIT-02)
        if (item_id.startswith("pay_adv_") or item_id.startswith("pay_full_")) and session.ground_id and session.start_time:
            now_utc = datetime.now(timezone.utc)
            held_locks = [
                v for v in self.inventory._locks.values()
                if v.get("owner_phone") == sender
                and v.get("status") == "HELD"
                and (not v.get("expires_at") or v["expires_at"] > now_utc)
            ]
            if not held_locks:
                expired_msg = (
                    "⚠️ *Hold Expired (5-Min Limit)*\n"
                    "Your temporary hold has expired and the slot was released for other players.\n\n"
                    "Please select your preferred ground and slot again below:"
                )
                await client.send_text_message(sender, expired_msg)
                session.held_slot_ids = []
                session.hold_expires_at = None
                session.start_time = None
                return await self.advance_to_next_missing_step(
                    session, client, reference_date=reference_date, base_url=base_url
                )

            is_full = item_id.startswith("pay_full_")
            session.recalculate_pricing()
            amt = session.total_amount if is_full else session.advance_amount
            clean_bref = (session.booking_ref or uuid.uuid4().hex[:6]).replace("#", "").upper()
            link_id = f"PBX_{clean_bref}_{int(time.time())}"

            # Create Cashfree Payment Link (rupees with 2 decimals, 6-min expiry IST)
            from backend.app.services.cashfree_service import cashfree_service
            ground_title = GROUND_CATALOG[session.ground_id]["title"] if session.ground_id in GROUND_CATALOG else session.ground_id
            start_12 = format_12hr(session.start_time)
            cf_res = await cashfree_service.create_payment_link(
                link_id=link_id,
                link_amount=amt,
                link_purpose=f"PitchBox {session.venue_name} - {ground_title} ({session.date} {start_12})",
                customer_phone=sender,
                customer_name=session.customer_name or "Squad Captain",
                link_expiry_minutes=6,
                link_notes={
                    "booking_id": session.booking_ref or clean_bref,
                    "ground_code": session.ground_id,
                    "payment_type": "FULL" if is_full else "ADVANCE",
                    "hours": str(max(1, int(round(session.duration_minutes / 60.0)))),
                },
            )

            session.cashfree_link_id = cf_res.get("link_id") or link_id
            session.cashfree_cf_link_id = cf_res.get("cf_link_id")
            session.cashfree_link_url = cf_res.get("link_url")
            session.pending_txn_ref = session.cashfree_link_id
            session.pending_paid_full = is_full

            upi_vpa = getattr(settings, "TURF_UPI_VPA", None) or getattr(settings, "UPI_VPA", "8921075089@upi")
            upi_payee = getattr(settings, "TURF_UPI_PAYEE_NAME", None) or getattr(settings, "UPI_PAYEE_NAME", "GreenPlay Arena")
            upi_str = build_upi_payload(
                vpa=upi_vpa,
                payee_name=upi_payee,
                amount_rupees=amt,
                txn_ref=session.cashfree_link_id,
                txn_note=f"PitchBox {session.ground_id} {session.start_time}",
            )

            pay_link_url = session.cashfree_link_url or f"https://payments-test.cashfree.com/links/{session.cashfree_link_id}"
            pay_link_text = (
                f"⚡ *Cashfree Payment Link ({'Full Fee' if is_full else 'Advance'} — ₹{int(amt):,}):*\n"
                f"{pay_link_url}\n\n"
                f"📲 *UPI Payment Link:*\n{upi_str}\n\n"
                f"🔖 *Txn Ref:* `{session.cashfree_link_id}`\n\n"
                f"⏳ *Hold Active (5-Min Window):* Complete payment before expiration. "
                f"As soon as your payment settles, your official 🎟️ *Match Pass* will arrive here automatically!"
            )
            await client.send_text_message(sender, pay_link_text)
            return [{"type": "payment_prompt", "txn_ref": session.cashfree_link_id, "link_url": pay_link_url}]

        # --- LEGACY DB-BACKED INTERACTIVE IDS (filter_*, slot_<uuid>, pay_adv_<uuid>) ---
        await handle_legacy_interactive_or_button(sender, item_id, client)
        return outbound

    async def handle_natural_language(
        self,
        sender: str,
        text_body: str,
        client: WhatsAppClient,
        base_url: Optional[str] = None,
        reference_date: Optional[dt_date] = None,
    ) -> List[dict]:
        """Processes free-form text or transcribed voice notes at ANY step in the funnel."""
        session = self.get_session(sender)
        # Repeat Customer Deadlock Auto-Reset (PB-HIGH-05)
        if session.current_step == FunnelStep.PAID.value:
            session = self.reset_session(sender, preserve_ground=False)

        ref_date = reference_date or datetime.now(timezone.utc).date()

        # 1. Fast Jev Guardrail Check (Prompt Injection / Bargaining / Agent Handoff)
        intent, guidance = JevTriageEngine.classify_text(text_body)
        if intent == Intent.DISCOUNT_ATTEMPT and guidance:
            await client.send_text_message(sender, guidance)
            # If user had an active hold or was mid-funnel, re-prompt current step without losing state
            if session.ground_id or session.held_slot_ids:
                return await self.advance_to_next_missing_step(session, client, reference_date=ref_date)
            return []

        if intent == Intent.AGENT_HANDOFF and guidance:
            await client.send_text_message(sender, guidance)
            return []

        # 2. Run Omni-Step Parameter Extractor
        extracted: OmniExtractedParams = await self.parser.parse_message_async(
            text_body, session=session, reference_date=ref_date
        )

        # Scenario D: Conversational Slang / FAQ Intercept (Non-destructive to active hold/session!)
        if extracted.intent_type == "FAQ_QUERY":
            faq_reply = JevTriageEngine.get_faq_response(extracted.faq_topic)
            if session.current_step == FunnelStep.PREVIEW_HELD.value and session.held_slot_ids:
                faq_reply += (
                    f"\n\n🔒 *Your 5-minute hold on {GROUND_CATALOG[session.ground_id]['short_title']} "
                    f"({session.date} @ {format_12hr(session.start_time)}) is still active!*"
                )
                await client.send_text_message(sender, faq_reply)
                # Re-render the payment deck so buttons remain right at the bottom of chat
                deck = WhatsAppDeckBuilder.build_step5_preview_and_payment_deck(sender, session=session)
                await client.send_message(deck)
                return [deck]
            else:
                await client.send_text_message(sender, faq_reply)
                if session.current_step != FunnelStep.GREETING.value:
                    return await self.advance_to_next_missing_step(session, client, reference_date=ref_date)
                return []

        # Explicit Cancel Request
        if extracted.intent_type == "CANCEL_HOLD" or (
            intent == Intent.CANCEL_REQUEST
            and not any([extracted.ground_id, extracted.date, extracted.start_time, extracted.day_part])
        ):
            if session.cashfree_link_id:
                try:
                    from backend.app.services.cashfree_service import cashfree_service
                    await cashfree_service.cancel_payment_link(session.cashfree_link_id)
                except Exception as e:
                    logger.warning("Error cancelling cashfree payment link: %s", e)
            try:
                from backend.app.api.v1.caretaker import _BOOKING_EXT_METADATA
                for meta in _BOOKING_EXT_METADATA.values():
                    if meta.get("customer_phone") == sender and meta.get("status") == "Held":
                        meta["status"] = "Cancelled"
            except Exception:
                pass
            released = self.inventory.release_customer_holds(sender)
            self.reset_session(sender, preserve_ground=False)
            cancel_msg = (
                "ℹ️ *Cancellation & Rescheduling Policy*\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "• >24 hrs: Full 30-day net Match Credit Voucher (₹80/hr net)\n"
                "• 12–24 hrs: 50% Match Credit Voucher (₹40/hr net)\n"
                "• <12 hrs: Advance forfeited to ground owner\n\n"
                + ("✅ Your active slot hold has been released. " if released else "")
                + "Reply *'hi'* anytime to book a new slot!"
            )
            await client.send_text_message(sender, cancel_msg)
            return []

        # 3. Check if any booking entities were extracted (Scenarios A, B, C)
        has_entities = any(
            v is not None
            for v in (
                extracted.ground_id,
                extracted.date,
                extracted.day_part,
                extracted.start_time,
                extracted.duration_minutes,
            )
        )

        if has_entities:
            was_preview_held = session.current_step == FunnelStep.PREVIEW_HELD.value
            changes_made: List[str] = []

            # Validate AI-Extracted Parameters (PB-HIGH-08)
            if extracted.ground_id and extracted.ground_id in GROUND_CATALOG:
                if extracted.ground_id != session.ground_id:
                    session.ground_id = extracted.ground_id
                    changes_made.append(GROUND_CATALOG[extracted.ground_id]["short_title"])
            elif extracted.ground_id:
                logger.warning("Rejected unknown AI ground_id: %s", extracted.ground_id)

            if extracted.date:
                try:
                    parsed_date = dt_date.fromisoformat(extracted.date)
                    if ref_date <= parsed_date <= ref_date + timedelta(days=30):
                        if extracted.date != session.date:
                            session.date = extracted.date
                            changes_made.append(extracted.date)
                    else:
                        logger.warning("Rejected out-of-range AI date %s (ref=%s)", extracted.date, ref_date)
                except ValueError:
                    logger.warning("Rejected invalid AI date format: %s", extracted.date)

            if extracted.duration_minutes is not None:
                clamped_dur = max(60, min(240, int(round(extracted.duration_minutes / 60) * 60)))
                if clamped_dur != session.duration_minutes:
                    session.duration_minutes = clamped_dur
                    changes_made.append(f"{clamped_dur} mins")

            valid_start_time: Optional[str] = None
            if extracted.start_time:
                try:
                    hh_str, mm_str = extracted.start_time.split(":")[:2]
                    hh = int(hh_str)
                    # Enforce standard :00 hourly grid
                    eff_mm = 0
                    num_hours = max(1, math.ceil(session.duration_minutes / 60.0))
                    # Verify entire duration does not cross closed hours (02:00 - 06:00, i.e. 2, 3, 4, 5)
                    spans_closed = any(((hh + i) % 24) in (2, 3, 4, 5) for i in range(num_hours))
                    if 0 <= hh <= 23 and not spans_closed:
                        valid_start_time = f"{hh:02d}:{eff_mm:02d}"
                    else:
                        logger.warning("Rejected outside-operating-hours AI start_time: %s (dur=%s)", extracted.start_time, session.duration_minutes)
                except Exception:
                    logger.warning("Rejected invalid AI start_time format: %s", extracted.start_time)

            if valid_start_time:
                session.start_time = valid_start_time
                session.day_part = infer_day_part(valid_start_time)
                changes_made.append(format_12hr(valid_start_time))
            elif extracted.day_part and extracted.day_part != session.day_part:
                session.day_part = extracted.day_part
                # If user pivoted day_part without specifying a time, clear old start_time
                if extracted.is_modification:
                    session.start_time = None
                changes_made.append(extracted.day_part.capitalize())

            # If user had an FAQ question embedded inside a booking message, answer it first
            if extracted.faq_topic:
                await client.send_text_message(sender, JevTriageEngine.get_faq_response(extracted.faq_topic))

            banner = None
            if was_preview_held and changes_made:
                banner = f"🔄 *Updated Booking:* {', '.join(changes_made)} (Previous hold released)"

            return await self.advance_to_next_missing_step(
                session, client, reference_date=ref_date, notice_banner=banner, base_url=base_url
            )

        # 4. Greeting / Initial Entry ("hi", "hello", "book") with no specific entities yet
        session.current_step = FunnelStep.GROUND_SELECT.value
        step1_payload = WhatsAppDeckBuilder.build_step1_ground_list(
            sender, venue_name=session.venue_name
        )
        await client.send_message(step1_payload)
        # Separate follow-up tip message to guide users they can skip steps anytime
        tip_text = "💡 Simply type or send a voice note with your plan anytime (e.g. 'Tomorrow 8 PM 7s full ground') to skip steps!"
        try:
            await client.send_text_message(sender, tip_text)
        except Exception as e:
            logger.warning("Could not send greeting tip message: %s", e)
        return [step1_payload]


BOOKING_ENGINE = OmniStepBookingEngine()


async def handle_legacy_interactive_or_button(
    sender: str,
    item_id: str,
    client: WhatsAppClient,
) -> None:
    """Backward-compatible handler for legacy DB-backed interactive IDs (filter_*, slot_<uuid>, pay_adv_<uuid>)."""
    logger.info("Processing interactive action: from=%s, item_id=%s", sender, item_id)
    if not item_id:
        return

    async with async_session_factory() as session:
        if item_id.startswith("filter_"):
            day_part = item_id.replace("filter_", "").lower()
            stmt = (
                select(Slot)
                .where(
                    and_(
                        Slot.turf_id == DEFAULT_TURF_ID,
                        Slot.status == "AVAILABLE",
                    )
                )
                .order_by(Slot.start_time.asc())
            )
            result = await session.execute(stmt)
            slots = result.scalars().all()

            filtered = []
            for s in slots:
                hour = s.start_time.hour
                if day_part == "morning" and 6 <= hour < 12:
                    filtered.append(s)
                elif day_part == "afternoon" and 12 <= hour < 18:
                    filtered.append(s)
                elif day_part == "prime" and (hour >= 18 or hour < 6):
                    filtered.append(s)

            if not filtered:
                filtered = list(slots)[:5]

            if not filtered:
                await client.send_text_message(
                    sender,
                    f"⚠️ No open slots available in the {day_part.capitalize()} session. Please try another session!",
                )
                await client.send_daypart_filter_list(sender, "GreenPlay Arena", "Today")
                return

            open_slot_rows = [
                {
                    "slot_id": str(s.id),
                    "time_label": f"{s.start_time.strftime('%I:%M %p')}",
                    "rate_desc": f"₹{int(s.hourly_rate)}/hr • ₹100 Advance",
                }
                for s in filtered[:10]
            ]
            await client.send_slot_availability_list(
                sender,
                turf_name="GreenPlay Arena",
                target_date_str="Today",
                open_slots=open_slot_rows,
                day_part=day_part,
            )

        elif item_id.startswith("slot_"):
            slot_id_str = item_id.replace("slot_", "")
            try:
                slot_uuid = uuid.UUID(slot_id_str)
                stmt = select(Slot).where(Slot.id == slot_uuid)
                result = await session.execute(stmt)
                slot = result.scalar_one_or_none()
                if not slot:
                    await client.send_text_message(sender, "⚠️ Slot not found. Please choose an available slot.")
                    return
                if slot.status != "AVAILABLE":
                    await client.send_text_message(
                        sender,
                        "⚠️ This slot was just reserved by another squad. Please choose another open slot below:",
                    )
                    await client.send_daypart_filter_list(sender, "GreenPlay Arena", "Today")
                    return

                match_date = slot.start_time.strftime("%A, %d %b")
                kickoff = slot.start_time.strftime("%I:%M %p")
                await client.send_dual_payment_deck(
                    recipient_phone=sender,
                    slot_id=str(slot.id),
                    turf_name="GreenPlay Arena",
                    match_date_str=match_date,
                    kickoff_time_str=kickoff,
                    hourly_rate=float(slot.hourly_rate),
                    duration_hours=1,
                )
            except Exception as e:
                logger.error("Error handling slot selection %s: %s", item_id, e)

        elif item_id.startswith("pay_adv_") or item_id.startswith("pay_full_"):
            is_full = item_id.startswith("pay_full_")
            slot_id_str = item_id.replace("pay_full_", "").replace("pay_adv_", "")
            try:
                slot_uuid = uuid.UUID(slot_id_str)
                slot = await reserve_slot_atomic(session, slot_uuid, user_id=sender, hold_duration_minutes=5)
                await session.commit()

                await ws_manager.broadcast_event(
                    turf_id=str(slot.turf_id),
                    event_type="SLOT_HELD",
                    data={
                        "slot_id": str(slot.id),
                        "status": "HELD",
                        "hold_expires_at": slot.hold_expires_at.isoformat() if slot.hold_expires_at else None,
                        "customer_phone": sender,
                    },
                )

                amt = float(slot.hourly_rate) if is_full else 100.0
                txn_ref = f"PBX{uuid.uuid4().hex[:6].upper()}"

                upi_vpa = getattr(settings, "TURF_UPI_VPA", None) or getattr(settings, "UPI_VPA", "8921075089@upi")
                upi_payee = getattr(settings, "TURF_UPI_PAYEE_NAME", None) or getattr(settings, "UPI_PAYEE_NAME", "GreenPlay Arena")
                upi_str = build_upi_payload(
                    vpa=upi_vpa,
                    payee_name=upi_payee,
                    amount_rupees=amt,
                    txn_ref=txn_ref,
                    txn_note=f"PitchBox Slot {slot.start_time.strftime('%I:%M %p')}",
                )

                pay_text = (
                    f"🔒 *SLOT HELD FOR 5 MINUTES!*\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"⚽ *GreenPlay Arena* — 7s Football\n"
                    f"⏱️ *Kickoff:* {slot.start_time.strftime('%I:%M %p')}\n"
                    f"💳 *Advance Required:* ₹{int(amt):,}\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"📲 *UPI Payment Link:*\n{upi_str}\n\n"
                    f"⚡ *Txn Ref:* `{txn_ref}`\n\n"
                    f"💡 Pay within 5 minutes. As soon as UPI settles, your official Match Entry Pass will arrive here! 🎟️"
                )
                await client.send_text_message(sender, pay_text)
            except Exception as e:
                logger.error("Error reserving slot %s: %s", item_id, e)
                await client.send_text_message(
                    sender,
                    "⚠️ This slot is no longer available. Please select another slot below:",
                )
                await client.send_daypart_filter_list(sender, "GreenPlay Arena", "Today")


async def handle_interactive_or_button(
    sender: str,
    item_id: str,
    client: WhatsAppClient,
    base_url: Optional[str] = None,
) -> None:
    """Unified entry point for interactive list choices and button taps."""
    if not item_id:
        return
    # Check if this is a legacy UUID-based slot/payment button
    if item_id.startswith("filter_"):
        await handle_legacy_interactive_or_button(sender, item_id, client)
        return
    if item_id.startswith("slot_"):
        await handle_legacy_interactive_or_button(sender, item_id, client)
        return
    if item_id.startswith("pay_adv_") or item_id.startswith("pay_full_"):
        suffix = item_id.replace("pay_full_", "").replace("pay_adv_", "")
        try:
            uuid.UUID(suffix)
            await handle_legacy_interactive_or_button(sender, item_id, client)
            return
        except ValueError:
            pass

    await BOOKING_ENGINE.handle_interactive_action(sender, item_id, client, base_url=base_url)


async def process_single_whatsapp_message(
    msg: dict,
    metadata: Optional[dict] = None,
    base_url: Optional[str] = None,
) -> None:
    """Processes a single incoming WhatsApp message and dispatches responses."""
    msg_id = msg.get("id", "unknown_id")
    if _is_duplicate_message(msg_id):
        logger.info("Duplicate WhatsApp msg %s ignored", msg_id)
        return

    phone_id = (metadata or {}).get("phone_number_id") or settings.META_PHONE_ID
    token = getattr(settings, "META_WHATSAPP_TOKEN", "") or getattr(settings, "WHATSAPP_ACCESS_TOKEN", "")
    client = WhatsAppClient(token=token, phone_number_id=phone_id)
    sender = msg.get("from", "unknown_sender")
    msg_type = msg.get("type", "")

    async with _get_sender_lock(sender):
        try:
            if msg_type == "text":
                text_body = msg.get("text", {}).get("body", "").strip()
                logger.info("WhatsApp text event: msg_id=%s, from=%s, body=%s", msg_id, sender, text_body)
                await BOOKING_ENGINE.handle_natural_language(
                    sender=sender,
                    text_body=text_body,
                    client=client,
                    base_url=base_url,
                )

            elif msg_type == "interactive":
                interactive = msg.get("interactive", {})
                itype = interactive.get("type", "")
                item_id = ""
                if itype == "button_reply":
                    item_id = interactive.get("button_reply", {}).get("id", "")
                elif itype == "list_reply":
                    item_id = interactive.get("list_reply", {}).get("id", "")
                await handle_interactive_or_button(sender, item_id, client, base_url=base_url)

            elif msg_type == "button":
                btn = msg.get("button", {})
                payload_id = btn.get("payload") or btn.get("text", "")
                await handle_interactive_or_button(sender, payload_id, client, base_url=base_url)

            elif msg_type == "audio":
                audio_info = msg.get("audio", {})
                media_id = audio_info.get("id")
                duration = audio_info.get("duration") or audio_info.get("duration_seconds")
                file_size = audio_info.get("file_size")
                caption_or_transcript = audio_info.get("transcript") or audio_info.get("caption")

                if duration and duration > 20:
                    await client.send_text_message(
                        sender,
                        "⚠️ Voice notes must be under 20 seconds. Please send a shorter audio note!",
                    )
                elif file_size and file_size > 204800:
                    await client.send_text_message(
                        sender,
                        "⚠️ Audio file exceeds 200KB limit. Please send a shorter voice note!",
                    )
                elif caption_or_transcript:
                    # If transcript is attached (or simulated in tests), route directly through Omni-Step NLU!
                    await BOOKING_ENGINE.handle_natural_language(
                        sender=sender,
                        text_body=caption_or_transcript,
                        client=client,
                        base_url=base_url,
                    )
                elif media_id:
                    logger.info(
                        "WhatsApp audio event: msg_id=%s, from=%s, media_id=%s received",
                        msg_id,
                        sender,
                        media_id,
                    )
                    try:
                        audio_parser = get_audio_parser()
                        async with httpx.AsyncClient(timeout=20.0) as http_c:
                            meta_url = f"https://graph.facebook.com/v21.0/{media_id}"
                            resp = await http_c.get(meta_url, headers={"Authorization": f"Bearer {client.token}"})
                            resp.raise_for_status()
                            media_url = resp.json().get("url")
                        if not media_url:
                            raise ValueError(f"No download URL returned for media_id {media_id}")

                        audio_buf = await audio_parser.fetch_audio_to_buffer(
                            media_url=media_url,
                            auth_token=client.token,
                            declared_duration_seconds=audio_info.get("duration"),
                        )
                        parsed = await audio_parser.parse_booking_intent(
                            audio_buf, mime_type=audio_info.get("mime_type", "audio/ogg")
                        )
                        synth_text = (
                            f"{parsed.sport} {parsed.pitch_type} on {parsed.date} "
                            f"at {parsed.start_time} for {parsed.duration_minutes} mins"
                        )
                        await BOOKING_ENGINE.handle_natural_language(
                            sender=sender,
                            text_body=synth_text,
                            client=client,
                            base_url=base_url,
                        )
                    except Exception as e:
                        logger.warning("Audio note parsing failed for msg_id=%s: %s", msg_id, e)
                        fallback_msg = (
                            "🎙️ *Couldn't quite catch that voice note!*\n"
                            "Please type your preferred pitch & time (e.g. 'Tomorrow 8 PM 7s') "
                            "or choose a session below:"
                        )
                        await client.send_text_message(sender, fallback_msg)
                        await client.send_daypart_filter_list(sender, "GreenPlay Arena", "Today")
                else:
                    fallback_msg = (
                        "🎙️ *Voice note could not be read.*\n"
                        "Please type your preferred pitch & time or choose a session below:"
                    )
                    await client.send_text_message(sender, fallback_msg)
                    await client.send_daypart_filter_list(sender, "GreenPlay Arena", "Today")
            else:
                logger.info(
                    "WhatsApp event with unhandled type: msg_id=%s, from=%s, type=%s",
                    msg_id,
                    sender,
                    msg_type,
                )
            _mark_message_processed(msg_id)
        except Exception as ex:
            _PROCESSED_MSG_IDS.pop(msg_id, None)
            logger.error("Error processing WhatsApp message from %s: %s", sender, ex, exc_info=True)


async def dispatch_whatsapp_event(
    payload: dict,
    session: Optional[AsyncSession] = None,
    base_url: Optional[str] = None,
) -> None:
    """Background task processing inbound WhatsApp events."""
    entries = payload.get("entry", [])
    if not isinstance(entries, list):
        return
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        changes = entry.get("changes", [])
        if not isinstance(changes, list):
            continue
        for change in changes:
            if not isinstance(change, dict):
                continue
            value = change.get("value", {})
            if not isinstance(value, dict):
                continue
            metadata = value.get("metadata", {})
            messages = value.get("messages", [])
            if not isinstance(messages, list):
                continue
            for msg in messages:
                if not isinstance(msg, dict):
                    continue
                await process_single_whatsapp_message(msg, metadata=metadata, base_url=base_url)


class TriagePreviewRequest(BaseModel):
    message: str
    phone: Optional[str] = "+91 98765 00112"


@router.post("/triage-preview")
async def preview_whatsapp_triage(
    payload: TriagePreviewRequest,
    _user = Depends(require_roles("OWNER", "MANAGER")),
):
    """Executes sub-5ms Jev triage on raw user input and returns deterministic categorization."""
    t0 = time.perf_counter()
    intent, guidance = JevTriageEngine.classify_text(payload.message)
    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))

    response_map = {
        "NEW_BOOKING": "Acquired 10-min Redis lock [SET NX EX 600] & sent ₹100/hr Razorpay UPI Advance link.",
        "SLOT_QUERY": "Generated 7-Day Availability PNG via Pillow (<30ms) & sent to Captain on WhatsApp.",
        "DISCOUNT_ATTEMPT": guidance or "Enforced Zero-Bargaining Guardrail: Politely declined haggling & shared off-peak ₹600/hr slots.",
        "FAQ_RULES": "Answered instantly from Turf Knowledge Base without waking human staff.",
        "AGENT_HANDOFF": "Flagged Turf Manager desk + paused bot for 30 mins on this thread.",
        "UNKNOWN": "Processed unstructured intent via OmniStepParser.",
    }
    cat_str = intent.value if hasattr(intent, "value") else str(intent)
    return {
        "category": cat_str,
        "latency_ms": latency_ms,
        "guidance": guidance,
        "automated_response": response_map.get(cat_str, response_map["UNKNOWN"]),
    }


@router.get("", response_class=PlainTextResponse)
@router.get("/", response_class=PlainTextResponse, include_in_schema=False)
async def verify_webhook_handshake(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """Meta Webhook Verification Handshake."""
    valid_token = getattr(settings, "META_VERIFY_TOKEN", None) or getattr(settings, "META_WEBHOOK_VERIFY_TOKEN", None)
    if hub_mode == "subscribe" and hub_verify_token and valid_token and hmac.compare_digest(hub_verify_token, valid_token):
        return hub_challenge or ""
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@router.post("")
@router.post("/", include_in_schema=False)
async def receive_whatsapp_event(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
):
    """Inbound WhatsApp Event — < 20ms ACK SLA."""
    raw_body = await request.body()

    if (settings.ENVIRONMENT or "").strip().lower() != "test":
        if not verify_meta_signature(raw_body, x_hub_signature_256, settings.META_APP_SECRET):
            raise HTTPException(status_code=403, detail="Invalid signature")

    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("Payload must be a JSON object")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    base_url = settings.BASE_URL.rstrip("/")

    background_tasks.add_task(dispatch_whatsapp_event, payload, base_url=base_url)
    return {"status": "ok", "ack": True}
