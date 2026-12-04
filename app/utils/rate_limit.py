"""Lightweight in-memory sliding-window rate limiter for sensitive endpoints."""

from collections import defaultdict, deque
from functools import wraps
import threading
import time
from flask import current_app, request
from app.utils.responses import api_error


class SlidingWindowLimiter:
    """Thread-safe per-key sliding window rate limiter."""

    def __init__(self, max_keys=5000):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()
        self._max_keys = max_keys

    def is_allowed(self, key, max_requests, window_seconds):
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if len(self._hits) > self._max_keys:
                stale_keys = [
                    k for k, q in self._hits.items()
                    if not q or q[-1] < cutoff
                ]
                for k in stale_keys:
                    del self._hits[k]
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                return False
            bucket.append(now)
            return True

    def reset(self):
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def rate_limit(max_requests=30, window_seconds=60, scope='default'):
    """Decorator to throttle repeated calls per client IP and scope."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_app.config.get('TESTING'):
                return fn(*args, **kwargs)
            ip = request.remote_addr or 'unknown'
            key = f'{scope}:{ip}'
            if not limiter.is_allowed(key, max_requests=max_requests, window_seconds=window_seconds):
                return api_error(
                    'Too many requests. Please wait a moment and try again.',
                    status_code=429,
                    code='rate_limited',
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
