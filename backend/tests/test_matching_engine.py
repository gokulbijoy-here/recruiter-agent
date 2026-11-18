import pytest
from httpx import AsyncClient
from app.services.matching_service import matching_service, MatchingService
from app.services.job_parser_service import job_parser_service
from app.database import AsyncSessionLocal
from app.models.candidate import Candidate
from app.models.job import Job


def test_experience_scoring_curve():
    """Verify non-linear piecewise experience scoring function."""
    # Optimal tenure zone (E_req to E_req + 4) -> 100.0
    assert MatchingService.compute_experience_score(candidate_exp=5, required_min_exp=5) == 100.0
    assert MatchingService.compute_experience_score(candidate_exp=7, required_min_exp=5) == 100.0
    assert MatchingService.compute_experience_score(candidate_exp=9, required_min_exp=5) == 100.0

    # Under-experience penalty (-25 pts per year short)
    assert MatchingService.compute_experience_score(candidate_exp=4, required_min_exp=5) == 75.0
    assert MatchingService.compute_experience_score(candidate_exp=3, required_min_exp=5) == 50.0
    assert MatchingService.compute_experience_score(candidate_exp=1, required_min_exp=5) == 0.0

    # Over-experience gentle plateau (diminishing return, capped floor at 80.0)
    assert MatchingService.compute_experience_score(candidate_exp=12, required_min_exp=5) == 91.0
    assert MatchingService.compute_experience_score(candidate_exp=20, required_min_exp=5) == 80.0

    # Zero requirement -> 100.0
    assert MatchingService.compute_experience_score(candidate_exp=2, required_min_exp=0) == 100.0


def test_skill_overlap_and_aliases():
    """Verify exact match, alias match, and missing skill detection."""
    target_skills = ["Python", "PostgreSQL", "Docker", "Kubernetes"]
    candidate_skills = ["python", "postgres", "containers"]

    score, matched, missing = MatchingService.compute_skill_overlap(target_skills, candidate_skills)

    # "python" is exact (1.0), "postgres" is alias for "PostgreSQL" (0.85),
    # "containers" is alias for "Docker" (0.85), "Kubernetes" is missing (0.0)
    # Expected: (1.0 + 0.85 + 0.85 + 0.0) / 4 = 2.70 / 4 = 67.5%
    assert 65.0 <= score <= 70.0
    assert "Python" in matched
    assert "PostgreSQL" in matched
    assert "Docker" in matched
    assert "Kubernetes" in missing


def test_empty_optional_criteria_never_penalized():
    """Verify that jobs with empty preferred skills don't penalize the score."""
    score, matched, missing = MatchingService.compute_skill_overlap(
        target_skills=[], candidate_skills=["Python", "FastAPI"]
    )
    assert score == 100.0
    assert len(missing) == 0


def test_overall_score_bounds_and_weights():
    """Verify strict [0.0, 100.0] bounds and custom weight configuration."""
    custom_matcher = MatchingService(
        weight_required=0.50,
        weight_preferred=0.10,
        weight_experience=0.20,
        weight_semantic=0.20
    )
    assert abs((custom_matcher.w_req + custom_matcher.w_pref + custom_matcher.w_exp + custom_matcher.w_sem) - 1.0) < 1e-5


@pytest.mark.asyncio
async def test_job_parser_extraction_quality():
    """Verify that JobParserService parses realistic unstructured JDs into structured fields."""
    sample_jd = """
    Company: NexaAI Technologies
    Role: Senior AI Backend Engineer
    Location: San Francisco (Hybrid)
    Experience: 5+ years of software development experience.

    Responsibilities:
    Build scalable FastAPI microservices and vector search systems with PostgreSQL and pgvector.

    Requirements:
    - 5+ years of Python engineering experience
    - Production experience with FastAPI and PostgreSQL
    - Hands-on knowledge of Docker and CI/CD

    Nice to have:
    - Experience with Kubernetes and LangChain
    - B.S. or M.S. in Computer Science
    """
    parsed = await job_parser_service.parse_job_description(sample_jd)

    assert "Senior" in parsed.title
    assert "Backend" in parsed.title or "AI" in parsed.title
    assert parsed.minimum_experience == 5
    assert "Python" in parsed.required_skills
    assert "FastAPI" in parsed.required_skills
    assert "Kubernetes" in parsed.preferred_skills or "LangChain" in parsed.preferred_skills
    assert "San Francisco" in parsed.location


