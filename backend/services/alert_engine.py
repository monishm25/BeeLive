"""
Rule-based alert engine for BeeLive.

Evaluates thresholds, deduplicates active alerts, and tracks resolution.
"""

from __future__ import annotations

import threading
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Callable


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AlertEngine:
    """
    In-memory alert store + rule evaluation.

    When a Mongo repository is attached, alerts are also persisted.
    """

    def __init__(
        self,
        thresholds: dict[str, float] | None = None,
        on_alert: Callable[[dict], None] | None = None,
    ):
        self._lock = threading.RLock()
        self._active: dict[str, dict[str, Any]] = {}  # key -> alert
        self._history: list[dict[str, Any]] = []
        self._previous_reading: dict[str, Any] | None = None
        self._thresholds = thresholds or {
            "innerTemperatureMin": 32.0,
            "innerTemperatureMax": 36.0,
            "outerTemperatureMin": 5.0,
            "outerTemperatureMax": 45.0,
            "innerHumidityMin": 55.0,
            "innerHumidityMax": 72.0,
            "outerHumidityMin": 30.0,
            "outerHumidityMax": 90.0,
            "weightChange": 1.0,
        }
        self._on_alert = on_alert
        self._repo = None  # optional Mongo repo
        self._edge_acknowledged = set()
        self._edge_previous = {}

    def set_repo(self, repo) -> None:
        self._repo = repo

    def get_thresholds(self) -> dict[str, float]:
        with self._lock:
            return dict(self._thresholds)

    def set_thresholds(self, updates: dict[str, float]) -> dict[str, float]:
        with self._lock:
            for k, v in updates.items():
                if k in self._thresholds:
                    self._thresholds[k] = float(v)
            return dict(self._thresholds)

    def _make_key(self, category: str, title: str) -> str:
        return f"{category}::{title}"

    def evaluate(self, reading: dict[str, Any]) -> list[dict[str, Any]]:
        """Evaluate reading against thresholds. Returns newly created alerts."""
        if not reading:
            return []

        if reading.get("source") in ("device", "mqtt"):
            return self._evaluate_edge(reading)

        inner = reading.get("innerTemperature", reading.get("temperature"))
        outer = reading.get("outerTemperature")
        weight = reading.get("weight")
        hive_id = reading.get("hive_id")
        device_id = reading.get("device_id")

        candidates: list[dict[str, Any]] = []
        t = self._thresholds

        if isinstance(inner, (int, float)):
            if inner > t.get("innerTemperatureMax", t.get("temperatureMax", 36)):
                candidates.append(
                    self._candidate(
                        "warning", "Inner Temperature", "High Inner Temperature Detected",
                        f"Inner temperature {inner}°C is above max.",
                        f"{inner}°C", hive_id, device_id,
                    )
                )
            if inner < t.get("innerTemperatureMin", t.get("temperatureMin", 32)):
                candidates.append(
                    self._candidate(
                        "warning", "Inner Temperature", "Low Inner Temperature Detected",
                        f"Inner temperature {inner}°C is below min.",
                        f"{inner}°C", hive_id, device_id,
                    )
                )

        if isinstance(outer, (int, float)):
            if outer > t.get("outerTemperatureMax", 45):
                candidates.append(
                    self._candidate(
                        "warning", "Outer Temperature", "High Outer Temperature Detected",
                        f"Outer temperature {outer}°C is above max.",
                        f"{outer}°C", hive_id, device_id,
                    )
                )
            if outer < t.get("outerTemperatureMin", 5):
                candidates.append(
                    self._candidate(
                        "warning", "Outer Temperature", "Low Outer Temperature Detected",
                        f"Outer temperature {outer}°C is below min.",
                        f"{outer}°C", hive_id, device_id,
                    )
                )

        inner_h = reading.get("innerHumidity", reading.get("humidity"))
        outer_h = reading.get("outerHumidity")

        if isinstance(inner_h, (int, float)):
            if inner_h > t.get("innerHumidityMax", t.get("humidityMax", 72)):
                candidates.append(
                    self._candidate(
                        "warning", "Inner Humidity", "High Inner Humidity Detected",
                        f"Inner humidity {inner_h}% is above max.",
                        f"{inner_h}%", hive_id, device_id,
                    )
                )
            if inner_h < t.get("innerHumidityMin", t.get("humidityMin", 55)):
                candidates.append(
                    self._candidate(
                        "warning", "Inner Humidity", "Low Inner Humidity Detected",
                        f"Inner humidity {inner_h}% is below min.",
                        f"{inner_h}%", hive_id, device_id,
                    )
                )

        if isinstance(outer_h, (int, float)):
            if outer_h > t.get("outerHumidityMax", 90):
                candidates.append(
                    self._candidate(
                        "warning", "Outer Humidity", "High Outer Humidity Detected",
                        f"Outer humidity {outer_h}% is above max.",
                        f"{outer_h}%", hive_id, device_id,
                    )
                )
            if outer_h < t.get("outerHumidityMin", 30):
                candidates.append(
                    self._candidate(
                        "warning", "Outer Humidity", "Low Outer Humidity Detected",
                        f"Outer humidity {outer_h}% is below min.",
                        f"{outer_h}%", hive_id, device_id,
                    )
                )



        prev = self._previous_reading
        if (
            prev
            and isinstance(weight, (int, float))
            and isinstance(prev.get("weight"), (int, float))
        ):
            delta = weight - prev["weight"]
            if abs(delta) >= t["weightChange"]:
                sign = "+" if delta > 0 else ""
                candidates.append(
                    self._candidate(
                        "critical", "Hive Weight", "Unusual Weight Change",
                        f"Weight changed by {sign}{delta:.2f} kg.",
                        f"{sign}{delta:.2f} kg", hive_id, device_id,
                    )
                )

        created: list[dict[str, Any]] = []
        with self._lock:
            current_keys = {self._make_key(c["category"], c["title"]) for c in candidates}

            # Resolve alerts that no longer apply
            for key in list(self._active.keys()):
                if isinstance(key, tuple):
                    continue  # Device edge alerts are managed only by their own snapshots.
                if key not in current_keys:
                    alert = self._active.pop(key)
                    alert["status"] = "resolved"
                    alert["resolved_at"] = utc_now()
                    self._history.insert(0, deepcopy(alert))
                    if self._repo:
                        try:
                            self._repo.save_alert(alert)
                        except Exception:
                            pass
                    if self._on_alert:
                        self._on_alert(deepcopy(alert))

            # Create or refresh active alerts (dedupe by key)
            for c in candidates:
                key = self._make_key(c["category"], c["title"])
                if key in self._active:
                    # Update value/timestamp but do not create a duplicate
                    self._active[key].update(c)
                    self._active[key]["updated_at"] = utc_now()
                    continue
                alert = {
                    "id": str(uuid.uuid4()),
                    **c,
                    "status": "active",
                    "created_at": utc_now(),
                    "updated_at": utc_now(),
                    "acknowledged": False,
                }
                self._active[key] = alert
                created.append(deepcopy(alert))
                if self._repo:
                    try:
                        self._repo.save_alert(alert)
                    except Exception:
                        pass
                if self._on_alert:
                    self._on_alert(deepcopy(alert))

            self._previous_reading = deepcopy(reading)

        return created

    def _notify_edge(self, alert):
        if self._repo:
            try:
                self._repo.save_alert(deepcopy(alert))
            except Exception:
                pass
        if self._on_alert:
            self._on_alert(deepcopy(alert))

    def _evaluate_edge(self, reading):
        # Never guess edge alert states from raw temperatures or default limits.
        if reading.get("environmentalAlertMode") != "edge-v1":
            return []
        states = reading.get("environmentalAlerts")
        fields = (
            ("highTemperatureActive", "HIGH_TEMPERATURE", "warning", "Temperature", "High", "Temperature", "°C", False),
            ("criticalTemperatureActive", "VERY_HIGH_TEMPERATURE", "critical", "Temperature", "Very High", "Temperature", "°C", False),
            ("highHumidityActive", "HIGH_HUMIDITY", "warning", "Humidity", "High", "Humidity", "%", False),
            ("criticalHumidityActive", "VERY_HIGH_HUMIDITY", "critical", "Humidity", "Very High", "Humidity", "%", False),
            ("rapidTemperatureRiseActive", "RAPID_TEMPERATURE_RISE_60S", "warning", "Temperature", "Rapid Rise in", "TempTrend60s", "°C change", True),
            ("rapidHumidityRiseActive", "RAPID_HUMIDITY_RISE_60S", "warning", "Humidity", "Rapid Rise in", "HumidityTrend60s", "percentage-point change", True),
        )
        # Defense in depth if evaluate is called without the input validator.
        if not isinstance(states, dict):
            return []
        for side in ("inside", "outside"):
            rules = states.get(side)
            if not isinstance(rules, dict) or any(type(rules.get(f[0])) is not bool for f in fields):
                return []
            if any(type(reading.get(side + suffix)) is not bool for suffix in ("Usable", "Fault")):
                return []
        hive = reading.get("hive_id")
        device = reading.get("device_id")
        created = []
        with self._lock:
            for side, display in (("inside", "Inner"), ("outside", "Outer")):
                available = reading[side + "Usable"] and not reading[side + "Fault"]
                for flag, code, severity, category, prefix, value_suffix, unit, trend in fields:
                    key = ("edge", hive, device, side, code)
                    active = self._active.get(key)
                    if not available:
                        # Unknown is not recovery. Keep the last alert explicitly marked.
                        if active and not active.get("sensor_unavailable"):
                            active["sensor_unavailable"] = True
                            active["transition"] = "SUSPENDED_SENSOR_UNAVAILABLE"
                            active["title"] = f"{side.upper()} | {severity.upper()} | {code} | SUSPENDED_SENSOR_UNAVAILABLE"
                            active["description"] = "Sensor data unavailable; last edge alert retained. Recovery is not confirmed."
                            active["updated_at"] = utc_now()
                            self._notify_edge(active)
                        continue
                    if not states[side][flag]:
                        self._edge_acknowledged.discard(key)
                        if active:
                            self._active.pop(key)
                            transition = "INACTIVE_AFTER_SENSOR_RECOVERY" if active.get("sensor_unavailable") else "CLEARED"
                            active.update(status="resolved", resolved_at=utc_now(), sensor_unavailable=False,
                                          transition=transition)
                            active["title"] = f"{side.upper()} | {severity.upper()} | {code} | {transition}"
                            active["description"] = ("Sensor is usable again and reports this rule inactive. This is state synchronization, not a replayed firmware CLEARED event."
                                if transition == "INACTIVE_AFTER_SENSOR_RECOVERY" else
                                f"ALERT: {side.upper()} | {severity.upper()} | {code} | CLEARED")
                            self._history.insert(0, deepcopy(active))
                            self._notify_edge(active)
                        continue
                    if key in self._edge_acknowledged:
                        continue
                    value_key = (side if trend else ("inner" if side == "inside" else "outer")) + value_suffix
                    value = reading.get(value_key)
                    formatted = f"{value:.2f} {unit}" if isinstance(value, (int, float)) else "Not available"
                    title = f"{side.upper()} | {severity.upper()} | {code} | ACTIVE"
                    candidate = self._candidate(severity, f"{display} {category}", title,
                        f"ALERT: {side.upper()} | {severity.upper()} | {code} | ACTIVE | value={formatted}",
                        formatted, hive, device)
                    candidate.update(decision_source="esp32-edge", rule_code=code,
                                     sensor=side, sensor_unavailable=False, transition="ACTIVE")
                    if active:
                        active.update(candidate, updated_at=utc_now())
                        continue
                    alert = dict(candidate, id=str(uuid.uuid4()), status="active",
                                 created_at=utc_now(), updated_at=utc_now(), acknowledged=False)
                    self._active[key] = alert
                    created.append(deepcopy(alert))
                    self._notify_edge(alert)
            # Preserve the existing calibrated-weight change rule, scoped per device.
            scope = (hive, device)
            weight = reading.get("weight")
            previous = self._edge_previous.get(scope)
            key = ("edge-weight", hive, device)
            numeric = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
            if numeric(weight):
                self._edge_previous[scope] = weight
                changed = numeric(previous) and abs(weight - previous) >= self._thresholds.get("weightChange", 1.0)
                if changed:
                    delta = weight - previous
                    candidate = self._candidate("critical", "Hive Weight", "Unusual Weight Change",
                        f"Weight changed by {delta:+.2f} kg.", f"{delta:+.2f} kg", hive, device)
                    if key not in self._active:
                        alert = dict(candidate, id=str(uuid.uuid4()), status="active",
                                     created_at=utc_now(), updated_at=utc_now(), acknowledged=False)
                        self._active[key] = alert
                        created.append(deepcopy(alert))
                        self._notify_edge(alert)
                    else:
                        self._active[key].update(candidate, updated_at=utc_now())
                elif key in self._active:
                    alert = self._active.pop(key)
                    alert.update(status="resolved", resolved_at=utc_now())
                    self._history.insert(0, deepcopy(alert))
                    self._notify_edge(alert)
        return created

    def _candidate(
        self, severity, category, title, description, value, hive_id, device_id
    ):
        return {
            "type": severity,
            "severity": severity,
            "category": category,
            "title": title,
            "description": description,
            "value": value,
            "hive_id": hive_id,
            "device_id": device_id,
        }

    def list_active(self) -> list[dict]:
        with self._lock:
            return [deepcopy(a) for a in self._active.values()]

    def list_history(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return deepcopy(self._history[:limit])

    def get_alert(self, alert_id: str) -> dict | None:
        with self._lock:
            for a in self._active.values():
                if a["id"] == alert_id:
                    return deepcopy(a)
            for a in self._history:
                if a["id"] == alert_id:
                    return deepcopy(a)
        return None

    def acknowledge(self, alert_id: str) -> dict | None:
        with self._lock:
            for key, alert in list(self._active.items()):
                if alert["id"] == alert_id:
                    if isinstance(key, tuple) and key[0] == "edge":
                        self._edge_acknowledged.add(key)
                    alert["acknowledged"] = True
                    alert["acknowledged_at"] = utc_now()
                    alert["status"] = "acknowledged"
                    # Move to history and clear from active
                    self._active.pop(key)
                    self._history.insert(0, deepcopy(alert))
                    if self._repo:
                        try:
                            self._repo.save_alert(alert)
                        except Exception:
                            pass
                    if self._on_alert:
                        self._on_alert(deepcopy(alert))
                    return deepcopy(alert)
        return None

    def clear(self) -> None:
        with self._lock:
            self._active.clear()
            self._history.clear()
            self._previous_reading = None
            self._edge_acknowledged.clear()
            self._edge_previous.clear()
