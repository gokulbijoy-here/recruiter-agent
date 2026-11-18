from fastapi import APIRouter
from app.api.candidates import router as candidates_router
from app.api.jobs import router as jobs_router
from app.api.matches import router as matches_router
from app.api.agent import router as agent_router

api_router = APIRouter(prefix="/api")
api_router.include_router(jobs_router)
api_router.include_router(candidates_router)
api_router.include_router(matches_router)
api_router.include_router(agent_router)

__all__ = ["api_router"]
