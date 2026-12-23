from __future__ import annotations

import json
import os
import time
from collections import OrderedDict
from copy import deepcopy
from queue import Full, Queue
from threading import Lock, Thread
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class TelegramNotifier:
    def __init__(self):
        self.token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

        requested = (
            os.getenv("TELEGRAM_ENABLED", "false").strip().lower()
            == "true"
        )

        self.enabled = requested and bool(self.token and self.chat_id)

        self._queue = Queue(maxsize=100)
        self._seen = OrderedDict()
        self._lock = Lock()

        if requested and not self.enabled:
            print("TELEGRAM: disabled because token or chat ID is missing.")

        if self.enabled:
            Thread(
                target=self._worker,
                name="telegram-notifier",
                daemon=True,
            ).start()

            print("TELEGRAM: notification service enabled.")

    def notify(self, alert: dict) -> bool:
        """Queue new activations and confirmed clearing events."""
        if not self.enabled or not isinstance(alert, dict):
            return False

        status = alert.get("status")

        # Acknowledgement is not environmental recovery.
        if status not in ("active", "resolved"):
            return False

        # Unavailable sensor data must not be described as recovery.
        if alert.get("sensor_unavailable"):
            return False

        if alert.get("transition") in (
            "SUSPENDED_SENSOR_UNAVAILABLE",
            "INACTIVE_AFTER_SENSOR_RECOVERY",
        ):
            return False

        alert_id = alert.get("id")

        if not alert_id:
            return False

        key = (str(alert_id), status)

        with self._lock:
            if key in self._seen:
                return False

            self._seen[key] = True

            try:
                self._queue.put_nowait((key, deepcopy(alert)))
            except Full:
                self._seen.pop(key, None)
                print("TELEGRAM: queue full; notification not queued.")
                return False

            # Bound the in-memory duplicate tracking.
            while len(self._seen) > 2000:
                self._seen.popitem(last=False)

        return True

    @staticmethod
    def _message(alert: dict) -> str:
        active = alert.get("status") == "active"

        heading = "BEELIVE ALERT" if active else "BEELIVE ALERT CLEARED"

        lines = [
            heading,
            "",
            f"Hive: {alert.get('hive_id') or 'Unknown'}",
            f"Device: {alert.get('device_id') or 'Unknown'}",
            f"Sensor: {str(alert.get('sensor') or alert.get('category') or 'Unknown').upper()}",
            f"Severity: {str(alert.get('severity') or alert.get('type') or 'warning').upper()}",
            f"Rule: {alert.get('rule_code') or alert.get('title') or 'Unknown'}",
        ]

        if active:
            lines.append(f"Value: {alert.get('value') or 'Not available'}")
        else:
            lines.append("State: Firmware/backend reports this condition cleared.")

        event_time = (
            alert.get("created_at")
            if active
            else alert.get("resolved_at") or alert.get("updated_at")
        )

        if event_time:
            lines.append(f"Time: {event_time}")

        # Leave room below Telegram's message-length limit.
        return "\n".join(lines)[:3900]

    def _send(self, alert: dict) -> None:
        payload = {
            "chat_id": self.chat_id,
            "text": self._message(alert),
        }

        request = Request(
            f"https://api.telegram.org/bot{self.token}/sendMessage",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urlopen(request, timeout=10) as response:
            result = json.load(response)

        if not result.get("ok"):
            raise ValueError("Telegram did not confirm delivery.")

    def _worker(self):
        while True:
            key, alert = self._queue.get()
            delivered = False

            try:
                for attempt in range(3):
                    retry_delay = 2

                    try:
                        self._send(alert)
                        delivered = True
                        break

                    except HTTPError as error:
                        if error.code == 429:
                            try:
                                details = json.loads(error.read())
                                retry_delay = max(
                                    2,
                                    int(
                                        details.get("parameters", {}).get(
                                            "retry_after", 2
                                        )
                                    ),
                                )
                            except (ValueError, TypeError):
                                retry_delay = 2

                        elif 400 <= error.code < 500:
                            print(
                                f"TELEGRAM: HTTP {error.code}; "
                                "check bot credentials and chat access."
                            )
                            break

                    except (
                        URLError,
                        TimeoutError,
                        OSError,
                        ValueError,
                    ):
                        pass

                    if attempt < 2:
                        time.sleep(retry_delay)

                if not delivered:
                    with self._lock:
                        self._seen.pop(key, None)

                    print("TELEGRAM: notification delivery failed.")

            finally:
                self._queue.task_done()

                # Space outgoing messages to the same chat.
                time.sleep(1.1)