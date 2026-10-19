"""Unit and Integration Tests for PitchBox Observability, PII Redaction, and SLA Metrics."""
import asyncio
import json
import logging
from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from backend.app.core.logging import (
    ObservabilityMiddleware,
    PIIMaskingFormatter,
    mask_pii,
    metrics_endpoint,
    record_security_failure,
)
from backend.app.main import app as main_app


def _build_test_app() -> FastAPI:
    test_app = FastAPI()
    test_app.add_middleware(ObservabilityMiddleware)
    test_app.add_api_route("/metrics", metrics_endpoint, methods=["GET"])

    @test_app.get("/ping")
    async def ping():
        return {"ok": True}

    @test_app.post("/api/v1/whatsapp")
    async def fast_webhook():
        return {"status": "ack"}

    @test_app.post("/webhook/whatsapp")
    async def slow_webhook():
        await asyncio.sleep(0.030)  # 30ms -> exceeds 20ms SLA
        return {"status": "ack_slow"}

    return test_app


def test_mask_pii_phone_numbers():
    """Verify international and 10-digit Indian phone numbers are properly masked."""
    raw_1 = "Booking request from +91 98765 43210 for 8 PM"
    masked_1 = mask_pii(raw_1)
    assert "98765 43210" not in masked_1
    assert "+91 98*** **210" in masked_1

    raw_2 = "Inbound webhook sender=+919876543210"
    masked_2 = mask_pii(raw_2)
    assert "9876543210" not in masked_2
    assert "+9198*****210" in masked_2

    raw_3 = "Captain phone: 9876543210 confirmed"
    masked_3 = mask_pii(raw_3)
    assert "9876543210" not in masked_3
    assert "98****3210" in masked_3


def test_mask_pii_upi_vpa():
    """Verify UPI Virtual Payment Addresses (VPAs) are masked before logging."""
    raw_1 = "Settlement received from test@icici via Soundbox"
    masked_1 = mask_pii(raw_1)
    assert "test@icici" not in masked_1
    assert "tes***@icici" in masked_1

    raw_2 = "Refund initiated to player.turf@oksbi for slot #42"
    masked_2 = mask_pii(raw_2)
    assert "player.turf@oksbi" not in masked_2
    assert "pla***@oksbi" in masked_2


def test_mask_pii_preserves_plain_text():
    """Verify non-PII operational logs remain untouched and readable."""
    plain = "Slot #104 transitioned from AVAILABLE to HELD for 300s (Pitch 1, 5v5 Football)"
    assert mask_pii(plain) == plain

    # Test PIIMaskingFormatter JSON structure
    formatter = PIIMaskingFormatter()
    record = logging.LogRecord(
        name="pitchbox.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=42,
        msg="User 9876543210 paid via captain@okaxis",
        args=(),
        exc_info=None,
    )
    formatted_json = json.loads(formatter.format(record))
    assert formatted_json["level"] == "INFO"
    assert formatted_json["logger"] == "pitchbox.test"
    assert "9876543210" not in formatted_json["message"]
    assert "captain@okaxis" not in formatted_json["message"]
    assert "98****3210" in formatted_json["message"]
    assert "cap***@okaxis" in formatted_json["message"]


def test_observability_middleware_request_id():
    """Verify X-Request-ID header is generated or propagated on every HTTP response."""
    client = TestClient(_build_test_app())

    # Auto-generated UUID
    resp_auto = client.get("/ping")
    assert resp_auto.status_code == 200
    assert "X-Request-ID" in resp_auto.headers
    assert len(resp_auto.headers["X-Request-ID"]) >= 32

    # Propagated custom correlation ID
    custom_id = "req-correlation-999"
    resp_custom = client.get("/ping", headers={"X-Request-ID": custom_id})
    assert resp_custom.status_code == 200
    assert resp_custom.headers["X-Request-ID"] == custom_id


def test_observability_middleware_records_metrics():
    """Verify HTTP request total counter and duration histogram increment on requests."""
    client = TestClient(_build_test_app())

    before_count = REGISTRY.get_sample_value(
        "pitchbox_http_requests_total",
        {"method": "GET", "endpoint": "/ping", "status": "200"},
    ) or 0.0

    response = client.get("/ping")
    assert response.status_code == 200

    after_count = REGISTRY.get_sample_value(
        "pitchbox_http_requests_total",
        {"method": "GET", "endpoint": "/ping", "status": "200"},
    ) or 0.0

    assert after_count == before_count + 1.0


def test_observability_webhook_sla_tracking(caplog):
    """Verify webhook latency histogram records observations and warns if >20ms."""
    client = TestClient(_build_test_app())

    before_webhook_count = (
        REGISTRY.get_sample_value("pitchbox_webhook_latency_seconds_count") or 0.0
    )

    # 1. Fast webhook (<20ms)
    res_fast = client.post("/api/v1/whatsapp", json={"object": "whatsapp_business_account"})
    assert res_fast.status_code == 200

    mid_webhook_count = (
        REGISTRY.get_sample_value("pitchbox_webhook_latency_seconds_count") or 0.0
    )
    assert mid_webhook_count == before_webhook_count + 1.0

    # 2. Slow webhook (>20ms) triggers SLA VIOLATION warning
    with caplog.at_level(logging.WARNING, logger="pitchbox.observability"):
        res_slow = client.post("/webhook/whatsapp", json={"object": "whatsapp_business_account"})
        assert res_slow.status_code == 200

    after_webhook_count = (
        REGISTRY.get_sample_value("pitchbox_webhook_latency_seconds_count") or 0.0
    )
    assert after_webhook_count == before_webhook_count + 2.0
    assert any("SLA VIOLATION: Webhook ACK took" in rec.message for rec in caplog.records)


def test_metrics_endpoint():
    """Verify GET /metrics on the main application returns Prometheus metrics payload."""
    client = TestClient(main_app)
    client.get("/health")

    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]

    body = response.text
    assert "pitchbox_webhook_latency_seconds" in body
    assert "pitchbox_http_requests_total" in body
    assert "pitchbox_http_request_duration_seconds" in body
    assert "pitchbox_security_failures_total" in body
    assert "pitchbox_active_locks" in body


def test_record_security_failure(caplog):
    """Verify security failure helper increments counter and redacts PII in warning logs."""
    reason = "invalid_hmac_signature"
    before_failures = (
        REGISTRY.get_sample_value("pitchbox_security_failures_total", {"reason": reason})
        or 0.0
    )

    with caplog.at_level(logging.WARNING, logger="pitchbox.observability"):
        record_security_failure(
            reason=reason,
            client_ip="203.0.113.5 (user=+919876543210)",
            path="/api/v1/whatsapp",
        )

    after_failures = (
        REGISTRY.get_sample_value("pitchbox_security_failures_total", {"reason": reason})
        or 0.0
    )
    assert after_failures == before_failures + 1.0
    assert any("invalid_hmac_signature" in rec.message for rec in caplog.records)
    assert all("9876543210" not in rec.message for rec in caplog.records)
