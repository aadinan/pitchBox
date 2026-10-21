"""PitchBox Root ASGI Entrypoint.

Exposes the FastAPI application instance from backend.app.main for convenience.
"""
from backend.app.main import app

__all__ = ["app"]
