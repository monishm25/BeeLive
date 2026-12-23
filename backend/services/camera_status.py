"""One saved camera address and bounded status checks for every UI page."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.request import ProxyHandler, build_opener


def camera_urls(stream_url, status_url=""):
    def validate(value):
        if not isinstance(value, str):
            raise ValueError("Camera address must be a URL string.")
        try:
            parsed = urlsplit(value.strip())
            port = parsed.port
        except ValueError:
            raise ValueError("Camera address has an invalid host or port.")
        if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username or parsed.password or parsed.fragment):
            raise ValueError("Use an http:// or https:// camera URL without credentials or fragments.")
        return parsed

    stream = validate(stream_url)
    if not stream.path or stream.path == "/":
        stream = stream._replace(path="/stream")
    if status_url:
        status = validate(status_url)
        status_url = urlunsplit(status)
    else:
        # Common ESP32 camera example serves stream on :81, status on :80.
        host = stream.netloc
        if stream.port == 81:
            host = stream.hostname
            if ":" in host:
                host = "[" + host + "]"
        status_url = urlunsplit((stream.scheme, host, "/api/status", "", ""))
    return urlunsplit(stream), status_url


class CameraStatus:
    def __init__(self, path, stream_url="", status_url="", timeout=2.0):
        self.path = Path(path)
        self.timeout = timeout
        self._lock = threading.RLock()
        self._opener = build_opener(ProxyHandler({}))
        self._checked = 0.0
        self._state = "unknown"
        self._error = None
        self.stream_url = ""
        self.status_url = ""
        # A URL explicitly saved through Camera overrides the initial .env default.
        try:
            saved = json.loads(self.path.read_text())
            stream_url = saved.get("stream_url") or stream_url
            status_url = saved.get("status_url") or status_url
        except (OSError, ValueError, AttributeError):
            pass
        if not stream_url and status_url:
            parsed = urlsplit(status_url)
            stream_url = urlunsplit((parsed.scheme, parsed.netloc, "/stream", "", ""))
        if stream_url:
            try:
                self.stream_url, self.status_url = camera_urls(stream_url, status_url)
            except ValueError as exc:
                self._error = str(exc)

    def configure(self, stream_url, status_url=""):
        stream_url, status_url = camera_urls(stream_url, status_url)
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps({
                "stream_url": stream_url, "status_url": status_url,
            }, indent=2))
            temporary.replace(self.path)
            self.stream_url, self.status_url = stream_url, status_url
            self._checked = 0.0
            return self.status(force=True)

    def status(self, force=False):
        with self._lock:
            if not self.status_url:
                return self._result()
            if not force and self._checked and time.monotonic() - self._checked < 3:
                return self._result()
            try:
                with self._opener.open(self.status_url, timeout=self.timeout) as response:
                    body = json.loads(response.read(4096))
                online = isinstance(body, dict) and body.get("status") == "online"
                self._state = "connected" if online else "disconnected"
                self._error = None if online else "Camera did not report status=online."
            except Exception:
                self._state = "disconnected"
                self._error = (
                    "Camera status unavailable. Check the saved IP, status port, "
                    "camera power, and that the laptop can open the status URL."
                )
            self._checked = time.monotonic()
            return self._result()

    def _result(self):
        return {
            "stream_url": self.stream_url,
            "status_url": self.status_url,
            "status": self._state,
            "last_error": self._error,
        }
