"""
Application Configuration Core Module
Manages environment variables, database connection strings, Gemini API settings,
embedding parameters, and CORS policies via Pydantic v2 Settings.
"""

import os
import json
from typing import List, Union, Optional
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Recruiter Agent API"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database Configuration (PostgreSQL 16 + pgvector / SQLite local fallback)
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "recruiter_agent"

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/recruiter_agent"
    DATABASE_URL_SYNC: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/recruiter_agent"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def assemble_database_url(cls, v: Optional[str]) -> str:
        if not v:
            return "postgresql+asyncpg://postgres:postgres@localhost:5432/recruiter_agent"
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+asyncpg://", 1)
        if v.startswith("postgresql://") and not v.startswith("postgresql+"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    @field_validator("DATABASE_URL_SYNC", mode="before")
    @classmethod
    def assemble_database_url_sync(cls, v: Optional[str]) -> str:
        if not v:
            return "postgresql+psycopg2://postgres:postgres@localhost:5432/recruiter_agent"
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+psycopg2://", 1)
        if v.startswith("postgresql://") and not v.startswith("postgresql+"):
            return v.replace("postgresql://", "postgresql+psycopg2://", 1)
        return v

    # Google Gemini API Settings (google-genai SDK)
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-flash"
    GEMINI_TEMPERATURE: float = 0.0

    # Fallback / OpenAI Settings
    OPENAI_API_KEY: Optional[str] = "mock-dev-key"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.0

    # Dense Vector Embedding Settings (Sentence Transformers)
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DEVICE: str = "cpu"
    DISABLE_LOCAL_EMBEDDINGS: bool = False
    VECTOR_DIMENSION: int = 384

    # Agent Orchestration Constraints
    MAX_AGENT_TURNS: int = 6
    DEFAULT_SHORTLIST_SIZE: int = 5
    MIN_SCORE_THRESHOLD: float = 65.0

    # Deterministic Matching Weights (Must sum to 1.00)
    WEIGHT_REQUIRED_SKILLS: float = 0.40
    WEIGHT_PREFERRED_SKILLS: float = 0.15
    WEIGHT_EXPERIENCE: float = 0.20
    WEIGHT_SEMANTIC: float = 0.25

    # CORS Origins for Frontend Integration (Next.js)
    CORS_ORIGINS: Union[str, List[str]] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000"
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.is_production:
            # Ensure debug mode is disabled in production unless explicitly overridden
            if "DEBUG" not in os.environ and self.DEBUG:
                self.DEBUG = False

            # Prevent silent localhost fallback in production
            db_lower = (self.DATABASE_URL or "").lower()
            if not db_lower or "localhost" in db_lower or "127.0.0.1" in db_lower:
                raise ValueError(
                    "Production configuration error: DATABASE_URL must be configured "
                    "and cannot fall back to localhost or 127.0.0.1."
                )

            # Derive DATABASE_URL_SYNC from DATABASE_URL if sync URL was not explicitly set
            sync_lower = (self.DATABASE_URL_SYNC or "").lower()
            if not sync_lower or "localhost" in sync_lower or "127.0.0.1" in sync_lower:
                self.DATABASE_URL_SYNC = (
                    self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
                    .replace("sqlite+aiosqlite://", "sqlite://", 1)
                )
        return self

    model_config = SettingsConfigDict(
        env_file=".env" if os.getenv("ENVIRONMENT", "development").strip().lower() != "production" else None,
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
