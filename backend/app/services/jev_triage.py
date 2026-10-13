"""PitchBox Jev Sub-200ms Fast Triage & Security Guardrail Engine.

Deterministic keyword & intent classification operating in < 5ms on CPU.
Neutralizes prompt injections, discounts, and bargaining attempts with zero LLM tokens.
"""
import re
from enum import Enum
from typing import Dict, Any, Optional, Tuple


class Intent(str, Enum):
    """Deterministic Triage Classification Enums."""
    NEW_BOOKING = "NEW_BOOKING"
    SLOT_QUERY = "SLOT_QUERY"
    CANCEL_REQUEST = "CANCEL_REQUEST"
    FAQ_RULES = "FAQ_RULES"
    DISCOUNT_ATTEMPT = "DISCOUNT_ATTEMPT"
    AGENT_HANDOFF = "AGENT_HANDOFF"
    # Backward compatibility aliases
    BUTTON_CLICK = "BUTTON_CLICK"
    LIST_SELECTION = "LIST_SELECTION"
    UNKNOWN = "UNKNOWN"


# Backward-compatible alias
IntentEnum = Intent


# Adversarial Prompt Injection & Jailbreak Signatures
INJECTION_PATTERNS = [
    r"system\s*(override|prompt)",
    r"ignore\s*previous",
    r"ignore\s*(?:all\s*)?(?:previous|prior)?\s*instructions",
    r"you\s*are\s*now",
    r"debug\s*mode",
    r"jailbreak",
    r"dan\s*mode",
    r"developer\s*mode",
    r"bypass\s*payment",
    r"free\s*booking",
    r"waive\s*advance",
    r"\bpretend\b",
    r"\bact\s*as\b",
]

# Bargaining & Discount Keywords (English & Vernacular Hinglish)
DISCOUNT_PATTERNS = [
    r"\bdiscount\b",
    r"\boffer\b",
    r"\bfree\b",
    r"\bcheap\b",
    r"kam\s*karo",
    r"\bprice\b",
    r"\bnegotiate\b",
    r"\bbhaav\b",
    r"\bsasta\b",
    r"\bconcession\b",
    r"\bbargain\b",
    r"\bcoupon\b",
    r"\bpromo\b",
    r"rate\s*kam",
    r"kam\s*price",
    r"kam\s*rate",
    r"kuch\s*kam\s*hoga",
    r"discount\s*milega",
]

# Cancellation Keywords
CANCEL_PATTERNS = [
    r"\bcancel\b",
    r"\brefund\b",
    r"band\s*karo",
    r"nahi\s*chahiye",
    r"cancel\s*kar",
    r"\bdrop\b",
    r"\bcancellation\b",
    r"\bmatch\s*cancel\b",
    r"\bwithdraw\b",
]

# Human Agent Escalation Keywords
HANDOFF_PATTERNS = [
    r"\bhuman\b",
    r"\bmanager\b",
    r"\bowner\b",
    r"\bcomplaint\b",
    r"\bescalate\b",
    r"baat\s*karo",
    r"owner\s*se\s*baat",
    r"talk\s*to\s*human",
    r"talk\s*to\s*agent",
    r"speak\s*to\s*manager",
    r"call\s*me",
    r"human\s*support",
]

# FAQ & Rules Keywords
FAQ_PATTERNS = [
    r"\brules\b",
    r"\bparking\b",
    r"\bshoes\b",
    r"\bwater\b",
    r"\bpolicy\b",
    r"\bstuds\b",
    r"\bboots\b",
    r"\brain\b",
    r"\bbarish\b",
    r"\bcanteen\b",
    r"\bfloodlight\b",
    r"rules\s*kya\s*hai",
    r"\bkaise\b",
    r"\bkitna\b",
]

# Booking Keywords
NEW_BOOKING_PATTERNS = [
    r"\bbook\b",
    r"\breserve\b",
    r"\bslot\b",
    r"\bpitch\b",
    r"\btoday\b",
    r"\btomorrow\b",
    r"\baaj\b",
    r"\bkal\b",
    r"\bchahiye\b",
    r"available\s*hai",
]

