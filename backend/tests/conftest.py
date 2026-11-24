"""PitchBox Test Suite Fixtures and In-Memory Database Configuration."""
import os
os.environ.setdefault("ENVIRONMENT", "test")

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

from backend.app.core.config import DEFAULT_TURF_ID
from backend.app.models.base import Base
from backend.app.models.turf import Turf
from backend.app.models.pitch import Pitch


TEST_DATABASE_URL = "sqlite+aiosqlite://"


@pytest.fixture(autouse=True)
def _force_test_environment(monkeypatch):
    """Runs backend test suite under ENVIRONMENT='test' so non-test envs enforce HMAC strictly."""
    from backend.app.core.config import settings
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")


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
        id=DEFAULT_TURF_ID,
        customer_id="cust_demo_001",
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
    return {"turf": turf, "pitch": pitch}


@pytest_asyncio.fixture(scope="function")
async def async_client(db_session: AsyncSession):
    """Yields an AsyncClient bound to backend.app.main with db_session override and default Owner authorization."""
    from httpx import AsyncClient, ASGITransport
    from backend.app.main import app
    from backend.app.core.database import get_db
    from backend.app.services.auth_service import create_access_token

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    token = create_access_token({
        "sub": "usr-owner-001",
        "mobile": "9999999999",
        "role": "OWNER",
        "name": "Arjun Nair (Owner)",
    })
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def client(async_client):
    """Alias for async_client."""
    yield async_client
