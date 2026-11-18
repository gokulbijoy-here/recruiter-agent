"""
Embedding Service Adapter Module
Provides backward-compatibility re-exports from app.services.embeddings.
"""

from app.services.embeddings import (
    EmbeddingEngine,
    embeddings_service,
    EmbeddingEngine as EmbeddingService,
    embeddings_service as embedding_service
)

__all__ = [
    "EmbeddingEngine",
    "embeddings_service",
    "EmbeddingService",
    "embedding_service"
]
