from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class AgentRunRequest(BaseModel):
    job_description: str = Field(..., min_length=30)
    job_title: Optional[str] = None
    max_shortlist_size: int = Field(default=5, ge=1, le=20)
    min_score_threshold: float = Field(default=65.0, ge=0.0, le=100.0)


class ToolLogItem(BaseModel):
    tool_name: str
    input_parameters: Dict[str, Any]
    output_result: Dict[str, Any]
    execution_time_ms: int
    created_at: Optional[datetime] = None


class AgentRunResponse(BaseModel):
    execution_id: UUID
    job_id: UUID
    status: str
    turn_count: int
    total_tokens: int
    shortlisted_count: int
    matches: List[Dict[str, Any]]
    execution_log: Optional[str]
    created_at: datetime


class AgentExecutionStatusResponse(BaseModel):
    id: UUID
    job_id: UUID
    status: str
    turn_count: int
    total_tokens: int
    tool_calls: List[Dict[str, Any]]
    logs: List[ToolLogItem]
    execution_log: Optional[str]
    created_at: datetime
