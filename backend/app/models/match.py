"""
Match model backward-compatibility module.
Re-exports Match from app.database.models.
"""
from app.database.models import Match

__all__ = ["Match"]
