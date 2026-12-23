"""Pytest fixtures — no live broker/DB required."""

import pytest
from app import create_app
from config import Config


class TestConfig(Config):
    TESTING = True
    SIMULATOR_ENABLED = False
    SIMULATOR_INTERVAL_SEC = 0.5
    MAX_HISTORY_SIZE = 10
    MQTT_ENABLED = False
    MONGO_ENABLED = False
    PREDICTION_DB_PATH = ":memory:"
    DEVICE_STALE_SEC = 5
    DEVICE_DISCONNECT_SEC = 15
    ALERT_TEMP_MIN = 32
    ALERT_TEMP_MAX = 36
    ALERT_HUMIDITY_MIN = 55
    ALERT_HUMIDITY_MAX = 72
    ALERT_BATTERY_MIN = 25
    ALERT_WEIGHT_CHANGE = 1.0


@pytest.fixture()
def app():
    application = create_app(
        config_object=TestConfig,
        start_simulator=False,
        start_mqtt=False,
        start_mongo=False,
    )
    yield application
    for key in ("simulator", "mqtt_service"):
        svc = application.extensions.get(key)
        if svc is not None and hasattr(svc, "stop"):
            svc.stop()
    store = application.extensions.get("telemetry_store")
    if store:
        store.clear()
    devices = application.extensions.get("device_tracker")
    if devices:
        devices.clear()
    alerts = application.extensions.get("alert_engine")
    if alerts:
        alerts.clear()
    pred_store = application.extensions.get("prediction_store")
    if pred_store:
        pred_store.clear()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def store(app):
    return app.extensions["telemetry_store"]


@pytest.fixture()
def simulator(app):
    return app.extensions["simulator"]


@pytest.fixture()
def mqtt_service(app):
    return app.extensions["mqtt_service"]


@pytest.fixture()
def devices(app):
    return app.extensions["device_tracker"]


@pytest.fixture()
def alerts(app):
    return app.extensions["alert_engine"]
