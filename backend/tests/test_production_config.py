"""
Tests for Production Configuration, Database URL Normalization, SSL, Redaction,
Connection Failure Handling, and Health Endpoint Degradation Behavior.
"""

import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport

from app.core.config import Settings
from app.database.connection import (
    redact_database_url,
    _prepare_async_engine_config,
    init_db,
    get_db,
)
from app.main import app


def test_missing_database_url_in_production():
    """Production must fail fast if DATABASE_URL is missing or empty."""
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(_env_file=None, ENVIRONMENT="production", DATABASE_URL="")


def test_localhost_fallback_prevented_in_production():
    """Production must reject localhost / 127.0.0.1 database URLs."""
    with pytest.raises(ValueError, match="localhost"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+asyncpg://postgres:pass@localhost:5432/recruiter_agent",
        )

    with pytest.raises(ValueError, match="127.0.0.1"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+asyncpg://postgres:pass@127.0.0.1:5432/recruiter_agent",
        )


def test_production_environment_detection_and_debug_default(monkeypatch):
    """When ENVIRONMENT=production, is_production is True and DEBUG defaults to False."""
    monkeypatch.delenv("DEBUG", raising=False)
    s = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgresql://postgres.ref:secret@aws-2-us-east-1.pooler.supabase.com:5432/postgres",
    )
    assert s.is_production is True
    assert s.DEBUG is False


def test_supabase_url_normalization_and_sync_derivation(monkeypatch):
    """Verify postgres:// and postgresql:// normalize to asyncpg and psycopg2, and sync URL is derived."""
    monkeypatch.delenv("DATABASE_URL_SYNC", raising=False)
    s = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgresql://postgres.ref:secret@aws-2-us-east-1.pooler.supabase.com:5432/postgres",
    )
    assert s.DATABASE_URL.startswith("postgresql+asyncpg://")
    assert s.DATABASE_URL_SYNC.startswith("postgresql+psycopg2://")
    assert "aws-2-us-east-1.pooler.supabase.com:5432" in s.DATABASE_URL_SYNC

    s2 = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgres://user:pass@aws-2-us-east-1.pooler.supabase.com:5432/postgres",
        DATABASE_URL_SYNC="postgres://user:pass@aws-2-us-east-1.pooler.supabase.com:5432/postgres",
    )
    assert s2.DATABASE_URL.startswith("postgresql+asyncpg://")
    assert s2.DATABASE_URL_SYNC.startswith("postgresql+psycopg2://")


def test_supabase_ssl_and_pooler_configuration():
    """Verify asyncpg SSL config, sslmode stripping, and port 6543 statement cache disabling."""
    clean_url, kwargs = _prepare_async_engine_config(
        "postgresql+asyncpg://postgres.ref:mysecret@aws-2-us-east-1.pooler.supabase.com:5432/postgres?sslmode=require"
    )
    assert "sslmode" not in clean_url.query
    assert kwargs["connect_args"]["ssl"] == "require"
    assert kwargs["connect_args"]["timeout"] == 15
    assert kwargs["pool_pre_ping"] is True

    _, pooler_kwargs = _prepare_async_engine_config(
        "postgresql+asyncpg://postgres.ref:mysecret@aws-2-us-east-1.pooler.supabase.com:6543/postgres"
    )
    assert pooler_kwargs["connect_args"]["ssl"] == "require"
    assert pooler_kwargs["connect_args"]["statement_cache_size"] == 0


def test_password_redaction():
    """Verify database passwords are always redacted in diagnostic output."""
    redacted = redact_database_url(
        "postgresql+asyncpg://postgres.ref:SuperSecretPass123@aws-2-us-east-1.pooler.supabase.com:5432/postgres"
    )
    assert "SuperSecretPass123" not in redacted
    assert "***" in redacted
    assert "aws-2-us-east-1.pooler.supabase.com" in redacted


@pytest.mark.asyncio
async def test_database_connection_failure_handling():
    """Verify init_db logs failure safely without crashing startup."""
    with patch("app.database.connection.async_engine") as mock_engine:
        mock_engine.begin.side_effect = ConnectionRefusedError(111, "Connection refused")
        await init_db()  # Must not raise


@pytest.mark.asyncio
async def test_health_endpoints_when_database_disconnected():
    """Verify /health reports degraded and /health/ready returns 503 when DB is unreachable."""
    failing_session = AsyncMock()
    failing_session.execute.side_effect = ConnectionRefusedError(111, "Connection refused")

    async def override_get_db():
        yield failing_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            live_resp = await ac.get("/health/live")
            assert live_resp.status_code == 200
            assert live_resp.json()["status"] == "alive"

            ready_resp = await ac.get("/health/ready")
            assert ready_resp.status_code == 503

            health_resp = await ac.get("/health")
            assert health_resp.status_code == 200
            data = health_resp.json()
            assert data["status"] == "degraded"
            assert data["database_connected"] is False
            assert data["vector_search_ready"] is False
    finally:
        app.dependency_overrides.pop(get_db, None)
