"""
BeeLive Flask backend.

Health, simulator, telemetry API, MQTT, device tracker,
MongoDB, alert engine, WebSocket push, component status,
and ML predictions.
"""

from __future__ import annotations

import logging
import math
import os
from datetime import datetime, timezone


from flask import Flask, jsonify, request
from flask_cors import CORS

from config import Config
from services.alert_engine import AlertEngine
from services.component_status import component_status
from services.camera_status import CameraStatus
from services.device_tracker import DeviceTracker
from services.mongo_repo import MongoRepo
from services.mqtt_service import MqttService
from services.prediction_service import PredictionService, PredictionStore
from services.simulator import SensorSimulator
from services.telemetry_store import TelemetryStore
from services.validation import validate_reading
from pathlib import Path
from dotenv import load_dotenv
from services.telegram_notifier import TelegramNotifier
from chronos_demo import get_simulation_forecast



logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("beelive")


# Optional Socket.IO: HTTP API works without it.
try:
    from flask_socketio import SocketIO

    SOCKETIO_AVAILABLE = True

except ImportError:
    SocketIO = None
    SOCKETIO_AVAILABLE = False


socketio = None


def create_app(
    config_object=Config,
    start_simulator: bool | None = None,
    start_mqtt: bool | None = None,
    start_mongo: bool | None = None,
):
    global socketio

    app = Flask(__name__)
    app.config.from_object(config_object)
    app.config["SECRET_KEY"] = config_object.SECRET_KEY

    CORS(
        app,
        origins=config_object.CORS_ORIGINS,
        supports_credentials=False,
    )

    if SOCKETIO_AVAILABLE:
        socketio = SocketIO(
            app,
            cors_allowed_origins=config_object.CORS_ORIGINS,
            async_mode="threading",
            logger=False,
            engineio_logger=False,
        )
    else:
        socketio = None

    def ws_emit(event: str, data: dict) -> None:
        if socketio is None:
            return

        try:
            socketio.emit(event, data)
        except Exception as exc:
            logger.debug("WebSocket emit failed: %s", exc)

    # ---------- Core services ----------

    store = TelemetryStore(
        max_size=config_object.MAX_HISTORY_SIZE
    )

    devices = DeviceTracker(
        stale_sec=config_object.DEVICE_STALE_SEC,
        disconnect_sec=config_object.DEVICE_DISCONNECT_SEC,
    )

    simulator = SensorSimulator(
        store=store,
        interval_sec=config_object.SIMULATOR_INTERVAL_SEC,
        hive_id=config_object.SIMULATOR_HIVE_ID,
        device_id=config_object.SIMULATOR_DEVICE_ID,
    )

    mongo_enabled = (
        config_object.MONGO_ENABLED
        if start_mongo is None
        else bool(start_mongo)
    )

    mongo = MongoRepo(
        uri=config_object.MONGO_URI,
        db_name=config_object.MONGO_DB_NAME,
        enabled=mongo_enabled,
    )

        # Load Telegram settings from this backend's .env file.
    load_dotenv(Path(__file__).resolve().with_name(".env"))

    telegram = TelegramNotifier()
    app.extensions["telegram_notifier"] = telegram

    def handle_alert_event(alert: dict) -> None:
        # Preserve existing dashboard notifications.
        ws_emit("alert", alert)

        # Send only environmental alerts decided by ESP32 firmware.
        # Simulation/manual threshold alerts are excluded.
        if alert.get("decision_source") == "esp32-edge":
            telegram.notify(alert)

    alerts = AlertEngine(
        thresholds={
            "innerTemperatureMin": getattr(
                config_object, "ALERT_INNER_TEMP_MIN", 32
            ),
            "innerTemperatureMax": getattr(
                config_object, "ALERT_INNER_TEMP_MAX", 36
            ),
            "outerTemperatureMin": getattr(
                config_object, "ALERT_OUTER_TEMP_MIN", 5
            ),
            "outerTemperatureMax": getattr(
                config_object, "ALERT_OUTER_TEMP_MAX", 45
            ),
            "innerHumidityMin": getattr(
                config_object,
                "ALERT_INNER_HUMIDITY_MIN",
                getattr(config_object, "ALERT_HUMIDITY_MIN", 55),
            ),
            "innerHumidityMax": getattr(
                config_object,
                "ALERT_INNER_HUMIDITY_MAX",
                getattr(config_object, "ALERT_HUMIDITY_MAX", 72),
            ),
            "outerHumidityMin": getattr(
                config_object, "ALERT_OUTER_HUMIDITY_MIN", 30
            ),
            "outerHumidityMax": getattr(
                config_object, "ALERT_OUTER_HUMIDITY_MAX", 90
            ),
            "weightChange": config_object.ALERT_WEIGHT_CHANGE,
        },
        on_alert=handle_alert_event,
    )

    alerts.set_repo(mongo)

    original_add = store.add

    def ingest(reading: dict) -> dict:
        stored = original_add(reading)

        device_id = str(
            stored.get("device_id") or "unknown"
        )

        devices.observe(device_id, stored)
        mongo.save_reading(stored)

        # AlertEngine invokes handle_alert_event for transitions.
        alerts.evaluate(stored)

        ws_emit("reading", stored)

        device = devices.get_device(device_id)

        if device:
            ws_emit("device_status", device)
            mongo.save_device(device)

        return stored

    store.add = ingest

    def handle_mqtt(raw: dict) -> None:
        reading, error = validate_reading(
            raw,
            config_object,
            default_source="mqtt",
            force_source="mqtt",
        )

        if error:
            raise ValueError(error)

        if "timestamp" not in reading:
            reading["timestamp"] = (
                datetime.now(timezone.utc).isoformat()
            )

        reading["ingestion"] = "mqtt"
        store.add(reading)

    mqtt_svc = MqttService(
        enabled=config_object.MQTT_ENABLED,
        host=config_object.MQTT_BROKER_HOST,
        port=config_object.MQTT_BROKER_PORT,
        client_id=config_object.MQTT_CLIENT_ID,
        topic=config_object.MQTT_TELEMETRY_TOPIC,
        username=config_object.MQTT_USERNAME,
        password=config_object.MQTT_PASSWORD,
        keepalive=config_object.MQTT_KEEPALIVE,
        tls_enabled=config_object.MQTT_TLS_ENABLED,
        on_message_handler=handle_mqtt,
    )

    app.extensions["telemetry_store"] = store
    app.extensions["simulator"] = simulator
    app.extensions["device_tracker"] = devices
    app.extensions["mqtt_service"] = mqtt_svc
    app.extensions["alert_engine"] = alerts
    app.extensions["mongo_repo"] = mongo
    app.extensions["socketio"] = socketio

    pred_store = PredictionStore(
        db_path=getattr(
            config_object,
            "PREDICTION_DB_PATH",
            None,
        )
    )

    predictions = PredictionService(store=pred_store)

    app.extensions["prediction_service"] = predictions
    app.extensions["prediction_store"] = pred_store

    simulator_enabled = (
        config_object.SIMULATOR_ENABLED
        if start_simulator is None
        else bool(start_simulator)
    )

    mqtt_enabled = (
        config_object.MQTT_ENABLED
        if start_mqtt is None
        else bool(start_mqtt)
    )

    if simulator_enabled:
        simulator.start()

    if mqtt_enabled:
        mqtt_svc.start()

    camera_status = CameraStatus(
        os.path.join(app.instance_path, "camera-config.json"),
        stream_url=os.getenv("CAMERA_STREAM_URL", ""),
        status_url=os.getenv("CAMERA_STATUS_URL", ""),
    )
    app.extensions["camera_status"] = camera_status

    # ---------- Health ----------

    @app.get("/api/health")
    def health():
        broker = mqtt_svc.status()

        return jsonify({
            "status": "ok",
            "service": config_object.APP_NAME,
            "version": config_object.APP_VERSION,
            "stage": config_object.STAGE,
            "environment": config_object.FLASK_ENV,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "simulator_running": simulator.is_running,
            "mqtt_enabled": broker["enabled"],
            "mqtt_connected": broker["connected"],
            "mongo": mongo.status(),
            "websocket": SOCKETIO_AVAILABLE,
            "readings_in_memory": store.count(),
            "active_alerts": len(alerts.list_active()),
            "message": "BeeLive backend complete.",
            "dashboard_revision": "2026-10-27-r2",
        }), 200

    # ---------- Telemetry ----------

    @app.get("/api/telemetry/current")
    def telemetry_current():
        current = store.get_current()

        if current is None:
            return jsonify({
                "status": "empty",
                "message": "No telemetry yet.",
                "data": None,
            }), 200

        return jsonify({
            "status": "ok",
            "data": current,
        }), 200

    @app.get("/api/telemetry/history")
    def telemetry_history():
        try:
            limit = int(request.args.get("limit", 50))
        except (TypeError, ValueError):
            return jsonify({
                "status": "error",
                "message": "limit must be an integer.",
            }), 400

        if limit < 1:
            return jsonify({
                "status": "error",
                "message": "limit must be at least 1.",
            }), 400

        limit = min(limit, store.max_size)

        if mongo.connected:
            history = list(
                reversed(mongo.get_readings(limit=limit))
            )

            if history:
                return jsonify({
                    "status": "ok",
                    "count": len(history),
                    "limit": limit,
                    "source": "mongodb",
                    "data": history,
                }), 200

        history = store.get_history(limit=limit)

        return jsonify({
            "status": "ok",
            "count": len(history),
            "limit": limit,
            "max_history_size": store.max_size,
            "source": "memory",
            "data": history,
            "note": (
                "In-memory history is lost on restart "
                "unless MongoDB is enabled."
            ),
        }), 200

    @app.post("/api/telemetry")
    def telemetry_post():
        if not request.is_json:
            return jsonify({
                "status": "error",
                "message": "Content-Type must be application/json.",
            }), 400

        payload = request.get_json(silent=True)

        reading, error = validate_reading(
            payload,
            config_object,
        )

        if error:
            return jsonify({
                "status": "error",
                "message": error,
            }), 400

        if "timestamp" not in reading:
            reading["timestamp"] = (
                datetime.now(timezone.utc).isoformat()
            )

        stored = store.add(reading)

        return jsonify({
            "status": "ok",
            "message": "Reading accepted.",
            "data": stored,
        }), 201

    # ---------- Component connectivity ----------

    @app.get("/api/components")
    def components():
        states = component_status(
            store.get_current(),
            config_object.DEVICE_STALE_SEC,
            config_object.DEVICE_DISCONNECT_SEC,
        )

        broker = mqtt_svc.status()

        if not broker["enabled"]:
            states["mqtt"] = "disabled"
        elif broker["connected"]:
            states["mqtt"] = "connected"
        else:
            states["mqtt"] = "disconnected"

        # The HTTP indicator follows actual HTTP device telemetry.
        states["http"] = (
            states["esp32"]
            if (store.get_current() or {}).get("source") == "device"
            else "disconnected"
        )
        states["esp32Cam"] = camera_status.status()["status"]

        return jsonify({
            "status": "ok",
            "data": states,
        }), 200

    @app.get("/api/camera/config")
    def get_camera_config():
        return jsonify({"status": "ok", "data": camera_status.status()}), 200

    @app.post("/api/camera/config")
    def set_camera_config():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"status": "error", "message": "JSON object required."}), 400
        try:
            data = camera_status.configure(
                payload.get("stream_url"), payload.get("status_url", "")
            )
        except ValueError as exc:
            return jsonify({"status": "error", "message": str(exc)}), 400
        except OSError:
            return jsonify({"status": "error", "message": "Could not save camera address."}), 500
        return jsonify({"status": "ok", "data": data}), 200

    # ---------- Simulator ----------

    @app.get("/api/simulator/status")
    def simulator_status():
        return jsonify({
            "status": "ok",
            "data": simulator.status(),
        }), 200

    @app.post("/api/simulator/start")
    def simulator_start():
        return jsonify({
            "status": "ok",
            "data": simulator.start(),
        }), 200

    @app.post("/api/simulator/stop")
    def simulator_stop():
        return jsonify({
            "status": "ok",
            "data": simulator.stop(),
        }), 200

    # ---------- MQTT ----------

    @app.get("/api/mqtt/status")
    def mqtt_status():
        return jsonify({
            "status": "ok",
            "data": mqtt_svc.status(),
        }), 200

    @app.post("/api/mqtt/start")
    def mqtt_start():
        return jsonify({
            "status": "ok",
            "data": mqtt_svc.start(),
        }), 200

    @app.post("/api/mqtt/stop")
    def mqtt_stop():
        return jsonify({
            "status": "ok",
            "data": mqtt_svc.stop(),
        }), 200

    # ---------- Devices ----------

    @app.get("/api/devices")
    def list_devices():
        data = devices.list_devices()

        return jsonify({
            "status": "ok",
            "count": len(data),
            "data": data,
            "note": (
                "Status is based on telemetry freshness, "
                "not MQTT broker state."
            ),
        }), 200

    @app.get("/api/devices/<device_id>")
    def get_device(device_id: str):
        record = devices.get_device(device_id)

        if record is None:
            return jsonify({
                "status": "error",
                "message": f"Device '{device_id}' not found.",
            }), 404

        return jsonify({
            "status": "ok",
            "data": record,
        }), 200

    @app.get("/api/devices/<device_id>/status")
    def get_device_status(device_id: str):
        return get_device(device_id)

    # ---------- Alerts ----------

    @app.get("/api/alerts")
    def list_alerts():
        status_filter = request.args.get("status")

        try:
            limit = int(request.args.get("limit", 50))
        except (TypeError, ValueError):
            limit = 50

        active = alerts.list_active()
        history = alerts.list_history(limit=limit)

        if status_filter == "active":
            data = active

        elif status_filter in ("resolved", "acknowledged"):
            data = [
                alert
                for alert in history
                if alert.get("status") == status_filter
            ][:limit]

        else:
            data = (active + history)[:limit]

        return jsonify({
            "status": "ok",
            "active_count": len(active),
            "count": len(data),
            "data": data,
        }), 200

    @app.get("/api/alerts/<alert_id>")
    def get_alert(alert_id: str):
        alert = alerts.get_alert(alert_id)

        if not alert:
            return jsonify({
                "status": "error",
                "message": "Alert not found.",
            }), 404

        return jsonify({
            "status": "ok",
            "data": alert,
        }), 200

    @app.post("/api/alerts/<alert_id>/acknowledge")
    def acknowledge_alert(alert_id: str):
        alert = alerts.acknowledge(alert_id)

        if not alert:
            return jsonify({
                "status": "error",
                "message": "Active alert not found.",
            }), 404

        ws_emit("alert", alert)

        return jsonify({
            "status": "ok",
            "message": "Alert acknowledged.",
            "data": alert,
        }), 200

    # ---------- Thresholds ----------

    @app.get("/api/thresholds")
    def get_thresholds():
        return jsonify({
            "status": "ok",
            "data": alerts.get_thresholds(),
        }), 200

    @app.put("/api/thresholds")
    def put_thresholds():
        if not request.is_json:
            return jsonify({
                "status": "error",
                "message": "JSON body required.",
            }), 400

        body = request.get_json(silent=True)

        if not isinstance(body, dict):
            return jsonify({
                "status": "error",
                "message": "JSON body must be an object.",
            }), 400

        allowed = {
            "temperatureMin",
            "temperatureMax",
            "innerTemperatureMin",
            "innerTemperatureMax",
            "outerTemperatureMin",
            "outerTemperatureMax",
            "humidityMin",
            "humidityMax",
            "innerHumidityMin",
            "innerHumidityMax",
            "outerHumidityMin",
            "outerHumidityMax",
            "weightChange",
        }

        updates = {
            key: value
            for key, value in body.items()
            if key in allowed
        }

        if not updates:
            return jsonify({
                "status": "error",
                "message": "No valid threshold fields.",
            }), 400

        try:
            for value in updates.values():
                if isinstance(value, bool):
                    raise ValueError("Boolean threshold")

                if not math.isfinite(float(value)):
                    raise ValueError("Non-finite threshold")

        except (TypeError, ValueError, OverflowError):
            return jsonify({
                "status": "error",
                "message": "Threshold values must be finite numbers.",
            }), 400

        result = alerts.set_thresholds(updates)
        ws_emit("thresholds", result)

        return jsonify({
            "status": "ok",
            "data": result,
        }), 200

    # ---------- Hive configuration ----------

    hive_config = {
        "name": "BeeLive",
        "id": config_object.SIMULATOR_HIVE_ID,
        "location": "Bangalore",
    }

    @app.get("/api/hive")
    def get_hive():
        return jsonify({
            "status": "ok",
            "data": hive_config,
        }), 200

    @app.put("/api/hive")
    def put_hive():
        if not request.is_json:
            return jsonify({
                "status": "error",
                "message": "JSON body required.",
            }), 400

        body = request.get_json(silent=True)

        if not isinstance(body, dict):
            return jsonify({
                "status": "error",
                "message": "JSON body must be an object.",
            }), 400

        for key in ("name", "id", "location"):
            if key in body and isinstance(body[key], str):
                hive_config[key] = body[key]

        return jsonify({
            "status": "ok",
            "data": hive_config,
        }), 200

    # ---------- Predictions ----------

    @app.get("/api/predictions/status")
    def predictions_status():
        hive_id = request.args.get("hive_id")
        history = store.get_history(limit=store.max_size)

        if hive_id:
            history = [
                reading
                for reading in history
                if reading.get("hive_id") == hive_id
            ]

        return jsonify({
            "status": "ok",
            "data": predictions.status(
                history=history,
                hive_id=hive_id,
            ),
        }), 200



    @app.get("/api/predictions/simulation")
    def predictions_simulation():
        try:
            target = float(
                request.args.get("target_kg", "3.5")
            )
            current = float(
                request.args.get("current_kg", "3.07")
            )
        except (TypeError, ValueError, OverflowError):
            return jsonify({
                "status": "error",
                "message": "Weights must be valid numbers.",
            }), 400

        if not math.isfinite(target) or target <= 0:
            return jsonify({
                "status": "error",
                "message": "target_kg must be a positive finite number.",
            }), 400

        if not math.isfinite(current) or not 0 <= current <= 25:
            return jsonify({
                "status": "error",
                "message": "current_kg must be between 0 and 25 kg.",
            }), 400

        try:
            result = get_simulation_forecast(
                target_kg=target,
                current_kg=current,
            )
        except Exception:
            logger.exception("Chronos simulation forecast failed")
            return jsonify({
                "status": "error",
                "message": (
                    "Simulation forecast failed. "
                    "Check the backend terminal for details."
                ),
            }), 503

        return jsonify({
            "status": "ok",
            "data": result,
        }), 200


    @app.get("/api/predictions/harvest")
    def predictions_harvest():
        hive_id = (
            request.args.get("hive_id")
            or config_object.SIMULATOR_HIVE_ID
        )

        history = store.get_history(limit=store.max_size)

        history = [
            reading
            for reading in history
            if reading.get("hive_id") == hive_id
        ]

        result = predictions.predict(
            history=history,
            hive_id=hive_id,
        )

        return jsonify({
            "status": "ok",
            "data": result,
        }), 200

    @app.get("/api/predictions/history")
    def predictions_history():
        hive_id = request.args.get("hive_id")

        try:
            limit = int(request.args.get("limit", 50))
        except (TypeError, ValueError):
            limit = 50

        items = predictions.store.list_predictions(
            hive_id=hive_id,
            limit=limit,
        )

        return jsonify({
            "status": "ok",
            "count": len(items),
            "data": items,
        }), 200

    @app.get("/api/predictions/harvest-records")
    def list_harvest_records():
        hive_id = request.args.get("hive_id")

        items = predictions.store.list_harvests(
            hive_id=hive_id,
            limit=100,
        )

        return jsonify({
            "status": "ok",
            "count": len(items),
            "data": items,
        }), 200

    @app.post("/api/predictions/harvest-records")
    def create_harvest_record():
        if not request.is_json:
            return jsonify({
                "status": "error",
                "message": "JSON body required.",
            }), 400

        body = request.get_json(silent=True)

        if not isinstance(body, dict):
            return jsonify({
                "status": "error",
                "message": "JSON body must be an object.",
            }), 400

        hive_id = (
            body.get("hive_id")
            or config_object.SIMULATOR_HIVE_ID
        )

        harvest_date = body.get("harvest_date")
        quantity = body.get("quantity_kg")

        if (
            not isinstance(hive_id, str)
            or not hive_id.strip()
            or not harvest_date
            or quantity is None
        ):
            return jsonify({
                "status": "error",
                "message": (
                    "hive_id, harvest_date, and quantity_kg "
                    "are required."
                ),
            }), 400

        try:
            parsed_harvest_date = datetime.strptime(
                str(harvest_date),
                "%Y-%m-%d",
            ).date()

            if isinstance(quantity, bool):
                raise ValueError("Boolean quantity")

            quantity = float(quantity)

        except (TypeError, ValueError, OverflowError):
            return jsonify({
                "status": "error",
                "message": (
                    "harvest_date must be YYYY-MM-DD "
                    "and quantity_kg must be a number."
                ),
            }), 400

        if not math.isfinite(quantity) or quantity <= 0:
            return jsonify({
                "status": "error",
                "message": (
                    "quantity_kg must be a finite number "
                    "greater than zero."
                ),
            }), 400

        if parsed_harvest_date > datetime.now(timezone.utc).date():
            return jsonify({
                "status": "error",
                "message": "harvest_date cannot be in the future.",
            }), 400

        record = predictions.record_harvest(
            hive_id=str(hive_id),
            harvest_date=str(harvest_date),
            quantity_kg=quantity,
            notes=body.get("notes"),
        )

        return jsonify({
            "status": "ok",
            "data": record,
        }), 201

    @app.post("/api/predictions/train")
    def train_predictions():
        """Train explicitly rather than on telemetry ingestion."""

        if config_object.FLASK_ENV == "production":
            configured_token = getattr(
                config_object,
                "TRAIN_TOKEN",
                "",
            )

            supplied_token = request.headers.get(
                "X-Train-Token",
                "",
            )

            if (
                not configured_token
                or supplied_token != configured_token
            ):
                return jsonify({
                    "status": "error",
                    "message": (
                        "Training requires a valid configured "
                        "X-Train-Token in production."
                    ),
                }), 403

        all_history = store.get_history(
            limit=store.max_size
        )

        if mongo.connected:
            persisted = mongo.get_readings(
                limit=max(store.max_size, 1000)
            )

            seen = {
                (
                    reading.get("hive_id"),
                    reading.get("timestamp"),
                    reading.get("device_id"),
                )
                for reading in all_history
            }

            for reading in persisted:
                key = (
                    reading.get("hive_id"),
                    reading.get("timestamp"),
                    reading.get("device_id"),
                )

                if key not in seen:
                    all_history.append(reading)
                    seen.add(key)

        by_hive = {}

        for reading in all_history:
            hive_id = (
                reading.get("hive_id")
                or config_object.SIMULATOR_HIVE_ID
            )

            by_hive.setdefault(hive_id, []).append(reading)

        result = predictions.train_from_harvests(by_hive)

        code = (
            200
            if result.get("status") == "trained"
            else 400
        )

        return jsonify({
            "status": "ok" if code == 200 else "error",
            "data": result,
        }), code

    # ---------- Error handlers ----------

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({
            "status": "error",
            "message": "Not found",
        }), 404

    @app.errorhandler(500)
    def server_error(_error):
        return jsonify({
            "status": "error",
            "message": "Internal server error",
        }), 500

    # ---------- WebSocket events ----------

    if socketio is not None:

        @socketio.on("connect")
        def on_connect():
            logger.info("WebSocket client connected")

        @socketio.on("disconnect")
        def on_disconnect():
            logger.info("WebSocket client disconnected")

    return app


app = create_app()



if __name__ == "__main__":
    if socketio is not None:
        socketio.run(
            app,
            host=Config.HOST,
            port=Config.PORT,
            debug=Config.DEBUG,
            use_reloader=False,
            allow_unsafe_werkzeug=True,
        )
    else:
        app.run(
            host=Config.HOST,
            port=Config.PORT,
            debug=Config.DEBUG,
            use_reloader=False,
        )