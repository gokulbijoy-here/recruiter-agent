"""
Recruiter Agent Evaluation Framework
Implements deterministic benchmarks and quantitative metrics for:
1. Retrieval Evaluation: Precision@5, Recall@5, Mean Reciprocal Rank (MRR).
2. LLM Explanation Evaluation: Factual Consistency, Evidence Coverage, Relevance, Completeness, Hallucination Rate.
"""

import math
import logging
from typing import List, Dict, Any, Tuple, Set
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.models import Candidate, Job
from app.services.candidate_service import candidate_service
from app.services.retrieval import retrieval_service
from app.services.explanation import explanation_service
from app.services.embeddings import embeddings_service
from app.services.matching import matching_engine

logger = logging.getLogger("recruiter_agent.evaluation")


# Ground-truth evaluation dataset: Sample job queries mapped to known relevant candidate names
GROUND_TRUTH_RETRIEVAL_DATASET = [
    {
        "query_id": "Q1",
        "query": "Senior Python Backend Engineer with FastAPI, PostgreSQL, and vector search pgvector",
        "job_title": "Senior AI Backend Engineer",
        "expected_relevant_candidates": ["Elena Rostova", "Priya Sharma", "Devon Patel"],
        "min_experience": 4
    },
    {
        "query_id": "Q2",
        "query": "Staff DevOps Platform Engineer with Kubernetes, AWS, Terraform infrastructure automation",
        "job_title": "Staff Platform DevOps Engineer",
        "expected_relevant_candidates": ["Marcus Vance"],
        "min_experience": 6
    },
    {
        "query_id": "Q3",
        "query": "Senior Frontend Developer with React, Next.js 14, TypeScript and Tailwind CSS",
        "job_title": "Senior Frontend Engineer",
        "expected_relevant_candidates": ["Sophia Chen"],
        "min_experience": 4
    },
    {
        "query_id": "Q4",
        "query": "Machine Learning Engineer with PyTorch, transformers, LLM fine-tuning and model evaluation",
        "job_title": "Machine Learning AI Engineer",
        "expected_relevant_candidates": ["Elena Rostova"],
        "min_experience": 4
    }
]


class RetrievalEvaluator:
    """
    Evaluates Candidate Vector Retrieval against ground-truth relevance datasets.
    Calculates Precision@K, Recall@K, and Mean Reciprocal Rank (MRR).
    """

    @classmethod
    async def evaluate_retrieval(
        cls,
        db: AsyncSession,
        dataset: List[Dict[str, Any]] = None,
        top_k: int = 5
    ) -> Dict[str, Any]:
        """Runs retrieval evaluation across all ground-truth queries."""
        eval_dataset = dataset or GROUND_TRUTH_RETRIEVAL_DATASET
        query_metrics: List[Dict[str, Any]] = []

        total_precision = 0.0
        total_recall = 0.0
        total_reciprocal_rank = 0.0

        for test_case in eval_dataset:
            query = test_case["query"]
            expected_names = set(test_case["expected_relevant_candidates"])

            # Execute search
            results = await candidate_service.search_candidates(
                db=db,
                query=query,
                limit=top_k
            )

            retrieved_names = [cand.name for cand, dist, score in results]

            # 1. Precision@K = (relevant retrieved) / K
            relevant_retrieved = [name for name in retrieved_names if name in expected_names]
            p_at_k = len(relevant_retrieved) / float(top_k) if top_k > 0 else 0.0

            # 2. Recall@K = (relevant retrieved) / (total relevant)
            r_at_k = len(relevant_retrieved) / float(len(expected_names)) if expected_names else 1.0

            # 3. Reciprocal Rank (1 / rank of first relevant candidate)
            reciprocal_rank = 0.0
            for rank_idx, name in enumerate(retrieved_names, start=1):
                if name in expected_names:
                    reciprocal_rank = 1.0 / rank_idx
                    break

            total_precision += p_at_k
            total_recall += r_at_k
            total_reciprocal_rank += reciprocal_rank

            query_metrics.append({
                "query_id": test_case["query_id"],
                "query": query,
                "expected": list(expected_names),
                "retrieved": retrieved_names,
                "precision_at_k": round(p_at_k, 4),
                "recall_at_k": round(r_at_k, 4),
                "reciprocal_rank": round(reciprocal_rank, 4)
            })

        num_queries = len(eval_dataset)
        mean_p = total_precision / num_queries if num_queries > 0 else 0.0
        mean_r = total_recall / num_queries if num_queries > 0 else 0.0
        mrr = total_reciprocal_rank / num_queries if num_queries > 0 else 0.0

        return {
            "top_k": top_k,
            "queries_evaluated": num_queries,
            "mean_precision_at_5": round(mean_p, 4),
            "mean_recall_at_5": round(mean_r, 4),
            "mean_reciprocal_rank": round(mrr, 4),
            "query_breakdowns": query_metrics
        }


