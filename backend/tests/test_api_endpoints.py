import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database_connected"] is True
    assert "database_backend" in data
    assert "vector_search_ready" in data


@pytest.mark.asyncio
async def test_health_probes(client: AsyncClient):
    live_resp = await client.get("/health/live")
    assert live_resp.status_code == 200
    assert live_resp.json()["status"] == "alive"

    ready_resp = await client.get("/health/ready")
    assert ready_resp.status_code == 200
    assert ready_resp.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_stats_endpoint(client: AsyncClient):
    response = await client.get("/api/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_candidates" in data
    assert "total_jobs" in data


@pytest.mark.asyncio
async def test_job_analyze_endpoint(client: AsyncClient):
    jd_payload = {
        "description": "We are seeking a Senior Backend Engineer with 5+ years of experience in Python, FastAPI, and PostgreSQL to lead database architecture."
    }
    response = await client.post("/api/jobs/analyze", json=jd_payload)
    assert response.status_code == 200
    data = response.json()
    assert "title" in data
    assert "Python" in data["required_skills"]
    assert data["minimum_experience"] == 5


@pytest.mark.asyncio
async def test_agent_run_endpoint(client: AsyncClient):
    run_payload = {
        "job_description": "Looking for a Python FastAPI developer with PostgreSQL experience to build AI APIs.",
        "job_title": "Python API Developer",
        "max_shortlist_size": 3,
        "min_score_threshold": 60.0
    }
    response = await client.post("/api/agent/run", json=run_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert "execution_id" in data
    assert "job_id" in data
    assert len(data["matches"]) > 0

    # Test fetching execution status
    exec_id = data["execution_id"]
    status_response = await client.get(f"/api/agent/{exec_id}")
    assert status_response.status_code == 200
    status_data = status_response.json()
    assert status_data["id"] == exec_id
    assert len(status_data["logs"]) > 0
