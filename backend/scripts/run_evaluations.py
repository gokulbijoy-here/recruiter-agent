"""
Recruiter Agent Evaluation Runner
Runs the full evaluation benchmark for:
1. RAG Candidate Resume Chunking & Vector Indexing.
2. Retrieval Evaluation: Precision@5, Recall@5, MRR.
3. Grounded LLM Explanation Evaluation: Factual Consistency, Evidence Coverage, Relevance, Completeness, Hallucination Rate.
"""

import sys
import os
import asyncio
import logging

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.connection import AsyncSessionLocal, init_db
from app.services.retrieval import retrieval_service
from app.services.evaluation import retrieval_evaluator, explanation_evaluator

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("evaluations")


async def main():
    logger.info("Initializing database and synchronizing schemas...")
    await init_db()

    async with AsyncSessionLocal() as db:
        # 1. Index document chunks for all candidates
        logger.info("Step 1: Indexing resume chunks into PostgreSQL/pgvector...")
        chunk_count = await retrieval_service.index_all_candidates(db, force_reindex=True)
        logger.info(f"Resume chunking complete: {chunk_count} chunks indexed.")

        # 2. Run Retrieval Evaluation
        logger.info("Step 2: Evaluating Retrieval Performance (Precision@5, Recall@5, MRR)...")
        retrieval_res = await retrieval_evaluator.evaluate_retrieval(db, top_k=5)
        print("\n" + "=" * 60)
        print("RETRIEVAL EVALUATION RESULTS (pgvector / SentenceTransformers)")
        print("=" * 60)
        print(f"Queries Evaluated:       {retrieval_res['queries_evaluated']}")
        print(f"Precision@5:             {retrieval_res['mean_precision_at_5'] * 100.0:.2f}%")
        print(f"Recall@5:                {retrieval_res['mean_recall_at_5'] * 100.0:.2f}%")
        print(f"Mean Reciprocal Rank:    {retrieval_res['mean_reciprocal_rank']:.4f}")
        print("\nQuery Details:")
        for q in retrieval_res["query_breakdowns"]:
            print(f"  - [{q['query_id']}] {q['query'][:55]}...")
            print(f"      Expected:  {q['expected']}")
            print(f"      Retrieved: {q['retrieved'][:3]}")
            print(f"      P@5: {q['precision_at_k'] * 100:.1f}%, R@5: {q['recall_at_k'] * 100:.1f}%, RR: {q['reciprocal_rank']:.2f}")

        # 3. Run LLM Explanation Evaluation
        logger.info("\nStep 3: Evaluating LLM Grounded Explanations...")
        llm_res = await explanation_evaluator.run_benchmark(db)
        print("\n" + "=" * 60)
        print("LLM GROUNDED EXPLANATION EVALUATION RESULTS")
        print("=" * 60)
        if llm_res.get("status") == "error":
            print(f"Evaluation Error: {llm_res.get('message')}")
        else:
            print(f"Samples Evaluated:       {llm_res['sample_size']}")
            print(f"Factual Consistency:     {llm_res['mean_factual_consistency']:.2f}%")
            print(f"Evidence Coverage:       {llm_res['mean_evidence_coverage']:.2f}%")
            print(f"Semantic Relevance:      {llm_res['mean_relevance']:.2f}%")
            print(f"Completeness:            {llm_res['mean_completeness']:.2f}%")
            print(f"Hallucination Rate:      {llm_res['mean_hallucination_rate']:.2f}% (Target: 0.0%)")
            print("\nDetailed Sample Evaluations:")
            for s in llm_res["detailed_samples"]:
                print(f"  - Candidate: {s['candidate_name']} -> Role: {s['job_title']}")
                print(f"      Factual Consistency: {s['factual_consistency']}% ({s['verified_evidence_count']}/{s['total_citations']} citations verified)")
                print(f"      Evidence Coverage:   {s['evidence_coverage']}%")
                print(f"      Relevance:           {s['relevance']}%")
                print(f"      Hallucination Rate:  {s['hallucination_rate']}%")

        print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
