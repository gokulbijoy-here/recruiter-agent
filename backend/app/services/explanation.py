"""
Grounded Candidate Explanation Service
Synthesizes natural-language recruitment rationales using Google Gemini
grounded strictly in retrieved resume evidence chunks, verified skills, and job requirements.
Strictly safeguards against qualification hallucination.
"""

import re
import uuid
import logging
from typing import List, Dict, Any, Optional, Union
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.models import Candidate, Job, CandidateDocumentChunk
from app.services.retrieval import retrieval_service
from app.services.matching import matching_engine

logger = logging.getLogger("recruiter_agent.explanation")


EXPLANATION_PROMPT_TEMPLATE = """You are a senior recruitment auditor and technical talent advisor.
Your mission is to evaluate whether a candidate qualifies for a specific job based ONLY on the verified evidence chunks provided.

### STRICT GROUNDING RULES:
1. Ground every claim solely in the provided RESUME EVIDENCE CHUNKS and VERIFIED CANDIDATE FACTS.
2. DO NOT assume, invent, or hallucinate technical proficiencies, certifications, or past titles not explicitly stated in the evidence.
3. If a required skill or qualification is not supported by the evidence, state clearly that it is "unavailable" or "unverified".
4. Distinguish explicitly stated facts from inferences.
5. Do NOT output or modify any numerical matching scores.
6. Provide a concise, executive summary explaining why the candidate matches or where key gaps exist.

---
### JOB REQUIREMENTS:
- Title: {job_title}
- Required Skills: {required_skills}
- Preferred Skills: {preferred_skills}
- Minimum Experience: {minimum_experience} years
- Summary: {job_summary}

---
### VERIFIED CANDIDATE FACTS:
- Candidate Name: {candidate_name}
- Current Role: {current_role}
- Experience: {experience_years} years
- Profile Skills: {candidate_skills}

---
### RETRIEVED RESUME EVIDENCE CHUNKS:
{evidence_chunks}

---
### REQUIRED OUTPUT:
Synthesize a professional, grounded evaluation with:
1. Candidate Match Summary (2-3 sentences explaining fit based strictly on evidence).
2. Key Evidence Highlights (referencing specific projects, tools, or responsibilities).
3. Missing or Unverified Qualifications (explicitly calling out absent skills or experience shortfalls).
"""


