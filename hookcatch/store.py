"""Thread-safe in-memory store for captured HTTP requests."""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass
from typing import Any

MAX_REQUESTS_DEFAULT = 100


@dataclass
class CapturedRequest:
    """A single captured HTTP request."""

    method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: str
    client: str
    timestamp: float

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict (JSON-safe)."""
        return asdict(self)


class BinStore:
    """A thread-safe, capped, append-only log of captured requests.

    Keeps the most recent ``max_requests`` entries; older entries are evicted
    once the cap is exceeded. Safe to share between the HTTP handler thread(s)
    and a consumer thread.
    """

    def __init__(self, max_requests: int = MAX_REQUESTS_DEFAULT) -> None:
        if max_requests <= 0:
            raise ValueError("max_requests must be a positive integer")
        self._lock = threading.Lock()
        self._requests: list[CapturedRequest] = []
        self._max = max_requests

    def add(self, req: CapturedRequest) -> None:
        """Append a captured request, evicting the oldest if over the cap."""
        with self._lock:
            self._requests.append(req)
            overflow = len(self._requests) - self._max
            if overflow > 0:
                del self._requests[:overflow]

    def all(self) -> list[CapturedRequest]:
        """Return a snapshot of every captured request (oldest first)."""
        with self._lock:
            return list(self._requests)

    def latest(self, n: int = 20) -> list[CapturedRequest]:
        """Return up to ``n`` most recent captures (oldest-first within slice)."""
        with self._lock:
            if n <= 0:
                return []
            return list(self._requests[-n:])

    def clear(self) -> int:
        """Drop all captured requests; return how many were removed."""
        with self._lock:
            count = len(self._requests)
            self._requests.clear()
            return count

    def __len__(self) -> int:
        with self._lock:
            return len(self._requests)
