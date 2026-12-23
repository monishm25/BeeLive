"""Determine component status from fresh ESP32 telemetry."""

from datetime import datetime, timezone
import math


def component_status(
    reading,
    stale_sec=30,
    disconnect_sec=120,
    now=None,
):
    now = now or datetime.now(timezone.utc)
    reading = reading or {}

    try:
        timestamp = (
            reading.get("received_at")
            or reading.get("timestamp")
        )

        timestamp = datetime.fromisoformat(
            str(timestamp).replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        age = max(0, (now - timestamp).total_seconds())

    except (ValueError, TypeError):
        age = float("inf")

    if age <= stale_sec:
        link_status = "connected"
    elif age <= disconnect_sec:
        link_status = "stale"
    else:
        link_status = "disconnected"

    # Simulated readings must not indicate physical connectivity.
    if reading.get("source") not in ("device", "mqtt"):
        link_status = (
            "simulation"
            if reading.get("source") == "simulation"
            and age <= stale_sec
            else "disconnected"
        )

    def valid_number(field):
        value = reading.get(field)

        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )

    def climate_status(measurement_prefix, health_prefix):
        if link_status != "connected":
            return link_status

        if (
            reading.get(health_prefix + "Fault") is True
            or reading.get(health_prefix + "Usable") is False
        ):
            return "error"

        temperature_ok = valid_number(
            measurement_prefix + "Temperature"
        )
        humidity_ok = valid_number(
            measurement_prefix + "Humidity"
        )

        return (
            "connected"
            if temperature_ok and humidity_ok
            else "disconnected"
        )

    weight_status = link_status

    if link_status == "connected":
        weight_status = (
            "connected"
            if valid_number("benchWeightGrams")
            or valid_number("weight")
            else "disconnected"
        )

    return {
        "esp32": link_status,
        "wifi": link_status,
        "dht22": climate_status("inner", "inside"),
        "outerTemp": climate_status("outer", "outside"),
        "hx711": weight_status,
    }