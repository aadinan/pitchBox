"""PitchBox Test Suite Fixtures and In-Memory Database Configuration."""
import os
os.environ.setdefault("ENVIRONMENT", "test")

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from backend.app.models.base import Base
from backend.app.core.database import get_db
from backend.app.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
test_session_factory = async_sessionmaker(
    bind=test_engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


@pytest.fixture(autouse=True)
def _force_test_environment(monkeypatch):
    """Runs test suite under ENVIRONMENT='test'."""
    from backend.app.core.config import settings as backend_settings
    monkeypatch.setattr(backend_settings, "ENVIRONMENT", "test")


@pytest_asyncio.fixture(scope="function")
async def db_session():
    """Yields a fresh in-memory database session for each test function."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_factory() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    """Yields an AsyncClient bound to the test database session."""
    from httpx import AsyncClient, ASGITransport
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
    ) as c:
        yield c
    app.dependency_overrides.clear()
