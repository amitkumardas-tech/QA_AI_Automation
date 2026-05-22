"""Thread-safe JWT cache with expiry buffer for platform and tenant auth."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

_TOKEN_EXPIRY_BUFFER_SECONDS = 30


def decode_expires_in_seconds(body: dict) -> int:
    """Return token TTL from an auth response body, defaulting to 300 seconds."""
    expires_in = body.get("expires_in")
    if isinstance(expires_in, int) and expires_in > 0:
        return expires_in
    return 300


class TokenCache:
    """Cache access tokens in memory with double-checked locking."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._access_token = ""
        self._expires_at = 0.0

    def get_valid(self, fetch: Callable[[], tuple[str, int]]) -> str:
        now = time.time()
        if self._access_token and now < self._expires_at - _TOKEN_EXPIRY_BUFFER_SECONDS:
            return self._access_token

        with self._lock:
            now = time.time()
            if self._access_token and now < self._expires_at - _TOKEN_EXPIRY_BUFFER_SECONDS:
                return self._access_token

            token, expires_in = fetch()
            self._access_token = token
            self._expires_at = now + expires_in
            return token

    def invalidate(self) -> None:
        with self._lock:
            self._access_token = ""
            self._expires_at = 0.0
