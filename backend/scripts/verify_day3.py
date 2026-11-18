import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import AsyncSessionLocal
from app.services.job_parser_service import job_parser_service
from app.services.candidate_service import candidate_service
from app.services.matching_service import matching_service
from app.models.job import Job

async def main():
    raw_jd = """
    We are seeking a Senior AI Backend Engineer to architect our next-generation retrieval platform.
    Location: San Francisco, CA (Hybrid)
    Requirements:
    - 5+ years of Python software engineering experience
    - Deep expertise in FastAPI, PostgreSQL, and pgvector
    - Experience building microservices with Docker
    Nice to have:
    - Familiarity with LangChain and vector databases
    - Experience with Kubernetes
    """
    print("=== 1. PARSING RAW JOB DESCRIPTION ===")
    parsed = await job_parser_service.parse_job_description(raw_jd)
    print(f"Title: {parsed.title}")
    print(f"Required Skills: {parsed.required_skills}")
    print(f"Preferred Skills: {parsed.preferred_skills}")
    print(f"Minimum Experience: {parsed.minimum_experience} years")
    print(f"Location: {parsed.location}")

    async with AsyncSessionLocal() as session:
        # Create persistent Job
        job = Job(
            title=parsed.title,
            description=raw_jd,
            required_skills=parsed.required_skills,
            preferred_skills=parsed.preferred_skills,
            minimum_experience=parsed.minimum_experience,
            location=parsed.location
        )
        session.add(job)
        await session.flush()

        print("\n=== 2. RETRIEVING TOP CANDIDATES VIA HYBRID SEARCH ===")
        search_query = f"{parsed.title} " + " ".join(parsed.required_skills)
        candidates = await candidate_service.search_candidates(
            session,
            query=search_query,
            minimum_experience=parsed.minimum_experience,
            limit=3
        )

        print("\n=== 3. COMPUTING DETERMINISTIC MATCH SCORES ===")
        for cand, dist, sem_score in candidates:
            eval_result = matching_service.evaluate_candidate(cand, job)
            print(f"\nCandidate: {cand.name} ({cand.current_role}) | Tenure: {cand.experience_years} yrs")
            print(f"  Overall Score: {eval_result['overall_score']}%")
            print(f"  - Required Skills ({eval_result['weights']['required_skills']*100:.0f}%): {eval_result['skill_score']}% (Matched: {eval_result['matched_required_skills']}, Missing: {eval_result['missing_required_skills']})")
            print(f"  - Preferred Skills ({eval_result['weights']['preferred_skills']*100:.0f}%): {eval_result['preferred_skill_score']}% (Matched: {eval_result['matched_preferred_skills']})")
            print(f"  - Experience ({eval_result['weights']['experience']*100:.0f}%): {eval_result['experience_score']}%")
            print(f"  - Semantic Alignment ({eval_result['weights']['semantic']*100:.0f}%): {eval_result['semantic_score']}%")
            print("  - Evidence:")
            for pt in eval_result['evidence_points']:
                print(f"    * {pt}")

if __name__ == "__main__":
    asyncio.run(main())
