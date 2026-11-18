"""
Deterministic & Explainable Candidate Matching Engine
Calculates multidimensional candidate match scores using transparent,
closed-form mathematical equations normalized to a 0–100 scale.
The LLM is strictly prohibited from generating numerical scores.
"""

import math
import logging
from typing import List, Dict, Any, Tuple, Optional, Set

from app.core.config import settings
from app.services.embeddings import embeddings_service
from app.database.models import Candidate, Job

logger = logging.getLogger("recruiter_agent.matching")

# Canonical tech skill alias and normalization mappings
SKILL_ALIASES = {
    "postgresql": {"postgres", "sql", "relational database"},
    "postgres": {"postgresql", "sql", "relational database"},
    "react": {"reactjs", "react.js", "next.js", "nextjs", "frontend"},
    "next.js": {"nextjs", "react", "react.js"},
    "nextjs": {"next.js", "react", "react.js"},
    "typescript": {"javascript", "ts", "js"},
    "javascript": {"typescript", "js"},
    "fastapi": {"python", "rest apis", "rest api", "backend"},
    "django": {"python", "rest apis", "backend"},
    "docker": {"containers", "containerization"},
    "kubernetes": {"k8s", "container orchestration"},
    "k8s": {"kubernetes", "container orchestration"},
    "aws": {"cloud", "amazon web services", "cloud infrastructure"},
    "gcp": {"cloud", "google cloud platform"},
    "terraform": {"iac", "infrastructure as code", "devops"},
    "langchain": {"llm", "rag", "openai api", "ai"},
    "pgvector": {"vector search", "vector db", "embeddings", "postgresql", "postgres"},
    "ci/cd": {"github actions", "gitlab ci", "continuous integration"}
}


