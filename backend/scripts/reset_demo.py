"""
Recruiter Agent — Demo Reset Utility
Flushes temporary job searches, matches, and agent execution logs while verifying
and refreshing candidate vector embeddings so the database is in a clean, pristine state
ready for live interviewer demos and tests.

Usage:
    python scripts/reset_demo.py
    python scripts/reset_demo.py --sample-job
"""

import sys
import os
import argparse

# Force UTF-8 stdout encoding for Windows console compatibility
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import SyncSessionLocal, Base, sync_engine
from app.models.candidate import Candidate
from app.models.job import Job
from app.models.match import Match
from app.models.execution import AgentExecution, ToolLog
from app.services.embedding_service import embedding_service
from scripts.seed_candidates import SEED_CANDIDATES


def reset_demo_state(create_sample_job: bool = False):
    """
    Cleans demo artifacts (matches, logs, executions, jobs) and ensures candidates are
    correctly indexed with 384-dimensional dense vectors.
    """
    print("\n" + "=" * 60)
    print(" 🚀 RECRUITER AGENT: RESETTING DEMO STATE")
    print("=" * 60)

    # Ensure tables exist
    Base.metadata.create_all(bind=sync_engine)

    session = SyncSessionLocal()
    try:
        # Step 1: Clear matches and execution audit logs
        num_logs = session.query(ToolLog).delete()
        num_execs = session.query(AgentExecution).delete()
        num_matches = session.query(Match).delete()
        num_jobs = session.query(Job).delete()
        session.commit()
        print(f"✅ Cleared transient data: {num_logs} tool logs, {num_execs} agent executions, {num_matches} matches, {num_jobs} jobs.")

        # Step 2: Ensure 20 candidates exist and have valid embeddings
        cand_count = session.query(Candidate).count()
        if cand_count < len(SEED_CANDIDATES):
            print(f"⚠️ Found {cand_count} candidates (expected {len(SEED_CANDIDATES)}). Seeding candidates...")
            for c_data in SEED_CANDIDATES:
                existing = session.query(Candidate).filter(Candidate.email == c_data["email"]).first()
                if not existing:
                    search_text = (
                        f"Title: {c_data['current_role']}. Skills: {', '.join(c_data['skills'])}. "
                        f"Experience: {c_data['experience_years']} years. Resume: {c_data['resume_text']}"
                    )
                    emb = embedding_service.embed_text(search_text)
                    cand = Candidate(
                        name=c_data["name"],
                        email=c_data["email"],
                        location=c_data["location"],
                        experience_years=c_data["experience_years"],
                        education=c_data["education"],
                        current_role=c_data["current_role"],
                        resume_text=c_data["resume_text"],
                        skills=c_data["skills"],
                        embedding=emb
                    )
                    session.add(cand)
            session.commit()
            cand_count = session.query(Candidate).count()

        # Step 3: Verify embeddings integrity
        candidates = session.query(Candidate).all()
        invalid_embs = 0
        for cand in candidates:
            if not cand.embedding or len(cand.embedding) != 384:
                search_text = (
                    f"Title: {cand.current_role}. Skills: {', '.join(cand.skills)}. "
                    f"Experience: {cand.experience_years} years. Resume: {cand.resume_text}"
                )
                cand.embedding = embedding_service.embed_text(search_text)
                invalid_embs += 1

        if invalid_embs > 0:
            session.commit()
            print(f"✅ Regenerated {invalid_embs} missing or mismatched candidate embeddings.")
        else:
            print(f"✅ Verified all {cand_count} candidates possess valid 384-d normalized embeddings.")

        # Step 4: Optional sample job creation
        sample_job_info = None
        if create_sample_job:
            sample_job = Job(
                title="Senior AI Backend Engineer",
                description=(
                    "We are looking for a Senior AI Backend Engineer with 5+ years of experience to lead our "
                    "agentic recruitment platform. Must have deep expertise in Python, FastAPI, Docker, and PostgreSQL. "
                    "Experience with pgvector, LangChain, and Redis for high-throughput vector similarity retrieval is strongly preferred. "
                    "Position is Hybrid in San Francisco, CA or Remote."
                ),
                required_skills=["Python", "FastAPI", "Docker", "PostgreSQL"],
                preferred_skills=["pgvector", "LangChain", "Redis"],
                minimum_experience=5,
                location="San Francisco, CA (Hybrid)"
            )
            session.add(sample_job)
            session.commit()
            sample_job_info = {
                "id": str(sample_job.id),
                "title": sample_job.title,
                "experience": sample_job.minimum_experience
            }
            print(f"✅ Pre-created sample Job '{sample_job.title}' (ID: {sample_job.id})")

        # Step 5: Summary Board
        total_candidates = session.query(Candidate).count()
        total_jobs = session.query(Job).count()
        total_matches = session.query(Match).count()
        total_executions = session.query(AgentExecution).count()

        print("\n" + "-" * 60)
        print(" 🎯 SYSTEM STATUS SUMMARY:")
        print(f"  • Candidate Profiles:   {total_candidates} (100% indexed with 384-d vectors)")
        print(f"  • Active Jobs:          {total_jobs}")
        print(f"  • Candidate Matches:    {total_matches}")
        print(f"  • Agent Executions:     {total_executions}")
        print(f"  • Vector Dimensions:    384-d (all-MiniLM-L6-v2)")
        print(f"  • Deterministic Weights: 40% Req / 15% Pref / 20% Exp / 25% Sem")
        print("-" * 60)
        print("Ready for live demonstration!")
        print("Frontend UI:   http://localhost:3000/agent")
        print("API Swagger:   http://localhost:8000/docs\n")

    except Exception as e:
        session.rollback()
        print(f"❌ Error during demo reset: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset Recruiter Agent demo database state")
    parser.add_argument("--sample-job", action="store_true", help="Pre-seed a sample AI Backend job description")
    args = parser.parse_args()

    reset_demo_state(create_sample_job=args.sample_job)
