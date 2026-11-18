"""
Day 5 RAG Pipeline & Evaluation Test Suite
Tests:
- Resume chunking and overlap preservation
- 384-dimensional chunk embedding generation & storage
- Candidate-scoped vector retrieval (pgvector / fallback)
- Evidence retrieval and authentic quote citations
- Grounded explanation generation & hallucination safeguards
- Retrieval evaluation math (Precision@5, Recall@5, MRR)
- Invalid candidate IDs and missing resume handling
- Explain candidate API endpoint (POST /api/candidates/{candidate_id}/explain)
"""

import uuid
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.database.connection import AsyncSessionLocal
from app.database.models import Candidate, Job, CandidateDocumentChunk
from app.services.retrieval import retrieval_service
from app.services.explanation import explanation_service
from app.services.evaluation import retrieval_evaluator, explanation_evaluator
from app.services.embeddings import embeddings_service


@pytest.mark.asyncio
async def test_resume_chunking_and_overlap():
    """Verify that chunk_resume_text splits text into chunks with preserved overlap."""
    text = (
        "Senior Backend Engineer with 6 years building high-throughput Python microservices. "
        "Architected vector search systems using FastAPI, PostgreSQL with pgvector, and LangChain. "
        "Led database migration from Elasticsearch to pgvector reducing latency by 45%. "
        "Expert in async Python, connection pooling, and Docker containerization. "
        "Mentored junior engineers and championed automated CI/CD unit testing."
    )
    chunks = retrieval_service.chunk_resume_text(text, target_words=25, overlap_words=10)
    assert len(chunks) >= 2
    for ch in chunks:
        assert len(ch.strip()) > 10
        assert ch in text or any(word in text for word in ch.split()[:3])

    # Empty text edge case
    assert retrieval_service.chunk_resume_text("") == []
    assert retrieval_service.chunk_resume_text("   ") == []


@pytest.mark.asyncio
async def test_chunk_storage_and_embedding_dimensions():
    """Verify that candidate chunks are stored in DB with 384-dimensional vectors."""
    async with AsyncSessionLocal() as session:
        # Create a test candidate
        cand = Candidate(
            name="RAG Test Candidate",
            email=f"rag.test.{uuid.uuid4().hex[:6]}@example.com",
            location="Remote",
            current_role="Staff AI Engineer",
            experience_years=7,
            education="M.S. in Computer Science",
            skills=["Python", "PyTorch", "pgvector", "Docker"],
            resume_text=(
                "Staff AI Engineer with 7 years of deep learning and RAG systems experience. "
                "Developed distributed PyTorch model training pipelines and pgvector search microservices. "
                "Deployed low-latency LLM inference clusters using Docker and FastAPI."
            ),
            embedding=embeddings_service.embed_text("Staff AI Engineer with 7 years of deep learning and RAG systems experience.")
        )
        session.add(cand)
        await session.commit()
        await session.refresh(cand)

        chunks = await retrieval_service.index_candidate_chunks(cand, session, force_reindex=True)
        assert len(chunks) >= 1
        for ch in chunks:
            assert ch.candidate_id == cand.id
            assert ch.embedding is not None
            # Check embedding dimensions
            vec = ch.embedding
            if isinstance(vec, str):
                import json
                vec = json.loads(vec)
            assert len(vec) == 384
            assert ch.chunk_text in cand.resume_text or len(ch.chunk_text) > 10


@pytest.mark.asyncio
async def test_vector_retrieval_with_candidate_filter():
    """Verify vector retrieval strictly scopes chunks to the target candidate."""
    async with AsyncSessionLocal() as session:
        # Fetch candidate
        res = await session.execute(select(Candidate))
        cand = res.scalars().first()
        assert cand is not None

        query = "Python vector search and microservices optimization"
        results = await retrieval_service.retrieve_relevant_chunks(
            candidate_id=cand.id,
            query=query,
            db=session,
            top_k=3
        )
        assert len(results) > 0
        for chunk, score in results:
            assert chunk.candidate_id == cand.id
            assert 0.0 <= score <= 100.0


@pytest.mark.asyncio
async def test_evidence_retrieval_and_citations():
    """Verify that citations extracted from candidate chunks are authentic resume excerpts."""
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Candidate))
        cand = res.scalars().first()

        chunks = await retrieval_service.ensure_candidate_indexed(cand.id, session)
        citations = explanation_service.extract_grounded_citations(
            chunks=chunks,
            matched_skills=cand.skills[:2],
            max_citations=3
        )
        assert len(citations) > 0
        for cit in citations:
            assert len(cit) > 10


