"""
Recruiter Agent API Routes
Provides endpoints to trigger autonomous Gemini agent runs and inspect tool execution traces.
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.connection import get_db
from app.database.models import AgentExecution, ToolLog
from app.agent.schemas import (
    AgentRunRequest,
    AgentRunResponse,
    AgentExecutionStatusResponse,
    ToolLogItem
)
from app.agent.orchestrator import agent_orchestrator

router = APIRouter(prefix="/agent", tags=["Agent"])


@router.post("/run", response_model=AgentRunResponse, summary="Trigger Autonomous Recruiter Agent")
async def run_recruiter_agent(
    request: AgentRunRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Triggers the autonomous Recruiter Agent tool-calling workflow with Gemini function calling.
    Logs every tool invocation with exact millisecond latencies, and returns shortlisted candidates.
    """
    return await agent_orchestrator.run(request=request, db=db)


@router.get("/{execution_id}", response_model=AgentExecutionStatusResponse, summary="Get Execution Status & Tool Logs")
async def get_agent_execution(
    execution_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Retrieve execution status, turn counts, and step-by-step tool invocation traces."""
    query = select(AgentExecution).where(AgentExecution.id == execution_id)
    result = await db.execute(query)
    execution = result.scalar_one_or_none()

    if not execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent execution {execution_id} not found."
        )

    log_query = select(ToolLog).where(ToolLog.execution_id == execution_id).order_by(ToolLog.created_at)
    log_result = await db.execute(log_query)
    tool_logs = log_result.scalars().all()

    return AgentExecutionStatusResponse(
        id=execution.id,
        job_id=execution.job_id,
        status=execution.status,
        turn_count=execution.turn_count,
        total_tokens=execution.total_tokens,
        tool_calls=execution.tool_calls,
        logs=[
            ToolLogItem(
                tool_name=log.tool_name,
                input_parameters=log.input_parameters,
                output_result=log.output_result,
                execution_time_ms=log.execution_time_ms,
                created_at=log.created_at
            )
            for log in tool_logs
        ],
        execution_log=execution.execution_log,
        created_at=execution.created_at
    )
