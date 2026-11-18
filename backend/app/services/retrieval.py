"""
RAG Candidate Document Retrieval Service
Chunks candidate resume texts, generates 384-dimensional dense vector embeddings,
persists document chunks in PostgreSQL (pgvector), and retrieves relevant evidence
snippets conditioned on job criteria and candidate filters.
"""

import re
import uuid
import logging
from typing import List, Dict, Any, Tuple, Optional, Union
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, and_

from app.core.config import settings
from app.database.models import Candidate, CandidateDocumentChunk
from app.services.embeddings import embeddings_service

logger = logging.getLogger("recruiter_agent.retrieval")

is_sqlite = "sqlite" in settings.DATABASE_URL.lower()

try:
    from pgvector.sqlalchemy import Vector
    HAS_PGVECTOR = True
except ImportError:
    HAS_PGVECTOR = False


class CandidateRetrievalService:
    """
    Retrieval-Augmented Generation (RAG) Service for Candidate Profile Information.
    Manages semantic document chunking, pgvector indexing, and candidate-scoped
    evidence retrieval.
    """

    def __init__(self, chunk_size: int = 40, chunk_overlap: int = 15):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @staticmethod
    def chunk_resume_text(
        resume_text: str,
        target_words: int = 40,
        overlap_words: int = 15
    ) -> List[str]:
        """
        Splits raw resume text into coherent, manageable document chunks.
        Preserves natural sentence boundaries and bullet points where possible.
        """
        if not resume_text or not resume_text.strip():
            return []

        # Split into sentences or major bullet points
        raw_sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+|\n+", resume_text)
            if s and s.strip()
        ]

        if not raw_sentences:
            return [resume_text.strip()]

        chunks: List[str] = []
        current_chunk_words: List[str] = []
        current_chunk_len = 0

        for sentence in raw_sentences:
            sent_words = sentence.split()
            if not sent_words:
                continue

            if current_chunk_len + len(sent_words) <= target_words:
                current_chunk_words.append(sentence)
                current_chunk_len += len(sent_words)
            else:
                if current_chunk_words:
                    chunk_str = " ".join(current_chunk_words).strip()
                    if chunk_str:
                        chunks.append(chunk_str)

                    # Preserve overlap from trailing words/sentence
                    overlap_buffer: List[str] = []
                    acc_words = 0
                    for prev_sent in reversed(current_chunk_words):
                        w_count = len(prev_sent.split())
                        if acc_words + w_count <= overlap_words:
                            overlap_buffer.insert(0, prev_sent)
                            acc_words += w_count
                        else:
                            break
                    current_chunk_words = overlap_buffer + [sentence]
                    current_chunk_len = sum(len(s.split()) for s in current_chunk_words)
                else:
                    # Single very long sentence
                    chunks.append(sentence)
                    current_chunk_words = []
                    current_chunk_len = 0

        if current_chunk_words:
            chunk_str = " ".join(current_chunk_words).strip()
            if chunk_str and (not chunks or chunk_str != chunks[-1]):
                chunks.append(chunk_str)

        # Fallback if text couldn't be split
        if not chunks and resume_text.strip():
            chunks.append(resume_text.strip())

        return chunks

    async def index_candidate_chunks(
        self,
        candidate: Candidate,
        db: AsyncSession,
        force_reindex: bool = False
    ) -> List[CandidateDocumentChunk]:
        """
        Generates and persists 384-dimensional vector embeddings for all resume chunks
        belonging to a candidate.
        """
        cand_uuid = candidate.id if isinstance(candidate.id, uuid.UUID) else uuid.UUID(str(candidate.id))

        # Check existing chunks
        if not force_reindex:
            existing = await db.execute(
                select(CandidateDocumentChunk)
                .where(CandidateDocumentChunk.candidate_id == cand_uuid)
                .order_by(CandidateDocumentChunk.chunk_index)
            )
            chunks_in_db = existing.scalars().all()
            if chunks_in_db:
                return list(chunks_in_db)

        # If re-indexing, remove stale chunks
        await db.execute(
            delete(CandidateDocumentChunk).where(CandidateDocumentChunk.candidate_id == cand_uuid)
        )
        await db.flush()

        raw_chunks = self.chunk_resume_text(candidate.resume_text)
        if not raw_chunks:
            # Fallback chunk with candidate profile summary
            fallback_text = f"{candidate.name} is a {candidate.current_role} with {candidate.experience_years} years experience in {', '.join(candidate.skills)}."
            raw_chunks = [fallback_text]

        # Generate 384-dimensional embeddings
        chunk_objects: List[CandidateDocumentChunk] = []
        for idx, chunk_text in enumerate(raw_chunks):
            vector = embeddings_service.embed_text(chunk_text)
            chunk_obj = CandidateDocumentChunk(
                candidate_id=cand_uuid,
                chunk_text=chunk_text,
                embedding=vector,
                chunk_index=idx
            )
            db.add(chunk_obj)
            chunk_objects.append(chunk_obj)

        await db.commit()
        for c in chunk_objects:
            await db.refresh(c)

        logger.info(f"Indexed {len(chunk_objects)} document chunks for candidate {cand_uuid} ({candidate.name}).")
        return chunk_objects

    async def ensure_candidate_indexed(
        self,
        candidate_id: Union[uuid.UUID, str],
        db: AsyncSession
    ) -> List[CandidateDocumentChunk]:
        """Ensures that resume chunks exist in PostgreSQL for the given candidate ID."""
        cand_uuid = candidate_id if isinstance(candidate_id, uuid.UUID) else uuid.UUID(str(candidate_id))
        res = await db.execute(
            select(CandidateDocumentChunk)
            .where(CandidateDocumentChunk.candidate_id == cand_uuid)
            .order_by(CandidateDocumentChunk.chunk_index)
        )
        existing = res.scalars().all()
        if existing:
            return list(existing)

        cand = await db.get(Candidate, cand_uuid)
        if not cand:
            return []

        return await self.index_candidate_chunks(cand, db)

    async def index_all_candidates(self, db: AsyncSession, force_reindex: bool = False) -> int:
        """Indexes document chunks for every candidate profile stored in the database."""
        result = await db.execute(select(Candidate))
        candidates = result.scalars().all()
        total_indexed = 0

        for cand in candidates:
            chunks = await self.index_candidate_chunks(cand, db, force_reindex=force_reindex)
            total_indexed += len(chunks)

        logger.info(f"Completed RAG indexing: {total_indexed} chunks indexed across {len(candidates)} candidates.")
        return total_indexed

    async def retrieve_relevant_chunks(
        self,
        candidate_id: Union[uuid.UUID, str],
        query: str,
        db: AsyncSession,
        top_k: int = 3
    ) -> List[Tuple[CandidateDocumentChunk, float]]:
        """
        Retrieves top-K most relevant resume chunks for a specific candidate
        matching the query criteria.
        Returns list of (CandidateDocumentChunk, relevance_score_pct [0.0 - 100.0]).
        """
        cand_uuid = candidate_id if isinstance(candidate_id, uuid.UUID) else uuid.UUID(str(candidate_id))

        # Ensure chunks exist
        await self.ensure_candidate_indexed(cand_uuid, db)

        # 1. Embed search query
        query_vector = embeddings_service.embed_text(query)

        # 2. Vector search execution
        if not is_sqlite and HAS_PGVECTOR:
            # Native PostgreSQL pgvector cosine distance
            stmt = (
                select(
                    CandidateDocumentChunk,
                    CandidateDocumentChunk.embedding.cosine_distance(query_vector).label("distance")
                )
                .where(CandidateDocumentChunk.candidate_id == cand_uuid)
                .order_by("distance")
                .limit(top_k)
            )
            res = await db.execute(stmt)
            rows = res.all()

            results: List[Tuple[CandidateDocumentChunk, float]] = []
            for chunk, dist in rows:
                distance = float(dist)
                cos_sim = 1.0 - distance
                relevance_pct = max(0.0, min(100.0, ((cos_sim - 0.15) / 0.75) * 100.0))
                results.append((chunk, round(relevance_pct, 2)))
            return results

        else:
            # SQLite / In-Process fallback
            stmt = (
                select(CandidateDocumentChunk)
                .where(CandidateDocumentChunk.candidate_id == cand_uuid)
            )
            res = await db.execute(stmt)
            chunks = res.scalars().all()

            scored: List[Tuple[CandidateDocumentChunk, float, float]] = []
            for ch in chunks:
                ch_vec = ch.embedding
                if isinstance(ch_vec, str):
                    import json
                    ch_vec = json.loads(ch_vec)

                dist = embeddings_service.cosine_distance(query_vector, ch_vec)
                cos_sim = 1.0 - dist
                relevance_pct = max(0.0, min(100.0, ((cos_sim - 0.15) / 0.75) * 100.0))
                scored.append((ch, dist, round(relevance_pct, 2)))

            # Sort ascending by distance (most similar first)
            scored.sort(key=lambda x: x[1])
            return [(item[0], item[2]) for item in scored[:top_k]]


# Global singleton instance
retrieval_service = CandidateRetrievalService()
