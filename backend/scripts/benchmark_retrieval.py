"""
Information Retrieval (IR) Evaluation Benchmark:
Computes Precision@K, Recall@K, and Mean Reciprocal Rank (MRR)
across 5 benchmark technology roles against our 20-candidate database.
"""

import sys
import os
import asyncio
from typing import List, Dict, Set

# Force UTF-8 stdout encoding for Windows console compatibility
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import AsyncSessionLocal
from app.services.candidate_service import candidate_service

BENCHMARK_DATASET = [
    {
        "role_name": "Senior Python Backend Engineer",
        "query": "Senior Backend Engineer with Python, FastAPI, and PostgreSQL building scalable microservices",
        "ground_truth_relevant": {
            "Elena Rostova",
            "Samuel O'Connor",
            "Fatima Zahra",
            "Arthur Pendelton"
        }
    },
    {
        "role_name": "Frontend React / Next.js Specialist",
        "query": "Senior Frontend Engineer with React, Next.js, TypeScript, and Tailwind CSS building web UIs",
        "ground_truth_relevant": {
            "Sophia Chen",
            "Rachel Goldberg",
            "Maya Lin"
        }
    },
    {
        "role_name": "DevOps & Cloud Platform Engineer",
        "query": "Staff Platform and DevOps Engineer with Kubernetes, AWS, Docker, and Terraform",
        "ground_truth_relevant": {
            "Marcus Vance",
            "Carlos Mendez",
            "Zoe Kravitz-Smith"
        }
    },
    {
        "role_name": "Machine Learning & NLP Scientist",
        "query": "Machine Learning Engineer with PyTorch, NLP, transformers, and vector embeddings",
        "ground_truth_relevant": {
            "Dr. Aris Thorne",
            "Nadia Morozova",
            "Amina Al-Mansoor"
        }
    },
    {
        "role_name": "Full-Stack TypeScript Developer",
        "query": "Full-Stack Engineer with TypeScript, React, Next.js, and Node.js REST APIs",
        "ground_truth_relevant": {
            "Hanna Lindqvist",
            "Kenji Takahashi",
            "Devon Patel"
        }
    }
]


async def run_benchmark():
    print("=" * 80)
    print("RECRUITER AGENT: INFORMATION RETRIEVAL (IR) EVALUATION BENCHMARK")
    print("=" * 80)

    total_p3 = 0.0
    total_r5 = 0.0
    total_rr = 0.0

    async with AsyncSessionLocal() as session:
        for idx, item in enumerate(BENCHMARK_DATASET, start=1):
            role = item["role_name"]
            query = item["query"]
            ground_truth = item["ground_truth_relevant"]

            # Retrieve top 5 candidates
            results = await candidate_service.search_candidates(
                db=session,
                query=query,
                limit=5
            )

            retrieved_names = [cand.name for cand, _, _ in results]
            retrieved_k3 = retrieved_names[:3]
            retrieved_k5 = retrieved_names[:5]

            # Precision@3 = |Retrieved_3 ∩ Relevant| / 3
            rel_in_k3 = len(set(retrieved_k3).intersection(ground_truth))
            p3 = rel_in_k3 / 3.0

            # Recall@5 = |Retrieved_5 ∩ Relevant| / |Relevant|
            rel_in_k5 = len(set(retrieved_k5).intersection(ground_truth))
            r5 = rel_in_k5 / float(len(ground_truth))

            # Reciprocal Rank (RR) = 1 / rank_of_first_relevant
            rr = 0.0
            for rank, name in enumerate(retrieved_names, start=1):
                if name in ground_truth:
                    rr = 1.0 / rank
                    break

            total_p3 += p3
            total_r5 += r5
            total_rr += rr

            print(f"\n[Test Query {idx}] {role}")
            print(f"  Query: \"{query}\"")
            print(f"  Target Ground Truth: {', '.join(ground_truth)}")
            print(f"  Retrieved Top 3:     {', '.join(retrieved_k3)}")
            print(f"  Metrics: Precision@3: {p3*100:.1f}% | Recall@5: {r5*100:.1f}% | RR: {rr:.3f}")

    num_queries = len(BENCHMARK_DATASET)
    mean_p3 = total_p3 / num_queries
    mean_r5 = total_r5 / num_queries
    mrr = total_rr / num_queries

    print("\n" + "=" * 80)
    print("AGGREGATE BENCHMARK RESULTS")
    print("=" * 80)
    print(f"Mean Precision@3: {mean_p3*100:.2f}%  (Target: >= 80.0%)")
    print(f"Mean Recall@5:    {mean_r5*100:.2f}%  (Target: >= 85.0%)")
    print(f"MRR:              {mrr:.4f}   (Mean Reciprocal Rank)")

    passed = mean_p3 >= 0.80 and mean_r5 >= 0.85 and mrr >= 0.90
    print("-" * 80)
    if passed:
        print(">>> BENCHMARK STATUS: PASSED (All IR Quality Thresholds Satisfied)")
    else:
        print(">>> BENCHMARK STATUS: NEEDS TUNING")
    print("=" * 80)
    return passed


if __name__ == "__main__":
    success = asyncio.run(run_benchmark())
    sys.exit(0 if success else 1)
