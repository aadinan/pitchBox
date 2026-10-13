"""PitchBox Meta WhatsApp Cloud API Inbound Webhook Router.
Features < 20ms HTTP 200 ACK SLA, HMAC-SHA256 verification, and asynchronous triage offload.
"""
import logging
from typing import Optional, Dict, Any
from fastapi import APIRouter, Request, Header, HTTPException, Query, BackgroundTasks, Response
from fastapi.responses import PlainTextResponse

from server.core.config import settings
from server.core.security import verify_meta_signature
from server.services.jev_triage import JevTriageEngine, IntentEnum

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhook/whatsapp", tags=["WhatsApp Webhook"])


@router.get("", response_class=PlainTextResponse)
async def verify_webhook_handshake(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """Meta Webhook Handshake Verification.
    Returns hub.challenge when hub.verify_token matches configured secret.
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.META_WEBHOOK_VERIFY_TOKEN:
        logger.info("Meta Webhook verification handshake successful.")
        return hub_challenge or ""
        
    logger.warning("Meta Webhook verification failed. Token mismatch.")
    raise HTTPException(status_code=403, detail="Verification token mismatch")


async def handle_inbound_payload(payload: Dict[str, Any]):
    """Asynchronous worker that triages and processes inbound WhatsApp payloads."""
    try:
        entries = payload.get("entry", [])
        for entry in entries:
            for change in entry.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])
                
                for msg in messages:
                    sender = msg.get("from")
                    msg_type = msg.get("type")
                    
                    if msg_type == "interactive":
                        interactive = msg.get("interactive", {})
                        i_type = interactive.get("type")
                        if i_type == "button_reply":
                            item_id = interactive.get("button_reply", {}).get("id")
                            intent, meta = JevTriageEngine.classify_interactive(i_type, item_id)
                            logger.info("Interactive button click: %s -> %s", item_id, intent)
                        elif i_type == "list_reply":
                            item_id = interactive.get("list_reply", {}).get("id")
                            intent, meta = JevTriageEngine.classify_interactive(i_type, item_id)
                            logger.info("Interactive list selection: %s -> %s", item_id, intent)
                            
                    elif msg_type == "text":
                        text_body = msg.get("text", {}).get("body", "")
                        intent, refusal = JevTriageEngine.classify_text(text_body)
                        logger.info("Text message from %s: '%s' -> %s", sender, text_body, intent)
                        
                    elif msg_type == "audio":
                        audio_info = msg.get("audio", {})
                        logger.info("Received audio note from %s (id: %s)", sender, audio_info.get("id"))
                        
    except Exception as e:
        logger.error("Error processing inbound WhatsApp event: %s", e, exc_info=True)


@router.post("")
async def receive_inbound_event(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
):
    """Inbound Webhook Event Ingestion.
    Validates HMAC SHA-256 signature and offloads event asynchronously (<20ms ACK SLA).
    """
    raw_body = await request.body()
    
    # 1. Cryptographic Authentication
    if settings.ENVIRONMENT == "production":
        if not verify_meta_signature(raw_body, x_hub_signature_256, settings.META_APP_SECRET):
            logger.warning("Rejected invalid Meta webhook signature: %s", x_hub_signature_256)
            raise HTTPException(status_code=403, detail="Invalid signature")
            
    # 2. Parse JSON Payload
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
        
    # 3. Asynchronously offload execution to preserve <20ms response SLA
    background_tasks.add_task(handle_inbound_payload, payload)
    
    return {"status": "ok", "ack": True}
