"""
MQTT subscriber for BeeLive telemetry.

Uses Paho MQTT. Safe when disabled or when the broker is unreachable —
the Flask API continues to run; status reports the failure.
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any, Callable

logger = logging.getLogger("beelive.mqtt")

try:
    import paho.mqtt.client as mqtt
except ImportError:  # pragma: no cover
    mqtt = None  # type: ignore


class MqttService:
    """Background MQTT client that feeds validated readings into the store."""

    def __init__(
        self,
        *,
        enabled: bool,
        host: str,
        port: int,
        client_id: str,
        topic: str,
        username: str | None = None,
        password: str | None = None,
        keepalive: int = 60,
        tls_enabled: bool = False,
        on_message_handler: Callable[[dict[str, Any]], None] | None = None,
    ):
        self._enabled = bool(enabled)
        self._host = host
        self._port = int(port)
        self._client_id = client_id
        self._topic = topic
        self._username = username
        self._password = password
        self._keepalive = keepalive
        self._tls_enabled = tls_enabled
        self._on_message_handler = on_message_handler

        self._lock = threading.RLock()
        self._client: Any = None
        self._connected = False
        self._subscribed = False
        self._last_error: str | None = None
        self._last_message_at: str | None = None
        self._messages_received = 0
        self._messages_rejected = 0
        self._started = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self) -> dict[str, Any]:
        """Connect and subscribe if enabled. Never raises to the caller."""
        with self._lock:
            if not self._enabled:
                self._last_error = None
                return self.status()

            if mqtt is None:
                self._last_error = "paho-mqtt is not installed"
                logger.error(self._last_error)
                return self.status()

            if self._started and self._client is not None:
                return self.status()

            try:
                # paho-mqtt 2.x uses CallbackAPIVersion; fall back for 1.x
                try:
                    from paho.mqtt.enums import CallbackAPIVersion

                    client = mqtt.Client(
                        callback_api_version=CallbackAPIVersion.VERSION1,
                        client_id=self._client_id,
                        clean_session=True,
                    )
                except (ImportError, TypeError, AttributeError):
                    client = mqtt.Client(client_id=self._client_id, clean_session=True)

                if self._username:
                    # Password may be empty string; do not log it
                    client.username_pw_set(self._username, self._password or "")

                if self._tls_enabled:
                    client.tls_set()

                client.on_connect = self._on_connect
                client.on_disconnect = self._on_disconnect
                client.on_message = self._on_message
                client.on_subscribe = self._on_subscribe

                client.reconnect_delay_set(min_delay=1, max_delay=30)
                client.connect_async(self._host, self._port, keepalive=self._keepalive)
                client.loop_start()

                self._client = client
                self._started = True
                self._last_error = None
                logger.info(
                    "MQTT client starting (host=%s port=%s topic=%s)",
                    self._host,
                    self._port,
                    self._topic,
                )
            except Exception as exc:  # noqa: BLE001
                self._last_error = f"MQTT start failed: {exc}"
                logger.exception("MQTT start failed")
                self._client = None
                self._started = False

            return self.status()

    def stop(self) -> dict[str, Any]:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.loop_stop()
                    self._client.disconnect()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("MQTT stop warning: %s", exc)
                self._client = None

            self._started = False
            self._connected = False
            self._subscribed = False
            return self.status()

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "enabled": self._enabled,
                "connected": self._connected if self._enabled else False,
                "subscribed": self._subscribed if self._enabled else False,
                "broker_host": self._host,
                "broker_port": self._port,
                "topic": self._topic,
                "client_id": self._client_id,
                "tls_enabled": self._tls_enabled,
                "last_error": self._last_error,
                "last_message_at": self._last_message_at,
                "messages_received": self._messages_received,
                "messages_rejected": self._messages_rejected,
                "note": (
                    "MQTT is disabled."
                    if not self._enabled
                    else (
                        "Broker connected does not mean an ESP32 is connected. "
                        "Device status is based on telemetry freshness."
                    )
                ),
            }

    # ------------------------------------------------------------------
    # Paho callbacks
    # ------------------------------------------------------------------
    def _on_connect(self, client, userdata, flags, rc):  # noqa: ANN001
        with self._lock:
            if rc == 0:
                self._connected = True
                self._last_error = None
                try:
                    client.subscribe(self._topic)
                    logger.info("MQTT subscribed to %s", self._topic)
                except Exception as exc:  # noqa: BLE001
                    self._last_error = f"Subscribe failed: {exc}"
                    logger.error(self._last_error)
            else:
                self._connected = False
                self._subscribed = False
                self._last_error = f"Connection refused (rc={rc})"
                logger.error(self._last_error)

    def _on_disconnect(self, client, userdata, rc):  # noqa: ANN001
        with self._lock:
            self._connected = False
            self._subscribed = False
            if rc != 0:
                self._last_error = f"Unexpected disconnect (rc={rc})"
                logger.warning(self._last_error)

    def _on_subscribe(self, client, userdata, mid, granted_qos):  # noqa: ANN001
        with self._lock:
            self._subscribed = True

    def _on_message(self, client, userdata, msg):  # noqa: ANN001
        try:
            payload_text = msg.payload.decode("utf-8", errors="replace")
            data = json.loads(payload_text)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            with self._lock:
                self._messages_rejected += 1
                self._last_error = f"Malformed MQTT JSON: {exc}"
            logger.warning("Rejected MQTT message: %s", self._last_error)
            return

        if not isinstance(data, dict):
            with self._lock:
                self._messages_rejected += 1
                self._last_error = "MQTT payload must be a JSON object"
            return

        # Ingestion path label — do not trust client-supplied source alone
        data.setdefault("ingestion", "mqtt")
        data["mqtt_topic"] = msg.topic

        if self._on_message_handler is not None:
            try:
                self._on_message_handler(data)
                with self._lock:
                    self._messages_received += 1
                    self._last_message_at = datetime.now(timezone.utc).isoformat()
                    self._last_error = None
            except Exception as exc:  # noqa: BLE001
                with self._lock:
                    self._messages_rejected += 1
                    self._last_error = f"Handler error: {exc}"
                logger.exception("MQTT message handler error")

    # ------------------------------------------------------------------
    # Test helper: process a payload without a real broker
    # ------------------------------------------------------------------
    def process_payload_for_tests(self, payload: dict[str, Any], topic: str = "beelive/test/telemetry") -> None:
        """Inject a message as if received from the broker (unit tests)."""
        class _Msg:
            def __init__(self, topic, payload_bytes):
                self.topic = topic
                self.payload = payload_bytes

        raw = json.dumps(payload).encode("utf-8")
        self._on_message(None, None, _Msg(topic, raw))
