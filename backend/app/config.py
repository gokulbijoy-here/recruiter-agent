"""
Backward-compatibility adapter re-exporting settings from app.core.config.
"""
from app.core.config import settings, Settings

__all__ = ["settings", "Settings"]
