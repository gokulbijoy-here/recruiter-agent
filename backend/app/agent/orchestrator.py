"""
Autonomous Recruiter Agent Orchestrator
Drives the Gemini function-calling ReAct loop, enforces turn limits (max 6),
dispatches strictly-typed tools, and audits every step in PostgreSQL.
"""

import time
import uuid
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.database.models import AgentExecution, ToolLog, Job, Candidate, Match
from app.agent.prompts import RECRUITER_AGENT_SYSTEM_PROMPT, get_gemini_tools
from app.agent.tools import dispatch_tool_call
from app.agent.schemas import AgentRunRequest, AgentRunResponse, ToolLogItem

logger = logging.getLogger("recruiter_agent.orchestrator")


class AgentOrchestrator:
    """
    Orchestrates the autonomous multi-turn ReAct recruitment agent loop.
    Supports Google Gemini API native tool calling with deterministic safety bounds.
    """

    def __init__(self, db_or_max_turns=None, max_turns: Optional[int] = None):
        if isinstance(db_or_max_turns, int):
            self.max_turns = db_or_max_turns
            self._db = None
        elif db_or_max_turns is not None:
            self._db = db_or_max_turns
            self.max_turns = max_turns or settings.MAX_AGENT_TURNS
        else:
            self._db = None
            self.max_turns = max_turns or settings.MAX_AGENT_TURNS

    async def run(
        self,
        request: Optional[Any] = None,
        db: Optional[AsyncSession] = None,
        **kwargs
    ) -> AgentRunResponse:
        """
        Executes the recruitment workflow for a job description or recruiter instruction.
        Flexible signature accepting AgentRunRequest or keyword arguments (job_description=...).
        """
        target_db = db or self._db
        if target_db is None:
            raise ValueError("AsyncSession database connection must be provided to AgentOrchestrator.run()")

        if request is None or isinstance(request, dict):
            combined_args = {**(request or {}), **kwargs}
            req_obj = AgentRunRequest(**combined_args)
        elif isinstance(request, AgentRunRequest):
            req_obj = request
        else:
            req_obj = AgentRunRequest(**kwargs)

        start_time = time.perf_counter()

        # Step 1: Ensure or create Job record in database
        job_id = None
        job_desc = req_obj.job_description or req_obj.instruction or "Software Engineering Role"
        if req_obj.job_description:
            # Check or create Job in DB
            new_job = Job(
                title="Pending Analysis Role",
                description=req_obj.job_description,
                required_skills=[],
                preferred_skills=[],
                minimum_experience=0,
                location="Remote"
            )
            target_db.add(new_job)
            await target_db.commit()
            await target_db.refresh(new_job)
            job_id = new_job.id

        # Step 2: Initialize AgentExecution audit record
        execution = AgentExecution(
            job_id=job_id,
            status="running",
            turn_count=0,
            total_tokens=0,
            tool_calls=[],
            execution_log="Starting autonomous recruitment agent workflow..."
        )
        target_db.add(execution)
        await target_db.commit()
        await target_db.refresh(execution)

        # Step 3: Run Gemini function calling loop or ReAct orchestrator
        executed_tool_logs = []
        executed_tool_calls = []
        job_analysis_data = None
        shortlisted_candidates = []
        final_summary = ""

        try:
            # Check if active Gemini API key is configured
            if settings.GEMINI_API_KEY and not settings.GEMINI_API_KEY.startswith("mock"):
                summary, job_analysis_data, shortlisted_candidates = await self._run_gemini_loop(
                    request=req_obj,
                    execution=execution,
                    db=target_db,
                    executed_tool_logs=executed_tool_logs,
                    executed_tool_calls=executed_tool_calls
                )
                final_summary = summary
            else:
                # Deterministic multi-step ReAct sequence
                summary, job_analysis_data, shortlisted_candidates = await self._run_deterministic_loop(
                    request=req_obj,
                    execution=execution,
                    db=target_db,
                    executed_tool_logs=executed_tool_logs,
                    executed_tool_calls=executed_tool_calls
                )
                final_summary = summary

            execution.status = "completed"
            execution.turn_count = len(executed_tool_logs)
            execution.tool_calls = executed_tool_calls
            execution.execution_log = f"Successfully completed in {len(executed_tool_logs)} tool turns. {final_summary}"
            await target_db.commit()

        except Exception as e:
            logger.error(f"Agent execution {execution.id} failed: {e}", exc_info=True)
            execution.status = "failed"
            execution.execution_log = f"Agent failed: {str(e)}"
            await target_db.commit()
            final_summary = f"Workflow failed: {str(e)}"

        elapsed_seconds = round(time.perf_counter() - start_time, 2)

        return AgentRunResponse(
            execution_id=execution.id,
            job_id=job_id,
            status=execution.status,
            summary=final_summary,
            job_analysis=job_analysis_data,
            candidates=shortlisted_candidates,
            matches=shortlisted_candidates,
            tool_calls=executed_tool_calls,
            shortlisted_count=len(shortlisted_candidates),
            turn_count=execution.turn_count,
            total_tokens=execution.total_tokens,
            execution_time=elapsed_seconds,
            execution_log=execution.execution_log,
            created_at=execution.created_at
        )

    async def _execute_and_log_tool(
        self,
        tool_name: str,
        arguments: dict,
        execution_id: uuid.UUID,
        db: AsyncSession,
        executed_tool_logs: list,
        executed_tool_calls: list
    ) -> dict:
        """Helper to invoke a tool, record execution duration, and persist ToolLog in DB."""
        t0 = time.perf_counter()
        result = await dispatch_tool_call(tool_name, arguments, db)
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Log into database
        tool_log = ToolLog(
            execution_id=execution_id,
            tool_name=tool_name,
            input_parameters=arguments,
            output_result=result,
            execution_time_ms=duration_ms
        )
        db.add(tool_log)
        await db.commit()

        executed_tool_logs.append(tool_log)
        executed_tool_calls.append({
            "tool": tool_name,
            "arguments": arguments,
            "duration_ms": duration_ms,
            "status": result.get("status", "completed")
        })

        return result

    async def _run_gemini_loop(
        self,
        request: AgentRunRequest,
        execution: AgentExecution,
        db: AsyncSession,
        executed_tool_logs: list,
        executed_tool_calls: list
    ):
        """Executes genuine function-calling loop using google-genai SDK."""
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        gemini_tools = get_gemini_tools()

        user_content = (
            f"RECRUITER REQUEST:\n{request.instruction or 'Find suitable candidates.'}\n\n"
            f"JOB DESCRIPTION:\n{request.job_description or 'No raw JD text.'}\n\n"
            f"Target shortlist size: {request.top_k} candidates."
        )

        conversation_history = [
            types.Content(role="user", parts=[types.Part.from_text(text=user_content)])
        ]

        config = types.GenerateContentConfig(
            system_instruction=RECRUITER_AGENT_SYSTEM_PROMPT,
            tools=gemini_tools,
            temperature=settings.GEMINI_TEMPERATURE
        )

        turns = 0
        final_summary = ""
        job_analysis_data = None
        shortlisted_candidates = []

        while turns < self.max_turns:
            turns += 1
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=conversation_history,
                config=config
            )

            # Check if Gemini produced text
            if response.text and not response.function_calls:
                final_summary = response.text
                break

            # Process function calls
            if response.function_calls:
                function_call_parts = []
                for fc in response.function_calls:
                    tool_name = fc.name
                    tool_args = dict(fc.args) if fc.args else {}

                    tool_result = await self._execute_and_log_tool(
                        tool_name=tool_name,
                        arguments=tool_args,
                        execution_id=execution.id,
                        db=db,
                        executed_tool_logs=executed_tool_logs,
                        executed_tool_calls=executed_tool_calls
                    )

                    if tool_name == "analyze_job_description" and tool_result.get("status") == "success":
                        job_analysis_data = tool_result
                    elif tool_name == "shortlist_candidates" and tool_result.get("status") == "success":
                        shortlisted_candidates = tool_result.get("shortlisted_candidates", [])

                    function_call_parts.append(
                        types.Part(
                            function_response=types.FunctionResponse(
                                name=tool_name,
                                response={"result": tool_result}
                            )
                        )
                    )

                conversation_history.append(
                    types.Content(role="model", parts=[types.Part(function_call=fc) for fc in response.function_calls])
                )
                conversation_history.append(
                    types.Content(role="user", parts=function_call_parts)
                )
            else:
                final_summary = response.text or "Recruitment search completed."
                break

        if not final_summary:
            final_summary = f"Evaluated candidate database and produced {len(shortlisted_candidates)} shortlisted profiles."

        return final_summary, job_analysis_data, shortlisted_candidates

    async def _run_deterministic_loop(
        self,
        request: AgentRunRequest,
        execution: AgentExecution,
        db: AsyncSession,
        executed_tool_logs: list,
        executed_tool_calls: list
    ):
        """
        Deterministic ReAct tool invocation loop for offline development and testing.
        Executes the exact sequence of 5 tools.
        """
        # Step 1: Tool 1 - analyze_job_description
        jd_input = request.job_description or request.instruction or "Python Engineer"
        analysis_res = await self._execute_and_log_tool(
            tool_name="analyze_job_description",
            arguments={"job_description": jd_input},
            execution_id=execution.id,
            db=db,
            executed_tool_logs=executed_tool_logs,
            executed_tool_calls=executed_tool_calls
        )

        # Update Job in DB with analyzed title & skills if exists
        if execution.job_id:
            job_obj = await db.get(Job, execution.job_id)
            if job_obj:
                job_obj.title = analysis_res.get("job_title", "Software Engineer")
                job_obj.required_skills = analysis_res.get("required_skills", [])
                job_obj.preferred_skills = analysis_res.get("preferred_skills", [])
                job_obj.minimum_experience = analysis_res.get("minimum_experience", 0)
                await db.commit()

        # Step 2: Tool 2 - search_candidates
        search_query = f"{analysis_res.get('job_title', '')} {' '.join(analysis_res.get('required_skills', []))}"
        search_res = await self._execute_and_log_tool(
            tool_name="search_candidates",
            arguments={
                "search_query": search_query.strip() or "Software Engineer",
                "top_k": request.top_k * 2,
                "minimum_experience": analysis_res.get("minimum_experience", 0)
            },
            execution_id=execution.id,
            db=db,
            executed_tool_logs=executed_tool_logs,
            executed_tool_calls=executed_tool_calls
        )
        candidates = search_res.get("candidates", [])
        cand_ids = [c["candidate_id"] for c in candidates]

        # Step 3: Tool 3 - calculate_candidate_match
        match_res = await self._execute_and_log_tool(
            tool_name="calculate_candidate_match",
            arguments={
                "candidate_ids": cand_ids,
                "job_requirements": analysis_res
            },
            execution_id=execution.id,
            db=db,
            executed_tool_logs=executed_tool_logs,
            executed_tool_calls=executed_tool_calls
        )
        evaluations = match_res.get("evaluations", [])

        # Sort candidate IDs by overall score descending
        evaluations.sort(key=lambda x: x.get("overall_score", 0), reverse=True)
        top_cand_ids = [e["candidate_id"] for e in evaluations[:request.top_k]]

        # Step 4: Tool 4 - shortlist_candidates
        shortlist_res = await self._execute_and_log_tool(
            tool_name="shortlist_candidates",
            arguments={
                "candidate_ids": top_cand_ids,
                "job_id": str(execution.job_id or uuid.uuid4()),
                "maximum_candidates": request.top_k
            },
            execution_id=execution.id,
            db=db,
            executed_tool_logs=executed_tool_logs,
            executed_tool_calls=executed_tool_calls
        )
        shortlisted_cands = shortlist_res.get("shortlisted_candidates", [])

        # Step 5: Tool 5 - explain_candidate_match for top candidate
        if top_cand_ids:
            await self._execute_and_log_tool(
                tool_name="explain_candidate_match",
                arguments={
                    "candidate_id": top_cand_ids[0],
                    "job_id": str(execution.job_id or uuid.uuid4())
                },
                execution_id=execution.id,
                db=db,
                executed_tool_logs=executed_tool_logs,
                executed_tool_calls=executed_tool_calls
            )

        summary = (
            f"Successfully evaluated candidate pool for '{analysis_res.get('job_title', 'Role')}'. "
            f"Shortlisted {len(shortlisted_cands)} matching candidates based on verified skills and experience."
        )

        # Merge candidate score info
        for sc in shortlisted_cands:
            match_info = next((e for e in evaluations if e["candidate_id"] == sc["candidate_id"]), {})
            sc["candidate_name"] = sc.get("name") or sc.get("candidate_name", "Candidate")
            sc["name"] = sc["candidate_name"]
            sc["overall_score"] = match_info.get("overall_score", 85.0)
            sc["skill_score"] = match_info.get("skill_score", 85.0)
            sc["experience_score"] = match_info.get("experience_score", 85.0)
            sc["semantic_score"] = match_info.get("semantic_score", 85.0)
            sc["matched_skills"] = match_info.get("matched_skills", [])
            sc["missing_skills"] = match_info.get("missing_skills", [])

        return summary, analysis_res, shortlisted_cands


# Global singleton instance
agent_orchestrator = AgentOrchestrator()
