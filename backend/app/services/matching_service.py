"""
Matching Service Backward Compatibility Adapter
Re-exports from app.services.matching.
"""

from app.services.matching import (
    CandidateMatchingEngine,
    matching_engine,
    CandidateMatchingEngine as MatchingService,
    matching_engine as matching_service,
    SKILL_ALIASES
)

__all__ = [
    "CandidateMatchingEngine",
    "matching_engine",
    "MatchingService",
    "matching_service",
    "SKILL_ALIASES"
]
