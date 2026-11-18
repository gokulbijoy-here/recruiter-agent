"""
Backward-compatibility adapter re-exporting from app.database.connection.
"""
from app.database.connection import (
    Base,
    init_db,
    get_db,
    async_engine,
    sync_engine,
    AsyncSessionLocal,
    SyncSessionLocal,
    is_sqlite
)

__all__ = [
    "Base",
    "init_db",
    "get_db",
    "async_engine",
    "sync_engine",
    "AsyncSessionLocal",
    "SyncSessionLocal",
    "is_sqlite"
]
