"""PitchBox Meta WhatsApp Cloud API Interactive Deck & Message Builders.
Enforces strict 3-button limits, 10-item list caps, and itemized ticket slips.
"""
from typing import Dict, Any, List
import uuid


def build_dual_payment_deck(
    recipient_phone: str,
    slot_id: str | uuid.UUID,
    turf_name: str,
    pitch_name: str,
    match_date_str: str,
    kickoff_time_str: str,
    hourly_rate: float,
    duration_hours: int = 1,
) -> Dict[str, Any]:
    """Builds the canonical 3-Button Dual-Payment & Smart Pivot Deck.
    Buttons:
    1. [💳 Pay ₹100 Advance] (or dynamic ₹200 for 2-hr)
    2. [💰 Pay Full Fee] (0% MDR direct to owner QR)
    3. [🔄 Change / Cancel] (Smart Pivot Prompt)
    """
    total_fee = int(hourly_rate * duration_hours)
    advance_fee = 100 * duration_hours
    balance_due = total_fee - advance_fee

    body_text = (
        f"⚽ *{turf_name.upper()} — {pitch_name}*\n"
        f"📅 *{match_date_str} • {kickoff_time_str} ({duration_hours}-Hour)*\n\n"
        f"• Total Ground Fee: ₹{total_fee:,}\n"
        f"• Advance Online: *₹{advance_fee:,}*\n"
        f"• Balance at Turf: *₹{balance_due:,}* (Soundbox UPI / Cash)\n\n"
        f"Choose payment mode to lock your pitch:"
    )

    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient_phone,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body_text},
            "action": {
                "buttons": [
                    {
                        "type": "reply",
                        "reply": {
                            "id": f"btn_pay_adv_{slot_id}",
                            "title": f"💳 Pay ₹{advance_fee} Advance",
                        },
                    },
                    {
                        "type": "reply",
                        "reply": {
                            "id": f"btn_pay_full_{slot_id}",
                            "title": "💰 Pay Full Fee",
                        },
                    },
                    {
                        "type": "reply",
                        "reply": {
                            "id": f"btn_change_cancel_{slot_id}",
                            "title": "🔄 Change / Cancel",
                        },
                    },
                ]
            },
        },
    }


def build_smart_pivot_prompt(
    recipient_phone: str,
    slot_id: str | uuid.UUID,
) -> Dict[str, Any]:
    """Secondary 2-button prompt when customer taps [🔄 Change / Cancel]."""
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient_phone,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {
                "text": "Need to adjust your reservation? You can choose a new time or release the hold below:"
            },
            "action": {
                "buttons": [
                    {
                        "type": "reply",
                        "reply": {
                            "id": f"btn_pick_new_{slot_id}",
                            "title": "📅 Pick New Time",
                        },
                    },
                    {
                        "type": "reply",
                        "reply": {
                            "id": f"btn_release_hold_{slot_id}",
                            "title": "❌ Cancel Hold",
                        },
                    },
                ]
            },
        },
    }


def build_daypart_filter_list(
    recipient_phone: str,
    turf_name: str,
    target_date_str: str,
) -> Dict[str, Any]:
    """Day-Part 3-Row Interactive List Menu (Meta 10-Item Cap Compliant)."""
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient_phone,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "header": {"type": "text", "text": "Filter Kickoff Hours"},
            "body": {
                "text": f"Select your preferred day-part for {turf_name} on {target_date_str}:"
            },
            "action": {
                "button": "View Day-Parts",
                "sections": [
                    {
                        "title": "📅 Day-Part Filtering",
                        "rows": [
                            {
                                "id": "filter_morning",
                                "title": "🌅 Morning Hours",
                                "description": "06:00 AM – 12:00 PM (Standard Rate)",
                            },
                            {
                                "id": "filter_afternoon",
                                "title": "☀️ Afternoon Hours",
                                "description": "12:00 PM – 06:00 PM (Standard Rate)",
                            },
                            {
                                "id": "filter_prime",
                                "title": "⚡ Prime Evening",
                                "description": "06:00 PM – 03:00 AM (Prime Rate)",
                            },
                        ],
                    }
                ],
            },
        },
    }


def build_filtered_slots_list(
    recipient_phone: str,
    daypart_title: str,
    open_slots: List[Dict[str, Any]],  # list of {slot_id, title, description}
) -> Dict[str, Any]:
    """Displays strictly vacant slots for the chosen daypart (4–8 items, < 10 rows)."""
    rows = []
    for s in open_slots[:10]:
        rows.append({
            "id": f"slot_select_{s['slot_id']}",
            "title": s["time_label"][:24],  # Meta max 24 chars title
            "description": s["rate_desc"][:72],  # Meta max 72 chars desc
        })

    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient_phone,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "header": {"type": "text", "text": daypart_title},
            "body": {"text": "Select an open kickoff slot to lock in 5 minutes:"},
            "action": {
                "button": "Select Slot",
                "sections": [{"title": "Open Match Slots", "rows": rows}],
            },
        },
    }


def build_match_ticket_slip(
    booking_ref: str,
    turf_name: str,
    pitch_name: str,
    match_date_str: str,
    kickoff_time_str: str,
    total_fee: float,
    advance_paid: float,
    balance_due: float,
    google_maps_url: str = "https://maps.google.com",
) -> str:
    """Generates the branded WhatsApp Match Ticket Slip."""
    return (
        f"🎟️ *MATCH PASS CONFIRMED* — {booking_ref}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"⚽ *Venue:* {turf_name}\n"
        f"🏟️ *Pitch:* {pitch_name}\n"
        f"📅 *Date & Time:* {match_date_str} @ {kickoff_time_str}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"• Total Ground Fee: ₹{int(total_fee):,}\n"
        f"• Advance Paid: *₹{int(advance_paid):,}* (Token Locked)\n"
        f"• Balance Due at Ground: *₹{int(balance_due):,}*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📍 *Venue Map:* {google_maps_url}\n"
        f"💡 *Ground Tip:* Please arrive 10 minutes early and settle balance via Soundbox UPI at the counter."
    )
