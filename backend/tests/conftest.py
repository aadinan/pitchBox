"""PitchBox Test Suite Fixtures and In-Memory Database Configuration."""
import asyncio
from datetime import datetime, timezone, timedelta
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncEngine,
)
from sqlalchemy.pool import StaticPool

from backend.app.models.base import Base
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch


TEST_DATABASE_URL = "sqlite+aiosqlite://"


@pytest_asyncio.fixture(scope="function")
async def engine() -> AsyncEngine:
    """Yields a fresh AsyncEngine per test function, ensuring event loop isolation."""
    test_engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_engine
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Yields an async session factory bound to the function-scoped test engine."""
    return async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )


@pytest_asyncio.fixture(scope="function")
async def db_session(session_factory: async_sessionmaker[AsyncSession]):
    """Yields a single scoped database session for setup and verification."""
    async with session_factory() as session:
        try:
            yield session
        finally:
            await session.close()


@pytest_asyncio.fixture(scope="function")
async def sample_facility(db_session: AsyncSession):
    """Creates a sample Turf facility with Pitch A and Pitch B."""
    turf = Turf(
        name="Apex Arena",
        phone="+919876543210",
        hourly_rate_standard=800.00,
        hourly_rate_prime=1200.00,
    )
    db_session.add(turf)
    await db_session.flush()

    pitch = Pitch(
        turf_id=turf.id,
        name="Pitch 1 (7s)",
        sport="football",
        pitch_type="7s",
    )
    db_session.add(pitch)
    await db_session.commit()
    await db_session.refresh(turf)
    await db_session.refresh(pitch)

    return {"turf": turf, "pitch": pitch}
