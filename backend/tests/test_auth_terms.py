"""Tests for Electronic Terms Acceptance Telemetry on /api/v1/auth/login."""
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import CURRENT_TERMS_VERSION
from backend.app.models.user import User


@pytest.mark.asyncio
async def test_login_persists_electronic_terms_telemetry_from_xff(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies login extracts first hop of X-Forwarded-For + User-Agent and persists terms telemetry."""
    assert CURRENT_TERMS_VERSION == "2026-12-v2"

    resp = await async_client.post(
        "/api/v1/auth/login",
        json={
            "mobile": "9999999999",
            "password": "owner123",
            "accepted_terms_version": "2026-12-v2",
        },
        headers={
            "X-Forwarded-For": "203.0.113.42, 10.0.0.5",
            "User-Agent": "BoxMyPitchWebCRM/2026.12 (Chrome)",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    assert body["user"]["terms_version"] == "2026-12-v2"
    assert body["user"]["terms_accepted_at"] is not None

    # Verify persistence in PostgreSQL/SQLite users table
    res = await db_session.execute(select(User).where(User.id == body["user"]["id"]))
    db_user = res.scalar_one_or_none()
    assert db_user is not None
    assert db_user.terms_accepted_at is not None
    assert db_user.terms_version == "2026-12-v2"
    assert db_user.terms_accepted_ip == "203.0.113.42"
    assert db_user.terms_accepted_ua == "BoxMyPitchWebCRM/2026.12 (Chrome)"


@pytest.mark.asyncio
async def test_caretaker_login_without_terms_field_stays_compatible(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Verifies Caretaker App login (omitting accepted_terms_version) keeps working and defaults terms version."""
    resp = await async_client.post(
        "/api/v1/auth/login",
        json={
            "mobile": "7777777777",
            "password": "caretaker123",
            "trusted_device": True,
        },
        headers={
            "User-Agent": "Dart/3.5 (dart:io) CaretakerApp",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["expires_in"] == 90 * 24 * 60 * 60
    assert body["user"]["role"] == "CARETAKER"
    assert body["user"]["terms_version"] == CURRENT_TERMS_VERSION

    # Verify /auth/me works with the newly issued token
    me_resp = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == body["user"]["id"]

    res = await db_session.execute(select(User).where(User.id == body["user"]["id"]))
    db_user = res.scalar_one_or_none()
    assert db_user is not None
    assert db_user.terms_version == CURRENT_TERMS_VERSION
    assert db_user.terms_accepted_ua == "Dart/3.5 (dart:io) CaretakerApp"
    assert db_user.terms_accepted_at is not None
