"""
Candidate Intelligence Embedding Engine
Loads Sentence-Transformers ('all-MiniLM-L6-v2') once as a singleton,
transforms unstructured resume text and structured skills into 384-dimensional dense vectors,
and enforces L2-normalization for exact pgvector cosine distance operations (<=>).
"""

import os
import math
import re
import hashlib
import logging
import threading
from typing import List, Optional, Union, Dict, Any
import numpy as np

from app.core.config import settings

logger = logging.getLogger("recruiter_agent.embeddings")


class EmbeddingEngine:
    """
    Singleton Embedding Service for candidate profiling and semantic search.
    Uses thread-safe lazy loading so the transformer model is initialized only once
    when embeddings are actually requested, keeping server startup memory minimal.
    """

    _instance = None
    _model = None
    _model_loaded = False
    _load_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, model_name: Optional[str] = None, dim: int = 384):
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self.dim = dim

    def _load_model(self):
        """Thread-safe lazy loader that initializes sentence-transformers at most once."""
        if EmbeddingEngine._model_loaded:
            return

        with EmbeddingEngine._load_lock:
            if EmbeddingEngine._model_loaded:
                return

            if settings.DISABLE_LOCAL_EMBEDDINGS or os.getenv("DISABLE_LOCAL_EMBEDDINGS", "false").lower() in ("1", "true", "yes"):
                logger.warning(
                    "Local SentenceTransformer disabled via DISABLE_LOCAL_EMBEDDINGS. "
                    "Semantic MiniLM embedding search is unavailable in this mode."
                )
                EmbeddingEngine._model = None
                EmbeddingEngine._model_loaded = True
                return

            try:
                try:
                    import torch
                    torch.set_num_threads(1)
                except ImportError:
                    pass

                from sentence_transformers import SentenceTransformer
                logger.info(f"Lazy-loading SentenceTransformer model '{self.model_name}' on device '{settings.EMBEDDING_DEVICE}'...")
                EmbeddingEngine._model = SentenceTransformer(
                    self.model_name,
                    device=settings.EMBEDDING_DEVICE
                )
                EmbeddingEngine._model_loaded = True
                logger.info(f"Successfully loaded SentenceTransformer '{self.model_name}' (384-d).")
            except ImportError:
                logger.warning("sentence-transformers not installed. Using calibrated mathematical vectorizer.")
                EmbeddingEngine._model = None
                EmbeddingEngine._model_loaded = True
            except Exception as e:
                logger.warning(f"Could not load SentenceTransformer ({e}). Using calibrated vectorizer.")
                EmbeddingEngine._model = None
                EmbeddingEngine._model_loaded = True

    @staticmethod
    def construct_candidate_text(
        current_role: Optional[str] = None,
        experience_years: Optional[int] = None,
        skills: Optional[List[str]] = None,
        education: Optional[str] = None,
        resume_text: Optional[str] = None
    ) -> str:
        """
        Combines structured profile metadata and resume description into
        an information-dense representation for semantic vector indexing.
        Gracefully handles missing or empty fields.
        """
        parts = []

        if current_role and current_role.strip():
            parts.append(f"Role: {current_role.strip()}")

        if experience_years is not None and experience_years >= 0:
            parts.append(f"Experience: {experience_years} years")

        if skills and len(skills) > 0:
            cleaned_skills = [s.strip() for s in skills if s and s.strip()]
            if cleaned_skills:
                parts.append(f"Technical Skills: {', '.join(cleaned_skills)}")

        if education and education.strip():
            parts.append(f"Education: {education.strip()}")

        if resume_text and resume_text.strip():
            # Clean excessive newlines/whitespace
            cleaned_resume = " ".join(resume_text.split())
            parts.append(f"Resume Summary: {cleaned_resume}")

        if not parts:
            return "General Technology Candidate"

        return ". ".join(parts)

    def embed_text(self, text: str) -> List[float]:
        """
        Generates a 384-dimensional unit-normalized dense float vector for a given text.
        """
        if not text or not text.strip():
            text = "General Technology Professional"

        self._load_model()

        if EmbeddingEngine._model is not None:
            try:
                raw_vector = EmbeddingEngine._model.encode(
                    text,
                    convert_to_numpy=True,
                    normalize_embeddings=True
                )
                return [float(x) for x in raw_vector.tolist()]
            except Exception as e:
                logger.error(f"Transformer inference error: {e}. Falling back to calibrated vectorizer.")

        # Fallback calibrated vectorizer
        return self._calibrated_fallback_embed(text)

    def embed_candidate_profile(
        self,
        current_role: Optional[str] = None,
        experience_years: Optional[int] = None,
        skills: Optional[List[str]] = None,
        education: Optional[str] = None,
        resume_text: Optional[str] = None
    ) -> List[float]:
        """Synthesizes candidate profile text and generates 384-d normalized vector."""
        text = self.construct_candidate_text(
            current_role=current_role,
            experience_years=experience_years,
            skills=skills,
            education=education,
            resume_text=resume_text
        )
        return self.embed_text(text)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Batch embedding of multiple text strings."""
        if not texts:
            return []

        self._load_model()

        if EmbeddingEngine._model is not None:
            try:
                embeddings = EmbeddingEngine._model.encode(
                    texts,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                    batch_size=32
                )
                return [[float(x) for x in v] for v in embeddings]
            except Exception as e:
                logger.error(f"Batch embedding error: {e}")

        return [self.embed_text(t) for t in texts]

    def _calibrated_fallback_embed(self, text: str) -> List[float]:
        """
        High-dimensional calibrated vectorizer ensuring consistent cluster alignment
        and exact unit L2-norm when PyTorch/transformer is offline.
        """
        SEMANTIC_ANCHORS = {
            "backend": ["python", "fastapi", "django", "flask", "sqlalchemy", "postgresql", "postgres", "redis", "microservices"],
            "ai_ml": ["machine learning", "pytorch", "transformers", "nlp", "llm", "embeddings", "pgvector", "langchain"],
            "frontend": ["react", "next.js", "typescript", "javascript", "tailwind", "css", "html", "vue"],
            "devops": ["kubernetes", "docker", "aws", "terraform", "ci/cd", "cloud", "linux", "prometheus"],
            "data": ["sql", "spark", "airflow", "snowflake", "big data", "etl", "analytics", "tableau"],
            "java": ["java", "spring boot", "spring", "jvm", "hibernate", "maven", "kafka"]
        }

        clean_text = text.lower()
        vec = [0.0] * self.dim

        # 1. Domain anchors
        domains = list(SEMANTIC_ANCHORS.keys())
        band_size = 20
        for d_idx, domain in enumerate(domains):
            weight = sum(1.5 for kw in SEMANTIC_ANCHORS[domain] if kw in clean_text)
            if weight > 0:
                start = d_idx * band_size
                for b in range(band_size):
                    vec[start + b] += weight * math.cos((b + 1) * 0.5)

        # 2. Token hashing for remainder
        words = re.findall(r"\b[a-zA-Z0-9_\-\.\+#]+\b", clean_text)
        for idx, word in enumerate(words):
            h = int(hashlib.sha256(word.encode("utf-8")).hexdigest(), 16)
            pos = 120 + (h % (self.dim - 120))
            val = ((h >> 8) % 1000) / 1000.0 - 0.5
            vec[pos] += val * (1.0 / math.sqrt(idx + 1))

        # 3. Strict L2 Normalization
        norm = math.sqrt(sum(x * x for x in vec))
        if norm > 1e-9:
            vec = [x / norm for x in vec]
        else:
            vec = [1.0 / math.sqrt(self.dim)] * self.dim

        return vec

    @staticmethod
    def cosine_similarity(v1: Optional[List[float]], v2: Optional[List[float]]) -> float:
        """Computes cosine similarity between two unit vectors: dot(v1, v2)."""
        if not v1 or not v2:
            return 0.0
        if len(v1) != len(v2):
            raise ValueError(f"Vector dimensions mismatch: {len(v1)} vs {len(v2)}")
        dot = sum(a * b for a, b in zip(v1, v2))
        return max(-1.0, min(1.0, dot))

    @staticmethod
    def cosine_distance(v1: List[float], v2: List[float]) -> float:
        """Computes cosine distance: 1.0 - cosine_similarity(v1, v2)."""
        sim = EmbeddingEngine.cosine_similarity(v1, v2)
        return max(0.0, 1.0 - sim)


# Global singleton instance
embeddings_service = EmbeddingEngine()
