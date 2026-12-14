"""PitchBox Meta WhatsApp Cloud API Client and Interactive UI Message Builder.

Strictly enforces Meta API payload limits:
- Interactive List: max 10 rows per section, 24-char title cap, 72-char desc cap.
- Interactive Button: max 3 buttons.
"""
import io
import logging
from typing import List, Dict, Any, Optional
import httpx

from backend.app.core.config import settings

logger = logging.getLogger("pitchbox.whatsapp_client")


class WhatsAppClient:
    """Meta WhatsApp Cloud API Client — Interactive UI Message Builder."""

    def __init__(self, token: str, phone_number_id: str):
        self.token = token
        self.phone_number_id = phone_number_id
        self._base_url = f"https://graph.facebook.com/v21.0/{phone_number_id}/messages"

    async def download_media(self, media_id: str) -> io.BytesIO:
        """Fetches media URL from Meta Graph API and downloads the binary payload into in-memory io.BytesIO."""
        async with httpx.AsyncClient(timeout=20.0) as client:
            meta_url = f"https://graph.facebook.com/v21.0/{media_id}"
            resp = await client.get(
                meta_url,
                headers={"Authorization": f"Bearer {self.token}"},
            )
            resp.raise_for_status()
            media_url = resp.json().get("url")
            if not media_url:
                raise ValueError(f"No download URL returned for media_id {media_id}")

            media_resp = await client.get(
                media_url,
                headers={"Authorization": f"Bearer {self.token}"},
            )
            media_resp.raise_for_status()
            buf = io.BytesIO(media_resp.content)
            buf.seek(0)
            return buf

    async def send_message(self, payload: dict) -> dict:
        """Sends a WhatsApp message payload via Meta Cloud API."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                self._base_url,
                json=payload,
                headers={"Authorization": f"Bearer {self.token}"},
            )
            if response.status_code >= 400:
                logger.error(
                    "Meta WhatsApp API error: status=%d, body=%s",
                    response.status_code,
                    response.text,
                )
            response.raise_for_status()
            return response.json()

    async def send_text_message(self, recipient_phone: str, text: str) -> dict:
        """Sends a simple plain-text message."""
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "text",
            "text": {"body": text},
        }
        return await self.send_message(payload)

    async def send_image_message(
        self,
        recipient_phone: str,
        image_url: str,
        caption: Optional[str] = None,
    ) -> dict:
        """Sends an 800x600 cinema-style schedule image or graphic with optional caption."""
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "image",
            "image": {
                "link": image_url,
            },
        }
        if caption:
            payload["image"]["caption"] = caption
        return await self.send_message(payload)

    async def send_slot_availability_list(
        self,
        recipient_phone: str,
        turf_name: str,
        target_date_str: str,
        open_slots: List[Dict[str, Any]],  # [{slot_id, time_label, rate_desc}]
        day_part: str = "prime",  # morning | afternoon | prime
        advance_per_hour: float = 100.0,
    ) -> dict:
        """Sends WhatsApp Interactive List Message with available slots.

        Meta cap: max 10 rows per section.
        Day-part labels: 🌅 Morning | ☀️ Afternoon | ⚡ Prime Evening
        """
        rows = [
            {
                "id": f"slot_{s['slot_id']}",
                "title": s["time_label"][:24],  # Meta 24-char max
                "description": s["rate_desc"][:72],  # Meta 72-char max
            }
            for s in open_slots[:10]  # Hard-cap at 10
        ]
        day_part_label_map = {
            "morning": "🌅 Morning",
            "afternoon": "☀️ Afternoon",
            "prime": "⚡ Prime Evening",
        }
        section_title = day_part_label_map.get(day_part.lower(), f"{day_part.capitalize()} Slots")
        adv_int = int(round(advance_per_hour))
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "header": {"type": "text", "text": f"⚽ {turf_name} — {target_date_str}"},
                "body": {"text": f"Select a kickoff slot to lock your pitch with ₹{adv_int}/hr advance:"},
                "action": {
                    "button": "View Open Slots",
                    "sections": [{"title": section_title, "rows": rows}],
                },
            },
        }
        return await self.send_message(payload)

    async def send_dual_payment_deck(
        self,
        recipient_phone: str,
        slot_id: str,
        turf_name: str,
        match_date_str: str,
        kickoff_time_str: str,
        hourly_rate: float,
        duration_hours: int = 1,
        advance_per_hour: float = 100.0,
    ) -> dict:
        """Sends 3-Button Dual-Payment Deck:
        [💳 Pay ₹{advance} Advance] [💰 Pay Full Fee] [🔄 Change/Cancel]
        """
        total_fee = int(hourly_rate * duration_hours)
        advance = int(round(advance_per_hour * duration_hours))
        balance = max(0, total_fee - advance)
        body = (
            f"⚽ *{turf_name}*\n"
            f"📅 {match_date_str} @ {kickoff_time_str} ({duration_hours}hr)\n\n"
            f"• Total: ₹{total_fee:,}\n"
            f"• Advance: *₹{advance:,}*\n"
            f"• Balance at Ground: *₹{balance:,}*"
        )
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body},
                "action": {
                    "buttons": [
                        {"type": "reply", "reply": {"id": f"pay_adv_{slot_id}", "title": f"💳 Pay ₹{advance} Advance"}},
                        {"type": "reply", "reply": {"id": f"pay_full_{slot_id}", "title": "💰 Pay Full Fee"}},
                        {"type": "reply", "reply": {"id": f"change_{slot_id}", "title": "🔄 Change / Cancel"}},
                    ]
                },
            },
        }
        return await self.send_message(payload)

    async def send_match_ticket(
        self,
        recipient_phone: str,
        booking_ref: str,
        turf_name: str,
        match_date_str: str,
        kickoff_time_str: str,
        total_fee: float,
        advance_paid: float,
        balance_due: float,
    ) -> dict:
        """Sends branded WhatsApp Match Ticket text message."""
        text = (
            f"🎟️ *MATCH PASS CONFIRMED* — {booking_ref}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"⚽ *Venue:* {turf_name}\n"
            f"📅 *Date:* {match_date_str} @ {kickoff_time_str}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"• Total Fee: ₹{int(total_fee):,}\n"
            f"• Advance Paid: *₹{int(advance_paid):,}*\n"
            f"• Balance Due at Ground: *₹{int(balance_due):,}*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💡 Arrive 10 mins early. Settle via Soundbox UPI at counter."
        )
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "text",
            "text": {"body": text},
        }
        return await self.send_message(payload)

    async def send_daypart_filter_list(
        self,
        recipient_phone: str,
        turf_name: str,
        target_date_str: str,
    ) -> dict:
        """Sends Day-Part 3-row filter list before showing available slots."""
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient_phone,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "header": {"type": "text", "text": "Filter Kickoff Hours"},
                "body": {"text": f"Select your preferred session for {turf_name} on {target_date_str}:"},
                "action": {
                    "button": "View Day-Parts",
                    "sections": [{
                        "title": "📅 Day-Part Filter",
                        "rows": [
                            {"id": "filter_morning", "title": "🌅 Morning", "description": "06:00 AM – 12:00 PM"},
                            {"id": "filter_afternoon", "title": "☀️ Afternoon", "description": "12:00 PM – 06:00 PM"},
                            {"id": "filter_prime", "title": "⚡ Prime Evening", "description": "06:00 PM – 03:00 AM"},
                        ],
                    }],
                },
            },
        }
        return await self.send_message(payload)


def get_whatsapp_client() -> WhatsAppClient:
    """Factory function returning a configured WhatsAppClient instance."""
    return WhatsAppClient(
        token=settings.META_WHATSAPP_TOKEN,
        phone_number_id=settings.META_PHONE_ID,
    )
