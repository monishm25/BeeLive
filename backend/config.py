"""BeeLive backend configuration from environment variables."""

import os
from dotenv import load_dotenv

load_dotenv()


def _bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in ("1", "true", "yes")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-key-change-me")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = _bool("FLASK_DEBUG", "true")
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "5000"))
    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]

    APP_NAME = "BeeLive API"
    APP_VERSION = "1.0.0"
    STAGE = "complete"

    MAX_HISTORY_SIZE = int(os.getenv("MAX_HISTORY_SIZE", "200"))

    SIMULATOR_ENABLED = _bool("SIMULATOR_ENABLED", "false")
    SIMULATOR_INTERVAL_SEC = float(os.getenv("SIMULATOR_INTERVAL_SEC", "5"))
    SIMULATOR_HIVE_ID = os.getenv("SIMULATOR_HIVE_ID", "HV-001")
    SIMULATOR_DEVICE_ID = os.getenv("SIMULATOR_DEVICE_ID", "sim-esp32-001")

    TEMP_MIN = float(os.getenv("TEMP_MIN", "-40"))
    TEMP_MAX = float(os.getenv("TEMP_MAX", "85"))
    HUMIDITY_MIN = float(os.getenv("HUMIDITY_MIN", "0"))
    HUMIDITY_MAX = float(os.getenv("HUMIDITY_MAX", "100"))
    WEIGHT_MIN = float(os.getenv("WEIGHT_MIN", "0"))
    WEIGHT_MAX = float(os.getenv("WEIGHT_MAX", "500"))
    BATTERY_MIN = float(os.getenv("BATTERY_MIN", "0"))
    BATTERY_MAX = float(os.getenv("BATTERY_MAX", "100"))

    DEVICE_STALE_SEC = int(os.getenv("DEVICE_STALE_SEC", "30"))
    DEVICE_DISCONNECT_SEC = int(os.getenv("DEVICE_DISCONNECT_SEC", "120"))

    MQTT_ENABLED = _bool("MQTT_ENABLED", "false")
    MQTT_BROKER_HOST = os.getenv("MQTT_BROKER_HOST", "localhost")
    MQTT_BROKER_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
    MQTT_USERNAME = os.getenv("MQTT_USERNAME", "") or None
    MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "") or None
    MQTT_CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "beelive-backend")
    MQTT_TELEMETRY_TOPIC = os.getenv("MQTT_TELEMETRY_TOPIC", "beelive/+/telemetry")
    MQTT_KEEPALIVE = int(os.getenv("MQTT_KEEPALIVE", "60"))
    MQTT_TLS_ENABLED = _bool("MQTT_TLS_ENABLED", "false")

    # MongoDB — optional; backend runs with in-memory fallback if unavailable
    MONGO_ENABLED = _bool("MONGO_ENABLED", "false")
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "beelive")

    # Durable prediction/harvest records (SQLite; independent of optional MongoDB)
    PREDICTION_DB_PATH = os.getenv("PREDICTION_DB_PATH", "") or None
    TRAIN_TOKEN = os.getenv("TRAIN_TOKEN", "")

    # Alert thresholds (rule-based)
    ALERT_INNER_TEMP_MIN = float(os.getenv("ALERT_INNER_TEMP_MIN", "32"))
    ALERT_INNER_TEMP_MAX = float(os.getenv("ALERT_INNER_TEMP_MAX", "36"))
    ALERT_OUTER_TEMP_MIN = float(os.getenv("ALERT_OUTER_TEMP_MIN", "5"))
    ALERT_OUTER_TEMP_MAX = float(os.getenv("ALERT_OUTER_TEMP_MAX", "45"))
    ALERT_HUMIDITY_MIN = float(os.getenv("ALERT_HUMIDITY_MIN", "55"))
    ALERT_HUMIDITY_MAX = float(os.getenv("ALERT_HUMIDITY_MAX", "72"))
    ALERT_INNER_HUMIDITY_MIN = float(os.getenv("ALERT_INNER_HUMIDITY_MIN", os.getenv("ALERT_HUMIDITY_MIN", "55")))
    ALERT_INNER_HUMIDITY_MAX = float(os.getenv("ALERT_INNER_HUMIDITY_MAX", os.getenv("ALERT_HUMIDITY_MAX", "72")))
    ALERT_OUTER_HUMIDITY_MIN = float(os.getenv("ALERT_OUTER_HUMIDITY_MIN", "30"))
    ALERT_OUTER_HUMIDITY_MAX = float(os.getenv("ALERT_OUTER_HUMIDITY_MAX", "90"))
    ALERT_WEIGHT_CHANGE = float(os.getenv("ALERT_WEIGHT_CHANGE", "1.0"))
