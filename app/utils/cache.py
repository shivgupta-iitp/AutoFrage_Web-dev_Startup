"""Lightweight thread-safe TTL cache for public storefront reads."""

import threading
import time
from flask import current_app, has_app_context


class TTLCache:
    """Thread-safe in-memory TTL cache."""

    def __init__(self, default_ttl=30):
        self._store = {}
        self._lock = threading.Lock()
        self.default_ttl = default_ttl

    def get(self, key):
        if has_app_context() and current_app.config.get('TESTING'):
            return None
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if now > expires_at:
                self._store.pop(key, None)
                return None
            return value

    def set(self, key, value, ttl=None):
        if has_app_context() and current_app.config.get('TESTING'):
            return
        ttl = self.default_ttl if ttl is None else ttl
        with self._lock:
            self._store[key] = (time.monotonic() + ttl, value)

    def invalidate(self, prefix=None):
        with self._lock:
            if prefix is None:
                self._store.clear()
            else:
                for k in [key for key in self._store if key.startswith(prefix)]:
                    self._store.pop(k, None)


storefront_cache = TTLCache(default_ttl=30)
