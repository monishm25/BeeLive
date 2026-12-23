"""
MongoDB persistence for BeeLive.

Graceful: if Mongo is disabled or unreachable, methods no-op / return empty
and the in-memory layers continue to work.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger("beelive.mongo")

try:
    from pymongo import ASCENDING, DESCENDING, MongoClient
    from pymongo.errors import PyMongoError
except ImportError:  # pragma: no cover
    MongoClient = None  # type: ignore
    PyMongoError = Exception  # type: ignore
    ASCENDING = DESCENDING = 1


class MongoRepo:
    def __init__(self, uri: str, db_name: str, enabled: bool = False):
        self.enabled = bool(enabled) and MongoClient is not None
        self._client = None
        self._db = None
        self.connected = False
        self.last_error: str | None = None

        if not self.enabled:
            self.last_error = None if not enabled else "pymongo not installed"
            return

        try:
            self._client = MongoClient(uri, serverSelectionTimeoutMS=2000)
            self._client.admin.command("ping")
            self._db = self._client[db_name]
            self._ensure_indexes()
            self.connected = True
            self.last_error = None
            logger.info("MongoDB connected: %s", db_name)
        except Exception as exc:  # noqa: BLE001
            self.connected = False
            self.last_error = str(exc)
            logger.warning("MongoDB unavailable: %s", exc)
            self._client = None
            self._db = None

    def _ensure_indexes(self) -> None:
        if self._db is None:
            return
        self._db.readings.create_index([("timestamp", DESCENDING)])
        self._db.readings.create_index([("hive_id", ASCENDING), ("timestamp", DESCENDING)])
        self._db.readings.create_index([("device_id", ASCENDING), ("timestamp", DESCENDING)])
        self._db.alerts.create_index([("status", ASCENDING), ("created_at", DESCENDING)])
        self._db.alerts.create_index([("id", ASCENDING)], unique=True)
        self._db.devices.create_index([("device_id", ASCENDING)], unique=True)

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "connected": self.connected,
            "last_error": self.last_error,
        }

    def save_reading(self, reading: dict[str, Any]) -> bool:
        if not self.connected or self._db is None:
            return False
        try:
            doc = dict(reading)
            doc["stored_at"] = datetime.now(timezone.utc).isoformat()
            self._db.readings.insert_one(doc)
            return True
        except PyMongoError as exc:
            self.last_error = str(exc)
            logger.warning("save_reading failed: %s", exc)
            return False

    def get_readings(self, limit: int = 50, hive_id: str | None = None) -> list[dict]:
        if not self.connected or self._db is None:
            return []
        try:
            q: dict = {}
            if hive_id:
                q["hive_id"] = hive_id
            cursor = (
                self._db.readings.find(q, {"_id": 0})
                .sort("timestamp", DESCENDING)
                .limit(limit)
            )
            return list(cursor)
        except PyMongoError as exc:
            self.last_error = str(exc)
            return []

    def save_alert(self, alert: dict[str, Any]) -> bool:
        if not self.connected or self._db is None:
            return False
        try:
            self._db.alerts.update_one(
                {"id": alert["id"]},
                {"$set": alert},
                upsert=True,
            )
            return True
        except PyMongoError as exc:
            self.last_error = str(exc)
            return False

    def get_alerts(self, status: str | None = None, limit: int = 50) -> list[dict]:
        if not self.connected or self._db is None:
            return []
        try:
            q: dict = {}
            if status:
                q["status"] = status
            cursor = (
                self._db.alerts.find(q, {"_id": 0})
                .sort("created_at", DESCENDING)
                .limit(limit)
            )
            return list(cursor)
        except PyMongoError as exc:
            self.last_error = str(exc)
            return []

    def save_device(self, device: dict[str, Any]) -> bool:
        if not self.connected or self._db is None:
            return False
        try:
            self._db.devices.update_one(
                {"device_id": device["device_id"]},
                {"$set": device},
                upsert=True,
            )
            return True
        except PyMongoError as exc:
            self.last_error = str(exc)
            return False

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self.connected = False