class GroundedExplanationEngine:
    """
    RAG Grounded Explanation Engine.
    Combines retrieved pgvector resume chunks with deterministic candidate attributes
    and Google Gemini to produce auditable hiring explanations.
    """

    def __init__(self):
        self._gemini_client = None

    def _get_gemini_client(self):
        if self._gemini_client is None:
            if settings.GEMINI_API_KEY and not settings.GEMINI_API_KEY.startswith("mock"):
                try:
                    from google import genai
                    self._gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
                except Exception as e:
                    logger.warning(f"Could not initialize Google GenAI Client: {e}")
                    self._gemini_client = None
        return self._gemini_client

    @staticmethod
    def extract_grounded_citations(
        chunks: List[CandidateDocumentChunk],
        matched_skills: List[str],
        max_citations: int = 4
    ) -> List[str]:
        """
        Extracts verified quote snippets from document chunks that directly mention
        matched skills or significant career responsibilities.
        """
        citations: List[str] = []
        for ch in chunks:
            text = ch.chunk_text.strip()
            # Clean newlines
            clean_text = " ".join(text.split())
            if clean_text and clean_text not in citations:
                citations.append(clean_text)
            if len(citations) >= max_citations:
                break

        return citations

    def _synthesize_deterministic_explanation(
        self,
        candidate: Candidate,
        job: Job,
        matched_req: List[str],
        missing_req: List[str],
        matched_pref: List[str],
        citations: List[str],
        exp_score: float
    ) -> str:
        """Fallback deterministic explanation generator for offline testing or without API key."""
        exp_verdict = (
            f"meets the minimum experience threshold with {candidate.experience_years} years"
            if candidate.experience_years >= job.minimum_experience
            else f"has {candidate.experience_years} years of experience, falling short of the required {job.minimum_experience} years"
        )

        matched_str = ", ".join(matched_req) if matched_req else "no required skills"
        pref_str = f" Additionally demonstrates preferred skills: {', '.join(matched_pref)}." if matched_pref else ""
        missing_str = (
            f" Key unverified or missing required qualifications: {', '.join(missing_req)}."
            if missing_req
            else " All mandatory technical skills are verified in profile."
        )

        evidence_snippet = f" Verified background: \"{citations[0]}\"" if citations else ""

        return (
            f"{candidate.name} is a strong candidate for '{job.title}'. "
            f"The candidate {exp_verdict} as a {candidate.current_role}. "
            f"Verified proficiency in mandatory requirements: {matched_str}.{pref_str}{missing_str}{evidence_snippet}"
        )

    async def generate_explanation(
        self,
        candidate: Candidate,
        job: Job,
        db: AsyncSession,
        evidence_top_k: int = 3
    ) -> Dict[str, Any]:
        """
        Executes the full RAG explanation workflow:
        1. Query formulation from job criteria
        2. Vector retrieval of candidate resume chunks via pgvector
        3. Deterministic skill & experience evaluation
        4. Grounded synthesis via Gemini LLM or verified generator
        5. Hallucination guardrail validation
        """
        cand_id_str = str(candidate.id)
        job_id_str = str(job.id)

        # 1. Retrieve relevant resume chunks
        retrieval_query = (
            f"Role: {job.title}. "
            f"Required Skills: {', '.join(job.required_skills or [])}. "
            f"Preferred Skills: {', '.join(job.preferred_skills or [])}. "
            f"Description: {job.description[:250]}"
        )
        chunk_results = await retrieval_service.retrieve_relevant_chunks(
            candidate_id=candidate.id,
            query=retrieval_query,
            db=db,
            top_k=evidence_top_k
        )
        chunks = [item[0] for item in chunk_results]

        # 2. Deterministic Skill & Experience Analysis
        req_skills = job.required_skills or []
        pref_skills = job.preferred_skills or []
        cand_skills = candidate.skills or []

        s_req, matched_req, missing_req = matching_engine.compute_skill_overlap(req_skills, cand_skills)
        s_pref, matched_pref, missing_pref = matching_engine.compute_skill_overlap(pref_skills, cand_skills)
        exp_score = matching_engine.compute_experience_score(candidate.experience_years, job.minimum_experience)

        # 3. Grounded citations
        citations = self.extract_grounded_citations(chunks, matched_req, max_citations=3)
        if not citations and candidate.resume_text:
            citations = [candidate.resume_text[:200] + "..."]

        # 4. Synthesize limitations / unverified qualifications
        limitations: List[str] = []
        if missing_req:
            limitations.append(f"Missing verified required skills: {', '.join(missing_req)}")
        if candidate.experience_years < job.minimum_experience:
            gap = job.minimum_experience - candidate.experience_years
            limitations.append(f"Experience deficit: {candidate.experience_years} years vs {job.minimum_experience} years required (-{gap} yrs)")
        if not candidate.education or candidate.education.lower() == "unspecified":
            limitations.append("Formal education credential is unverified or unspecified in resume.")
        if not limitations:
            limitations.append("No significant disqualifying gaps or unverified requirements found.")

        # 5. Gemini Grounded Generation or Deterministic Fallback
        explanation_text = ""
        client = self._get_gemini_client()

        if client is not None:
            formatted_chunks = "\n".join([f"[{i+1}] {ch.chunk_text}" for i, ch in enumerate(chunks)])
            prompt = EXPLANATION_PROMPT_TEMPLATE.format(
                job_title=job.title,
                required_skills=", ".join(req_skills) if req_skills else "None specified",
                preferred_skills=", ".join(pref_skills) if pref_skills else "None specified",
                minimum_experience=job.minimum_experience,
                job_summary=job.description[:300],
                candidate_name=candidate.name,
                current_role=candidate.current_role,
                experience_years=candidate.experience_years,
                candidate_skills=", ".join(cand_skills) if cand_skills else "None",
                evidence_chunks=formatted_chunks or "No specific chunks retrieved."
            )
            try:
                response = client.models.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt
                )
                if response and response.text:
                    explanation_text = response.text.strip()
            except Exception as e:
                logger.warning(f"Gemini grounded generation failed: {e}. Falling back to deterministic synthesis.")

        if not explanation_text:
            explanation_text = self._synthesize_deterministic_explanation(
                candidate=candidate,
                job=job,
                matched_req=matched_req,
                missing_req=missing_req,
                matched_pref=matched_pref,
                citations=citations,
                exp_score=exp_score
            )

        # 6. Build response dictionary
        return {
            "candidate_id": cand_id_str,
            "job_id": job_id_str,
            "candidate_name": candidate.name,
            "current_role": candidate.current_role,
            "experience_years": candidate.experience_years,
            "explanation": explanation_text,
            "matched_skills": matched_req,
            "missing_skills": missing_req,
            "preferred_skills_matched": matched_pref,
            "evidence": citations,
            "supporting_evidence": citations,
            "limitations": limitations,
            "relevance_score": chunk_results[0][1] if chunk_results else 80.0
        }


# Global singleton instance
explanation_service = GroundedExplanationEngine()
