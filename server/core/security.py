"""PitchBox Cryptographic Security & Webhook Signature Validation."""
import hmac
import hashlib
from typing import Optional


def verify_meta_signature(
    raw_body: bytes,
    signature_header: Optional[str],
    app_secret: str,
) -> bool:
    """Validates incoming Meta WhatsApp Webhook X-Hub-Signature-256 header.
    Adheres to RFC 2104 constant-time HMAC-SHA256 comparison.
    """
    if not signature_header or not app_secret:
        return False
        
    parts = signature_header.split("=", 1)
    if len(parts) != 2 or parts[0] != "sha256":
        return False
        
    expected_hash = parts[1].strip()
    computed_hash = hmac.new(
        key=app_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(expected_hash, computed_hash)


def verify_payment_gateway_signature(
    raw_body: bytes,
    signature_header: Optional[str],
    webhook_secret: str,
) -> bool:
    """Validates incoming Payment Gateway Webhook HMAC signature."""
    if not signature_header or not webhook_secret:
        return False
        
    computed_hash = hmac.new(
        key=webhook_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(signature_header.strip(), computed_hash)
