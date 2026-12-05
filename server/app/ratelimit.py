"""In-process sliding-window throttling for the authentication endpoints.

State lives in this process only: it resets on restart and is not shared between instances.
That fits the single Render instance this app runs on; more instances would need a shared store.
"""
import math
import threading
import time
from collections import deque
from typing import Callable, Hashable, Optional


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window_seconds
        self.clock = clock
        self._events: dict = {}
        self._lock = threading.Lock()

    def _prune(self, key: Hashable, now: float) -> deque:
        events = self._events.get(key)
        if events is None:
            return deque()
        while events and events[0] <= now - self.window:
            events.popleft()
        if not events:
            del self._events[key]
        return events

    def retry_after(self, key: Hashable) -> Optional[int]:
        """Seconds until another event is allowed for key, or None when it is allowed now."""
        with self._lock:
            now = self.clock()
            events = self._prune(key, now)
            if len(events) < self.limit:
                return None
            return max(1, math.ceil(events[0] + self.window - now))

    def add(self, key: Hashable) -> None:
        with self._lock:
            now = self.clock()
            if len(self._events) > 10_000:
                for stale in list(self._events):
                    self._prune(stale, now)
            self._events.setdefault(key, deque()).append(now)

    def reset(self, key: Hashable) -> None:
        with self._lock:
            self._events.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


# Every attempt from one client address, whatever the e-mail.
LOGIN_ATTEMPTS = SlidingWindowLimiter(limit=30, window_seconds=5 * 60)
# Failed password logins for one e-mail, from anywhere. A success clears it.
LOGIN_FAILURES = SlidingWindowLimiter(limit=10, window_seconds=15 * 60)
REGISTRATIONS = SlidingWindowLimiter(limit=5, window_seconds=60 * 60)
GOOGLE_ATTEMPTS = SlidingWindowLimiter(limit=30, window_seconds=5 * 60)
ALL_LIMITERS = (LOGIN_ATTEMPTS, LOGIN_FAILURES, REGISTRATIONS, GOOGLE_ATTEMPTS)
