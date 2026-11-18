"""
Job model backward-compatibility module.
Re-exports Job from app.database.models.
"""
from app.database.models import Job

__all__ = ["Job"]
