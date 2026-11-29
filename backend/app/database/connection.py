"""
Database Connection & Session Management
Provides SQLAlchemy 2.0 async engine (asyncpg), synchronous engine,
session factories, and database initialization lifecycle handlers.
"""

import os
import logging
from typing import AsyncGenerator, Dict, Any, Tuple
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncAttrs
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from app.core.config import settings

logger = logging.getLogger("recruiter_agent.database")


def redact_database_url(url_str: str) -> str:
    """Safely format a database URL for diagnostics with credentials redacted."""
    try:
        return make_url(url_str).render_as_string(hide_password=True)
    except Exception:
        return "<invalid-database-url>"


def _prepare_async_engine_config(url_str: str) -> Tuple[Any, Dict[str, Any]]:
    """
    Normalizes asyncpg connection options (SSL, timeout, PgBouncer statement cache)
    while remaining compatible with SQLite for local dev/testing.
    """
    is_sqlite_url = "sqlite" in url_str.lower()
    if is_sqlite_url:
        return url_str, {"connect_args": {"check_same_thread": False}}

    url = make_url(url_str)
    query = dict(url.query)
    connect_args: Dict[str, Any] = {"timeout": 15}

    # asyncpg rejects 'sslmode' query param; map it to asyncpg's 'ssl' kwarg
    sslmode = query.pop("sslmode", None)
    if sslmode and sslmode != "disable":
        connect_args["ssl"] = "require"
    elif url.host and ("supabase.co" in url.host or "supabase.com" in url.host):
        connect_args["ssl"] = "require"

    # Disable prepared statement cache for PgBouncer transaction pooler (port 6543)
    stmt_cache = query.pop("prepared_statement_cache_size", None)
    if stmt_cache == "0" or url.port == 6543:
        connect_args["statement_cache_size"] = 0

    clean_url = url.set(query=query)
    return clean_url, {
        "pool_pre_ping": True,
        "connect_args": connect_args,
    }


is_sqlite = "sqlite" in settings.DATABASE_URL.lower()
is_sqlite_sync = "sqlite" in settings.DATABASE_URL_SYNC.lower()

_async_url, _async_kwargs = _prepare_async_engine_config(settings.DATABASE_URL)

# Async Engine (asyncpg for PostgreSQL / aiosqlite for SQLite)
async_engine = create_async_engine(
    _async_url,
    echo=settings.DEBUG and not is_sqlite,
    future=True,
    **_async_kwargs
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

# Synchronous Engine (psycopg2 for PostgreSQL / sqlite3 for SQLite)
sync_engine = create_engine(
    settings.DATABASE_URL_SYNC,
    future=True,
    **({"connect_args": {"check_same_thread": False}} if is_sqlite_sync else {"pool_pre_ping": True})
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    autocommit=False,
    autoflush=False
)


class Base(AsyncAttrs, DeclarativeBase):
    """SQLAlchemy 2.0 Declarative Base with Async Attribute Loading support."""
    pass


async def init_db():
    """
    Initializes PostgreSQL extensions (uuid-ossp and pgvector) and synchronizes
    all declarative table schemas.
    """
    redacted_url = redact_database_url(settings.DATABASE_URL)
    db_env_configured = bool(os.getenv("DATABASE_URL"))
    try:
        parsed_u = make_url(settings.DATABASE_URL)
        diag_info = (
            f"env_configured={db_env_configured}, driver={parsed_u.drivername}, "
            f"host={parsed_u.host}, port={parsed_u.port}, db={parsed_u.database}"
        )
    except Exception:
        diag_info = f"env_configured={db_env_configured}"

    logger.info(f"Initializing database connection ({diag_info}) -> {redacted_url}")

    if not db_env_configured and settings.ENVIRONMENT.lower() == "production":
        logger.error(
            "DATABASE_URL environment variable is NOT set! Falling back to default localhost URL will fail in production."
        )
    elif settings.ENVIRONMENT.lower() == "production" and ("localhost" in redacted_url or "127.0.0.1" in redacted_url):
        logger.error(
            "Production environment is configured with a localhost DATABASE_URL! "
            "Set DATABASE_URL and DATABASE_URL_SYNC in your cloud environment variables."
        )

    try:
        async with async_engine.begin() as conn:
            if not is_sqlite:
                logger.info("Enabling PostgreSQL extensions (uuid-ossp, pgvector)...")
                try:
                    await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'))
                    await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
                    logger.info("pgvector extension verified.")
                except Exception as e:
                    logger.warning(f"Could not execute CREATE EXTENSION: {e}")

            # Synchronize tables
            await conn.run_sync(Base.metadata.create_all)

            # SQLite column migration safety check
            if is_sqlite:
                try:
                    await conn.execute(text("ALTER TABLE jobs ADD COLUMN embedding JSON;"))
                except Exception:
                    pass

            logger.info("Database schema synchronized.")
    except Exception as e:
        logger.error(
            f"Database startup initialization failed for target '{redacted_url}': {type(e).__name__}: {e}. "
            "Server will still bind its HTTP port; /health/ready will report 503 until database connectivity is restored."
        )


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields an isolated asynchronous database session
    per incoming HTTP request.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
