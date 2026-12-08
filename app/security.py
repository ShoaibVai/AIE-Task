"""API Key authentication and sliding-window rate limiting."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request, status

from app.config import Settings, get_settings


class InMemoryRateLimiter:
    """Thread-safe sliding window rate limiter (60s window)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_sec: float = 60.0) -> bool:
        now = time.monotonic()
        cutoff = now - window_sec
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = InMemoryRateLimiter()


def require_api_key(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> str:
    api_key = request.headers.get("X-API-Key", "")
    if not api_key or not hmac.compare_digest(api_key, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "UNAUTHORIZED",
                "message": "Invalid or missing X-API-Key",
                "details": None,
            },
        )
    if not rate_limiter.check(f"general:{api_key}", settings.rate_limit_general_per_min):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "RATE_LIMITED",
                "message": "General rate limit exceeded",
                "details": None,
            },
        )
    return api_key


def require_upload_rate_limit(
    api_key: str = Depends(require_api_key),
    settings: Settings = Depends(get_settings),
) -> str:
    if not rate_limiter.check(f"upload:{api_key}", settings.rate_limit_upload_per_min):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "UPLOAD_RATE_LIMITED",
                "message": "Upload rate limit exceeded",
                "details": None,
            },
        )
    return api_key
