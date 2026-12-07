"""Process-local sliding-window rate limiter.

Adequate for a single backend process. A multi-process/multi-host deployment needs a
shared store (e.g. Redis) — tracked as a production follow-up.
"""

import time
from collections import defaultdict, deque
from threading import Lock

# Failed logins allowed per account (any IP) = per-IP-and-account limit x this factor.
ACCOUNT_LIMIT_FACTOR = 4


class SlidingWindowRateLimiter:
    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self._max = max_attempts
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and now - hits[0] >= self._window:
            hits.popleft()
        return hits

    def _evict_if_idle(self, key: str) -> None:
        # Keeps memory bounded: keys with no hits inside the window are dropped.
        if not self._hits.get(key):
            self._hits.pop(key, None)

    def is_limited(self, key: str) -> bool:
        with self._lock:
            limited = len(self._prune(key, time.monotonic())) >= self._max
            self._evict_if_idle(key)
            return limited

    def hit(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._prune(key, now).append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)
