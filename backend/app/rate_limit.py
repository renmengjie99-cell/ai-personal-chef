"""Tiny in-memory sliding-window rate limiter for public demo deployments."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque

_lock = threading.Lock()
_hits: dict[str, Deque[float]] = defaultdict(deque)

WINDOW_SECONDS = 60.0


def client_ip(request) -> str:
    """Best-effort client IP; trusts proxy headers set by Cloudflare / reverse proxies."""
    for header in ("cf-connecting-ip", "x-forwarded-for"):
        value = request.headers.get(header)
        if value:
            return value.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def allow(scope: str, request, limit_per_minute: int) -> bool:
    """Return True and record a hit if the caller is under the per-minute limit."""
    if limit_per_minute <= 0:
        return True
    now = time.monotonic()
    key = f"{scope}:{client_ip(request)}"
    with _lock:
        queue = _hits[key]
        while queue and now - queue[0] > WINDOW_SECONDS:
            queue.popleft()
        if len(queue) >= limit_per_minute:
            return False
        queue.append(now)
        return True


def reset() -> None:
    """Clear all recorded hits (used by tests)."""
    with _lock:
        _hits.clear()
