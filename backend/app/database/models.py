"""
SQLAlchemy 2.0 Database Models
Defines relational schemas for Candidates, Jobs, Matches, and AgentExecutions
with 384-dimensional dense vector embeddings powered by pgvector.
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import String, Integer, Float, Text, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym
from app.database.connection import Base
from app.core.config import settings
from app.database.vector_type import VectorType

is_sqlite = "sqlite" in settings.DATABASE_URL.lower()
JSON_COLUMN_TYPE = JSON if is_sqlite else JSONB


class Candidate(Base):
    """
    Candidate entity storing verified profile data, career history,
    skills, resume text, and 384-dimensional dense vector embeddings.
    """
    __tablename__ = "candidates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    current_role: Mapped[str] = mapped_column(String(255), nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    education: Mapped[str] = mapped_column(String(500), nullable=False)
    skills: Mapped[list] = mapped_column(JSON_COLUMN_TYPE, default=list, nullable=False)
    resume_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(VectorType(dim=384), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    matches: Mapped[List["Match"]] = relationship(
        "Match", back_populates="candidate", cascade="all, delete-orphan"
    )
    chunks: Mapped[List["CandidateDocumentChunk"]] = relationship(
        "CandidateDocumentChunk", back_populates="candidate", cascade="all, delete-orphan", order_by="CandidateDocumentChunk.chunk_index"
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "email": self.email,
            "location": self.location,
            "current_role": self.current_role,
            "experience_years": self.experience_years,
            "education": self.education,
            "skills": self.skills,
            "resume_text": self.resume_text,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class CandidateDocumentChunk(Base):
    """
    CandidateDocumentChunk entity storing granular chunks of candidate resumes
    and their 384-dimensional dense vector embeddings for RAG retrieval.
    """
    __tablename__ = "candidate_document_chunks"
    __table_args__ = (
        UniqueConstraint("candidate_id", "chunk_index", name="unique_candidate_chunk_index"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(VectorType(dim=384), nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    candidate: Mapped["Candidate"] = relationship("Candidate", back_populates="chunks")

    def to_dict(self):
        return {
            "id": str(self.id),
            "candidate_id": str(self.candidate_id),
            "chunk_text": self.chunk_text,
            "chunk_index": self.chunk_index,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Job(Base):
    """
    Job entity representing open roles, extracted skills, experience requirements,
    and semantic 384-dimensional dense vector embeddings.
    """
    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list] = mapped_column(JSON_COLUMN_TYPE, default=list, nullable=False)
    preferred_skills: Mapped[list] = mapped_column(JSON_COLUMN_TYPE, default=list, nullable=False)
    minimum_experience: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    location: Mapped[str] = mapped_column(String(255), default="Remote", nullable=False)
    embedding = mapped_column(VectorType(dim=384), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    matches: Mapped[List["Match"]] = relationship(
        "Match", back_populates="job", cascade="all, delete-orphan"
    )
    executions: Mapped[List["AgentExecution"]] = relationship(
        "AgentExecution", back_populates="job", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "title": self.title,
            "description": self.description,
            "required_skills": self.required_skills,
            "preferred_skills": self.preferred_skills,
            "minimum_experience": self.minimum_experience,
            "location": self.location,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Match(Base):
    """
    Match entity recording calculated candidate-job match metrics,
    deterministic score breakdowns, verifiable citations, and recruiter status.
    """
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("candidate_id", "job_id", name="unique_candidate_job_match"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    skill_score: Mapped[float] = mapped_column(Float, nullable=False)
    experience_score: Mapped[float] = mapped_column(Float, nullable=False)
    semantic_score: Mapped[float] = mapped_column(Float, nullable=False)
    breakdown: Mapped[dict] = mapped_column(JSON_COLUMN_TYPE, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    candidate: Mapped["Candidate"] = relationship("Candidate", back_populates="matches")
    job: Mapped["Job"] = relationship("Job", back_populates="matches")

    def to_dict(self):
        return {
            "id": str(self.id),
            "candidate_id": str(self.candidate_id),
            "job_id": str(self.job_id),
            "overall_score": round(self.overall_score, 2),
            "skill_score": round(self.skill_score, 2),
            "experience_score": round(self.experience_score, 2),
            "semantic_score": round(self.semantic_score, 2),
            "breakdown": self.breakdown,
            "explanation": self.explanation,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class AgentExecution(Base):
    """
    AgentExecution entity tracking autonomous recruiter agent runs,
    tool invocation traces, turn counts, and final shortlists.
    """
    __tablename__ = "agent_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(50), default="running", nullable=False, index=True
    )  # 'running', 'completed', 'failed', 'timeout_aborted'
    turn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tool_calls: Mapped[list] = mapped_column(JSON_COLUMN_TYPE, default=list, nullable=False)
    execution_log: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Compatibility alias for execution_status
    execution_status = synonym("status")

    # Relationships
    job: Mapped["Job"] = relationship("Job", back_populates="executions")
    logs: Mapped[List["ToolLog"]] = relationship(
        "ToolLog", back_populates="execution", cascade="all, delete-orphan", order_by="ToolLog.created_at"
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "job_id": str(self.job_id),
            "status": self.status,
            "execution_status": self.status,
            "turn_count": self.turn_count,
            "total_tokens": self.total_tokens,
            "tool_calls": self.tool_calls,
            "execution_log": self.execution_log,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class ToolLog(Base):
    """
    ToolLog entity recording individual tool executions with precise millisecond latencies,
    input arguments, and output artifacts for auditability.
    """
    __tablename__ = "tool_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False)
    input_parameters: Mapped[dict] = mapped_column(JSON_COLUMN_TYPE, default=dict, nullable=False)
    output_result: Mapped[dict] = mapped_column(JSON_COLUMN_TYPE, default=dict, nullable=False)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    execution: Mapped["AgentExecution"] = relationship("AgentExecution", back_populates="logs")

    def to_dict(self):
        return {
            "id": str(self.id),
            "execution_id": str(self.execution_id),
            "tool_name": self.tool_name,
            "input_parameters": self.input_parameters,
            "output_result": self.output_result,
            "execution_time_ms": round(self.execution_time_ms, 2),
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
