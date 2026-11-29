"""
In-memory sliding window rate limiting middleware for Relay API.
Prevents rapid abuse, request flooding, and API retry loops.
"""

import time
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class SlidingWindowRateLimiter:
    """
    Sliding window rate limiter storing timestamps in-memory.
    """

    def __init__(self, requests_per_minute: int = 60, window_seconds: int = 60):
        self.requests_per_minute = requests_per_minute
        self.window_seconds = window_seconds
        self.requests: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, client_key: str) -> tuple[bool, int]:
        """
        Check if client_key is allowed to make a request.
        Returns: (is_allowed: bool, retry_after_seconds: int)
        """
        now = time.time()
        cutoff = now - self.window_seconds

        # Clean old timestamps
        timestamps = [t for t in self.requests[client_key] if t > cutoff]
        self.requests[client_key] = timestamps

        if len(timestamps) >= self.requests_per_minute:
            oldest = timestamps[0]
            retry_after = max(1, int(oldest + self.window_seconds - now))
            return False, retry_after

        self.requests[client_key].append(now)
        return True, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware applying rate limits to API routes.
    """

    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.limiter = SlidingWindowRateLimiter(requests_per_minute=requests_per_minute)

    async def dispatch(self, request: Request, call_next):
        # Allow preflight CORS requests and health/docs endpoints without rate limiting
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path
        if path.startswith("/health") or path.startswith("/docs") or path.startswith("/openapi.json"):
            return await call_next(request)

        # Identify client by Authorization token header or client host IP
        auth_header = request.headers.get("Authorization", "")
        client_key = auth_header[-32:] if len(auth_header) > 32 else (request.client.host if request.client else "unknown")

        allowed, retry_after = self.limiter.is_allowed(client_key)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again shortly."},
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
