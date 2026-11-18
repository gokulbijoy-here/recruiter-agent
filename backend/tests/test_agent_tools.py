import pytest
from httpx import AsyncClient
from app.database import AsyncSessionLocal
from app.agent.tools import (
    dispatch_tool_call,
    execute_analyse_job_description,
    execute_search_candidates,
    execute_calculate_candidate_match,
    execute_shortlist_candidates,
    execute_explain_candidate_match
)
from app.agent.orchestrator import AgentOrchestrator
from app.models.candidate import Candidate


@pytest.mark.asyncio
async def test_tool_1_analyse_job_description():
    """Verify Tool 1 extracts structured criteria."""
    args = {
        "job_description": "Looking for a Senior Python Backend Engineer with 5+ years experience in FastAPI and PostgreSQL."
    }
    result = await execute_analyse_job_description(args)
    assert result["status"] == "success"
    assert "job_title" in result
    assert "Python" in result["required_skills"]
    assert result["minimum_experience"] >= 3


@pytest.mark.asyncio
async def test_tool_2_search_candidates():
    """Verify Tool 2 returns candidate profiles from database."""
    async with AsyncSessionLocal() as session:
        args = {
            "semantic_query": "Senior Python Backend Engineer FastAPI PostgreSQL",
            "limit": 5
        }
        result = await execute_search_candidates(args, db=session)
        assert result["status"] == "success"
        assert result["count"] > 0
        assert "name" in result["candidates"][0]
        assert "skills" in result["candidates"][0]


@pytest.mark.asyncio
async def test_tool_3_calculate_candidate_match():
    """Verify Tool 3 computes deterministic math scores."""
    args = {
        "candidate_id": "test-uuid-1",
        "candidate_skills": ["Python", "FastAPI", "Docker"],
        "candidate_experience_years": 5,
        "job_required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "job_preferred_skills": ["Docker"],
        "job_minimum_experience": 4
    }
    result = await execute_calculate_candidate_match(args)
    assert result["status"] == "success"
    assert 0.0 <= result["overall_score"] <= 100.0
    assert 0.0 <= result["skill_score"] <= 100.0
    assert result["experience_score"] == 100.0
    assert "Python" in result["matched_required_skills"]
    assert "PostgreSQL" in result["missing_required_skills"]


@pytest.mark.asyncio
async def test_tool_4_shortlist_candidates():
    """Verify Tool 4 ranks and filters candidates by threshold and capacity."""
    args = {
        "candidate_evaluations": [
            {"candidate_id": "c1", "overall_score": 92.5},
            {"candidate_id": "c2", "overall_score": 58.0},
            {"candidate_id": "c3", "overall_score": 78.4},
            {"candidate_id": "c4", "overall_score": 85.0}
        ],
        "max_shortlist_size": 2,
        "min_score_threshold": 65.0
    }
    result = await execute_shortlist_candidates(args)
    assert result["status"] == "success"
    assert result["shortlisted_count"] == 2
    # c1 (92.5) should be rank 1, c4 (85.0) rank 2
    assert result["shortlisted"][0]["candidate_id"] == "c1"
    assert result["shortlisted"][1]["candidate_id"] == "c4"
    # c2 (58.0) is rejected
    rejected_ids = [r["candidate_id"] for r in result["rejected_or_saved"]]
    assert "c2" in rejected_ids


@pytest.mark.asyncio
async def test_tool_5_explain_candidate_match():
    """Verify Tool 5 extracts genuine citations from candidate resume."""
    resume = (
        "Senior Backend Engineer with 5 years building FastAPI microservices and PostgreSQL databases. "
        "Architected high-throughput REST APIs and containerized applications with Docker."
    )
    args = {
        "candidate_name": "Elena Rostova",
        "candidate_role": "Senior Backend Engineer",
        "resume_text": resume,
        "job_title": "Senior AI Backend Engineer",
        "overall_score": 88.5,
        "matched_skills": ["Python", "FastAPI"],
        "missing_skills": ["Kubernetes"]
    }
    result = await execute_explain_candidate_match(args)
    assert result["status"] == "success"
    assert len(result["grounded_citations"]) > 0
    # Citations must be authentic substrings of the resume
    for citation in result["grounded_citations"]:
        assert citation in resume


@pytest.mark.asyncio
async def test_invalid_tool_call_error_handling():
    """Verify that dispatch_tool_call handles invalid tool names and schema errors gracefully."""
    async with AsyncSessionLocal() as session:
        # Unknown tool
        res1 = await dispatch_tool_call("non_existent_tool", {}, session)
        assert res1["status"] == "error"
        assert res1["error_type"] == "UnknownTool"

        # Invalid arguments for valid tool
        res2 = await dispatch_tool_call("analyse_job_description", {"invalid_key": 123}, session)
        assert res2["status"] == "error"
        assert res2["error_type"] == "ValidationError"


@pytest.mark.asyncio
async def test_orchestrator_end_to_end():
    """Verify that AgentOrchestrator runs the complete tool-calling lifecycle."""
    async with AsyncSessionLocal() as session:
        orchestrator = AgentOrchestrator(session)
        jd_text = (
            "We need a Senior Python Backend Engineer with 5+ years of experience. "
            "Must know Python, FastAPI, and PostgreSQL. Nice to have Docker."
        )
        res = await orchestrator.run(
            job_description=jd_text,
            max_shortlist_size=3,
            min_score_threshold=60.0
        )

        assert res["status"] == "completed"
        assert res["turn_count"] >= 5
        assert res["shortlisted_count"] > 0
        assert len(res["matches"]) > 0
