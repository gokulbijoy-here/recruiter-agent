"""
AgentExecution & ToolLog model backward-compatibility module.
Re-exports from app.database.models.
"""
from app.database.models import AgentExecution, ToolLog

__all__ = ["AgentExecution", "ToolLog"]
