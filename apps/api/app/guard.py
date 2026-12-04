"""Cheap, dependency-free guardrails for a public pilot surface.

Limits are per process. The pilot runs a single API worker, so this is the
right trade-off: no Redis, no extra service, and a hard ceiling that still
holds when a client ignores every client-side limit.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import settings

UPLOAD_PATH = "/documents"
UPLOAD_CEILING = 11 * 1024 * 1024


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, seconds: int = 60) -> bool:
        if limit <= 0:
            return False
        now = time.monotonic()
        cutoff = now - seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            if len(self._hits) > 4096:
                for stale in [name for name, hits in self._hits.items() if not hits or hits[-1] <= cutoff]:
                    self._hits.pop(stale, None)
            return True


limits = SlidingWindow()


def require(key: str, limit: int, seconds: int = 60) -> None:
    if not limits.allow(key, limit, seconds):
        raise HTTPException(429, "Too many requests. Wait a minute and try again.")


def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()[:64]
    host = request.client.host if request.client else "unknown"
    return host[:64]


class GuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith("/api"):
            if not limits.allow(f"api:{client_key(request)}", settings.api_requests_per_minute):
                return JSONResponse(
                    {"detail": "Too many requests. Wait a minute and try again."},
                    status_code=429, headers={"Retry-After": "60", "Cache-Control": "no-store"},
                )
            declared = request.headers.get("content-length")
            if declared:
                try:
                    length = int(declared)
                except ValueError:
                    return JSONResponse({"detail": "Invalid Content-Length"}, status_code=400)
                ceiling = UPLOAD_CEILING if UPLOAD_PATH in path else settings.max_api_body_bytes
                if length > ceiling:
                    return JSONResponse(
                        {"detail": "The request body is too large."},
                        status_code=413, headers={"Cache-Control": "no-store"},
                    )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Server"] = "verifret"
        if path.startswith("/api"):
            if "cache-control" not in response.headers:
                response.headers["Cache-Control"] = "no-store"
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response
