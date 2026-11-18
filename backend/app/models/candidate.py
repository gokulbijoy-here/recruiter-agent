"""
Candidate model backward-compatibility module.
Re-exports Candidate from app.database.models.
"""
from app.database.models import Candidate, CandidateDocumentChunk

__all__ = ["Candidate", "CandidateDocumentChunk"]
