"""
Database Connection & Session Management
Provides SQLAlchemy 2.0 async engine (asyncpg), synchronous engine,
session factories, and database initialization lifecycle handlers.
"""

import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncAttrs
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy import create_engine, text
from app.core.config import settings

logger = logging.getLogger("recruiter_agent.database")

is_sqlite = "sqlite" in settings.DATABASE_URL.lower()
is_sqlite_sync = "sqlite" in settings.DATABASE_URL_SYNC.lower()

# Async Engine (asyncpg for PostgreSQL / aiosqlite for SQLite)
async_engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG and not is_sqlite,
    future=True,
    **({"connect_args": {"check_same_thread": False}} if is_sqlite else {"pool_pre_ping": True})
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
