"""
Backward-compatibility adapter re-exporting VectorType from app.database.vector_type.
"""
from app.database.vector_type import VectorType, HAS_PGVECTOR

__all__ = ["VectorType", "HAS_PGVECTOR"]
