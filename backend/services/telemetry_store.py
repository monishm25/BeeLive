"""
Thread-safe in-memory store for sensor readings.

Stage 2 only — data is lost when the process restarts.
MongoDB persistence is planned for a later stage.
"""

from __future__ import annotations

import threading
from collections import deque
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TelemetryStore:
    """In-memory ring buffer of telemetry readings."""

    def __init__(self, max_size: int = 200):
        if max_size < 1:
            raise ValueError("max_size must be at least 1")
        self._max_size = max_size
        self._lock = threading.RLock()
        self._readings: deque[dict[str, Any]] = deque(maxlen=max_size)

    @property
    def max_size(self) -> int:
        return self._max_size

    def add(self, reading: dict[str, Any]) -> dict[str, Any]:
        """Store a reading and return a copy with an assigned id if missing."""
        with self._lock:
            stored = deepcopy(reading)
            if "id" not in stored:
                stored["id"] = f"rd-{utc_now_iso()}-{len(self._readings)}"
            if "received_at" not in stored:
                stored["received_at"] = utc_now_iso()
            self._readings.append(stored)
            return deepcopy(stored)

    def get_current(self) -> dict[str, Any] | None:
        with self._lock:
            if not self._readings:
                return None
            return deepcopy(self._readings[-1])

    def get_history(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            if limit < 1:
                limit = 1
            limit = min(limit, self._max_size)
            items = list(self._readings)
            return deepcopy(items[-limit:])

    def count(self) -> int:
        with self._lock:
            return len(self._readings)

    def clear(self) -> None:
        """Clear all readings (used by tests)."""
        with self._lock:
            self._readings.clear()
