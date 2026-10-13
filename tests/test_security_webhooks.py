"""Tests for cryptographic security and webhook signature verification."""
import hmac
import hashlib
import pytest
from server.core.security import verify_meta_signature, verify_payment_gateway_signature


def test_meta_signature_valid():
    """Verifies that authentic Meta X-Hub-Signature-256 header evaluates to True."""
    raw_body = b'{"object":"whatsapp_business_account","entry":[]}'
    secret = "production_super_secret_key_123"
    
    computed_digest = hmac.new(
        key=secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()
    
    header = f"sha256={computed_digest}"
    assert verify_meta_signature(raw_body, header, secret) is True


def test_meta_signature_tampered_payload():
    """Verifies that tampered payloads fail verification."""
    original_body = b'{"object":"whatsapp_business_account"}'
    tampered_body = b'{"object":"whatsapp_business_account","injected":"true"}'
    secret = "production_super_secret_key_123"
    
    computed_digest = hmac.new(
        key=secret.encode("utf-8"),
        msg=original_body,
        digestmod=hashlib.sha256,
    ).hexdigest()
    
    header = f"sha256={computed_digest}"
    assert verify_meta_signature(tampered_body, header, secret) is False


def test_meta_signature_invalid_format():
    """Verifies that missing prefix or empty headers fail gracefully."""
    raw_body = b'{"test":"data"}'
    secret = "secret"
    
    assert verify_meta_signature(raw_body, None, secret) is False
    assert verify_meta_signature(raw_body, "", secret) is False
    assert verify_meta_signature(raw_body, "md5=12345", secret) is False
    assert verify_meta_signature(raw_body, "malformed_header_without_equals", secret) is False


def test_payment_gateway_signature_valid():
    """Verifies payment gateway webhook signature verification."""
    raw_body = b'{"event":"payment.captured","payload":{"payment":{"entity":{"id":"pay_123"}}}}'
    secret = "pg_webhook_secret_xyz"
    
    computed_digest = hmac.new(
        key=secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()
    
    assert verify_payment_gateway_signature(raw_body, computed_digest, secret) is True
    assert verify_payment_gateway_signature(raw_body, "wrong_hash", secret) is False
    assert verify_payment_gateway_signature(raw_body, None, secret) is False