class ExplanationEvaluator:
    """
    Evaluates Grounded Explanations for factual consistency, coverage,
    relevance, completeness, and hallucination rate.
    """

    @classmethod
    def evaluate_explanation(
        cls,
        candidate: Candidate,
        job: Job,
        explanation_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Runs deterministic audit checks on an explanation result dictionary.
        """
        explanation_text = explanation_result.get("explanation", "")
        evidence_list = explanation_result.get("evidence", [])
        matched_skills = explanation_result.get("matched_skills", [])
        missing_skills = explanation_result.get("missing_skills", [])
        limitations = explanation_result.get("limitations", [])

        resume_lower = (candidate.resume_text or "").lower()
        skills_set = {s.lower() for s in (candidate.skills or [])}

        # 1. Factual Consistency (% of evidence citations authentically in candidate resume)
        supported_citations = 0
        total_citations = len(evidence_list)
        for ev in evidence_list:
            ev_clean = " ".join(ev.lower().split())
            if ev_clean in " ".join(resume_lower.split()) or any(token in resume_lower for token in ev_clean.split()[:5]):
                supported_citations += 1

        factual_consistency = (supported_citations / total_citations * 100.0) if total_citations > 0 else 100.0

        # 2. Evidence Coverage (% of matched skills backed by resume text or citation)
        covered_skills = 0
        for skill in matched_skills:
            if skill.lower() in resume_lower or skill.lower() in skills_set:
                covered_skills += 1
        evidence_coverage = (covered_skills / len(matched_skills) * 100.0) if matched_skills else 100.0

        # 3. Relevance (Cosine similarity between explanation and Job description)
        exp_vec = embeddings_service.embed_text(explanation_text)
        job_vec = embeddings_service.embed_text(job.description)
        relevance_cos = embeddings_service.cosine_similarity(exp_vec, job_vec)
        relevance_score = max(0.0, min(100.0, ((relevance_cos - 0.20) / 0.70) * 100.0))

        # 4. Completeness (% of true missing skills correctly listed in missing_skills or limitations)
        req_skills = job.required_skills or []
        true_missing = [s for s in req_skills if s.lower() not in skills_set and s.lower() not in resume_lower]
        if true_missing:
            identified = 0
            for ms in true_missing:
                if any(ms.lower() in s.lower() for s in missing_skills) or any(ms.lower() in l.lower() for l in limitations):
                    identified += 1
            completeness = (identified / len(true_missing)) * 100.0
        else:
            completeness = 100.0

        # 5. Hallucination Rate (% of claimed skills in matched_skills that candidate lacks)
        hallucinated_count = 0
        for skill in matched_skills:
            if skill.lower() not in skills_set and skill.lower() not in resume_lower:
                hallucinated_count += 1
        hallucination_rate = (hallucinated_count / len(matched_skills) * 100.0) if matched_skills else 0.0

        return {
            "candidate_name": candidate.name,
            "job_title": job.title,
            "factual_consistency": round(factual_consistency, 2),
            "evidence_coverage": round(evidence_coverage, 2),
            "relevance": round(relevance_score, 2),
            "completeness": round(completeness, 2),
            "hallucination_rate": round(hallucination_rate, 2),
            "verified_evidence_count": supported_citations,
            "total_citations": total_citations
        }

    @classmethod
    async def run_benchmark(cls, db: AsyncSession) -> Dict[str, Any]:
        """Runs benchmark evaluation across top candidate-job pairs in database."""
        cands_res = await db.execute(select(Candidate).limit(5))
        candidates = cands_res.scalars().all()

        jobs_res = await db.execute(select(Job).limit(2))
        jobs = jobs_res.scalars().all()

        if not candidates or not jobs:
            return {"status": "error", "message": "Database requires seeded candidates and jobs to run evaluation."}

        results = []
        for cand in candidates[:3]:
            for job in jobs[:1]:
                exp_res = await explanation_service.generate_explanation(cand, job, db)
                metrics = cls.evaluate_explanation(cand, job, exp_res)
                results.append(metrics)

        avg_consistency = sum(r["factual_consistency"] for r in results) / len(results)
        avg_coverage = sum(r["evidence_coverage"] for r in results) / len(results)
        avg_relevance = sum(r["relevance"] for r in results) / len(results)
        avg_completeness = sum(r["completeness"] for r in results) / len(results)
        avg_hallucination = sum(r["hallucination_rate"] for r in results) / len(results)

        return {
            "sample_size": len(results),
            "mean_factual_consistency": round(avg_consistency, 2),
            "mean_evidence_coverage": round(avg_coverage, 2),
            "mean_relevance": round(avg_relevance, 2),
            "mean_completeness": round(avg_completeness, 2),
            "mean_hallucination_rate": round(avg_hallucination, 2),
            "detailed_samples": results
        }


retrieval_evaluator = RetrievalEvaluator()
explanation_evaluator = ExplanationEvaluator()
