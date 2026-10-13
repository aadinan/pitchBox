"""PitchBox Async Database Connection Pooling and Session Management.

Configured for PostgreSQL 16 over local Unix domain socket (/var/run/postgresql)
with graceful fallback/override for SQLite in-memory during test runs.
"""
from typing import AsyncGenerator, Optional, Dict, Any
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncEngine,
)
from sqlalchemy.pool import StaticPool
from backend.app.core.config import settings


def get_engine_kwargs(database_url: str) -> Dict[str, Any]:
    """Builds appropriate engine keyword arguments based on database dialect."""
    kwargs: Dict[str, Any] = {
        "echo": settings.ENVIRONMENT == "development",
    }
    
    if "postgresql" in database_url:
        kwargs.update({
            "pool_size": settings.DB_POOL_SIZE,
            "max_overflow": settings.DB_MAX_OVERFLOW,
            "pool_timeout": settings.DB_POOL_TIMEOUT,
            "pool_recycle": settings.DB_POOL_RECYCLE,
        })
    elif "sqlite" in database_url:
        kwargs.update({
            "connect_args": {"check_same_thread": False},
        })
        if ":memory:" in database_url or "mode=memory" in database_url:
            kwargs["poolclass"] = StaticPool

    return kwargs


def build_async_engine(database_url: Optional[str] = None) -> AsyncEngine:
    """Instantiates a new AsyncEngine for the specified or configured URL."""
    url = database_url or settings.DATABASE_URL
    kwargs = get_engine_kwargs(url)
    return create_async_engine(url, **kwargs)


def build_session_factory(engine_instance: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Constructs an async sessionmaker bound to the given engine."""
    return async_sessionmaker(
        bind=engine_instance,
        expire_on_commit=False,
        class_=AsyncSession,
    )


# Default engine & session factory
engine: AsyncEngine = build_async_engine()
async_session_factory: async_sessionmaker[AsyncSession] = build_session_factory(engine)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency that yields scoped asynchronous database sessions with automatic rollback on exception."""
    async with async_session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
