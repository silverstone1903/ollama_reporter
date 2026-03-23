from __future__ import annotations

import time
import logging
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger(__name__)

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory sliding-window rate limiter.

    Limits are per-client IP. Exempt: health check and schema endpoints.
    """

    EXEMPT_PATHS = {"/health", "/schema", "/docs", "/openapi.json", "/redoc"}

    def __init__(self, app, max_requests: int = 20, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _clean_old(self, ip: str, now: float) -> None:
        cutoff = now - self.window
        self._hits[ip] = [t for t in self._hits[ip] if t > cutoff]

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)
        if request.headers.get("upgrade", "").lower() == "websocket":
            return await call_next(request)

        ip = self._get_client_ip(request)
        now = time.time()
        self._clean_old(ip, now)

        if len(self._hits[ip]) >= self.max_requests:
            retry_after = int(self.window - (now - self._hits[ip][0]))
            logger.warning("Rate limit exceeded for %s", ip)
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Too many requests",
                    "detail": f"Limit: {self.max_requests} requests per {self.window}s. Retry after {retry_after}s.",
                },
                headers={"Retry-After": str(retry_after)},
            )

        self._hits[ip].append(now)
        return await call_next(request)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs method, path, status code, and response time for every request."""

    QUIET_PATHS = {"/health", "/_stcore/health"}

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000

        path = request.url.path
        # Don't spam logs with health check polls
        if path in self.QUIET_PATHS:
            return response

        client_ip = request.client.host if request.client else "-"
        logger.info(
            "%s %s %s → %d (%.0fms)",
            client_ip,
            request.method,
            path,
            response.status_code,
            elapsed_ms,
        )

        return response
