"""PitchBox Cryptographic Security & Webhook Signature Validation.
Adheres to RFC 2104 constant-time HMAC-SHA256 comparison.
"""
import hmac
import hashlib
from typing import Optional


def verify_meta_signature(
    raw_body: bytes,
    signature_header: Optional[str],
    app_secret: str,
) -> bool:
    """
    Validates incoming Meta WhatsApp Webhook X-Hub-Signature-256 header.
    
    Args:
        raw_body: The raw, unmodified request body bytes.
        signature_header: The value of X-Hub-Signature-256 header (e.g. 'sha256=abc123...')
        app_secret: The META_APP_SECRET from settings.
    
    Returns:
        True if signature is valid, False otherwise.
    
    Security:
        Uses hmac.compare_digest() for constant-time comparison to prevent
        timing side-channel attacks.
    """
    if not signature_header or not app_secret:
        return False
    
    parts = signature_header.split("=", 1)
    if len(parts) != 2 or parts[0] != "sha256":
        return False
    
    expected_hash = parts[1].strip()
    if not expected_hash:
        return False

    computed_hash = hmac.new(
        key=app_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(expected_hash, computed_hash)


def verify_payment_signature(
    raw_body: bytes,
    signature_header: Optional[str],
    webhook_secret: str,
) -> bool:
    """Validates Payment Gateway Webhook HMAC-SHA256 signature."""
    if not signature_header or not webhook_secret:
        return False
    
    sig = signature_header.strip()
    if sig.startswith("sha256="):
        sig = sig.split("=", 1)[1].strip()
        
    if not sig:
        return False

    computed_hash = hmac.new(
        key=webhook_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(sig, computed_hash)


# Alias for backward-compatibility if referenced
verify_payment_gateway_signature = verify_payment_signature


def generate_match_pass_signature(booking_ref: str, secret: str) -> str:
    """Generates a deterministic HMAC-SHA256 signature for a match-pass URL."""
    clean_ref = (booking_ref or "").strip().lstrip("#").upper()
    return hmac.new(
        key=secret.encode("utf-8"),
        msg=f"match-pass:{clean_ref}".encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()


def verify_match_pass_signature(
    booking_ref: str,
    signature: Optional[str],
    secret: str,
) -> bool:
    """Validates a match-pass URL ?sig= query parameter using constant-time comparison."""
    if not booking_ref or not signature or not secret:
        return False
    expected = generate_match_pass_signature(booking_ref, secret)
    return hmac.compare_digest(signature.strip().lower(), expected.lower())


def mask_phone_number(phone: Optional[str]) -> str:
    """Masks a phone number leaving only the last 4 digits visible (e.g. '+91 ******3210')."""
    if not phone:
        return "+91 ******0000"
    digits = "".join(c for c in str(phone) if c.isdigit())
    if len(digits) < 4:
        return "******"
    last4 = digits[-4:]
    if len(digits) == 12 and digits.startswith("91"):
        return f"+91 ******{last4}"
    if len(digits) == 10:
        return f"+91 ******{last4}"
    if len(digits) > 10:
        cc = digits[:-10]
        return f"+{cc} ******{last4}"
    return f"******{last4}"

