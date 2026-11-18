import os
import sys
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Set test database before importing app
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_recruiter_agent.db"
os.environ["DATABASE_URL_SYNC"] = "sqlite:///./test_recruiter_agent.db"

from app.main import app
from app.database import init_db, async_engine, Base, AsyncSessionLocal
from app.models.candidate import Candidate
from app.services.embedding_service import embedding_service


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_db():
    """Setup test database tables and seed test candidate data."""
    await init_db()

    async with AsyncSessionLocal() as session:
        cand1 = Candidate(
            name="Alice Test",
            email="alice.test@example.com",
            location="Remote",
            experience_years=5,
            education="B.S. in Computer Science",
            current_role="Senior Python Engineer",
            skills=["Python", "FastAPI", "PostgreSQL"],
            resume_text="Senior Python Engineer with 5 years building FastAPI microservices and PostgreSQL databases.",
            embedding=embedding_service.embed_text("Senior Python Engineer with FastAPI and PostgreSQL microservices")
        )
        cand2 = Candidate(
            name="Bob Staff",
            email="bob.staff@example.com",
            location="Austin, TX",
            experience_years=8,
            education="B.S. in Information Systems",
            current_role="Staff DevOps Engineer",
            skills=["Kubernetes", "AWS", "Terraform", "Docker"],
            resume_text="Staff DevOps Engineer with 8 years architecting Kubernetes clusters and AWS infrastructure.",
            embedding=embedding_service.embed_text("Staff DevOps Engineer Kubernetes AWS Terraform Docker")
        )
        session.add_all([cand1, cand2])
        await session.commit()

    yield

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
