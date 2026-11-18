import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.deps import get_db
from app.models.match import Match
from app.models.candidate import Candidate
from app.models.job import Job
from app.schemas.match import (
    MatchResponse,
    MatchStatusUpdateRequest,
    MatchCalculateRequest,
    MatchRunRequest,
    MatchRunResponse,
    MatchRunItem
)
from app.services.matching import matching_engine, matching_engine as matching_service
from app.services.embeddings import embeddings_service
from app.services.candidate_service import candidate_service

router = APIRouter(prefix="/matches", tags=["Matches"])


@router.post("/calculate", response_model=MatchResponse)
async def calculate_candidate_match_endpoint(
    request: MatchCalculateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Computes a deterministic match score and breakdown between a candidate and a job.
    Saves or updates the Match record in the database.
    """
    cand = await db.get(Candidate, request.candidate_id)
    if not cand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found.")

    job = await db.get(Job, request.job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    eval_result = matching_service.evaluate_candidate(candidate=cand, job=job)

    # Check for existing match record
    query = select(Match).where(
        Match.candidate_id == cand.id,
        Match.job_id == job.id
    )
    result = await db.execute(query)
    match_obj = result.scalar_one_or_none()

    explanation = (
        f"Candidate {cand.name} scored {eval_result['overall_score']}% overall match. "
        + " ".join(eval_result["evidence_points"])
    )

    if match_obj:
        match_obj.overall_score = eval_result["overall_score"]
        match_obj.skill_score = eval_result["skill_score"]
        match_obj.experience_score = eval_result["experience_score"]
        match_obj.semantic_score = eval_result["semantic_score"]
        match_obj.breakdown = eval_result
        match_obj.explanation = explanation
    else:
        match_obj = Match(
            candidate_id=cand.id,
            job_id=job.id,
            overall_score=eval_result["overall_score"],
            skill_score=eval_result["skill_score"],
            experience_score=eval_result["experience_score"],
            semantic_score=eval_result["semantic_score"],
            breakdown=eval_result,
            explanation=explanation,
            status="shortlisted" if eval_result["overall_score"] >= 65.0 else "pending"
        )
        db.add(match_obj)

    await db.commit()
    await db.refresh(match_obj)

    return MatchResponse(
        id=match_obj.id,
        candidate_id=cand.id,
        candidate_name=cand.name,
        candidate_role=cand.current_role,
        candidate_location=cand.location,
        candidate_experience_years=cand.experience_years,
        job_id=job.id,
        overall_score=match_obj.overall_score,
        skill_score=match_obj.skill_score,
        experience_score=match_obj.experience_score,
        semantic_score=match_obj.semantic_score,
        breakdown=match_obj.breakdown or {},
        explanation=match_obj.explanation,
        status=match_obj.status,
        created_at=match_obj.created_at
    )


@router.get("/job/{job_id}", response_model=List[MatchResponse])
async def get_matches_for_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Fetch all candidate matches evaluated for a specific job."""
    query = (
        select(Match, Candidate)
        .join(Candidate, Match.candidate_id == Candidate.id)
        .where(Match.job_id == job_id)
        .order_by(Match.overall_score.desc())
    )
    result = await db.execute(query)
    rows = result.all()
    
    matches_list = []
    for match_obj, cand_obj in rows:
        matches_list.append(
            MatchResponse(
                id=match_obj.id,
                candidate_id=cand_obj.id,
                candidate_name=cand_obj.name,
                candidate_role=cand_obj.current_role,
                candidate_location=cand_obj.location,
                candidate_experience_years=cand_obj.experience_years,
                job_id=match_obj.job_id,
                overall_score=match_obj.overall_score,
                skill_score=match_obj.skill_score,
                experience_score=match_obj.experience_score,
                semantic_score=match_obj.semantic_score,
                breakdown=match_obj.breakdown or {},
                explanation=match_obj.explanation,
                status=match_obj.status,
                created_at=match_obj.created_at
            )
        )
    return matches_list


@router.patch("/{match_id}/status", response_model=MatchResponse)
async def update_match_status(
    match_id: uuid.UUID,
    status_update: MatchStatusUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    """Update candidate decision status (e.g. 'shortlisted', 'rejected', 'saved')."""
    query = (
        select(Match, Candidate)
        .join(Candidate, Match.candidate_id == Candidate.id)
        .where(Match.id == match_id)
    )
    result = await db.execute(query)
    row = result.first()
    
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match record {match_id} not found."
        )
    
    match_obj, cand_obj = row
    match_obj.status = status_update.status
    await db.commit()
    await db.refresh(match_obj)
    
    return MatchResponse(
        id=match_obj.id,
        candidate_id=cand_obj.id,
        candidate_name=cand_obj.name,
        candidate_role=cand_obj.current_role,
        candidate_location=cand_obj.location,
        candidate_experience_years=cand_obj.experience_years,
        job_id=match_obj.job_id,
        overall_score=match_obj.overall_score,
        skill_score=match_obj.skill_score,
        experience_score=match_obj.experience_score,
        semantic_score=match_obj.semantic_score,
        breakdown=match_obj.breakdown or {},
        explanation=match_obj.explanation,
        status=match_obj.status,
        created_at=match_obj.created_at
    )


@router.post("/run", response_model=MatchRunResponse, summary="Execute Matching Engine Workflow")
async def run_matching_workflow(
    request: MatchRunRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Executes the complete deterministic candidate matching workflow for a job:
    1. Retrieves job from database.
    2. Ensures job dense embedding exists (generates if missing).
    3. Retrieves candidates via pgvector semantic vector search.
    4. Evaluates required skills, preferred skills, experience, and semantic similarity.
    5. Calculates overall deterministic scores and ranks candidates.
    6. Persists/updates match records in PostgreSQL.
    7. Returns ranked candidates with score breakdown and skill gap analysis.
    """
    job = await db.get(Job, request.job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {request.job_id} not found."
        )

    # Ensure job has 384-d dense embedding
    if job.embedding is None:
        emb_text = f"Title: {job.title}. Required: {', '.join(job.required_skills)}. Description: {job.description}"
        job.embedding = embeddings_service.embed_text(emb_text)
        await db.commit()

    # Retrieve all candidate profiles to evaluate
    cand_query = select(Candidate)
    cand_result = await db.execute(cand_query)
    all_candidates = cand_result.scalars().all()

    if not all_candidates:
        return MatchRunResponse(
            job_id=job.id,
            total_candidates=0,
            matches=[]
        )

    # Evaluate each candidate deterministically
    evaluated = []
    for cand in all_candidates:
        eval_res = matching_engine.evaluate_candidate(
            candidate=cand,
            job=job,
            candidate_vector=cand.embedding,
            job_vector=job.embedding
        )
        evaluated.append((cand, eval_res))

    # Rank by overall_score descending
    evaluated.sort(key=lambda x: x[1]["overall_score"], reverse=True)
    top_matches = evaluated[:request.top_k]

    # Save or update match records in the database
    match_items = []
    for cand, eval_res in top_matches:
        query = select(Match).where(
            Match.candidate_id == cand.id,
            Match.job_id == job.id
        )
        res = await db.execute(query)
        match_record = res.scalar_one_or_none()

        explanation = (
            f"Candidate {cand.name} scored {eval_res['overall_score']}% overall match. "
            + " ".join(eval_res["evidence_points"])
        )

        if match_record:
            match_record.overall_score = eval_res["overall_score"]
            match_record.skill_score = eval_res["skill_score"]
            match_record.experience_score = eval_res["experience_score"]
            match_record.semantic_score = eval_res["semantic_score"]
            match_record.breakdown = eval_res
            match_record.explanation = explanation
        else:
            match_record = Match(
                candidate_id=cand.id,
                job_id=job.id,
                overall_score=eval_res["overall_score"],
                skill_score=eval_res["skill_score"],
                experience_score=eval_res["experience_score"],
                semantic_score=eval_res["semantic_score"],
                breakdown=eval_res,
                explanation=explanation,
                status="shortlisted" if eval_res["overall_score"] >= 65.0 else "pending"
            )
            db.add(match_record)

        match_items.append(
            MatchRunItem(
                candidate_id=cand.id,
                name=cand.name,
                overall_score=eval_res["overall_score"],
                skill_score=eval_res["skill_score"],
                experience_score=eval_res["experience_score"],
                semantic_score=eval_res["semantic_score"],
                matched_skills=eval_res["matched_skills"],
                missing_skills=eval_res["missing_skills"]
            )
        )

    await db.commit()

    return MatchRunResponse(
        job_id=job.id,
        total_candidates=len(match_items),
        matches=match_items
    )
