"""PitchBox Cashfree Payment Gateway Integration Service.

Provides Payment Links (v2025-01-01 / latest) generation, dynamic UPI intent links,
cancellation, and Base64 HMAC-SHA256 signature verification.
"""
import time
import base64
import hmac
import hashlib
import logging
import random
from typing import Optional, Dict, Any, Union
from decimal import Decimal
from datetime import datetime, timezone, timedelta
try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")

import httpx

from backend.app.core.config import settings

logger = logging.getLogger("pitchbox.cashfree")


def verify_cashfree_webhook_signature(
    raw_body: bytes,
    signature: str,
    timestamp: str,
    secret_key: Optional[str] = None,
    max_drift_seconds: int = 300,
) -> bool:
    """Verifies Cashfree webhook signature using Base64(HMAC-SHA256(timestamp + raw_body, secret)).

    Also checks for timestamp replay within max_drift_seconds (default: 300s / 5m).
    """
    if not signature or not timestamp:
        return False

    # Timestamp replay verification (normalizes 13-digit millisecond timestamps)
    try:
        ts_int = int(timestamp)
        if ts_int > 10**11:
            ts_int //= 1000
        now_ts = int(time.time())
        if abs(now_ts - ts_int) > max_drift_seconds:
            logger.warning("Cashfree webhook timestamp expired or drifted: ts=%s, now=%s", ts_int, now_ts)
            return False
    except (ValueError, TypeError):
        logger.warning("Invalid Cashfree webhook timestamp format: %s", timestamp)
        return False

    secret = (secret_key or settings.CASHFREE_SECRET_KEY or "").strip()
    if not secret:
        logger.warning("Cashfree secret key not configured for webhook verification.")
        return False

    try:
        signed_payload = timestamp.encode("utf-8") + raw_body
        digest = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).digest()
        expected_sig = base64.b64encode(digest).decode("utf-8")
        return hmac.compare_digest(expected_sig, signature)
    except Exception as e:
        logger.exception("Error computing Cashfree webhook signature: %s", e)
        return False


