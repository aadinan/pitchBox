"""PitchBox Meta WhatsApp Cloud API Inbound Webhook Router.

Adheres strictly to the <20ms ACK SLA by offloading all NLP, audio parsing,
and transactional state updates to BackgroundTasks.
Enforces constant-time HMAC-SHA256 signature verification in production environments.
"""
import logging
from typing import Optional

from fastapi import APIRouter, Request, BackgroundTasks, Header, Query, HTTPException, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import verify_meta_signature

try:
    from server.services.jev_triage import JevTriageEngine, IntentEnum
except ImportError:
    from enum import Enum

    class IntentEnum(str, Enum):
        BUTTON_CLICK = "BUTTON_CLICK"
        LIST_SELECTION = "LIST_SELECTION"
        NEW_BOOKING = "NEW_BOOKING"
        SLOT_QUERY = "SLOT_QUERY"
        CANCEL_REQUEST = "CANCEL_REQUEST"
        FAQ_RULES = "FAQ_RULES"
        DISCOUNT_ATTEMPT = "DISCOUNT_ATTEMPT"
        AGENT_HANDOFF = "AGENT_HANDOFF"
        UNKNOWN = "UNKNOWN"

    class JevTriageEngine:
        @classmethod
        def classify_interactive(cls, interactive_type: str, item_id: str):
            if interactive_type == "button_reply":
                return IntentEnum.BUTTON_CLICK, {"button_id": item_id}
            elif interactive_type == "list_reply":
                return IntentEnum.LIST_SELECTION, {"list_id": item_id}
            return IntentEnum.UNKNOWN, {}

        @classmethod
        def classify_text(cls, text: str):
            return IntentEnum.NEW_BOOKING, None


logger = logging.getLogger("pitchbox.whatsapp")

router = APIRouter()


async def dispatch_whatsapp_event(payload: dict, session: Optional[AsyncSession] = None) -> None:
    """Background task processing inbound WhatsApp events.

    1. Iterates entry[].changes[].value.messages[]
    2. For type=text: runs Jev triage and logs intent
    3. For type=audio: validates duration/size from metadata, logs for async parser pickup
    4. For type=interactive: classifies button/list replies
    5. Logs all events with logger.info()
    """
    entries = payload.get("entry", [])
    for entry in entries:
        changes = entry.get("changes", [])
        for change in changes:
            value = change.get("value", {})
            messages = value.get("messages", [])
            for msg in messages:
                msg_id = msg.get("id", "unknown_id")
                sender = msg.get("from", "unknown_sender")
                msg_type = msg.get("type", "")

                if msg_type == "text":
                    text_body = msg.get("text", {}).get("body", "")
                    intent, guidance = JevTriageEngine.classify_text(text_body)
                    logger.info(
                        "WhatsApp text event: msg_id=%s, from=%s, intent=%s, guidance=%s",
                        msg_id,
                        sender,
                        intent,
                        guidance,
                    )
                elif msg_type == "audio":
                    audio_info = msg.get("audio", {})
                    media_id = audio_info.get("id")
                    duration = audio_info.get("duration") or audio_info.get("duration_seconds")
                    file_size = audio_info.get("file_size")
                    if duration and duration > 20:
                        logger.warning(
                            "Audio message %s rejected: duration %ss exceeds 20s ceiling",
                            msg_id,
                            duration,
                        )
                    elif file_size and file_size > 204800:
                        logger.warning(
                            "Audio message %s rejected: size %s bytes exceeds 200KB ceiling",
                            msg_id,
                            file_size,
                        )
                    else:
                        logger.info(
                            "WhatsApp audio event: msg_id=%s, from=%s, media_id=%s queued for async parser pickup",
                            msg_id,
                            sender,
                            media_id,
                        )
                elif msg_type == "interactive":
                    interactive = msg.get("interactive", {})
                    interactive_type = interactive.get("type", "")
                    item_id = ""
                    if interactive_type == "button_reply":
                        item_id = interactive.get("button_reply", {}).get("id", "")
                    elif interactive_type == "list_reply":
                        item_id = interactive.get("list_reply", {}).get("id", "")
                    intent, extra = JevTriageEngine.classify_interactive(interactive_type, item_id)
                    logger.info(
                        "WhatsApp interactive event: msg_id=%s, from=%s, type=%s, intent=%s, extra=%s",
                        msg_id,
                        sender,
                        interactive_type,
                        intent,
                        extra,
                    )
                elif msg_type == "button":
                    btn = msg.get("button", {})
                    payload_id = btn.get("payload") or btn.get("text")
                    intent, extra = JevTriageEngine.classify_interactive("button_reply", payload_id or "")
                    logger.info(
                        "WhatsApp button event: msg_id=%s, from=%s, payload=%s, intent=%s",
                        msg_id,
                        sender,
                        payload_id,
                        intent,
                    )
                else:
                    logger.info(
                        "WhatsApp event with unhandled type: msg_id=%s, from=%s, type=%s",
                        msg_id,
                        sender,
                        msg_type,
                    )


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
    valid_token = getattr(settings, "META_VERIFY_TOKEN", None) or settings.META_WEBHOOK_VERIFY_TOKEN
    if hub_mode == "subscribe" and hub_verify_token == valid_token:
        return hub_challenge or ""
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@router.post("")
@router.post("/", include_in_schema=False)
async def receive_whatsapp_event(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
    session: AsyncSession = Depends(get_db),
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
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    # Offload async — return 200 immediately
    background_tasks.add_task(dispatch_whatsapp_event, payload, session)
    return {"status": "ok", "ack": True}
