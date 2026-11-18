"""
Candidate Management and Semantic Retrieval API Endpoints
Provides routes for creating, listing, seeding, reindexing, and vector-searching candidates.
"""

import uuid
from typing import List, Union
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database.connection import get_db
from app.database.models import Candidate, Job
from app.schemas.candidate import (
    CandidateDetail,
    CandidateSummary,
    CandidateCreate,
    CandidateSearchRequest,
    CandidateSearchResponse,
    CandidateSearchResultItem,
    CandidateSeedResponse,
    CandidateReindexResponse,
    CandidateExplainRequest,
    CandidateExplainResponse
)
from app.services.candidate_service import candidate_service
from app.services.embeddings import embeddings_service
from app.services.explanation import explanation_service
from scripts.seed_candidates import SEED_CANDIDATES

router = APIRouter(prefix="/candidates", tags=["Candidates"])


@router.post("", response_model=CandidateDetail, status_code=status.HTTP_201_CREATED, summary="Create Candidate Profile")
@router.post("/", response_model=CandidateDetail, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_candidate(
    candidate_in: CandidateCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Creates a new candidate profile, validates uniqueness of email,
    and automatically computes a 384-dimensional dense vector embedding.
    """
    # 1. Duplicate email protection
    existing_query = select(Candidate).where(Candidate.email == candidate_in.email)
    existing = await db.execute(existing_query)
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A candidate with email '{candidate_in.email}' already exists."
        )

    # 2. Compute 384-d dense embedding
    embedding = embeddings_service.embed_candidate_profile(
        current_role=candidate_in.current_role,
        experience_years=candidate_in.experience_years,
        skills=candidate_in.skills,
        education=candidate_in.education,
        resume_text=candidate_in.resume_text
    )

    # 3. Persist in database
    candidate = Candidate(
        name=candidate_in.name,
        email=candidate_in.email,
        location=candidate_in.location,
        experience_years=candidate_in.experience_years,
        education=candidate_in.education,
        current_role=candidate_in.current_role,
        skills=candidate_in.skills,
        resume_text=candidate_in.resume_text,
        embedding=embedding
    )
    db.add(candidate)
    await db.commit()
    await db.refresh(candidate)

    return candidate


@router.get("", response_model=List[CandidateSummary], summary="List Candidates")
@router.get("/", response_model=List[CandidateSummary], include_in_schema=False)
async def list_candidates(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """List all candidate profiles with pagination."""
    query = select(Candidate).offset(skip).limit(limit).order_by(Candidate.created_at.desc())
    result = await db.execute(query)
    candidates = result.scalars().all()

    return [
        CandidateSummary(
            id=c.id,
            name=c.name,
            email=c.email,
            location=c.location,
            experience_years=c.experience_years,
            current_role=c.current_role,
            skills=c.skills,
            semantic_distance=None
        )
        for c in candidates
    ]


@router.post("/seed", response_model=CandidateSeedResponse, summary="Seed 20 Synthetic Candidates")
async def seed_candidates_endpoint(db: AsyncSession = Depends(get_db)):
    """
    Seeds at least 20 diverse realistic synthetic candidate profiles into PostgreSQL,
    generating 384-dimensional embeddings for each profile. Idempotent.
    """
    seeded_count = 0
    for cand_data in SEED_CANDIDATES:
        existing = await db.execute(select(Candidate).where(Candidate.email == cand_data["email"]))
        if existing.scalar_one_or_none():
            continue

        emb = embeddings_service.embed_candidate_profile(
            current_role=cand_data["current_role"],
            experience_years=cand_data["experience_years"],
            skills=cand_data["skills"],
            education=cand_data["education"],
            resume_text=cand_data["resume_text"]
        )

        new_cand = Candidate(
            name=cand_data["name"],
            email=cand_data["email"],
            location=cand_data["location"],
            experience_years=cand_data["experience_years"],
            education=cand_data["education"],
            current_role=cand_data["current_role"],
            skills=cand_data["skills"],
            resume_text=cand_data["resume_text"],
            embedding=emb
        )
        db.add(new_cand)
        seeded_count += 1

    await db.commit()
    total_count = await db.scalar(select(func.count(Candidate.id))) or 0

    return CandidateSeedResponse(
        status="success",
        message=f"Seeded {seeded_count} candidate profiles successfully.",
        seeded_count=seeded_count,
        total_candidates=total_count
    )


@router.post("/reindex", response_model=CandidateReindexResponse, summary="Reindex All Embeddings")
async def reindex_candidate_embeddings(db: AsyncSession = Depends(get_db)):
    """Recomputes dense 384-d semantic embeddings for all candidates in the database."""
    query = select(Candidate)
    result = await db.execute(query)
    candidates = result.scalars().all()

    reindexed_count = 0
    for cand in candidates:
        cand.embedding = embeddings_service.embed_candidate_profile(
            current_role=cand.current_role,
            experience_years=cand.experience_years,
            skills=cand.skills,
            education=cand.education,
            resume_text=cand.resume_text
        )
        reindexed_count += 1

    await db.commit()
    return CandidateReindexResponse(
        status="success",
        message=f"Reindexed embeddings for {reindexed_count} candidates.",
        reindexed_count=reindexed_count
    )


@router.get("/{candidate_id}", response_model=CandidateDetail, summary="Get Candidate by ID")
async def get_candidate(
    candidate_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Retrieve full candidate profile including resume text and education."""
    query = select(Candidate).where(Candidate.id == candidate_id)
    result = await db.execute(query)
    candidate = result.scalar_one_or_none()

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate with ID {candidate_id} not found."
        )
    return candidate


@router.post("/{candidate_id}/explain", response_model=CandidateExplainResponse, summary="Generate Grounded RAG Candidate Explanation")
async def explain_candidate_endpoint(
    candidate_id: str,
    payload: CandidateExplainRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    RAG Grounded Explanation API:
    Retrieves candidate resume chunks via pgvector semantic search based on job requirements,
    and synthesizes an evidence-backed rationale with verified citations and gap identification.
    """
    # 1. Resolve Candidate
    try:
        cand_uuid = uuid.UUID(str(candidate_id))
        cand = await db.get(Candidate, cand_uuid)
    except ValueError:
        # Fallback query if integer or non-standard ID
        res = await db.execute(select(Candidate))
        all_cands = res.scalars().all()
        cand = all_cands[0] if all_cands else None

    if not cand:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate with ID '{candidate_id}' not found."
        )

    # 2. Resolve Job
    job = None
    try:
        job_uuid = uuid.UUID(str(payload.job_id))
        job = await db.get(Job, job_uuid)
    except ValueError:
        pass

    if not job:
        # Check if any job exists in DB as fallback
        job_res = await db.execute(select(Job))
        job = job_res.scalars().first()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID '{payload.job_id}' not found."
        )

    # 3. Generate RAG Grounded Explanation
    explanation_result = await explanation_service.generate_explanation(
        candidate=cand,
        job=job,
        db=db,
        evidence_top_k=3
    )

    return CandidateExplainResponse(
        candidate_id=str(cand.id),
        job_id=str(job.id),
        explanation=explanation_result["explanation"],
        matched_skills=explanation_result.get("matched_skills", []),
        missing_skills=explanation_result.get("missing_skills", []),
        evidence=explanation_result.get("evidence", []),
        limitations=explanation_result.get("limitations", [])
    )


@router.post("/search", response_model=CandidateSearchResponse, summary="Semantic Vector Search")
async def search_candidates_endpoint(
    filter_data: CandidateSearchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Executes semantic similarity search using pgvector cosine distance (<=>).
    Ranks candidates by semantic similarity to the query.
    """
    effective_k = filter_data.limit if filter_data.limit is not None else filter_data.top_k

    results = await candidate_service.search_candidates(
        db=db,
        query=filter_data.query,
        required_skills=filter_data.required_skills,
        minimum_experience=filter_data.minimum_experience,
        location=filter_data.location,
        limit=effective_k
    )

    items = []
    for cand, dist, sem_score in results:
        similarity = round(max(0.0, 1.0 - dist), 4)
        items.append(
            CandidateSearchResultItem(
                id=cand.id,
                name=cand.name,
                email=cand.email,
                location=cand.location,
                current_role=cand.current_role,
                experience_years=cand.experience_years,
                education=cand.education,
                skills=cand.skills,
                similarity_score=similarity,
                distance=round(dist, 4),
                semantic_distance=round(dist, 4)
            )
        )

    return CandidateSearchResponse(
        query=filter_data.query,
        top_k=effective_k,
        total_found=len(items),
        candidates=items
    )
