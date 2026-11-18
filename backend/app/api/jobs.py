"""
Job Management and Analysis API Endpoints
Provides routes for AI job parsing with Gemini, job persistence, and retrieval.
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.connection import get_db
from app.database.models import Job
from app.schemas.job import JobDetail, JobCreate, JobAnalyzeRequest, JobAnalyzeResponse
from app.services.job_analyzer import job_analyzer
from app.services.embeddings import embeddings_service

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("/analyze", response_model=JobAnalyzeResponse, summary="Analyze Job Description with Gemini")
async def analyze_job_description(request: JobAnalyzeRequest):
    """
    Parses unstructured job description into structured criteria using
    Google Gemini API with non-hallucination guardrails and ontology fallback.
    """
    try:
        return await job_analyzer.analyze(request.description)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Job analysis failed: {str(e)}"
        )


@router.post("", response_model=JobDetail, status_code=status.HTTP_201_CREATED, summary="Create Job")
@router.post("/", response_model=JobDetail, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_job(
    job_in: JobCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Saves an analyzed job to PostgreSQL and generates a 384-dimensional dense
    vector embedding for semantic candidate matching. Avoids duplicate embedding generation.
    """
    # 1. Generate 384-d dense embedding from job text
    embedding_text = (
        f"Title: {job_in.title}. "
        f"Required Skills: {', '.join(job_in.required_skills)}. "
        f"Preferred Skills: {', '.join(job_in.preferred_skills)}. "
        f"Minimum Experience: {job_in.minimum_experience} years. "
        f"Description: {job_in.description}"
    )
    job_vector = embeddings_service.embed_text(embedding_text)

    # 2. Persist in database
    job = Job(
        title=job_in.title,
        description=job_in.description,
        required_skills=job_in.required_skills,
        preferred_skills=job_in.preferred_skills,
        minimum_experience=job_in.minimum_experience,
        location=job_in.location,
        embedding=job_vector
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    return job


@router.get("", response_model=List[JobDetail], summary="List Jobs")
@router.get("/", response_model=List[JobDetail], include_in_schema=False)
async def list_jobs(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """List all created recruitment jobs with pagination."""
    query = select(Job).offset(skip).limit(limit).order_by(Job.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{job_id}", response_model=JobDetail, summary="Get Job by ID")
async def get_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Retrieve details for a specific job by ID."""
    query = select(Job).where(Job.id == job_id)
    result = await db.execute(query)
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found."
        )
    return job
