"""PitchBox Backend FastAPI Application Entrypoint."""
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api.v1.whatsapp import router as whatsapp_router
from backend.app.core.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pitchbox.backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("PitchBox Backend starting [env=%s]", settings.ENVIRONMENT)
    yield
    logger.info("PitchBox Backend shutting down.")


app = FastAPI(
    title="PitchBox API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(whatsapp_router, prefix="/api/v1/whatsapp", tags=["WhatsApp Webhook"])
app.include_router(whatsapp_router, prefix="/webhook/whatsapp", tags=["WhatsApp Webhook"])


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "pitchbox-backend", "version": "1.0.0"}
