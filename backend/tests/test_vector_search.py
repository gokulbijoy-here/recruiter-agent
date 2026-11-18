import math
import time
import pytest
from httpx import AsyncClient
from app.services.embedding_service import embedding_service
from app.services.candidate_service import candidate_service
from app.database import AsyncSessionLocal
from app.models.candidate import Candidate


def test_embedding_dimensions_and_norm():
    """Verify vectors are exactly 384 dimensions and strictly unit-normalized."""
    sample_text = "Senior Python Engineer with experience in FastAPI, PostgreSQL, and vector search."
    vector = embedding_service.embed_text(sample_text)

    assert len(vector) == 384
    l2_norm = math.sqrt(sum(x * x for x in vector))
    assert abs(l2_norm - 1.0) < 1e-4, f"Vector norm {l2_norm} is not unit normalized"


def test_cosine_similarity_identity():
    """Verify that identical vectors have similarity 1.0 and distance 0.0."""
    v1 = embedding_service.embed_text("React TypeScript frontend developer")
    sim = embedding_service.cosine_similarity(v1, v1)
    dist = embedding_service.cosine_distance(v1, v1)

    assert abs(sim - 1.0) < 1e-5
    assert abs(dist - 0.0) < 1e-5


def test_semantic_cluster_discrimination():
    """
    Verify semantic discrimination:
    Backend query must be more similar to backend profile than to frontend profile.
    Frontend query must be more similar to frontend profile than to backend profile.
    """
    backend_query = "FastAPI Python PostgreSQL backend engineer building microservices"
    frontend_query = "React Next.js TypeScript modern UI developer with Tailwind CSS"

    backend_profile = "Elena Rostova. Senior AI Backend Engineer with Python, FastAPI, PostgreSQL, and pgvector."
    frontend_profile = "Sophia Chen. Senior Frontend Engineer specializing in React, Next.js 14, TypeScript, Tailwind."

    q_back_emb = embedding_service.embed_text(backend_query)
    q_front_emb = embedding_service.embed_text(frontend_query)
    p_back_emb = embedding_service.embed_text(backend_profile)
    p_front_emb = embedding_service.embed_text(frontend_profile)

    sim_back_to_back = embedding_service.cosine_similarity(q_back_emb, p_back_emb)
    sim_back_to_front = embedding_service.cosine_similarity(q_back_emb, p_front_emb)

    sim_front_to_front = embedding_service.cosine_similarity(q_front_emb, p_front_emb)
    sim_front_to_back = embedding_service.cosine_similarity(q_front_emb, p_back_emb)

    assert sim_back_to_back > sim_back_to_front, (
        f"Backend query expected closer to backend profile ({sim_back_to_back:.3f}) "
        f"than frontend profile ({sim_back_to_front:.3f})"
    )
    assert sim_front_to_front > sim_front_to_back, (
        f"Frontend query expected closer to frontend profile ({sim_front_to_front:.3f}) "
        f"than backend profile ({sim_front_to_back:.3f})"
    )


@pytest.mark.asyncio
async def test_hybrid_search_with_experience_filter():
    """Verify that candidate service search applies experience filters."""
    async with AsyncSessionLocal() as session:
        # Query for experienced staff engineers with min 8 years
        results = await candidate_service.search_candidates(
            db=session,
            query="Staff Platform DevOps Engineer Kubernetes AWS",
            minimum_experience=7,
            limit=5
        )

        for cand, distance, sem_score in results:
            assert cand.experience_years >= 7, (
                f"Candidate {cand.name} has {cand.experience_years} years, expected >= 7"
            )
            assert 0.0 <= sem_score <= 100.0


@pytest.mark.asyncio
async def test_search_latency_benchmark():
    """Verify that hybrid search latency is sub-50ms."""
    async with AsyncSessionLocal() as session:
        start_time = time.perf_counter()
        results = await candidate_service.search_candidates(
            db=session,
            query="Senior AI Backend Engineer with FastAPI and pgvector",
            limit=5
        )
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        assert len(results) > 0
        assert elapsed_ms < 50.0, f"Search latency {elapsed_ms:.2f}ms exceeded 50ms benchmark"


@pytest.mark.asyncio
async def test_search_api_endpoint(client: AsyncClient):
    """Test POST /api/candidates/search endpoint with semantic distance."""
    search_payload = {
        "query": "Senior AI Backend Engineer with Python and pgvector",
        "top_k": 5
    }
    response = await client.post("/api/candidates/search", json=search_payload)
    assert response.status_code == 200
    data = response.json()

    candidates = data["candidates"] if isinstance(data, dict) and "candidates" in data else data
    assert len(candidates) > 0
    top_cand = candidates[0]
    assert "distance" in top_cand or "semantic_distance" in top_cand
    dist = top_cand.get("distance", top_cand.get("semantic_distance"))
    assert dist is not None
    assert dist < 1.0
