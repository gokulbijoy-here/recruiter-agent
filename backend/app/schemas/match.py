"""
Pydantic Schemas for Match Calculation, Execution, and Ranking
Structures inputs and outputs for deterministic candidate matching APIs.
"""

from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ScoreBreakdown(BaseModel):
    required_skill_score: float = Field(..., ge=0.0, le=100.0)
    preferred_skill_score: float = Field(..., ge=0.0, le=100.0)
    experience_score: float = Field(..., ge=0.0, le=100.0)
    semantic_score: float = Field(..., ge=0.0, le=100.0)
    weights: Dict[str, float]
    matched_required_skills: List[str] = []
    missing_required_skills: List[str] = []
    matched_preferred_skills: List[str] = []
    missing_preferred_skills: List[str] = []


class MatchCalculateRequest(BaseModel):
    candidate_id: UUID
    job_id: UUID


class MatchStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(pending|shortlisted|rejected|saved)$")


class MatchResponse(BaseModel):
    id: UUID
    candidate_id: UUID
    candidate_name: str
    candidate_role: str
    candidate_location: str
    candidate_experience_years: int
    job_id: UUID
    overall_score: float
    skill_score: float
    experience_score: float
    semantic_score: float
    breakdown: Dict[str, Any]
    explanation: str
    status: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class MatchRunItem(BaseModel):
    candidate_id: UUID
    name: str
    overall_score: float
    skill_score: float
    experience_score: float
    semantic_score: float
    matched_skills: List[str]
    missing_skills: List[str]


class MatchRunRequest(BaseModel):
    job_id: UUID
    top_k: int = Field(default=10, ge=1, le=50, json_schema_extra={"example": 10})


class MatchRunResponse(BaseModel):
    job_id: UUID
    total_candidates: int
    matches: List[MatchRunItem]
