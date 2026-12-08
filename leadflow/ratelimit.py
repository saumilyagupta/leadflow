"""Sliding-window rate limiter keyed by client, with bounded memory."""
import threading
import time
from collections import deque
from typing import Callable, Deque, Dict


class RateLimiter:
    def __init__(self, limit: int, window_s: float = 60.0, clock: Callable[[], float] = time.monotonic,
                 max_clients: int = 10000) -> None:
        self._limit = limit
        self._window_s = window_s
        self._clock = clock
        self._max_clients = max_clients
        self._hits = {}  # type: Dict[str, Deque[float]]
        self._lock = threading.Lock()

    @property
    def tracked_clients(self) -> int:
        return len(self._hits)

    def allow(self, client: str) -> bool:
        if self._limit <= 0:
            return True
        now = self._clock()
        with self._lock:
            hits = self._hits.get(client)
            if hits is None:
                self._make_room(now)
                hits = self._hits.setdefault(client, deque())
            while hits and now - hits[0] >= self._window_s:
                hits.popleft()
            if len(hits) >= self._limit:
                return False
            hits.append(now)
            return True

    def _make_room(self, now: float) -> None:
        if len(self._hits) < self._max_clients:
            return
        for key in [k for k, v in self._hits.items() if not v or now - v[-1] >= self._window_s]:
            del self._hits[key]
        while len(self._hits) >= self._max_clients:
            oldest = min(self._hits, key=lambda k: self._hits[k][-1] if self._hits[k] else 0.0)
            del self._hits[oldest]
