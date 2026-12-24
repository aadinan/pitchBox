"""Cashfree Payment Gateway Integration Service for PitchBox.

Creates dynamic Cashfree Payment Links (via PG API v2025-01-01 / 2026-01-01) with
UPI-first checkout, enforces Demo Sandbox vs Live Easy Split isolation, and
provides raw-body HMAC-SHA256 webhook signature verification.
"""
import base64
import hashlib
import hmac
import logging
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Union

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")

import httpx

from backend.app.core.config import settings

logger = logging.getLogger("pitchbox.cashfree")

CASHFREE_SANDBOX_BASE_URL = "https://sandbox.cashfree.com/pg"
CASHFREE_LIVE_BASE_URL = "https://api.cashfree.com/pg"


def get_cashfree_webhook_secret(is_demo: Optional[bool] = None) -> str:
    """Resolves the Cashfree HMAC webhook secret for Sandbox (is_demo=True) or Live (is_demo=False)."""
    if is_demo is True:
        return (
            getattr(settings, "CASHFREE_SANDBOX_SECRET_KEY", None)
            or getattr(settings, "CASHFREE_SECRET_KEY", None)
            or ""
        ).strip()
    if is_demo is False:
        return (
            getattr(settings, "CASHFREE_LIVE_SECRET_KEY", None)
            or getattr(settings, "CASHFREE_SECRET_KEY", None)
            or ""
        ).strip()
    return (getattr(settings, "CASHFREE_SECRET_KEY", None) or "").strip()


