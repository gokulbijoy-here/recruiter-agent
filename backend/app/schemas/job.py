"""
Pydantic Schemas for Job Description Analysis and Management
Structures inputs and outputs for Gemini extraction and PostgreSQL storage.
"""

from typing import List, Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class JobAnalyzeRequest(BaseModel):
    description: str = Field(
        ...,
        min_length=20,
        max_length=50000,
        json_schema_extra={
            "example": "We are looking for a Senior AI Backend Engineer with 5+ years of experience in Python, FastAPI, and PostgreSQL..."
        }
    )


class JobAnalyzeResponse(BaseModel):
    title: str = Field(..., json_schema_extra={"example": "Senior AI Backend Engineer"})
    summary: Optional[str] = Field(default=None, json_schema_extra={"example": "Lead engineering of high-throughput vector retrieval microservices."})
    required_skills: List[str] = Field(default=[], json_schema_extra={"example": ["Python", "FastAPI", "PostgreSQL", "Docker"]})
    preferred_skills: List[str] = Field(default=[], json_schema_extra={"example": ["pgvector", "LangChain", "Redis"]})
    minimum_experience: int = Field(default=0, ge=0, json_schema_extra={"example": 5})
    maximum_experience: Optional[int] = Field(default=None, ge=0, json_schema_extra={"example": 10})
    education_requirements: Optional[str] = Field(default=None, json_schema_extra={"example": "B.S. in Computer Science or equivalent"})
    location: Optional[str] = Field(default="Remote", json_schema_extra={"example": "San Francisco, CA (Hybrid)"})
    employment_type: Optional[str] = Field(default="Full-time", json_schema_extra={"example": "Full-time"})
    responsibilities: List[str] = Field(default=[], json_schema_extra={"example": ["Architect async APIs", "Scale vector search pipeline"]})


class JobBase(BaseModel):
    title: str = Field(..., json_schema_extra={"example": "Senior AI Backend Engineer"})
    description: str = Field(..., min_length=20)
    required_skills: List[str] = Field(default=[], json_schema_extra={"example": ["Python", "FastAPI", "PostgreSQL"]})
    preferred_skills: List[str] = Field(default=[], json_schema_extra={"example": ["pgvector", "Docker", "AWS"]})
    minimum_experience: int = Field(default=0, ge=0, json_schema_extra={"example": 4})
    location: str = Field(default="Remote", json_schema_extra={"example": "Remote / US"})


class JobCreate(JobBase):
    pass


class JobDetail(JobBase):
    id: UUID
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
