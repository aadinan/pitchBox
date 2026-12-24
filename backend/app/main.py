"""PitchBox Backend FastAPI Application Entrypoint."""
import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.v1.admin import (
    router as admin_router,
)
from backend.app.api.v1.admin import (
    staff_router as admin_staff_router,
)
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.caretaker import router as caretaker_router
from backend.app.api.v1.caretaker import slots_router
from backend.app.api.v1.hq import router as hq_router
from backend.app.api.v1.payments import (
    public_router as payments_public_router,
)
from backend.app.api.v1.payments import (
    router as payments_router,
)
from backend.app.api.v1.payments import (
    staff_router as payments_staff_router,
)
from backend.app.api.v1.public_portal import router as public_portal_router
from backend.app.api.v1.schedule import router as schedule_router
from backend.app.api.v1.whatsapp import router as whatsapp_router
from backend.app.core.config import settings
from backend.app.core.database import async_session_factory, get_db
from backend.app.core.logging import (
    ObservabilityMiddleware,
    PIIMaskingFormatter,
    metrics_endpoint,
)
from backend.app.crud.booking import release_expired_holds
from backend.app.services.auth_service import require_roles
from backend.app.services.overdue_ladder import OverdueLadderMonitor

# Configure structured JSON logging with PII redaction
root_logger = logging.getLogger()
if not root_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(PIIMaskingFormatter())
    root_logger.addHandler(handler)
root_logger.setLevel(logging.INFO)

logger = logging.getLogger("pitchbox.backend")

SWEEPER_INTERVAL_SECONDS = 30


async def _background_sweeper() -> None:
    """Periodic background worker releasing expired holds and evaluating the overdue ladder every 30s."""
    logger.info("Background sweeper started (interval=%ds)", SWEEPER_INTERVAL_SECONDS)
    while True:
        try:
            await asyncio.sleep(SWEEPER_INTERVAL_SECONDS)
            async with async_session_factory() as db:
                await release_expired_holds(db)
                now_utc = datetime.now(UTC)
                await OverdueLadderMonitor.evaluate_overdue_matches(db, now_utc)
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in background sweeper cycle")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("BoxMyPitch Backend starting [env=%s]", settings.ENVIRONMENT)
    sweeper_task = asyncio.create_task(_background_sweeper())
    try:
        yield
    finally:
        sweeper_task.cancel()
        with suppress(asyncio.CancelledError):
            await sweeper_task
        logger.info("BoxMyPitch Backend shutting down.")


app = FastAPI(
    title="BoxMyPitch API",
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
app.include_router(public_portal_router, prefix="/api/v1", tags=["Consumer Web Portal"])
app.include_router(caretaker_router, prefix="/api/v1", tags=["Caretaker CRM"])
app.include_router(slots_router, prefix="/api/v1", tags=["Slots & Availability"])
app.include_router(schedule_router, prefix="/api/v1", tags=["Schedule Grid"])
app.include_router(admin_staff_router, prefix="/api/v1", tags=["Admin Operations"])
app.include_router(admin_router, prefix="/api/v1", tags=["Admin Operations"])
app.include_router(auth_router, prefix="/api/v1", tags=["Authentication & RBAC"])
app.include_router(
    hq_router,
    prefix="/api/v1/hq",
    tags=["PitchBox HQ"],
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)

# Prometheus Telemetry Endpoint
app.add_api_route("/metrics", metrics_endpoint, methods=["GET"], tags=["Observability"])


@app.get("/")
async def root():
    return {
        "service": "BoxMyPitch Operations Backend",
        "message": "BoxMyPitch Operations Backend",
        "version": "1.2.0",
        "status": "online",
    }


@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "service": "BoxMyPitch",
            "version": "1.2.0",
            "environment": settings.ENVIRONMENT,
        }
    except Exception as exc:  # noqa: BLE001
        logger.error("Health check database ping failed: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "degraded",
                "database": "disconnected",
                "service": "BoxMyPitch",
                "error": "Database service unavailable",
                "version": "1.2.0",
                "environment": settings.ENVIRONMENT,
            },
        )
