import uuid
from typing import List, Optional, Dict, Any, Tuple
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.candidate import Candidate
from app.services.embedding_service import embedding_service
from app.config import settings

logger = logging.getLogger("recruiter_agent.candidate_service")

is_sqlite = "sqlite" in settings.DATABASE_URL.lower()

try:
    from pgvector.sqlalchemy import Vector
    HAS_PGVECTOR = True
except ImportError:
    HAS_PGVECTOR = False


class CandidateService:
    """
    Candidate Retrieval Service:
    Executes hybrid semantic search combining pgvector cosine distance (<=>)
    with SQL relational filters (experience, location, required skills).
    Includes in-process vector cosine distance fallback for SQLite local development.
    """

    @staticmethod
    def construct_candidate_search_text(candidate: Candidate) -> str:
        """Constructs an information-dense text representation for vector indexing."""
        skills_str = ", ".join(candidate.skills) if candidate.skills else "None"
        return (
            f"Title: {candidate.current_role}. "
            f"Experience: {candidate.experience_years} years. "
            f"Skills: {skills_str}. "
            f"Education: {candidate.education}. "
            f"Resume: {candidate.resume_text}"
        )

    @classmethod
    async def reembed_all_candidates(cls, db: AsyncSession) -> int:
        """
        Embeds all candidate profiles using the active EmbeddingService
        and commits the vectors to the database.
        """
        query = select(Candidate)
        result = await db.execute(query)
        candidates = result.scalars().all()

        updated_count = 0
        for cand in candidates:
            search_text = cls.construct_candidate_search_text(cand)
            cand.embedding = embedding_service.embed_text(search_text)
            updated_count += 1

        await db.commit()
        logger.info(f"Successfully re-embedded {updated_count} candidates.")
        return updated_count

    @classmethod
    async def search_candidates(
        cls,
        db: AsyncSession,
        query: str,
        required_skills: Optional[List[str]] = None,
        minimum_experience: Optional[int] = 0,
        location: Optional[str] = None,
        limit: int = 10
    ) -> List[Tuple[Candidate, float, float]]:
        """
        Executes hybrid vector similarity search + relational filtering.
        Returns a list of tuples: (Candidate, cosine_distance, semantic_score_pct)
        where cosine_distance is in [0, 2] and semantic_score_pct is in [0, 100].
        """
        # 1. Embed query into 384-dimensional dense vector
        query_vector = embedding_service.embed_text(query)

        # 2. Query execution based on database engine
        if not is_sqlite and HAS_PGVECTOR:
            # Native PostgreSQL pgvector cosine distance: Candidate.embedding.cosine_distance(query_vector)
            stmt = select(
                Candidate,
                Candidate.embedding.cosine_distance(query_vector).label("distance")
            )
            filters = []
            if minimum_experience and minimum_experience > 0:
                filters.append(Candidate.experience_years >= minimum_experience)
            if location:
                import re
                from sqlalchemy import or_
                city = re.sub(r"\(.*?\)", "", location).strip().split(",")[0].strip()
                if city and city.lower() not in ["remote", "any", "all", ""]:
                    filters.append(or_(
                        Candidate.location.ilike(f"%{city}%"),
                        Candidate.location.ilike("%Remote%")
                    ))

            if filters:
                stmt = stmt.where(and_(*filters))

            stmt = stmt.order_by("distance").limit(limit)
            result = await db.execute(stmt)
            rows = result.all()

            results = []
            for cand, distance in rows:
                dist = float(distance)
                # Convert cosine distance to normalized similarity score [0, 100]
                # Distance = 1 - cos(theta) => cos(theta) = 1 - distance
                cos_sim = 1.0 - dist
                sem_score = max(0.0, min(100.0, ((cos_sim - 0.20) / 0.70) * 100.0))
                results.append((cand, dist, round(sem_score, 2)))
            return results

        else:
            # SQLite / In-Process fallback with exact cosine similarity computation
            stmt = select(Candidate)
            filters = []
            if minimum_experience and minimum_experience > 0:
                filters.append(Candidate.experience_years >= minimum_experience)
            if location:
                import re
                from sqlalchemy import or_
                city = re.sub(r"\(.*?\)", "", location).strip().split(",")[0].strip()
                if city and city.lower() not in ["remote", "any", "all", ""]:
                    filters.append(or_(
                        Candidate.location.ilike(f"%{city}%"),
                        Candidate.location.ilike("%Remote%")
                    ))

            if filters:
                stmt = stmt.where(and_(*filters))

            result = await db.execute(stmt)
            candidates = result.scalars().all()

            # Rank candidates by vector cosine distance
            scored_candidates = []
            for cand in candidates:
                cand_vec = cand.embedding
                if isinstance(cand_vec, str):
                    import json
                    cand_vec = json.loads(cand_vec)
                elif cand_vec is None:
                    cand_vec = embedding_service.embed_candidate_profile(
                        current_role=cand.current_role,
                        experience_years=cand.experience_years,
                        skills=cand.skills,
                        education=cand.education,
                        resume_text=cand.resume_text
                    )

                dist = embedding_service.cosine_distance(query_vector, cand_vec)
                cos_sim = 1.0 - dist
                sem_score = max(0.0, min(100.0, ((cos_sim - 0.20) / 0.70) * 100.0))
                scored_candidates.append((cand, dist, round(sem_score, 2)))

            # Sort ascending by distance (most similar first)
            scored_candidates.sort(key=lambda x: x[1])
            return scored_candidates[:limit]


candidate_service = CandidateService()
