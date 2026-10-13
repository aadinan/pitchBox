"""PitchBox FastAPI Backend Application Entrypoint."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from server.core.config import settings
from server.routers.webhook_whatsapp import router as whatsapp_router
from server.routers.payments import router as payments_router
from server.routers.caretaker import router as caretaker_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("pitchbox")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifespan management."""
    logger.info("Starting PitchBox Server [Env: %s, Port: %d]", settings.ENVIRONMENT, settings.PORT)
    yield
    logger.info("Shutting down PitchBox Server cleanly.")


app = FastAPI(
    title="PitchBox Operations Suite API",
    description="Hybrid Sports Facility Operations Suite & FinTech Engine for Box Cricket and Football Turfs",
    version="1.2.0",
    lifespan=lifespan,
)

# CORS middleware for Caretaker Mobile PWA
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount core routers
app.include_router(whatsapp_router)
app.include_router(payments_router)
app.include_router(caretaker_router)


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint for VPS uptime monitors and canary verification."""
    return {
        "status": "healthy",
        "service": "PitchBox",
        "version": "1.2.0",
        "environment": settings.ENVIRONMENT,
    }


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "PitchBox Sports Facility Operations Suite API",
        "docs_url": "/docs",
        "health_url": "/health",
    }
