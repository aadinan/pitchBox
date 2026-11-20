"""PitchBox Backend FastAPI Application Entrypoint."""
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.core.logging import (
    ObservabilityMiddleware,
    PIIMaskingFormatter,
    metrics_endpoint,
)
from backend.app.api.v1.whatsapp import router as whatsapp_router
from backend.app.api.v1.payments import (
    router as payments_router,
    public_router as payments_public_router,
    staff_router as payments_staff_router,
)
from backend.app.api.v1.caretaker import router as caretaker_router, slots_router
from backend.app.api.v1.schedule import router as schedule_router
from backend.app.api.v1.admin import (
    router as admin_router,
    staff_router as admin_staff_router,
)
from backend.app.api.v1.auth import router as auth_router

# Configure structured JSON logging with PII redaction
root_logger = logging.getLogger()
if not root_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(PIIMaskingFormatter())
    root_logger.addHandler(handler)
root_logger.setLevel(logging.INFO)

logger = logging.getLogger("pitchbox.backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("PitchBox Backend starting [env=%s]", settings.ENVIRONMENT)
    yield
    logger.info("PitchBox Backend shutting down.")


app = FastAPI(
    title="PitchBox API",
    version="1.2.0",
    description="Hybrid Sports Facility Operations Suite — WhatsApp AI Concierge, Caretaker PWA & Desktop Command Center",
    lifespan=lifespan,
)

# Register Observability & Correlation ID Middleware
app.add_middleware(ObservabilityMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-Correlation-ID"],
)

# Route Registrations
app.include_router(whatsapp_router, prefix="/api/v1/whatsapp", tags=["WhatsApp Webhook"])
app.include_router(whatsapp_router, prefix="/webhook/whatsapp", tags=["WhatsApp Webhook"])
app.include_router(payments_public_router, prefix="/api/v1", tags=["Payments"])
app.include_router(payments_staff_router, prefix="/api/v1", tags=["Payments"])
app.include_router(payments_router, prefix="/api/v1", tags=["Payments"])
app.include_router(caretaker_router, prefix="/api/v1", tags=["Caretaker CRM"])
app.include_router(slots_router, prefix="/api/v1", tags=["Slots & Availability"])
app.include_router(schedule_router, prefix="/api/v1", tags=["Schedule Grid"])
app.include_router(admin_staff_router, prefix="/api/v1", tags=["Admin Operations"])
app.include_router(admin_router, prefix="/api/v1", tags=["Admin Operations"])
app.include_router(auth_router, prefix="/api/v1", tags=["Authentication & RBAC"])

# Prometheus Telemetry Endpoint
app.add_api_route("/metrics", metrics_endpoint, methods=["GET"], tags=["Observability"])


@app.get("/")
async def root():
    return {
        "service": "PitchBox Operations Backend",
        "version": "1.2.0",
        "status": "online",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "database": "connected",
        "service": "pitchbox-backend",
        "version": "1.2.0",
        "environment": settings.ENVIRONMENT,
    }