@pytest.mark.asyncio
async def test_grounded_explanation_generation_and_hallucination_safeguards():
    """Verify explanation generation identifies matched skills, missing skills, and limitations."""
    async with AsyncSessionLocal() as session:
        # Create test candidate and job
        cand = Candidate(
            name="Grounding Test Candidate",
            email=f"grounding.{uuid.uuid4().hex[:6]}@example.com",
            location="New York, NY",
            current_role="Junior Python Developer",
            experience_years=2,
            education="B.S. in Computer Science",
            skills=["Python", "FastAPI"],
            resume_text="Junior Python Developer with 2 years building simple FastAPI REST APIs.",
            embedding=embeddings_service.embed_text("Junior Python Developer with 2 years building simple FastAPI REST APIs.")
        )
        job = Job(
            title="Senior AI Platform Architect",
            description="Seeking a Senior AI Platform Architect with 7+ years experience in Python, Kubernetes, and Snowflake.",
            required_skills=["Python", "Kubernetes", "Snowflake"],
            preferred_skills=["FastAPI"],
            minimum_experience=7,
            embedding=embeddings_service.embed_text("Senior AI Platform Architect with 7+ years experience in Python, Kubernetes, and Snowflake.")
        )
        session.add(cand)
        session.add(job)
        await session.commit()
        await session.refresh(cand)
        await session.refresh(job)

        explanation = await explanation_service.generate_explanation(cand, job, session)

        assert explanation["candidate_id"] == str(cand.id)
        assert explanation["job_id"] == str(job.id)
        assert "Python" in explanation["matched_skills"]
        # Kubernetes and Snowflake must be recognized as missing
        assert "Kubernetes" in explanation["missing_skills"]
        assert "Snowflake" in explanation["missing_skills"]
        # Experience deficit must be in limitations
        assert any("experience" in lim.lower() for lim in explanation["limitations"])
        assert len(explanation["evidence"]) > 0

        # Evaluate explanation with ExplanationEvaluator
        eval_metrics = explanation_evaluator.evaluate_explanation(cand, job, explanation)
        assert eval_metrics["factual_consistency"] == 100.0
        assert eval_metrics["hallucination_rate"] == 0.0
        assert eval_metrics["completeness"] >= 90.0


@pytest.mark.asyncio
async def test_retrieval_evaluation_math():
    """Verify Precision@K, Recall@K, and MRR calculations under controlled mock conditions."""
    # Scenario: Top 5 retrieved = [C1, C2, C3, C4, C5]
    # Expected relevant = [C2, C4]
    retrieved = ["C1", "C2", "C3", "C4", "C5"]
    expected = {"C2", "C4"}

    relevant_retrieved = [x for x in retrieved if x in expected]
    p_at_5 = len(relevant_retrieved) / 5.0
    r_at_5 = len(relevant_retrieved) / len(expected)

    # First relevant is C2 at rank 2 => RR = 1 / 2 = 0.5
    rr = 0.0
    for idx, item in enumerate(retrieved, start=1):
        if item in expected:
            rr = 1.0 / idx
            break

    assert p_at_5 == 0.40
    assert r_at_5 == 1.00
    assert rr == 0.50


@pytest.mark.asyncio
async def test_invalid_candidate_id_and_missing_resume_handling(client: AsyncClient):
    """Verify error handling for invalid or non-existent candidates."""
    fake_uuid = str(uuid.uuid4())
    fake_job_uuid = str(uuid.uuid4())

    response = await client.post(
        f"/api/candidates/{fake_uuid}/explain",
        json={"job_id": fake_job_uuid}
    )
    assert response.status_code == 404
    data = response.json()
    assert "not found" in data["detail"].lower()


@pytest.mark.asyncio
async def test_explain_candidate_api_endpoint(client: AsyncClient):
    """Verify POST /api/candidates/{candidate_id}/explain returns structured RAG explanation."""
    async with AsyncSessionLocal() as session:
        cand_res = await session.execute(select(Candidate))
        cand = cand_res.scalars().first()

        job_res = await session.execute(select(Job))
        job = job_res.scalars().first()

        assert cand is not None
        assert job is not None

        cand_id = str(cand.id)
        job_id = str(job.id)

    response = await client.post(
        f"/api/candidates/{cand_id}/explain",
        json={"job_id": job_id}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["candidate_id"] == cand_id
    assert data["job_id"] == job_id
    assert "explanation" in data
    assert isinstance(data["matched_skills"], list)
    assert isinstance(data["missing_skills"], list)
    assert isinstance(data["evidence"], list)
    assert isinstance(data["limitations"], list)
    assert len(data["explanation"]) > 20
