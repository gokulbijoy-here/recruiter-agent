"""
Pydantic Schemas for Candidate Data & Semantic Search
Validates inputs and structures JSON responses for Candidate Management APIs.
"""

from typing import List, Optional, Union
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class CandidateBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=255, json_schema_extra={"example": "Elena Rostova"})
    email: EmailStr = Field(..., json_schema_extra={"example": "elena.rostova@techmail.com"})
    location: str = Field(..., min_length=2, max_length=255, json_schema_extra={"example": "San Francisco, CA (Hybrid)"})
    experience_years: int = Field(..., ge=0, le=60, json_schema_extra={"example": 6})
    education: str = Field(..., min_length=2, max_length=500, json_schema_extra={"example": "B.S. in Computer Science, UC Berkeley"})
    current_role: str = Field(..., min_length=2, max_length=255, json_schema_extra={"example": "Senior AI Backend Engineer"})
    skills: List[str] = Field(..., min_length=1, json_schema_extra={"example": ["Python", "FastAPI", "PostgreSQL", "Docker", "pgvector"]})


class CandidateCreate(CandidateBase):
    resume_text: str = Field(..., min_length=20, json_schema_extra={"example": "Senior Backend Engineer with 6 years of experience specializing in high-throughput Python microservices..."})
    embedding: Optional[List[float]] = None


class CandidateSummary(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    location: str
    experience_years: int
    current_role: str
    skills: List[str]
    semantic_distance: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class CandidateDetail(CandidateBase):
    id: UUID
    resume_text: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CandidateSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, json_schema_extra={"example": "Python backend developer with FastAPI and PostgreSQL experience"})
    top_k: Optional[int] = Field(default=5, ge=1, le=50, json_schema_extra={"example": 5})
    limit: Optional[int] = Field(default=None, ge=1, le=50)
    minimum_experience: Optional[int] = Field(default=0, ge=0)
    required_skills: Optional[List[str]] = Field(default=None)
    location: Optional[str] = None


# Alias for backwards compatibility
CandidateSearchFilter = CandidateSearchRequest


class CandidateSearchResultItem(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    location: str
    current_role: str
    experience_years: int
    education: str
    skills: List[str]
    similarity_score: float
    distance: float
    semantic_distance: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class CandidateSearchResponse(BaseModel):
    query: str
    top_k: int
    total_found: int
    candidates: List[CandidateSearchResultItem]


class CandidateSeedResponse(BaseModel):
    status: str
    message: str
    seeded_count: int
    total_candidates: int


class CandidateReindexResponse(BaseModel):
    status: str
    message: str
    reindexed_count: int


class CandidateExplainRequest(BaseModel):
    job_id: Union[UUID, str, int] = Field(..., description="Job UUID or identifier to evaluate candidate fit against.")


class CandidateExplainResponse(BaseModel):
    candidate_id: Union[str, int]
    job_id: Union[str, int]
    explanation: str
    matched_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
