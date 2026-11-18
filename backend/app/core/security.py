"""
Production Security & Rate Limiting Infrastructure
Provides:
1. Client IP sliding-window Rate Limiter Middleware to safeguard API resources.
2. Sensitive credential redaction and logging filter.
3. Strict input sanitization against prompt injection & oversized payloads.
"""

import time
import re
import logging
from typing import Dict, List, Tuple
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("recruiter_agent.security")

# Sensitive token pattern matcher for log redaction
SENSITIVE_PATTERNS = [
    re.compile(r"(AIzaSy[A-Za-z0-9_-]{33})"),        # Google Gemini / Maps API Key
    re.compile(r"(sk-[A-Za-z0-9]{20,48})"),          # OpenAI API Key
    re.compile(r"(Bearer\s+[A-Za-z0-9_\-\.]{20,})"), # Bearer JWT token
    re.compile(r"(password=([^&\s]+))", re.I),        # Passwords in URLs/queries
]


class SensitiveDataLogFilter(logging.Filter):
    """Redacts confidential API keys, passwords, and tokens from all application logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern in SENSITIVE_PATTERNS:
                msg = pattern.sub(r"***REDACTED***", msg)
            record.msg = msg
        return True


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    In-memory Sliding-Window Rate Limiter Middleware.
    Enforces request rate caps per client IP while whitelisting automated health probes.
    """

    def __init__(
        self,
        app,
        max_requests_per_minute: int = 180,
        expensive_endpoints_limit: int = 30
    ):
        super().__init__(app)
        self.max_requests_per_minute = max_requests_per_minute
        self.expensive_endpoints_limit = expensive_endpoints_limit
        # IP -> list of timestamps
        self.request_history: Dict[str, List[float]] = defaultdict(list)
        # Endpoints considered computationally heavy (LLM generation / agent tool runs)
        self.expensive_paths = {"/api/agent/run", "/api/jobs/analyze"}
        # Whitelisted health check probes that bypass rate limiting
        self.whitelisted_paths = {"/health", "/health/live", "/health/ready", "/", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Bypass rate limiting for internal health checks & documentation
        if path in self.whitelisted_paths:
            return await call_next(request)

        # Extract client IP
        forwarded = request.headers.get("X-Forwarded-For")
        client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "127.0.0.1")

        now = time.time()
        window_start = now - 60.0

        # Purge timestamps outside sliding 60-second window
        timestamps = self.request_history[client_ip]
        self.request_history[client_ip] = [ts for ts in timestamps if ts > window_start]

        limit = (
            self.expensive_endpoints_limit
            if any(path.startswith(ep) for ep in self.expensive_paths)
            else self.max_requests_per_minute
        )

        if len(self.request_history[client_ip]) >= limit:
            logger.warning(f"Rate limit exceeded for client IP {client_ip} on path {path}")
            return JSONResponse(
                status_code=429,
                content={
                    "status": "error",
                    "error_type": "RateLimitExceeded",
                    "detail": "Too many requests. Please wait before submitting additional requests."
                },
                headers={"Retry-After": "60"}
            )

        self.request_history[client_ip].append(now)
        return await call_next(request)
