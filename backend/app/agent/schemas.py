"""
Pydantic Schemas for Recruiter Agent Function Calling and Execution
Defines strictly-typed tool arguments, tool outputs, and agent API schemas.
"""

from typing import List, Dict, Any, Optional, Union
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, model_validator


# -------------------------------------------------------------------------
# Tool Input Schemas
# -------------------------------------------------------------------------

class AnalyzeJobDescriptionInput(BaseModel):
    job_description: str = Field(..., min_length=20, description="Raw job description text to parse into structured criteria.")


class SearchCandidatesInput(BaseModel):
    search_query: str = Field(..., min_length=2, description="Semantic text query describing the role and required qualifications.")
    top_k: int = Field(default=5, ge=1, le=50, description="Maximum number of candidate records to retrieve.")
    required_skills: Optional[List[str]] = Field(default=None, description="Optional list of mandatory technical skills to filter by.")
    minimum_experience: Optional[int] = Field(default=0, ge=0, description="Minimum years of professional experience required.")


class CalculateCandidateMatchInput(BaseModel):
    candidate_ids: List[str] = Field(..., min_length=1, description="List of candidate UUID strings to evaluate.")
    job_requirements: Dict[str, Any] = Field(..., description="Dictionary containing required_skills, preferred_skills, minimum_experience, and title.")


class ShortlistCandidatesInput(BaseModel):
    candidate_ids: List[str] = Field(..., min_length=1, description="List of candidate UUID strings to shortlist.")
    job_id: str = Field(..., description="UUID of the job description.")
    maximum_candidates: int = Field(default=5, ge=1, le=20, description="Maximum number of candidates to shortlist.")


class ExplainCandidateMatchInput(BaseModel):
    candidate_id: str = Field(..., description="UUID of the candidate to explain.")
    job_id: str = Field(..., description="UUID of the job description.")


# -------------------------------------------------------------------------
# Agent API Request & Response Schemas
# -------------------------------------------------------------------------

class AgentRunRequest(BaseModel):
    job_description: Optional[str] = Field(default=None, description="Raw job description text.")
    instruction: Optional[str] = Field(default=None, description="Natural-language instruction for the recruiter agent.")
    top_k: int = Field(default=5, ge=1, le=20, description="Target shortlist size.")
    # Compatibility aliases
    max_shortlist_size: Optional[int] = Field(default=None, ge=1, le=20)
    min_score_threshold: Optional[float] = Field(default=65.0, ge=0.0, le=100.0)

    @model_validator(mode="after")
    def check_inputs(self):
        if not self.job_description and not self.instruction:
            raise ValueError("Either 'job_description' or 'instruction' must be provided.")
        if self.max_shortlist_size is not None:
            self.top_k = self.max_shortlist_size
        return self


class ToolLogItem(BaseModel):
    tool_name: str
    input_parameters: Dict[str, Any]
    output_result: Dict[str, Any]
    execution_time_ms: float
    created_at: Optional[datetime] = None


class AgentRunResponse(BaseModel):
    execution_id: Union[UUID, str]
    job_id: Optional[Union[UUID, str]] = None
    status: str
    summary: str
    job_analysis: Optional[Dict[str, Any]] = None
    candidates: List[Dict[str, Any]] = []
    matches: List[Dict[str, Any]] = []  # Frontend compatibility
    tool_calls: List[Dict[str, Any]] = []
    shortlisted_count: int = 0
    turn_count: int = 0
    total_tokens: int = 0
    execution_time: float = 0.0
    execution_log: Optional[str] = None
    created_at: Optional[datetime] = None

    def __getitem__(self, item):
        """Allows dictionary subscript access for backwards compatibility with tests."""
        return getattr(self, item)


class AgentExecutionStatusResponse(BaseModel):
    id: UUID
    job_id: Optional[UUID] = None
    status: str
    turn_count: int
    total_tokens: int
    tool_calls: List[Dict[str, Any]]
    logs: List[ToolLogItem]
    execution_log: Optional[str] = None
    created_at: Optional[datetime] = None