class CandidateMatchingEngine:
    """
    Transparent Candidate Matching Engine:
    Weights:
      - Required Skills: 40%
      - Preferred Skills: 15%
      - Experience: 20%
      - Semantic Cosine Similarity: 25%
    """

    def __init__(
        self,
        weight_required: Optional[float] = None,
        weight_preferred: Optional[float] = None,
        weight_experience: Optional[float] = None,
        weight_semantic: Optional[float] = None
    ):
        self.w_req = weight_required if weight_required is not None else settings.WEIGHT_REQUIRED_SKILLS
        self.w_pref = weight_preferred if weight_preferred is not None else settings.WEIGHT_PREFERRED_SKILLS
        self.w_exp = weight_experience if weight_experience is not None else settings.WEIGHT_EXPERIENCE
        self.w_sem = weight_semantic if weight_semantic is not None else settings.WEIGHT_SEMANTIC

        # Ensure weights sum to 1.00
        total_w = self.w_req + self.w_pref + self.w_exp + self.w_sem
        if total_w > 0:
            self.w_req /= total_w
            self.w_pref /= total_w
            self.w_exp /= total_w
            self.w_sem /= total_w

    @staticmethod
    def _normalize_skill(skill: str) -> str:
        return skill.strip().lower()

    @classmethod
    def match_single_skill(cls, target_skill: str, candidate_skills: List[str]) -> Tuple[float, Optional[str]]:
        """
        Calculates match quality for a single target skill against candidate skills.
        Returns: (quality [0.0 to 1.0], matched_skill_name or None)
        """
        target_norm = cls._normalize_skill(target_skill)
        candidate_norms = [cls._normalize_skill(s) for s in candidate_skills]

        # 1. Exact match (1.0)
        for original, norm in zip(candidate_skills, candidate_norms):
            if target_norm == norm:
                return 1.0, original

        # 2. Known alias / synonym match (0.85)
        aliases = SKILL_ALIASES.get(target_norm, set())
        for original, norm in zip(candidate_skills, candidate_norms):
            if norm in aliases or target_norm in SKILL_ALIASES.get(norm, set()):
                return 0.85, original

        # 3. Substring containment match (0.75)
        for original, norm in zip(candidate_skills, candidate_norms):
            if (len(target_norm) > 3 and target_norm in norm) or (len(norm) > 3 and norm in target_norm):
                return 0.75, original

        return 0.0, None

    @classmethod
    def compute_skill_overlap(
        cls,
        target_skills: List[str],
        candidate_skills: List[str]
    ) -> Tuple[float, List[str], List[str]]:
        """
        Calculates normalized skill overlap score in [0.0, 100.0].
        Returns: (score, matched_skills, missing_skills)
        """
        if not target_skills:
            return 100.0, [], []

        total_quality = 0.0
        matched = []
        missing = []

        for req_skill in target_skills:
            quality, matched_cand_skill = cls.match_single_skill(req_skill, candidate_skills)
            total_quality += quality
            if quality > 0.0:
                matched.append(req_skill)
            else:
                missing.append(req_skill)

        score = (total_quality / len(target_skills)) * 100.0
        return max(0.0, min(100.0, score)), matched, missing

    @classmethod
    def compute_experience_score(cls, candidate_exp: int, required_min_exp: int) -> float:
        """
        Computes experience relevance score on [0.0, 100.0].
        If candidate meets or exceeds min exp: 100.0.
        If under-qualified: penalizes 25 points per missing year (floored at 0.0).
        Mild graceful plateau if significantly over-qualified (capped at 80.0 minimum).
        """
        if required_min_exp <= 0:
            return 100.0

        if candidate_exp >= required_min_exp and candidate_exp <= required_min_exp + 4:
            return 100.0
        elif candidate_exp < required_min_exp:
            delta = required_min_exp - candidate_exp
            return max(0.0, 100.0 - (25.0 * delta))
        else:
            excess = candidate_exp - (required_min_exp + 4)
            return max(80.0, 100.0 - (3.0 * excess))

    @classmethod
    def compute_semantic_score(cls, jd_vector: List[float], candidate_vector: List[float]) -> float:
        """
        Calculates normalized semantic score on [0.0, 100.0] from cosine similarity.
        """
        if not jd_vector or not candidate_vector:
            return 50.0

        sim = embeddings_service.cosine_similarity(jd_vector, candidate_vector)
        # Scaled linearly from [0.20, 0.90] cosine range to [0.0, 100.0]
        scaled = ((sim - 0.20) / 0.70) * 100.0
        return max(0.0, min(100.0, scaled))

    def evaluate_candidate(
        self,
        candidate: Candidate,
        job: Job,
        candidate_vector: Optional[List[float]] = None,
        job_vector: Optional[List[float]] = None
    ) -> Dict[str, Any]:
        """
        Evaluates a candidate against a job description deterministically.
        Returns a complete score breakdown dictionary.
        """
        cand_skills = candidate.skills or []
        req_skills = job.required_skills or []
        pref_skills = job.preferred_skills or []

        # 1. Required Skills Score (40%)
        s_req, matched_req, missing_req = self.compute_skill_overlap(req_skills, cand_skills)

        # 2. Preferred Skills Score (15%)
        s_pref, matched_pref, missing_pref = self.compute_skill_overlap(pref_skills, cand_skills)

        # 3. Experience Relevance Score (20%)
        s_exp = self.compute_experience_score(candidate.experience_years, job.minimum_experience)

        # 4. Semantic Similarity Score (25%)
        c_vec = candidate_vector or candidate.embedding
        if isinstance(c_vec, str):
            import json
            c_vec = json.loads(c_vec)

        j_vec = job_vector or job.embedding
        if j_vec is None:
            text = f"Title: {job.title}. Required: {', '.join(req_skills)}. Description: {job.description}"
            j_vec = embeddings_service.embed_text(text)
        elif isinstance(j_vec, str):
            import json
            j_vec = json.loads(j_vec)

        s_sem = self.compute_semantic_score(j_vec, c_vec)

        # 5. Weighted Overall Score
        overall = (
            (self.w_req * s_req) +
            (self.w_pref * s_pref) +
            (self.w_exp * s_exp) +
            (self.w_sem * s_sem)
        )
        overall = max(0.0, min(100.0, overall))

        # 6. Factual evidence explanations
        evidence_points = [
            f"Experience: {candidate.experience_years} years vs {job.minimum_experience} years minimum requirement ({s_exp:.1f}% alignment).",
            f"Required Skills: Matched {len(matched_req)}/{len(req_skills)} ({', '.join(matched_req) if matched_req else 'None'}).",
        ]
        if missing_req:
            evidence_points.append(f"Missing Required Skills: {', '.join(missing_req)}.")
        if matched_pref:
            evidence_points.append(f"Bonus Preferred Skills: {', '.join(matched_pref)}.")
        evidence_points.append(f"Semantic Cosine Alignment: {s_sem:.1f}%.")

        return {
            "overall_score": round(overall, 2),
            "skill_score": round(s_req, 2),
            "preferred_skill_score": round(s_pref, 2),
            "experience_score": round(s_exp, 2),
            "semantic_score": round(s_sem, 2),
            "matched_required_skills": matched_req,
            "missing_required_skills": missing_req,
            "matched_skills": matched_req,
            "missing_skills": missing_req,
            "matched_preferred_skills": matched_pref,
            "missing_preferred_skills": missing_pref,
            "weights": {
                "required_skills": round(self.w_req, 2),
                "preferred_skills": round(self.w_pref, 2),
                "experience": round(self.w_exp, 2),
                "semantic": round(self.w_sem, 2)
            },
            "evidence_points": evidence_points
        }


# Global singleton instance
matching_engine = CandidateMatchingEngine()
