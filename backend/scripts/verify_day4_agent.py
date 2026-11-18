import asyncio
import sys
import os
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import AsyncSessionLocal
from app.agent.orchestrator import AgentOrchestrator
from app.models.execution import AgentExecution, ToolLog
from sqlalchemy import select

async def main():
    jd = """
    Role: Senior AI Full-Stack Engineer
    Location: San Francisco, CA (Hybrid)
    Requirements:
    - 5+ years of software engineering experience
    - Proficiency in Python, FastAPI, and React
    - Hands-on experience with PostgreSQL and Docker
    Nice to have:
    - Experience with pgvector and OpenAI API
    """

    print("=== EXECUTING RECRUITER AGENT WORKFLOW ===")
    async with AsyncSessionLocal() as session:
        orchestrator = AgentOrchestrator(session)
        result = await orchestrator.run(
            job_description=jd,
            max_shortlist_size=3,
            min_score_threshold=60.0
        )

        exec_id = uuid.UUID(result['execution_id'])
        print(f"\nExecution ID: {exec_id}")
        print(f"Status: {result['status']}")
        print(f"Turn Count: {result['turn_count']}")
        print(f"Shortlisted Candidates Count: {result['shortlisted_count']}")

        print("\n=== STEP-BY-STEP TOOL CALL TRACES (AUDIT TRAIL) ===")
        log_query = select(ToolLog).where(
            ToolLog.execution_id == exec_id
        ).order_by(ToolLog.created_at)
        tool_logs = (await session.execute(log_query)).scalars().all()

        for idx, tl in enumerate(tool_logs, 1):
            print(f"\n[Turn {idx}] Tool: {tl.tool_name} ({tl.execution_time_ms}ms)")
            print(f"  Input: {tl.input_parameters}")
            output_str = str(tl.output_result)
            if len(output_str) > 250:
                output_str = output_str[:250] + "..."
            print(f"  Output: {output_str}")

        print("\n=== EVALUATED CANDIDATES WITH GROUNDED EXPLANATIONS ===")
        for cand in result["matches"]:
            print(f"\nCandidate: {cand['candidate_name']} ({cand['candidate_role']})")
            print(f"  Status: {cand['status'].upper()} | Overall Score: {cand['overall_score']}%")
            print(f"  Explanation: {cand['explanation']}")
            if cand.get("citations"):
                print("  Grounded Citations from Resume:")
                for c in cand["citations"]:
                    print(f"    * \"{c}\"")

if __name__ == "__main__":
    asyncio.run(main())
