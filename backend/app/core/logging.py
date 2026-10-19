"""PitchBox Structured Logging, PII Redaction, and Prometheus Observability Module.

Enforces:
1. Pre-logging regex PII redaction for Indian/International phone numbers and UPI VPAs.
2. Structured JSON log formatting with correlation request IDs.
3. Prometheus telemetry counters, gauges, and histograms (including the <20ms webhook ACK SLA).
"""
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import re
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

# Context variable for tracking per-request correlation IDs across async tasks
request_id_ctx_var: ContextVar[str] = ContextVar("request_id", default="")

logger = logging.getLogger("pitchbox.observability")

# ==============================================================================
# 1. PII Redaction Patterns & Masking Logic
# ==============================================================================

# Matches "+91 98765 43210" or "+91-98765-43210"
_PHONE_INTL_SPACED_RE = re.compile(r"(\+\d{1,3}[\s-])(\d{2})\d{3}([\s-])\d{2}(\d{3})\b")

# Matches "+919876543210" (compact international format)
_PHONE_INTL_COMPACT_RE = re.compile(r"(\+\d{1,3})(\d{2})\d{5}(\d{3})\b")

# Matches standalone 10-digit Indian mobile numbers starting with 6-9 ("9876543210")
_PHONE_LOCAL_10_RE = re.compile(r"\b([6-9]\d)\d{4}(\d{4})\b")

# Matches UPI VPAs / Email-like handles (e.g., "player.turf@oksbi", "test@icici")
_UPI_VPA_RE = re.compile(r"\b([a-zA-Z0-9._-]{1,64})@([a-zA-Z0-9.-]{2,64})\b")


def _mask_vpa_match(match: re.Match) -> str:
    handle = match.group(1)
    provider = match.group(2)
    if len(handle) <= 2:
        masked_handle = handle[0] + "***"
    else:
        masked_handle = handle[:3] + "***"
    return f"{masked_handle}@{provider}"


def mask_pii(text: str) -> str:
    """Redact phone numbers and UPI VPAs from strings before log emission."""
    if not text or not isinstance(text, str):
        return text

    # 1. Spaced international phone numbers: "+91 98765 43210" -> "+91 98*** **210"
    masked = _PHONE_INTL_SPACED_RE.sub(r"\1\2*** **\4", text)

    # 2. Compact international phone numbers: "+919876543210" -> "+9198*****210"
    masked = _PHONE_INTL_COMPACT_RE.sub(r"\1\2*****\3", masked)

    # 3. 10-digit local Indian phone numbers: "9876543210" -> "98****3210"
    masked = _PHONE_LOCAL_10_RE.sub(r"\1****\2", masked)

    # 4. UPI VPAs: "someone@okaxis" -> "som***@okaxis"
    masked = _UPI_VPA_RE.sub(_mask_vpa_match, masked)

    return masked


class PIIMaskingFormatter(logging.Formatter):
    """Structured JSON log formatter that automatically scrubs PII from log messages."""

    def format(self, record: logging.LogRecord) -> str:
        raw_message = record.getMessage()
        safe_message = mask_pii(raw_message)

        req_id = getattr(record, "request_id", None) or request_id_ctx_var.get("")

        log_payload = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": safe_message,
            "process": record.process,
            "thread": record.thread,
        }
        if req_id:
            log_payload["request_id"] = req_id

        if record.exc_info:
            exc_text = self.formatException(record.exc_info)
            log_payload["exception"] = mask_pii(exc_text)

        return json.dumps(log_payload, ensure_ascii=False)


# ==============================================================================
# 2. Prometheus Telemetry Metrics
# ==============================================================================

pitchbox_webhook_latency_seconds = Histogram(
    "pitchbox_webhook_latency_seconds",
    "Webhook ACK latency in seconds",
    buckets=[0.005, 0.010, 0.015, 0.020, 0.030, 0.050, 0.1, 0.25, 0.5, 1.0],
)

pitchbox_http_requests_total = Counter(
    "pitchbox_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)

pitchbox_http_request_duration_seconds = Histogram(
    "pitchbox_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
)

pitchbox_security_failures_total = Counter(
    "pitchbox_security_failures_total",
    "Total security failures",
    ["reason"],
)

pitchbox_active_locks = Gauge(
    "pitchbox_active_locks",
    "Number of currently active slot holds",
)


def record_security_failure(reason: str, client_ip: str = "unknown", path: str = "unknown") -> None:
    """Increment security failure counter and emit a PII-redacted warning log."""
    pitchbox_security_failures_total.labels(reason=reason).inc()
    safe_message = mask_pii(
        f"Security verification failure: reason={reason} client_ip={client_ip} path={path}"
    )
    logger.warning(safe_message)


# ==============================================================================
# 3. FastAPI Observability Middleware & Prometheus Endpoint
# ==============================================================================

WEBHOOK_SLA_PATHS = {"/api/v1/whatsapp", "/webhook/whatsapp"}
WEBHOOK_SLA_THRESHOLD_SECONDS = 0.020  # 20ms SLA ceiling


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Middleware for request correlation IDs, Prometheus metrics, and 20ms Webhook SLA monitoring."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx_var.set(req_id)

        method = request.method
        path = request.url.path
        start_time = time.perf_counter()
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            duration = time.perf_counter() - start_time

            # Record general HTTP metrics
            pitchbox_http_request_duration_seconds.labels(
                method=method, endpoint=path
            ).observe(duration)
            pitchbox_http_requests_total.labels(
                method=method, endpoint=path, status=str(status_code)
            ).inc()

            # Check Webhook SLA (<20ms ACK requirement)
            normalized_path = path.rstrip("/") or "/"
            if normalized_path in WEBHOOK_SLA_PATHS:
                pitchbox_webhook_latency_seconds.observe(duration)
                if duration > WEBHOOK_SLA_THRESHOLD_SECONDS:
                    duration_ms = duration * 1000.0
                    logger.warning(
                        "SLA VIOLATION: Webhook ACK took %.2f ms (exceeds 20ms SLA threshold) [path=%s, request_id=%s]",
                        duration_ms,
                        normalized_path,
                        req_id,
                    )

            request_id_ctx_var.reset(token)


async def metrics_endpoint() -> Response:
    """Expose Prometheus metrics in text format."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