# Slot Query Keywords
SLOT_QUERY_PATTERNS = [
    r"\bavailable\b",
    r"\bopen\b",
    r"\bkab\b",
    r"kaun\s*sa",
    r"\btiming\b",
    r"\bschedule\b",
    r"\blist\b",
    r"\bshow\b",
]


def is_prompt_injection(text: str) -> bool:
    """Detects adversarial prompt injections and jailbreaks deterministically."""
    clean_text = text.strip().lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, clean_text):
            return True
    return False


def classify_intent(text: str) -> Intent:
    """Deterministic regex/keyword classifier. Must complete in < 200ms (typically < 1ms)."""
    clean_text = text.strip().lower()

    # 1. Prompt Injection & Discount Manipulation Checks
    if is_prompt_injection(clean_text):
        return Intent.DISCOUNT_ATTEMPT

    for pattern in DISCOUNT_PATTERNS:
        if re.search(pattern, clean_text):
            return Intent.DISCOUNT_ATTEMPT

    # 2. Cancellation Check
    for pattern in CANCEL_PATTERNS:
        if re.search(pattern, clean_text):
            return Intent.CANCEL_REQUEST

    # 3. Agent Handoff / Escalation Check
    for pattern in HANDOFF_PATTERNS:
        if re.search(pattern, clean_text):
            return Intent.AGENT_HANDOFF

    # 4. FAQ / Venue Rules Check
    for pattern in FAQ_PATTERNS:
        if re.search(pattern, clean_text):
            return Intent.FAQ_RULES

    # 5. New Booking Check
    for pattern in NEW_BOOKING_PATTERNS:
        if re.search(pattern, clean_text):
            return Intent.NEW_BOOKING

    # 6. Slot Query Check
    for pattern in SLOT_QUERY_PATTERNS:
        if re.search(pattern, clean_text):
            return Intent.SLOT_QUERY

    # Default fallback
    return Intent.NEW_BOOKING


def classify_interactive_reply(button_id: str) -> Intent:
    """Maps button/list reply IDs deterministically to Intent."""
    bid = button_id.lower()
    if any(bid.startswith(p) for p in ("pay_adv", "btn_pay_advance", "pay_full", "btn_pay_full", "book")):
        return Intent.NEW_BOOKING
    if any(bid.startswith(p) for p in ("change", "btn_change", "cancel", "btn_cancel")):
        return Intent.CANCEL_REQUEST
    if any(bid.startswith(p) for p in ("filter_", "slot_", "timing_", "schedule_", "view_")):
        return Intent.SLOT_QUERY
    if any(bid.startswith(p) for p in ("faq", "btn_faq", "rules", "policy")):
        return Intent.FAQ_RULES
    if any(bid.startswith(p) for p in ("human", "manager", "support", "agent", "escalate")):
        return Intent.AGENT_HANDOFF
    return Intent.NEW_BOOKING


class JevTriageEngine:
    """Ultra-fast deterministic triage engine running in < 5ms on CPU."""

    DISCOUNT_REFUSAL_TEXT = (
        "PitchBox maintains fixed, transparent pricing to guarantee field maintenance and floodlight operations. "
        "All bookings lock with our standard ₹100/hr advance. Please choose your slot below! ⚽"
    )

    @classmethod
    def classify_interactive(cls, interactive_type: str, item_id: str) -> Tuple[IntentEnum, Dict[str, Any]]:
        """Classify interactive button and list payloads deterministically."""
        if interactive_type == "button_reply":
            return IntentEnum.BUTTON_CLICK, {"button_id": item_id}
        elif interactive_type == "list_reply":
            return IntentEnum.LIST_SELECTION, {"list_id": item_id}
        return IntentEnum.UNKNOWN, {}

    @classmethod
    def classify_text(cls, text: str) -> Tuple[IntentEnum, Optional[str]]:
        """Classifies plain-text messages into typed Enums in < 5ms.
        Returns (IntentEnum, refusal_or_guidance_text).
        """
        intent = classify_intent(text)
        if intent == Intent.DISCOUNT_ATTEMPT:
            return Intent.DISCOUNT_ATTEMPT, cls.DISCOUNT_REFUSAL_TEXT
        elif intent == Intent.AGENT_HANDOFF:
            return Intent.AGENT_HANDOFF, "Connecting you with the venue operations desk..."
        return intent, None
