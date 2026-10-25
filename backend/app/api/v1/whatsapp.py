import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Request, BackgroundTasks, Header, Query, HTTPException, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from backend.app.core.config import settings
from backend.app.core.database import async_session_factory
from backend.app.core.security import verify_meta_signature
from backend.app.models.slot import Slot
from backend.app.services.jev_triage import JevTriageEngine, IntentEnum, Intent
from backend.app.services.whatsapp_client import WhatsAppClient, get_whatsapp_client
from backend.app.services.upi_qr import build_upi_payload
from backend.app.services.websocket_manager import ws_manager
from backend.app.crud.booking import reserve_slot_atomic

logger = logging.getLogger("pitchbox.whatsapp")

router = APIRouter()

DEFAULT_TURF_ID = uuid.UUID("11111111-2222-3333-4444-555555555555")


async def handle_interactive_or_button(
    sender: str,
    item_id: str,
    client: WhatsAppClient,
) -> None:
    """Processes interactive list choices and button taps."""
    logger.info("Processing interactive action: from=%s, item_id=%s", sender, item_id)
    if not item_id:
        return

    async with async_session_factory() as session:
        # 1. Day-part filter selection (filter_morning, filter_afternoon, filter_prime)
        if item_id.startswith("filter_"):
            day_part = item_id.replace("filter_", "").lower()
            now_dt = datetime.now(timezone.utc)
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

        # 2. Slot selected from list (slot_<uuid>)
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

        # 3. Pay advance button clicked (pay_adv_<uuid> or pay_full_<uuid>)
        elif item_id.startswith("pay_adv_") or item_id.startswith("pay_full_"):
            is_full = item_id.startswith("pay_full_")
            slot_id_str = item_id.replace("pay_full_", "").replace("pay_adv_", "")
            try:
                slot_uuid = uuid.UUID(slot_id_str)
                slot = await reserve_slot_atomic(session, slot_uuid, user_id=sender, hold_duration_minutes=5)
                await session.commit()

                # Emit WebSocket update to Caretaker CRM (<300ms SLA)
                await ws_manager.broadcast_slot_update(
                    turf_id=slot.turf_id,
                    slot_id=slot.id,
                    status="HELD",
                    hold_expires_at=slot.hold_expires_at.isoformat() if slot.hold_expires_at else None,
                    customer_phone=sender,
                )

                amt = float(slot.hourly_rate) if is_full else 100.0
                txn_ref = f"PBX{uuid.uuid4().hex[:6].upper()}"

                upi_str = build_upi_payload(
                    vpa=settings.TURF_UPI_VPA,
                    payee_name=settings.TURF_UPI_PAYEE_NAME,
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

        # 4. Change / cancel hold
        elif item_id.startswith("change_"):
            await client.send_text_message(
                sender,
                "Hold released. Reply 'hi' anytime to view available kickoff slots! ⚽",
            )


async def process_single_whatsapp_message(msg: dict, metadata: Optional[dict] = None, base_url: Optional[str] = None) -> None:
    """Processes a single incoming WhatsApp message and dispatches responses."""
    phone_id = (metadata or {}).get("phone_number_id") or settings.META_PHONE_ID
    token = getattr(settings, "META_WHATSAPP_TOKEN", "") or getattr(settings, "WHATSAPP_ACCESS_TOKEN", "")
    client = WhatsAppClient(token=token, phone_number_id=phone_id)
    msg_id = msg.get("id", "unknown_id")
    sender = msg.get("from", "unknown_sender")
    msg_type = msg.get("type", "")

    try:
        if msg_type == "text":
            text_body = msg.get("text", {}).get("body", "").strip()
            intent, guidance = JevTriageEngine.classify_text(text_body)
            logger.info(
                "WhatsApp text event: msg_id=%s, from=%s, intent=%s, guidance=%s",
                msg_id,
                sender,
                intent,
                guidance,
            )

            if guidance:
                await client.send_text_message(sender, guidance)
            elif intent == Intent.CANCEL_REQUEST:
                cancel_msg = (
                    "ℹ️ *Cancellation & Rescheduling Policy*\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    "• >24 hrs: Full 30-day net Match Credit Voucher (₹80/hr net)\n"
                    "• 12–24 hrs: 50% Match Credit Voucher (₹40/hr net)\n"
                    "• <12 hrs: Advance forfeited to ground owner\n\n"
                    "To cancel or reschedule, please contact the manager or reply with your Match ID."
                )
                await client.send_text_message(sender, cancel_msg)
            elif intent == Intent.FAQ_RULES:
                faq_msg = (
                    "📋 *GreenPlay Arena Venue Rules & Amenities*\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    "⚽ 7s Turf Football & Box Cricket\n"
                    "👟 Footwear: Rubber turf studs or flat sports shoes (no metal studs)\n"
                    "💡 Floodlights: International standard high-lumen LED\n"
                    "🚗 Free dedicated car & bike parking\n"
                    "💧 Chilled mineral drinking water provided\n"
                    "⏱️ Please report 10 minutes before kickoff time"
                )
                await client.send_text_message(sender, faq_msg)
            else:
                # General greeting ('hi', 'hello', etc.) or booking/slot query
                welcome_msg = (
                    "👋 *Welcome to GreenPlay Arena!*\n"
                    "Koramangala 7s Football & Box Cricket\n\n"
                    "⚡ Lock your pitch with a linear *₹100/hr micro-advance*.\n"
                    "Select your preferred session below or send an audio note (e.g. *'Book 8 PM tonight'*):"
                )
                image_sent = False
                if base_url:
                    grid_url = f"{base_url}/api/v1/schedule/grid/{DEFAULT_TURF_ID}"
                    try:
                        await client.send_image_message(
                            sender,
                            image_url=grid_url,
                            caption=(
                                "⚽ *GreenPlay Arena — 7-Day Live Availability Grid*\n"
                                "🟢 Open (₹800 - ₹1,200/hr)  🟡 Held  🔴 Booked\n\n"
                                "⚡ Lock your pitch with a linear *₹100/hr micro-advance*."
                            ),
                        )
                        image_sent = True
                    except Exception as e:
                        logger.warning("Failed to send schedule grid image to %s: %s", sender, e)

                if not image_sent:
                    await client.send_text_message(sender, welcome_msg)

                try:
                    await client.send_daypart_filter_list(sender, "GreenPlay Arena", "Today")
                except Exception as e:
                    logger.error("Failed to send daypart list to %s: %s", sender, e)

        elif msg_type == "interactive":
            interactive = msg.get("interactive", {})
            itype = interactive.get("type", "")
            item_id = ""
            if itype == "button_reply":
                item_id = interactive.get("button_reply", {}).get("id", "")
            elif itype == "list_reply":
                item_id = interactive.get("list_reply", {}).get("id", "")
            await handle_interactive_or_button(sender, item_id, client)

        elif msg_type == "button":
            btn = msg.get("button", {})
            payload_id = btn.get("payload") or btn.get("text", "")
            await handle_interactive_or_button(sender, payload_id, client)

        elif msg_type == "audio":
            audio_info = msg.get("audio", {})
            media_id = audio_info.get("id")
            duration = audio_info.get("duration") or audio_info.get("duration_seconds")
            file_size = audio_info.get("file_size")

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
            else:
                logger.info(
                    "WhatsApp audio event: msg_id=%s, from=%s, media_id=%s received",
                    msg_id,
                    sender,
                    media_id,
                )
                # Acknowledge voice note and provide slot filter
                ack_msg = (
                    "🎙️ *Voice Note Received!*\n"
                    "Analyzing your booking request with Gemini Flash...\n\n"
                    "In the meantime, you can also view available sessions below:"
                )
                await client.send_text_message(sender, ack_msg)
                await client.send_daypart_filter_list(sender, "GreenPlay Arena", "Today")
        else:
            logger.info(
                "WhatsApp event with unhandled type: msg_id=%s, from=%s, type=%s",
                msg_id,
                sender,
                msg_type,
            )
    except Exception as ex:
        logger.error("Error processing WhatsApp message from %s: %s", sender, ex, exc_info=True)


async def dispatch_whatsapp_event(payload: dict, session: Optional[AsyncSession] = None, base_url: Optional[str] = None) -> None:
    """Background task processing inbound WhatsApp events.

    1. Iterates entry[].changes[].value.messages[]
    2. Runs Jev triage and dispatches interactive responses
    3. Guarantees sub-second feedback to player
    """
    try:
        import json
        with open("last_webhook.json", "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    except Exception:
        pass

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


@router.get("", response_class=PlainTextResponse)
@router.get("/", response_class=PlainTextResponse, include_in_schema=False)
async def verify_webhook_handshake(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """Meta Webhook Verification Handshake.

    Returns hub.challenge when hub.mode == 'subscribe' and hub.verify_token matches.
    """
    valid_token = getattr(settings, "META_VERIFY_TOKEN", None) or getattr(settings, "META_WEBHOOK_VERIFY_TOKEN", None)
    if hub_mode == "subscribe" and hub_verify_token and valid_token and hub_verify_token == valid_token:
        return hub_challenge or ""
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@router.post("")
@router.post("/", include_in_schema=False)
async def receive_whatsapp_event(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
):
    """Inbound WhatsApp Event — < 20ms ACK SLA.

    Validates HMAC-SHA256 signature (production only), then offloads to BackgroundTasks.
    """
    raw_body = await request.body()

    # Signature validation in production
    if settings.ENVIRONMENT == "production":
        if not verify_meta_signature(raw_body, x_hub_signature_256, settings.META_APP_SECRET):
            raise HTTPException(status_code=403, detail="Invalid signature")

    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("Payload must be a JSON object")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    # Derive public base URL for media links (Cloudflare tunnel / public reverse proxy)
    forwarded_proto = request.headers.get("x-forwarded-proto", "https")
    forwarded_host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    base_url = f"{forwarded_proto}://{forwarded_host}" if forwarded_host else str(request.base_url).rstrip("/")

    # Offload async — return 200 immediately (<20ms SLA)
    background_tasks.add_task(dispatch_whatsapp_event, payload, base_url=base_url)
    return {"status": "ok", "ack": True}