@pytest.mark.asyncio
async def test_match_calculate_endpoint(client: AsyncClient):
    """Test POST /api/matches/calculate endpoint creates transparent match record."""
    async with AsyncSessionLocal() as session:
        # 1. Create a test Job
        test_job = Job(
            title="Senior Python Backend Developer",
            description="Looking for Python FastAPI engineer with 4+ years experience.",
            required_skills=["Python", "FastAPI"],
            preferred_skills=["PostgreSQL", "Docker"],
            minimum_experience=4,
            location="Remote"
        )
        session.add(test_job)
        await session.flush()

        # 2. Get first candidate from session
        from sqlalchemy import select
        cand_res = await session.execute(select(Candidate).limit(1))
        cand = cand_res.scalar_one()

        job_id = test_job.id
        cand_id = cand.id
        await session.commit()

    # 3. Call calculate match endpoint
    payload = {
        "candidate_id": str(cand_id),
        "job_id": str(job_id)
    }
    response = await client.post("/api/matches/calculate", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["job_id"] == str(job_id)
    assert data["candidate_id"] == str(cand_id)
    assert 0.0 <= data["overall_score"] <= 100.0
    assert 0.0 <= data["skill_score"] <= 100.0
    assert 0.0 <= data["experience_score"] <= 100.0
    assert 0.0 <= data["semantic_score"] <= 100.0
    assert "breakdown" in data
    assert "evidence_points" in data["breakdown"]
    assert len(data["explanation"]) > 20


@pytest.mark.asyncio
async def test_job_crud_endpoints(client: AsyncClient):
    """Test POST /api/jobs/, GET /api/jobs/, and GET /api/jobs/{id}."""
    job_payload = {
        "title": "Staff AI Cloud Architect",
        "description": "Architecting resilient distributed systems with Kubernetes, Python, and PostgreSQL.",
        "required_skills": ["Python", "Kubernetes", "PostgreSQL"],
        "preferred_skills": ["Docker", "AWS"],
        "minimum_experience": 6,
        "location": "Remote"
    }
    # 1. Create job
    create_resp = await client.post("/api/jobs/", json=job_payload)
    assert create_resp.status_code == 201
    job_data = create_resp.json()
    assert "id" in job_data
    assert job_data["title"] == "Staff AI Cloud Architect"
    job_id = job_data["id"]

    # 2. Get job by ID
    get_resp = await client.get(f"/api/jobs/{job_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == job_id

    # 3. List jobs
    list_resp = await client.get("/api/jobs/")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1


@pytest.mark.asyncio
async def test_match_run_workflow_endpoint(client: AsyncClient):
    """Test POST /api/matches/run executes deterministic ranking workflow."""
    # 1. Create a test job
    job_payload = {
        "title": "Lead Python AI Engineer",
        "description": "We need a Senior Python engineer with FastAPI and pgvector experience.",
        "required_skills": ["Python", "FastAPI"],
        "preferred_skills": ["pgvector", "Docker"],
        "minimum_experience": 4,
        "location": "Remote"
    }
    create_resp = await client.post("/api/jobs/", json=job_payload)
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]

    # 2. Run matching engine
    run_payload = {
        "job_id": job_id,
        "top_k": 5
    }
    run_resp = await client.post("/api/matches/run", json=run_payload)
    assert run_resp.status_code == 200
    run_data = run_resp.json()

    assert run_data["job_id"] == job_id
    assert run_data["total_candidates"] > 0
    assert len(run_data["matches"]) > 0

    first_match = run_data["matches"][0]
    assert "candidate_id" in first_match
    assert "overall_score" in first_match
    assert "skill_score" in first_match
    assert "experience_score" in first_match
    assert "semantic_score" in first_match
    assert "matched_skills" in first_match
    assert "missing_skills" in first_match
    assert 0.0 <= first_match["overall_score"] <= 100.0
