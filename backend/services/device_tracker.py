"""
Device registry with truthful connection status based on telemetry freshness.

Statuses:
  connected   — valid telemetry arrived within DEVICE_STALE_SEC
  stale       — last telemetry between STALE and DISCONNECT thresholds
  disconnected — never seen, or older than DISCONNECT threshold
  simulation  — device only ever seen via simulation source
"""

from __future__ import annotations

import threading
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any


def _parse_ts(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (TypeError, ValueError):
        return None


class DeviceTracker:
    """Thread-safe per-device last-seen tracker."""

    def __init__(self, stale_sec: int = 30, disconnect_sec: int = 120):
        self._stale_sec = max(1, stale_sec)
        self._disconnect_sec = max(self._stale_sec + 1, disconnect_sec)
        self._lock = threading.RLock()
        self._devices: dict[str, dict[str, Any]] = {}

    def observe(self, device_id: str, reading: dict[str, Any]) -> dict[str, Any]:
        """Record a reading for a device. Returns updated device record."""
        if not device_id:
            device_id = "unknown"

        source = str(reading.get("source") or "unknown")
        hive_id = reading.get("hive_id")
        ts = (
            _parse_ts(reading.get("timestamp"))
            or _parse_ts(reading.get("received_at"))
            or datetime.now(timezone.utc)
        )

        with self._lock:
            prev = self._devices.get(device_id, {})
            # Once a device has been seen via non-simulation, keep that identity
            origins = set(prev.get("origins") or [])
            origins.add(source)

            record = {
                "device_id": device_id,
                "hive_id": hive_id or prev.get("hive_id"),
                "last_seen": ts.isoformat(),
                "last_source": source,
                "origins": sorted(origins),
                "last_reading": {
                    "temperature": reading.get("temperature"),
                    "humidity": reading.get("humidity"),
                    "weight": reading.get("weight"),
                    "battery": reading.get("battery"),
                },
            }
            self._devices[device_id] = record
            return deepcopy(self._status_for(record))

    def _status_for(self, record: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        last = _parse_ts(record.get("last_seen"))
        origins = set(record.get("origins") or [])
        last_source = record.get("last_source")

        # Pure simulation devices are labelled simulation (not green connected)
        only_simulation = origins and origins <= {"simulation"}

        if last is None:
            status = "disconnected"
            age_sec = None
        else:
            age_sec = max(0.0, (now - last).total_seconds())
            if age_sec <= self._stale_sec:
                status = "simulation" if only_simulation else "connected"
            elif age_sec <= self._disconnect_sec:
                status = "stale"
            else:
                status = "disconnected"

        return {
            "device_id": record.get("device_id"),
            "hive_id": record.get("hive_id"),
            "status": status,
            "last_seen": record.get("last_seen"),
            "last_source": last_source,
            "origins": list(record.get("origins") or []),
            "age_sec": round(age_sec, 1) if age_sec is not None else None,
            "last_reading": record.get("last_reading"),
            "note": (
                "Simulated telemetry only — not a physical ESP32 connection."
                if status == "simulation"
                else None
            ),
        }

    def list_devices(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._status_for(r) for r in self._devices.values()]

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        with self._lock:
            record = self._devices.get(device_id)
            if record is None:
                return None
            return self._status_for(record)

    def clear(self) -> None:
        with self._lock:
            self._devices.clear()
