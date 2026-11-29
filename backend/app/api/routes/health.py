"""
Health & Diagnostics API Route
Provides service liveness, readiness, and PostgreSQL + pgvector connection status.
"""

from datetime import datetime, timezone
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database.connection import get_db, is_sqlite
from app.core.config import settings

logger = logging.getLogger("recruiter_agent.health")

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Service Health Check")
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    Comprehensive health check verifying:
    1. FastAPI application liveness
    2. Database connectivity
    3. PostgreSQL pgvector extension availability
    """
    db_connected = False
    pgvector_ready = False
    db_type = "SQLite (Local Dev)" if is_sqlite else "PostgreSQL"

    try:
        # Check basic database connectivity
        result = await db.execute(text("SELECT 1;"))
        if result.scalar() == 1:
            db_connected = True

        # Check pgvector extension on PostgreSQL
        if not is_sqlite:
            vec_check = await db.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector';")
            )
            pgvector_ready = vec_check.scalar() is not None
            if pgvector_ready:
                db_type = "PostgreSQL + pgvector"
        else:
            pgvector_ready = True  # Simulated in-memory for local SQLite dev

    except Exception as e:
        logger.error(f"Health check database error: {e}")
        db_connected = False

    overall_status = "healthy" if db_connected else "degraded"

    return {
        "status": overall_status,
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "debug": settings.DEBUG,
        "database_backend": db_type,
        "database_connected": db_connected,
        "vector_search_ready": pgvector_ready,
        "local_embeddings_enabled": not settings.DISABLE_LOCAL_EMBEDDINGS,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@router.get("/health/live", summary="Kubernetes / Docker Liveness Probe")
async def liveness_probe():
    """Simple ping returning 200 OK if FastAPI process is alive."""
    return {"status": "alive", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/health/ready", summary="Kubernetes / Docker Readiness Probe")
async def readiness_probe(db: AsyncSession = Depends(get_db)):
    """Readiness probe verifying database connectivity before accepting traffic."""
    try:
        await db.execute(text("SELECT 1;"))
        return {"status": "ready", "timestamp": datetime.now(timezone.utc).isoformat()}
    except Exception as e:
        logger.error(f"Readiness probe failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service not ready"
        )
