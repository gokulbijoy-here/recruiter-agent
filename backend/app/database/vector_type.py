"""
Polymorphic Vector Type for SQLAlchemy
Seamlessly handles native pgvector.sqlalchemy.Vector on PostgreSQL,
and falls back to JSON-serialized lists of floats for SQLite development and testing.
"""

import json
from sqlalchemy import types
from app.core.config import settings

is_sqlite = "sqlite" in settings.DATABASE_URL.lower()

try:
    from pgvector.sqlalchemy import Vector
    HAS_PGVECTOR = True
except ImportError:
    HAS_PGVECTOR = False


class VectorType(types.TypeDecorator):
    """
    Polymorphic Vector Type:
    Uses native pgvector.sqlalchemy.Vector on PostgreSQL with dimension checking.
    Gracefully falls back to JSON-serialized floats on SQLite or in environments without pgvector.
    """
    impl = types.JSON
    cache_ok = True
    comparator_factory = Vector.comparator_factory if HAS_PGVECTOR else types.TypeDecorator.Comparator

    def __init__(self, dim=384, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and HAS_PGVECTOR:
            return dialect.type_descriptor(Vector(self.dim))
        else:
            return dialect.type_descriptor(types.JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, (list, tuple)):
            if dialect.name == "postgresql" and HAS_PGVECTOR:
                return [float(x) for x in value]
            return json.dumps([float(x) for x in value])
        return value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):
            try:
                return json.loads(value)
            except Exception:
                return value
        return value
