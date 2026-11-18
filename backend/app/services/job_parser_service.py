"""
Job Parser Service Backward Compatibility Adapter
Re-exports from app.services.job_analyzer.
"""
from app.services.job_analyzer import (
    JobAnalyzer,
    job_analyzer,
    JobAnalyzer as JobParserService,
    job_analyzer as job_parser_service
)

__all__ = [
    "JobAnalyzer",
    "job_analyzer",
    "JobParserService",
    "job_parser_service"
]
