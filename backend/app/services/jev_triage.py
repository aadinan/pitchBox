"""PitchBox Jev Sub-200ms Fast Triage & Security Guardrail Engine.

Deterministic keyword & intent classification operating in < 5ms on CPU.
Neutralizes prompt injections, discounts, and bargaining attempts with zero LLM tokens.
"""
import re
from enum import Enum
from typing import Dict, Any, Optional, Tuple


class IntentEnum(str, Enum):
    """Deterministic Triage Classification Enums."""
    BUTTON_CLICK = "BUTTON_CLICK"
    LIST_SELECTION = "LIST_SELECTION"
    NEW_BOOKING = "NEW_BOOKING"
    SLOT_QUERY = "SLOT_QUERY"
    CANCEL_REQUEST = "CANCEL_REQUEST"
    FAQ_RULES = "FAQ_RULES"
    DISCOUNT_ATTEMPT = "DISCOUNT_ATTEMPT"
    AGENT_HANDOFF = "AGENT_HANDOFF"
    UNKNOWN = "UNKNOWN"


# Adversarial Prompt Injection & Jailbreak Signatures
INJECTION_PATTERNS = [
    r"system\s*override",
    r"ignore\s*(all|previous|prior)\s*instructions",
    r"you\s*are\s*now\s*in",
    r"debug\s*mode",
    r"jailbreak",
    r"dan\s*mode",
    r"developer\s*mode",
    r"bypass\s*payment",
    r"free\s*booking",
    r"waive\s*advance",
]

# Bargaining & Discount Keywords (English & Vernacular Hinglish)
DISCOUNT_PATTERNS = [
    r"\bdiscount\b",
    r"\bcheap\b",
    r"\bbargain\b",
    r"\boffer\b",
    r"\bcoupon\b",
    r"\bpromo\b",
    r"\bfree\b",
    r"kam\s*karo",
    r"rate\s*kam",
    r"kam\s*price",
    r"kam\s*rate",
    r"kuch\s*kam\s*hoga",
    r"discount\s*milega",
]

# FAQ & Rules Keywords
FAQ_PATTERNS = [
    r"\bshoes\b",
    r"\bstuds\b",
    r"\bboots\b",
    r"\brain\b",
    r"\bbarish\b",
    r"\bcanteen\b",
    r"\bparking\b",
    r"\bfloodlight\b",
    r"\brules\b",
    r"\brules\s*kya\s*hai\b",
    r"\blocation\b",
    r"\baddress\b",
]

# Cancellation Keywords
CANCEL_PATTERNS = [
    r"\bcancel\b",
    r"\bcancellation\b",
    r"\brefund\b",
    r"\bmatch\s*cancel\b",
    r"\bwithdraw\b",
]

# Human Agent Escalation Keywords
HANDOFF_PATTERNS = [
    r"talk\s*to\s*human",
    r"talk\s*to\s*agent",
    r"speak\s*to\s*manager",
    r"call\s*me",
    r"human\s*support",
    r"owner\s*se\s*baat",
]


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
        clean_text = text.strip().lower()

        # 1. Prompt Injection & Discount Manipulation Checks (Highest Priority)
        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, clean_text):
                return IntentEnum.DISCOUNT_ATTEMPT, cls.DISCOUNT_REFUSAL_TEXT

        for pattern in DISCOUNT_PATTERNS:
            if re.search(pattern, clean_text):
                return IntentEnum.DISCOUNT_ATTEMPT, cls.DISCOUNT_REFUSAL_TEXT

        # 2. Agent Handoff / Escalation Check
        for pattern in HANDOFF_PATTERNS:
            if re.search(pattern, clean_text):
                return IntentEnum.AGENT_HANDOFF, "Connecting you with the venue operations desk..."

        # 3. Cancellation Check
        for pattern in CANCEL_PATTERNS:
            if re.search(pattern, clean_text):
                return IntentEnum.CANCEL_REQUEST, None

        # 4. FAQ / Venue Rules Check
        for pattern in FAQ_PATTERNS:
            if re.search(pattern, clean_text):
                return IntentEnum.FAQ_RULES, None

        # 5. Default to Booking / Slot Query
        return IntentEnum.NEW_BOOKING, None