def verify_cashfree_webhook_signature(
    raw_body: bytes,
    signature: str,
    timestamp: str,
    secret_key: Optional[str] = None,
    max_drift_seconds: int = 300,
    is_demo: Optional[bool] = None,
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

    secret = (secret_key or get_cashfree_webhook_secret(is_demo=is_demo) or "").strip()
    if not secret:
        logger.warning("Cashfree secret key not configured for webhook verification (is_demo=%s).", is_demo)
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
    """Cashfree Payment Gateway Integration Client with Sandbox/Live isolation & Easy Split."""

    def __init__(
        self,
        app_id: Optional[str] = None,
        secret_key: Optional[str] = None,
        api_version: Optional[str] = None,
        base_url: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        is_demo: Optional[bool] = None,
    ):
        self._app_id = app_id
        self._secret_key = secret_key
        self._api_version = api_version
        self._base_url = base_url
        self._transport = transport
        self._is_demo = is_demo

    def _resolve_config(self, is_demo: Optional[bool] = None) -> Dict[str, Any]:
        """Resolves base_url, credentials, and environment label honoring constructor overrides."""
        effective_is_demo = is_demo if is_demo is not None else self._is_demo

        if effective_is_demo is True:
            resolved_base_url = (self._base_url or CASHFREE_SANDBOX_BASE_URL).rstrip("/")
            resolved_app_id = (
                self._app_id
                or getattr(settings, "CASHFREE_SANDBOX_APP_ID", None)
                or getattr(settings, "CASHFREE_APP_ID", None)
                or ""
            ).strip()
            resolved_secret_key = (
                self._secret_key
                or getattr(settings, "CASHFREE_SANDBOX_SECRET_KEY", None)
                or getattr(settings, "CASHFREE_SECRET_KEY", None)
                or ""
            ).strip()
            env_label = "SANDBOX"
        elif effective_is_demo is False:
            resolved_base_url = (self._base_url or CASHFREE_LIVE_BASE_URL).rstrip("/")
            resolved_app_id = (
                self._app_id
                or getattr(settings, "CASHFREE_LIVE_APP_ID", None)
                or getattr(settings, "CASHFREE_APP_ID", None)
                or ""
            ).strip()
            resolved_secret_key = (
                self._secret_key
                or getattr(settings, "CASHFREE_LIVE_SECRET_KEY", None)
                or getattr(settings, "CASHFREE_SECRET_KEY", None)
                or ""
            ).strip()
            env_label = "LIVE"
        else:
            resolved_base_url = (self._base_url or settings.cashfree_base_url).rstrip("/")
            inferred_demo = "sandbox" in resolved_base_url.lower()
            effective_is_demo = inferred_demo
            resolved_app_id = (
                self._app_id
                or getattr(settings, "CASHFREE_APP_ID", None)
                or ""
            ).strip()
            resolved_secret_key = (
                self._secret_key
                or getattr(settings, "CASHFREE_SECRET_KEY", None)
                or ""
            ).strip()
            env_label = "SANDBOX" if inferred_demo else "LIVE"

        return {
            "is_demo": effective_is_demo,
            "environment": env_label,
            "base_url": resolved_base_url,
            "app_id": resolved_app_id,
            "secret_key": resolved_secret_key,
        }

    @property
    def app_id(self) -> str:
        return self._resolve_config(self._is_demo)["app_id"]

    @property
    def secret_key(self) -> str:
        return self._resolve_config(self._is_demo)["secret_key"]

    @property
    def api_version(self) -> str:
        return (self._api_version or settings.CASHFREE_API_VERSION or "2026-01-01").strip()

    @property
    def base_url(self) -> str:
        return self._resolve_config(self._is_demo)["base_url"]

    def get_headers(self, is_demo: Optional[bool] = None) -> Dict[str, str]:
        cfg = self._resolve_config(is_demo)
        return {
            "x-client-id": cfg["app_id"],
            "x-client-secret": cfg["secret_key"],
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
        is_demo: Optional[bool] = None,
        vendor_id: Optional[str] = None,
        owner_share_inr: Optional[Union[Decimal, float]] = None,
        order_splits: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Creates a Cashfree Payment Link (POST /links).

        link_amount is formatted as rupees with 2 decimal places (e.g., 100.00).
        link_expiry_time is set to an ISO-8601 IST timestamp (now + link_expiry_minutes).
        Routes to Sandbox when is_demo=True and Live when is_demo=False.
        Attaches Easy Split order_splits only when is_demo is False.
        """
        cfg = self._resolve_config(is_demo)
        effective_is_demo: bool = cfg["is_demo"]
        env_label: str = cfg["environment"]

        resolved_amount = link_amount if link_amount is not None else (amount if amount is not None else 100.00)
        resolved_purpose = link_purpose or description or "BoxMyPitch Slot Booking"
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

        payload: Dict[str, Any] = {
            "link_id": link_id,
            "link_amount": amount_val,
            "link_currency": "INR",
            "link_purpose": (resolved_purpose or "BoxMyPitch Slot Booking")[:500],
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

        # Easy Split: ONLY attach order_splits when is_demo is explicitly False (Live)
        resolved_order_splits: Optional[List[Dict[str, Any]]] = None
        if effective_is_demo is False:
            if order_splits:
                resolved_order_splits = list(order_splits)
            elif vendor_id and str(vendor_id).strip() and owner_share_inr is not None:
                resolved_order_splits = [
                    {
                        "vendor_id": str(vendor_id).strip(),
                        "amount": round(float(owner_share_inr), 2),
                    }
                ]
            if resolved_order_splits:
                payload["order_splits"] = resolved_order_splits

        endpoint = f"{cfg['base_url']}/links"
        headers = {
            "x-client-id": cfg["app_id"],
            "x-client-secret": cfg["secret_key"],
            "x-api-version": self.api_version,
            "Content-Type": "application/json",
        }

        # Offline / test environment mock fallback
        is_test_env = (settings.ENVIRONMENT or "").strip().lower() in ("test", "development")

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
                        "environment": env_label,
                        "order_splits": resolved_order_splits,
                        "raw_response": data,
                    }
                else:
                    logger.warning(
                        "Cashfree create_payment_link (%s) returned %s: %s",
                        env_label,
                        resp.status_code,
                        resp.text,
                    )
                    if not is_test_env:
                        resp.raise_for_status()
        except Exception as e:
            logger.warning("Cashfree create_payment_link (%s) network/API error: %s", env_label, e)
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
            "environment": env_label,
            "order_splits": resolved_order_splits,
            "raw_response": {"mock": True, "link_id": link_id, "amount": amount_val},
        }

    async def get_payment_link(self, link_id: str, is_demo: Optional[bool] = None) -> Dict[str, Any]:
        """Fetches active status and details of a Cashfree payment link (GET /links/{link_id})."""
        cfg = self._resolve_config(is_demo)
        endpoint = f"{cfg['base_url']}/links/{link_id}"
        headers = self.get_headers(is_demo=is_demo)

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

    async def cancel_payment_link(self, link_id: str, is_demo: Optional[bool] = None) -> Dict[str, Any]:
        """Cancels an active Cashfree payment link (POST /links/{link_id}/cancel)."""
        cfg = self._resolve_config(is_demo)
        endpoint = f"{cfg['base_url']}/links/{link_id}/cancel"
        headers = self.get_headers(is_demo=is_demo)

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

    async def create_order(
        self,
        order_id: str,
        order_amount: Union[Decimal, float],
        customer_id: str,
        customer_phone: str,
        customer_name: Optional[str] = None,
        return_url: Optional[str] = None,
        notify_url: Optional[str] = None,
        expiry_minutes: int = 5,
        order_note: str = "BoxMyPitch Web Portal Booking",
        order_tags: Optional[Dict[str, str]] = None,
        is_demo: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Creates a Cashfree PG Order (POST /orders) returning payment_session_id for web checkout."""
        cfg = self._resolve_config(is_demo)
        effective_is_demo: bool = cfg["is_demo"]
        env_label: str = cfg["environment"]

        clean_phone = "".join(filter(str.isdigit, str(customer_phone or "")))
        if len(clean_phone) > 10:
            clean_phone = clean_phone[-10:]
        elif not clean_phone:
            clean_phone = "9876543210"

        now_ist = datetime.now(IST)
        # Cashfree order_expiry_time minimum is ~15 min on live PG; clamp softly while enforcing our own 5m DB lock
        expiry_dt = now_ist + timedelta(minutes=max(16, expiry_minutes))
        expiry_iso = expiry_dt.isoformat()

        effective_notify_url = notify_url or f"{settings.BASE_URL.rstrip('/')}/api/v1/webhooks/payment"
        order_meta: Dict[str, Any] = {
            "notify_url": effective_notify_url,
            "payment_methods": "upi,cc,dc,nb",
        }
        if return_url:
            order_meta["return_url"] = return_url

        amount_val = round(float(order_amount), 2)
        payload: Dict[str, Any] = {
            "order_id": order_id,
            "order_amount": amount_val,
            "order_currency": "INR",
            "customer_details": {
                "customer_id": (customer_id or clean_phone)[:50],
                "customer_name": (customer_name or "Player")[:100],
                "customer_phone": clean_phone,
            },
            "order_meta": order_meta,
            "order_expiry_time": expiry_iso,
            "order_note": (order_note or "BoxMyPitch Web Portal Booking")[:200],
        }
        if order_tags:
            payload["order_tags"] = {str(k): str(v)[:250] for k, v in list(order_tags.items())[:10]}

        endpoint = f"{cfg['base_url']}/orders"
        headers = {
            "x-client-id": cfg["app_id"],
            "x-client-secret": cfg["secret_key"],
            "x-api-version": self.api_version,
            "Content-Type": "application/json",
        }

        is_test_env = (settings.ENVIRONMENT or "").strip().lower() in ("test", "development")
        client_kwargs: Dict[str, Any] = {"timeout": 10.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(endpoint, json=payload, headers=headers)
                if resp.status_code in (200, 201):
                    data = resp.json()
                    return {
                        "cf_order_id": data.get("cf_order_id"),
                        "order_id": data.get("order_id", order_id),
                        "payment_session_id": data.get("payment_session_id"),
                        "order_status": data.get("order_status", "ACTIVE"),
                        "payment_link": (data.get("payments") or {}).get("url")
                        if isinstance(data.get("payments"), dict)
                        else None,
                        "environment": env_label,
                        "is_mock": False,
                        "raw_response": data,
                    }
                logger.warning(
                    "Cashfree create_order (%s) returned %s: %s",
                    env_label,
                    resp.status_code,
                    resp.text,
                )
                if not is_test_env:
                    resp.raise_for_status()
        except Exception as e:
            logger.warning("Cashfree create_order (%s) error: %s", env_label, e)
            if not is_test_env:
                raise

        mock_session = f"session_mock_{order_id}"
        return {
            "cf_order_id": int(time.time() * 1000) % 100000000,
            "order_id": order_id,
            "payment_session_id": mock_session,
            "order_status": "ACTIVE",
            "payment_link": f"https://payments-test.cashfree.com/links/{order_id}",
            "environment": env_label,
            "is_mock": True,
            "raw_response": {"mock": True, "order_id": order_id, "amount": amount_val},
        }

    async def get_order(self, order_id: str, is_demo: Optional[bool] = None) -> Dict[str, Any]:
        """Fetches authoritative Cashfree PG Order status (GET /orders/{order_id})."""
        cfg = self._resolve_config(is_demo)
        endpoint = f"{cfg['base_url']}/orders/{order_id}"
        headers = self.get_headers(is_demo=is_demo)

        client_kwargs: Dict[str, Any] = {"timeout": 10.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.get(endpoint, headers=headers)
                if resp.status_code == 200:
                    return resp.json()
                logger.warning("Cashfree get_order returned %s: %s", resp.status_code, resp.text)
        except Exception as e:
            logger.warning("Cashfree get_order error: %s", e)

        return {"order_id": order_id, "order_status": "UNKNOWN"}


cashfree_service = CashfreeService()
