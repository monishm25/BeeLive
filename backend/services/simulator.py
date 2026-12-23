"""
Sensor simulator for BeeLive development.

Publishes SIMULATION-labelled readings into the in-memory TelemetryStore.
Does NOT claim physical ESP32 hardware is connected.
"""

from __future__ import annotations

import random
import threading
import time
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from services.telemetry_store import TelemetryStore


class SensorSimulator:
    """Background thread that generates realistic hive sensor readings."""

    def __init__(
        self,
        store: "TelemetryStore",
        interval_sec: float = 5.0,
        hive_id: str = "HV-001",
        device_id: str = "sim-esp32-001",
    ):
        self._store = store
        self._interval = max(0.5, float(interval_sec))
        self._hive_id = hive_id
        self._device_id = device_id

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

        # Starting values similar to the frontend demo
        self._temperature = 34.5
        self._humidity = 67.0
        self._weight = 42.8
        self._battery = 81.0

    def _random_walk(self, value: float, amount: float, lo: float, hi: float) -> float:
        value = value + (random.random() - 0.5) * amount
        return max(lo, min(hi, value))

    def _next_reading(self) -> dict:
        self._temperature = self._random_walk(self._temperature, 0.4, 30.0, 38.0)
        self._humidity = self._random_walk(self._humidity, 1.2, 50.0, 75.0)
        self._weight = self._random_walk(self._weight, 0.06, 40.0, 45.0)
        self._battery = max(0.0, self._battery - 0.01)

        return {
            "temperature": round(self._temperature, 1),
            "humidity": round(self._humidity, 1),
            "weight": round(self._weight, 2),
            "battery": round(self._battery, 0),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "hive_id": self._hive_id,
            "device_id": self._device_id,
            "source": "simulation",
            "data_source_label": "SIMULATION",
        }

    def _run(self) -> None:
        while not self._stop_event.is_set():
            reading = self._next_reading()
            self._store.add(reading)
            self._stop_event.wait(self._interval)

    def start(self) -> dict:
        """Start the simulator. Safe to call if already running."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return {
                    "running": True,
                    "message": "Simulator is already running.",
                    "interval_sec": self._interval,
                }

            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                name="beelive-sensor-simulator",
                daemon=True,
            )
            self._thread.start()
            return {
                "running": True,
                "message": "Simulator started.",
                "interval_sec": self._interval,
                "hive_id": self._hive_id,
                "device_id": self._device_id,
            }

    def stop(self) -> dict:
        """Stop the simulator. Safe to call if not running."""
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = None
                return {
                    "running": False,
                    "message": "Simulator is not running.",
                }

            self._stop_event.set()
            self._thread.join(timeout=self._interval + 2.0)
            self._thread = None
            return {
                "running": False,
                "message": "Simulator stopped.",
            }

    def status(self) -> dict:
        with self._lock:
            running = self._thread is not None and self._thread.is_alive()
            return {
                "running": running,
                "interval_sec": self._interval,
                "hive_id": self._hive_id,
                "device_id": self._device_id,
                "source": "simulation",
                "note": (
                    "Simulated telemetry only. Physical ESP32 is not connected."
                    if running
                    else "Simulator is stopped."
                ),
            }

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()