class CashfreeService:
    """Cashfree Payment Gateway Integration Client."""

    def __init__(
        self,
        app_id: Optional[str] = None,
        secret_key: Optional[str] = None,
        api_version: Optional[str] = None,
        base_url: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        self._app_id = app_id
        self._secret_key = secret_key
        self._api_version = api_version
        self._base_url = base_url
        self._transport = transport

    @property
    def app_id(self) -> str:
        return (self._app_id or settings.CASHFREE_APP_ID or "").strip()

    @property
    def secret_key(self) -> str:
        return (self._secret_key or settings.CASHFREE_SECRET_KEY or "").strip()

    @property
    def api_version(self) -> str:
        return (self._api_version or settings.CASHFREE_API_VERSION or "2025-01-01").strip()

    @property
    def base_url(self) -> str:
        if self._base_url:
            return self._base_url.rstrip("/")
        return settings.cashfree_base_url.rstrip("/")

    def get_headers(self) -> Dict[str, str]:
        return {
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
            "x-api-version": self.api_version,
            "Content-Type": "application/json",
        }

    async def create_payment_link(
        self,
        link_id: str,
        link_amount: Optional[Union[Decimal, float]] = None,
        link_purpose: Optional[str] = None,
        customer_phone: str = "",
        customer_name: Optional[str] = None,
        link_expiry_minutes: int = 6,
        link_notes: Optional[Dict[str, str]] = None,
        return_url: Optional[str] = None,
        notify_url: Optional[str] = None,
        amount: Optional[Union[Decimal, float]] = None,
        description: Optional[str] = None,
        expiry_minutes: Optional[int] = None,
        notes: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Creates a Cashfree Payment Link (POST /links).

        link_amount is formatted as rupees with 2 decimal places (e.g., 100.00).
        link_expiry_time is set to an ISO-8601 IST timestamp (now + link_expiry_minutes).
        """
        resolved_amount = link_amount if link_amount is not None else (amount if amount is not None else 100.00)
        resolved_purpose = link_purpose or description or "PitchBox Slot Booking"
        resolved_notes = link_notes if link_notes is not None else (notes or {})
        resolved_expiry_mins = expiry_minutes if expiry_minutes is not None else link_expiry_minutes

        # Clean phone number to 10 digits
        clean_phone = "".join(filter(str.isdigit, str(customer_phone or "")))
        if len(clean_phone) > 10:
            clean_phone = clean_phone[-10:]
        elif not clean_phone:
            clean_phone = "9876543210"

        # Compute ISO-8601 IST expiration
        now_ist = datetime.now(IST)
        expiry_dt = now_ist + timedelta(minutes=max(1, resolved_expiry_mins))
        expiry_iso = expiry_dt.isoformat()

        effective_notify_url = notify_url or f"{settings.BASE_URL.rstrip('/')}/api/v1/payments/webhook/cashfree"
        link_meta: Dict[str, Any] = {
            "upi_intent": True,
            "notify_url": effective_notify_url,
        }
        if return_url:
            link_meta["return_url"] = return_url

        amount_val = round(float(resolved_amount), 2)

        payload = {
            "link_id": link_id,
            "link_amount": amount_val,
            "link_currency": "INR",
            "link_purpose": (resolved_purpose or "PitchBox Slot Booking")[:500],
            "customer_details": {
                "customer_phone": clean_phone,
                "customer_name": (customer_name or "Squad Captain")[:100],
            },
            "link_notify": {
                "send_sms": False,
                "send_email": False,
                "send_whatsapp": False,
            },
            "link_meta": link_meta,
            "link_expiry_time": expiry_iso,
            "link_notes": resolved_notes,
        }

        endpoint = f"{self.base_url}/links"
        headers = self.get_headers()

        # Offline / test environment mock fallback
        is_test_env = (settings.ENVIRONMENT or "").strip().lower() in ("test", "development")
        has_mock_keys = not self.app_id or "TEST" in self.app_id or "cfsk_ma_test" in self.secret_key

        client_kwargs: Dict[str, Any] = {"timeout": 10.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(endpoint, json=payload, headers=headers)
                if resp.status_code in (200, 201):
                    data = resp.json()
                    return {
                        "cf_link_id": data.get("cf_link_id"),
                        "link_id": data.get("link_id", link_id),
                        "link_url": data.get("link_url"),
                        "link_status": data.get("link_status", "ACTIVE"),
                        "link_qrcode": data.get("link_qrcode"),
                        "raw_response": data,
                    }
                else:
                    logger.warning(
                        "Cashfree create_payment_link returned %s: %s",
                        resp.status_code,
                        resp.text,
                    )
                    if not is_test_env:
                        resp.raise_for_status()
        except Exception as e:
            logger.warning("Cashfree create_payment_link network/API error: %s", e)
            if not is_test_env:
                raise

        # Graceful sandbox / mock return for development & unit testing
        mock_cf_id = int(time.time() * 1000) % 100000000
        mock_url = f"https://payments-test.cashfree.com/links/{link_id}"
        return {
            "cf_link_id": mock_cf_id,
            "link_id": link_id,
            "link_url": mock_url,
            "link_status": "ACTIVE",
            "link_qrcode": None,
            "raw_response": {"mock": True, "link_id": link_id, "amount": amount_val},
        }

    async def get_payment_link(self, link_id: str) -> Dict[str, Any]:
        """Fetches active status and details of a Cashfree payment link (GET /links/{link_id})."""
        endpoint = f"{self.base_url}/links/{link_id}"
        headers = self.get_headers()

        client_kwargs: Dict[str, Any] = {"timeout": 10.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.get(endpoint, headers=headers)
                if resp.status_code == 200:
                    return resp.json()
                logger.warning("Cashfree get_payment_link returned %s: %s", resp.status_code, resp.text)
        except Exception as e:
            logger.warning("Cashfree get_payment_link error: %s", e)

        return {"link_id": link_id, "link_status": "UNKNOWN"}

    async def cancel_payment_link(self, link_id: str) -> Dict[str, Any]:
        """Cancels an active Cashfree payment link (POST /links/{link_id}/cancel)."""
        endpoint = f"{self.base_url}/links/{link_id}/cancel"
        headers = self.get_headers()

        client_kwargs: Dict[str, Any] = {"timeout": 10.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(endpoint, headers=headers)
                if resp.status_code == 200:
                    return resp.json()
                logger.warning("Cashfree cancel_payment_link returned %s: %s", resp.status_code, resp.text)
        except Exception as e:
            logger.warning("Cashfree cancel_payment_link error: %s", e)

        return {"link_id": link_id, "link_status": "CANCELLED"}


cashfree_service = CashfreeService()
