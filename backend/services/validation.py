"""
Input validation for telemetry readings (dual temp + dual humidity).

Weight is optional: a valid climate reading is accepted when the HX711
is temporarily unavailable. Missing fields are stored as null — never fabricated.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any


def _parse_timestamp(value: Any) -> str | None:
    if value is None or value == "":
        return None

    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(
                float(value),
                tz=timezone.utc,
            ).isoformat()
        except (OverflowError, OSError, ValueError):
            return None

    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.isoformat()

    except (TypeError, ValueError):
        return None


def _num(payload: dict, *keys):
    for key in keys:
        if (
            key not in payload
            or payload[key] is None
            or payload[key] == ""
        ):
            continue

        value = payload[key]

        if isinstance(value, bool):
            raise ValueError(f"{key} must be a number")

        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{key} must be a number")

        if not math.isfinite(number):
            raise ValueError(f"{key} must be a finite number")

        return number

    return None



EDGE_ALERT_FIELDS = (
    "highTemperatureActive", "criticalTemperatureActive",
    "highHumidityActive", "criticalHumidityActive",
    "rapidTemperatureRiseActive", "rapidHumidityRiseActive",
)


def _edge_snapshot(payload):
    mode = payload.get("environmentalAlertMode")
    if mode is None:
        if "environmentalAlerts" in payload:
            raise ValueError("environmentalAlertMode is required for environmentalAlerts.")
        return None
    if mode != "edge-v1":
        raise ValueError("environmentalAlertMode must be edge-v1.")
    states = payload.get("environmentalAlerts")
    if not isinstance(states, dict) or set(states) != {"inside", "outside"}:
        raise ValueError("environmentalAlerts must contain inside and outside objects.")
    result = {}
    for side in ("inside", "outside"):
        rules = states[side]
        if not isinstance(rules, dict) or set(rules) != set(EDGE_ALERT_FIELDS):
            raise ValueError(f"environmentalAlerts.{side} requires all six alert flags.")
        if any(type(rules[field]) is not bool for field in EDGE_ALERT_FIELDS):
            raise ValueError(f"environmentalAlerts.{side} flags must be true or false.")
        for flag in (f"{side}Usable", f"{side}Fault"):
            if type(payload.get(flag)) is not bool:
                raise ValueError(f"{flag} must be true or false for edge snapshots.")
        result[side] = dict(rules)
    return result

def validate_reading(
    payload: Any,
    config,
    *,
    default_source: str = "api",
    force_source: str | None = None,
) -> tuple[dict | None, str | None]:
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    try:
        edge_states = _edge_snapshot(payload)
    except ValueError as exc:
        return None, str(exc)

    # Parse sensor measurements.
    # Calibrated weight is in kilograms.
    # Prototype bench weight is separately stored in grams.
    try:
        inner_t = _num(
            payload,
            "innerTemperature",
            "inner_temperature",
            "temperature",
        )
        outer_t = _num(
            payload,
            "outerTemperature",
            "outer_temperature",
        )
        inner_h = _num(
            payload,
            "innerHumidity",
            "inner_humidity",
            "humidity",
        )
        outer_h = _num(
            payload,
            "outerHumidity",
            "outer_humidity",
        )

        weight = _num(payload, "weight")
        bench_weight = _num(payload, "benchWeightGrams")
        battery = _num(payload, "battery")

    except ValueError as exc:
        return None, str(exc)

    # Validate optional firmware flags without converting strings to bool.
    health_flags = {}

    for field in (
        "weightCalibrated",
        "insideUsable",
        "outsideUsable",
        "insideFault",
        "outsideFault",
    ):
        if field in payload:
            if not isinstance(payload[field], bool):
                return None, f"{field} must be true or false."

            health_flags[field] = payload[field]

    # Do not expose explicitly uncalibrated weight as calibrated hive mass.
    if health_flags.get("weightCalibrated") is False:
        weight = None

    if edge_states is None and all(
        value is None
        for value in (
            inner_t,
            outer_t,
            inner_h,
            outer_h,
            weight,
            bench_weight,
        )
    ):
        return None, (
            "At least one measurement is required "
            "(inner/outer temperature, inner/outer humidity, "
            "weight, or benchWeightGrams)."
        )

    def in_range(value, low, high, name):
        if value is None:
            return None

        if not low <= value <= high:
            return f"{name} must be between {low} and {high}."

        return None

    for error in (
        in_range(
            inner_t,
            config.TEMP_MIN,
            config.TEMP_MAX,
            "innerTemperature",
        ),
        in_range(
            outer_t,
            config.TEMP_MIN,
            config.TEMP_MAX,
            "outerTemperature",
        ),
        in_range(
            inner_h,
            config.HUMIDITY_MIN,
            config.HUMIDITY_MAX,
            "innerHumidity",
        ),
        in_range(
            outer_h,
            config.HUMIDITY_MIN,
            config.HUMIDITY_MAX,
            "outerHumidity",
        ),
        in_range(
            weight,
            config.WEIGHT_MIN,
            config.WEIGHT_MAX,
            "weight",
        ),
        in_range(
            bench_weight,
            0,
            25000,
            "benchWeightGrams",
        ),
    ):
        if error:
            return None, error

    if battery is not None:
        error = in_range(
            battery,
            config.BATTERY_MIN,
            config.BATTERY_MAX,
            "battery",
        )

        if error:
            return None, error

    if force_source is not None:
        source = force_source
    else:
        source = str(payload.get("source") or default_source)

        if source not in (
            "api",
            "simulation",
            "manual",
            "mqtt",
            "device",
        ):
            source = default_source

    hive_id = str(
        payload.get("hive_id")
        or getattr(config, "SIMULATOR_HIVE_ID", "HV-001")
    )

    device_id = str(
        payload.get("device_id") or "unknown-device"
    )

    if source == "simulation":
        label = "SIMULATION"
    elif source == "mqtt":
        label = "MQTT_DEVICE"
    elif source == "device":
        label = "HTTP_DEVICE"
    else:
        label = source.upper()

    reading = {
        "innerTemperature": (
            round(inner_t, 1) if inner_t is not None else None
        ),
        "outerTemperature": (
            round(outer_t, 1) if outer_t is not None else None
        ),
        "innerHumidity": (
            round(inner_h, 1) if inner_h is not None else None
        ),
        "outerHumidity": (
            round(outer_h, 1) if outer_h is not None else None
        ),

        # Legacy aliases for older frontend consumers.
        "temperature": (
            round(inner_t, 1) if inner_t is not None else None
        ),
        "humidity": (
            round(inner_h, 1) if inner_h is not None else None
        ),

        # Calibrated hive weight in kilograms.
        "weight": (
            round(weight, 3) if weight is not None else None
        ),

        # Prototype bench display in grams.
        # Zero is valid; unavailable/settling values remain null.
        "benchWeightGrams": (
            round(bench_weight, 2)
            if bench_weight is not None
            else None
        ),

        "hive_id": hive_id,
        "device_id": device_id,
        "source": source,
        "data_source_label": label,
    }

    reading.update(health_flags)
    if edge_states is not None:
        reading["environmentalAlertMode"] = "edge-v1"
        reading["environmentalAlerts"] = edge_states
        try:
            for field in (
                "insideTempTrend60s", "outsideTempTrend60s",
                "insideHumidityTrend60s", "outsideHumidityTrend60s",
            ):
                reading[field] = _num(payload, field)
        except ValueError as exc:
            return None, str(exc)

    if battery is not None:
        reading["battery"] = round(battery, 0)

    timestamp_value = payload.get("timestamp")
    timestamp = _parse_timestamp(timestamp_value)

    if (
        timestamp_value is not None
        and timestamp_value != ""
        and timestamp is None
    ):
        return None, (
            "timestamp must be a valid ISO-8601 string "
            "or unix epoch."
        )

    if timestamp is not None:
        reading["timestamp"] = timestamp

    # Device uptime is separate from an absolute timestamp.
    if "uptimeMs" in payload:
        uptime = payload["uptimeMs"]

        if (
            not isinstance(uptime, int)
            or isinstance(uptime, bool)
            or uptime < 0
            or uptime > 4294967295
        ):
            return None, (
                "uptimeMs must be an integer between "
                "0 and 4294967295."
            )

        reading["uptimeMs"] = uptime

    if payload.get("mqtt_topic"):
        reading["mqtt_topic"] = str(payload["mqtt_topic"])

    if payload.get("ingestion"):
        reading["ingestion"] = str(payload["ingestion"])

    return reading, None