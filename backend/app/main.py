import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.config import settings
from app.core.security import RateLimiterMiddleware, SensitiveDataLogFilter
from app.database.connection import init_db, get_db
from app.database.models import Candidate, Job, Match
from app.api.routes.health import router as health_router
from app.api import api_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger("recruiter_agent")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle hook for startup and shutdown procedures."""
    logger.info(f"Starting {settings.PROJECT_NAME} v{settings.VERSION} [{settings.ENVIRONMENT}]")
    await init_db()
    logger.info("Database initialized successfully.")
    yield
    logger.info(f"Shutting down {settings.PROJECT_NAME}")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "Production-Grade Recruiter Agent API featuring autonomous tool-calling LLM orchestration, "
        "pgvector semantic search, and deterministic explainable candidate ranking."
    ),
    debug=settings.DEBUG,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Sanitize unhandled exceptions in production so internal details are never leaked."""
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {type(exc).__name__}: {exc}")
    if settings.DEBUG:
        return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {str(exc)}"})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})

# Apply sensitive credential redaction filter to root loggers
logging.getLogger().addFilter(SensitiveDataLogFilter())

# Configure Rate Limiting Middleware
app.add_middleware(RateLimiterMiddleware, max_requests_per_minute=240, expensive_endpoints_limit=40)

# Configure CORS for Next.js frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Health & Diagnostics Router
app.include_router(health_router)

# Register Feature API Routes (Candidates, Jobs, Matches, Agent)
app.include_router(api_router)


@app.get("/", tags=["General"])
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "online",
        "documentation": "/docs",
        "health": "/health"
    }


@app.get("/api/stats", tags=["General"])
async def get_system_stats(db: AsyncSession = Depends(get_db)):
    """Provides high-level system aggregates for the recruiter dashboard."""
    cand_count = await db.scalar(select(func.count(Candidate.id))) or 0
    job_count = await db.scalar(select(func.count(Job.id))) or 0
    match_count = await db.scalar(select(func.count(Match.id))) or 0
    shortlisted_count = await db.scalar(select(func.count(Match.id)).where(Match.status == "shortlisted")) or 0

    return {
        "total_candidates": cand_count,
        "total_jobs": job_count,
        "total_matches_computed": match_count,
        "total_shortlisted": shortlisted_count
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
