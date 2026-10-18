"""PitchBox Backend FastAPI Application Entrypoint."""
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.api.v1.whatsapp import router as whatsapp_router
from backend.app.api.v1.payments import router as payments_router
from backend.app.api.v1.caretaker import router as caretaker_router
from backend.app.api.v1.schedule import router as schedule_router
from backend.app.api.v1.admin import router as admin_router

logging.basicConfig(level=logging.INFO)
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Route Registrations
app.include_router(whatsapp_router, prefix="/api/v1/whatsapp", tags=["WhatsApp Webhook"])
app.include_router(whatsapp_router, prefix="/webhook/whatsapp", tags=["WhatsApp Webhook"])
app.include_router(payments_router, prefix="/api/v1", tags=["Payments"])
app.include_router(caretaker_router, prefix="/api/v1", tags=["Caretaker CRM"])
app.include_router(schedule_router, prefix="/api/v1", tags=["Schedule Grid"])
app.include_router(admin_router, prefix="/api/v1", tags=["Admin Operations"])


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
        "service": "pitchbox-backend",
        "version": "1.2.0",
        "environment": settings.ENVIRONMENT,
    }
