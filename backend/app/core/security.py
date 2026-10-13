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
