"""
Honey harvest prediction service for BeeLive.

Honest behavior:
- Returns "model_not_trained" or "insufficient_data" when no validated model exists.
- Never fabricates harvest dates or yields as trained-model output.
- Optional experimental weight-trend baseline is clearly labeled experimental.
- Supervised training requires real harvest records (labels).
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
import threading
import uuid
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

MODEL_DIR = Path(__file__).resolve().parent.parent / "ml_artifacts"
MODEL_META_PATH = MODEL_DIR / "model_meta.json"
MODEL_PATH = MODEL_DIR / "harvest_model.joblib"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ts(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


class PredictionStore:
    """SQLite-backed prediction and actual-harvest store.

    Use PREDICTION_DB_PATH=:memory: for isolated tests. For normal runs, data
    survives Flask restarts in backend/instance/predictions.sqlite3.
    """

    def __init__(self, db_path: str | None = None):
        default_path = Path(__file__).resolve().parent.parent / "instance" / "predictions.sqlite3"
        self.db_path = db_path or os.getenv("PREDICTION_DB_PATH", str(default_path))
        self._lock = threading.RLock()
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=10)
        self._conn.row_factory = sqlite3.Row
        with self._conn:
            self._conn.execute("CREATE TABLE IF NOT EXISTS predictions (id TEXT PRIMARY KEY, hive_id TEXT NOT NULL, generated_at TEXT NOT NULL, payload TEXT NOT NULL)")
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_predictions_hive_time ON predictions(hive_id, generated_at DESC)")
            self._conn.execute("CREATE TABLE IF NOT EXISTS harvests (id TEXT PRIMARY KEY, hive_id TEXT NOT NULL, harvest_date TEXT NOT NULL, recorded_at TEXT NOT NULL, payload TEXT NOT NULL)")
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_harvests_hive_date ON harvests(hive_id, harvest_date DESC)")

    def add_prediction(self, pred: dict) -> dict:
        with self._lock, self._conn:
            stored = deepcopy(pred)
            stored.setdefault("id", str(uuid.uuid4()))
            stored.setdefault("generated_at", utc_now())
            self._conn.execute("INSERT OR REPLACE INTO predictions(id,hive_id,generated_at,payload) VALUES(?,?,?,?)", (stored["id"], stored.get("hive_id", "HV-001"), stored["generated_at"], json.dumps(stored)))
            return deepcopy(stored)

    def list_predictions(self, hive_id: str | None = None, limit: int = 50) -> list[dict]:
        limit = max(1, min(int(limit), 500))
        with self._lock:
            if hive_id:
                rows = self._conn.execute("SELECT payload FROM predictions WHERE hive_id=? ORDER BY generated_at DESC LIMIT ?", (hive_id, limit)).fetchall()
            else:
                rows = self._conn.execute("SELECT payload FROM predictions ORDER BY generated_at DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(row["payload"]) for row in rows]

    def latest(self, hive_id: str | None = None) -> dict | None:
        items = self.list_predictions(hive_id=hive_id, limit=1)
        return items[0] if items else None

    def add_harvest(self, record: dict) -> dict:
        with self._lock, self._conn:
            stored = deepcopy(record)
            stored.setdefault("id", str(uuid.uuid4()))
            stored.setdefault("recorded_at", utc_now())
            self._conn.execute("INSERT OR REPLACE INTO harvests(id,hive_id,harvest_date,recorded_at,payload) VALUES(?,?,?,?,?)", (stored["id"], stored["hive_id"], stored["harvest_date"], stored["recorded_at"], json.dumps(stored)))
            return deepcopy(stored)

    def list_harvests(self, hive_id: str | None = None, limit: int = 100) -> list[dict]:
        limit = max(1, min(int(limit), 10000))
        with self._lock:
            if hive_id:
                rows = self._conn.execute("SELECT payload FROM harvests WHERE hive_id=? ORDER BY harvest_date DESC, recorded_at DESC LIMIT ?", (hive_id, limit)).fetchall()
            else:
                rows = self._conn.execute("SELECT payload FROM harvests ORDER BY harvest_date DESC, recorded_at DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(row["payload"]) for row in rows]

    def harvest_count(self, hive_id: str | None = None) -> int:
        with self._lock:
            if hive_id:
                row = self._conn.execute("SELECT COUNT(*) AS n FROM harvests WHERE hive_id=?", (hive_id,)).fetchone()
            else:
                row = self._conn.execute("SELECT COUNT(*) AS n FROM harvests").fetchone()
            return int(row["n"])

    def clear(self) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM predictions")
            self._conn.execute("DELETE FROM harvests")

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class PredictionService:
    MIN_HISTORY_POINTS = 12  # ~1 minute at 5s, or longer depending on interval
    MIN_HARVEST_LABELS = 5   # supervised training threshold

    def __init__(self, store: PredictionStore | None = None):
        self.store = store or PredictionStore()
        self._lock = threading.RLock()
        self._model = None
        self._meta: dict[str, Any] | None = None
        self._load_model_artifact()

    def _load_model_artifact(self) -> None:
        self._meta = None
        self._model = None
        if MODEL_META_PATH.exists():
            try:
                self._meta = json.loads(MODEL_META_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                self._meta = None
        if MODEL_PATH.exists():
            try:
                import joblib  # type: ignore

                self._model = joblib.load(MODEL_PATH)
            except Exception:
                self._model = None

    def status(self, history: list[dict] | None = None, hive_id: str | None = None) -> dict:
        history = history or []
        weights = [r.get("weight") for r in history if isinstance(r.get("weight"), (int, float))]
        n_labels = self.store.harvest_count(hive_id=hive_id)
        trained = bool(self._model and self._meta and self._meta.get("status") == "trained")
        return {
            "model_available": trained,
            "model_version": (self._meta or {}).get("model_version"),
            "last_trained_at": (self._meta or {}).get("trained_at"),
            "training_sample_count": (self._meta or {}).get("training_sample_count"),
            "evaluation": (self._meta or {}).get("evaluation"),
            "harvest_records": n_labels,
            "min_harvest_records_for_training": self.MIN_HARVEST_LABELS,
            "telemetry_points": len(history),
            "weight_points": len(weights),
            "min_weight_points_for_baseline": self.MIN_HISTORY_POINTS,
            "can_train_supervised": n_labels >= self.MIN_HARVEST_LABELS,
            "can_run_experimental_baseline": len(weights) >= self.MIN_HISTORY_POINTS,
            "note": (
                "Supervised harvest prediction requires real harvest outcome records. "
                "Without them, the API returns insufficient_data or an experimental baseline only."
            ),
        }

    def _extract_series(self, history: list[dict]) -> dict[str, list]:
        series = {
            "timestamps": [],
            "weight": [],
            "innerTemperature": [],
            "outerTemperature": [],
            "innerHumidity": [],
            "outerHumidity": [],
        }
        for r in history:
            ts = _parse_ts(r.get("timestamp") or r.get("received_at"))
            series["timestamps"].append(ts)
            for key in (
                "weight",
                "innerTemperature",
                "outerTemperature",
                "innerHumidity",
                "outerHumidity",
            ):
                val = r.get(key)
                series[key].append(float(val) if isinstance(val, (int, float)) else None)
        return series

    def _weight_trend(self, weights: list[float | None]) -> dict:
        vals = [(i, w) for i, w in enumerate(weights) if w is not None]
        if len(vals) < 2:
            return {
                "direction": "unknown",
                "slope_kg_per_step": None,
                "delta_kg": None,
                "latest_kg": None,
            }
        xs = [v[0] for v in vals]
        ys = [v[1] for v in vals]
        n = len(xs)
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        den = sum((x - mean_x) ** 2 for x in xs) or 1.0
        slope = num / den
        delta = ys[-1] - ys[0]
        if slope > 0.001:
            direction = "increasing"
        elif slope < -0.001:
            direction = "decreasing"
        else:
            direction = "stable"
        return {
            "direction": direction,
            "slope_kg_per_step": round(slope, 5),
            "delta_kg": round(delta, 3),
            "latest_kg": round(ys[-1], 3),
            "n_points": n,
        }

    def predict(
        self,
        history: list[dict],
        hive_id: str = "HV-001",
        allow_experimental_baseline: bool = True,
    ) -> dict:
        """
        Return latest prediction structure.

        kind:
          - validated_ml
          - experimental_baseline
          - insufficient_data
          - model_not_trained
        """
        status = self.status(history=history, hive_id=hive_id)
        series = self._extract_series(history)
        trend = self._weight_trend(series["weight"])
        generated_at = utc_now()

        base = {
            "hive_id": hive_id,
            "generated_at": generated_at,
            "status": "insufficient_data",
            "kind": "insufficient_data",
            "predicted_harvest_date": None,
            "predicted_harvest_date_start": None,
            "predicted_harvest_date_end": None,
            "days_remaining": None,
            "predicted_yield_kg": None,
            "yield_range_kg": None,
            "uncertainty_note": None,
            "model_version": None,
            "features_used": [],
            "weight_trend": trend,
            "limitations": [
                "Hive weight includes bees, comb, brood, pollen, and honey — not honey alone.",
                "Environmental readings alone cannot accurately predict honey yield.",
                "Actual harvest requires beekeeper inspection; model output is not a harvest order.",
            ],
            "data_needed": [],
            "observed_summary": {
                "telemetry_points": len(history),
                "weight_points": trend.get("n_points") or 0,
                "latest_weight_kg": trend.get("latest_kg"),
            },
        }

        # Validated model path
        if self._model and self._meta and self._meta.get("status") == "trained":
            try:
                features = self._feature_vector(series, trend)
                # Expected: model predicts days_to_harvest and/or yield
                pred_arr = self._model.predict([features])
                days = float(pred_arr[0]) if hasattr(pred_arr, "__len__") else float(pred_arr)
                days = max(0.0, days)
                harvest_dt = datetime.now(timezone.utc) + timedelta(days=days)
                # This model is trained for days-to-harvest only. Yield is deliberately
                # left null until a separately trained and evaluated yield model exists.
                yield_est = None
                result = {
                    **base,
                    "status": "forecast_available",
                    "kind": "validated_ml",
                    "predicted_harvest_date": harvest_dt.date().isoformat(),
                    "predicted_harvest_date_start": (harvest_dt - timedelta(days=3)).date().isoformat(),
                    "predicted_harvest_date_end": (harvest_dt + timedelta(days=3)).date().isoformat(),
                    "days_remaining": round(days, 1),
                    "predicted_yield_kg": round(yield_est, 2) if yield_est is not None else None,
                    "model_version": self._meta.get("model_version"),
                    "features_used": self._meta.get("features", []),
                    "uncertainty_note": "Model estimates days until a recorded harvest outcome; it does not predict honey quantity. Not a guarantee of harvest readiness.",
                    "evaluation": self._meta.get("evaluation"),
                }
                self.store.add_prediction(result)
                return result
            except Exception as exc:  # noqa: BLE001
                base["status"] = "model_error"
                base["kind"] = "model_error"
                base["uncertainty_note"] = f"Model inference failed: {exc}"
                return base

        # No trained model
        if status["harvest_records"] < self.MIN_HARVEST_LABELS:
            base["data_needed"].append(
                f"At least {self.MIN_HARVEST_LABELS} real harvest records "
                "(date + quantity) linked to this hive for supervised training."
            )

        if (trend.get("n_points") or 0) < self.MIN_HISTORY_POINTS:
            base["data_needed"].append(
                f"At least {self.MIN_HISTORY_POINTS} calibrated weight readings over time."
            )
            base["status"] = "insufficient_data"
            base["kind"] = "insufficient_data"
            base["uncertainty_note"] = (
                "Not enough labeled harvest outcomes and/or weight history for a defensible forecast."
            )
            return base

        # Experimental baseline only (explicitly not validated ML)
        if allow_experimental_baseline and trend.get("direction") == "increasing":
            slope = trend.get("slope_kg_per_step") or 0
            # Heuristic: assume target net gain of 2 kg from recent baseline (experimental only)
            target_gain = 2.0
            if slope > 0:
                steps = target_gain / slope
                # Convert steps to days assuming ~5s interval ≈ 17280 steps/day — use elapsed time instead
                timestamps = [t for t in series["timestamps"] if t is not None]
                if len(timestamps) >= 2:
                    span_sec = max(1.0, (timestamps[-1] - timestamps[0]).total_seconds())
                    sec_per_step = span_sec / max(1, (trend["n_points"] - 1))
                    days = (steps * sec_per_step) / 86400.0
                else:
                    days = None
            else:
                days = None

            if days is not None and math.isfinite(days):
                days = max(1.0, min(days, 60.0))
                harvest_dt = datetime.now(timezone.utc) + timedelta(days=days)
                result = {
                    **base,
                    "status": "experimental_baseline",
                    "kind": "experimental_baseline",
                    "predicted_harvest_date": harvest_dt.date().isoformat(),
                    "predicted_harvest_date_start": (harvest_dt - timedelta(days=5)).date().isoformat(),
                    "predicted_harvest_date_end": (harvest_dt + timedelta(days=5)).date().isoformat(),
                    "days_remaining": round(days, 1),
                    "predicted_yield_kg": None,
                    "yield_range_kg": None,
                    "model_version": "experimental-weight-trend-v0",
                    "features_used": ["weight_slope", "weight_delta", "weight_latest"],
                    "uncertainty_note": (
                        "EXPERIMENTAL baseline only — not a trained ML model. "
                        "Uses weight trend heuristics. Do not treat as a harvest recommendation."
                    ),
                    "limitations": base["limitations"]
                    + [
                        "This baseline is not evaluated against real harvest outcomes.",
                        "Weight gain is not equivalent to honey yield.",
                    ],
                }
                self.store.add_prediction(result)
                return result

        base["status"] = "model_not_trained"
        base["kind"] = "model_not_trained"
        base["uncertainty_note"] = (
            "No validated model artifact is available. Record real harvests and run training "
            "before expecting supervised forecasts."
        )
        if not base["data_needed"]:
            base["data_needed"].append(
                "Train the supervised model after collecting enough harvest records "
                f"(minimum {self.MIN_HARVEST_LABELS})."
            )
        return base

    def _feature_vector(self, series: dict, trend: dict) -> list[float]:
        def mean(vals):
            nums = [v for v in vals if v is not None]
            return sum(nums) / len(nums) if nums else 0.0

        return [
            trend.get("latest_kg") or 0.0,
            trend.get("delta_kg") or 0.0,
            trend.get("slope_kg_per_step") or 0.0,
            mean(series["innerTemperature"]),
            mean(series["outerTemperature"]),
            mean(series["innerHumidity"]),
            mean(series["outerHumidity"]),
            float(trend.get("n_points") or 0),
        ]

    def record_harvest(
        self,
        hive_id: str,
        harvest_date: str,
        quantity_kg: float,
        notes: str | None = None,
    ) -> dict:
        record = {
            "hive_id": hive_id,
            "harvest_date": harvest_date,
            "quantity_kg": float(quantity_kg),
            "notes": notes or "",
            "recorded_at": utc_now(),
        }
        return self.store.add_harvest(record)

    def train_from_harvests(self, history_by_hive: dict[str, list[dict]]) -> dict:
        """
        Train only when enough harvest labels exist.
        Features are built from telemetry strictly before each harvest date (no leakage).
        """
        harvests = sorted(self.store.list_harvests(limit=10_000), key=lambda h: str(h.get("harvest_date", "")))
        if len(harvests) < self.MIN_HARVEST_LABELS:
            return {
                "status": "insufficient_training_data",
                "message": (
                    f"Need at least {self.MIN_HARVEST_LABELS} harvest records; "
                    f"found {len(harvests)}."
                ),
                "harvest_records": len(harvests),
            }

        rows_x: list[list[float]] = []
        rows_y: list[float] = []

        for h in harvests:
            hive_id = h.get("hive_id")
            h_date = _parse_ts(h.get("harvest_date"))
            if not hive_id or not h_date:
                continue
            hist = history_by_hive.get(hive_id) or []
            # Only readings strictly before harvest date
            prior = []
            for r in hist:
                ts = _parse_ts(r.get("timestamp") or r.get("received_at"))
                if ts and ts < h_date:
                    prior.append(r)
            if len(prior) < self.MIN_HISTORY_POINTS:
                continue
            series = self._extract_series(prior)
            trend = self._weight_trend(series["weight"])
            last_ts = None
            for t in reversed(series["timestamps"]):
                if t is not None:
                    last_ts = t
                    break
            if last_ts is None:
                continue
            days = (h_date - last_ts).total_seconds() / 86400.0
            if days < 0:
                continue
            rows_x.append(self._feature_vector(series, trend))
            rows_y.append(days)

        if len(rows_x) < self.MIN_HARVEST_LABELS:
            return {
                "status": "insufficient_training_data",
                "message": (
                    "Not enough harvest events with sufficient pre-harvest telemetry "
                    f"(need {self.MIN_HARVEST_LABELS}, built {len(rows_x)})."
                ),
                "usable_samples": len(rows_x),
            }

        try:
            import numpy as np
            from sklearn.linear_model import Ridge
            from sklearn.model_selection import TimeSeriesSplit, cross_val_score
            import joblib
        except ImportError:
            return {
                "status": "dependency_missing",
                "message": "Install scikit-learn, numpy, and joblib to train.",
            }

        X = np.array(rows_x, dtype=float)
        y = np.array(rows_y, dtype=float)
        model = Ridge(alpha=1.0)
        # Order rows chronologically by harvest date before this stage. Use forward-
        # chaining validation rather than shuffled folds to reduce temporal leakage.
        if len(y) >= 5:
            splitter = TimeSeriesSplit(n_splits=min(3, len(y) - 1))
            try:
                mae_scores = -cross_val_score(model, X, y, cv=splitter, scoring="neg_mean_absolute_error")
                mae = float(mae_scores.mean())
            except ValueError:
                mae = None
        else:
            mae = None
        model.fit(X, y)

        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, MODEL_PATH)
        meta = {
            "status": "trained",
            "model_version": f"ridge-harvest-days-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
            "trained_at": utc_now(),
            "training_sample_count": len(y),
            "features": [
                "weight_latest",
                "weight_delta",
                "weight_slope",
                "mean_inner_temp",
                "mean_outer_temp",
                "mean_inner_humidity",
                "mean_outer_humidity",
                "weight_n_points",
            ],
            "target": "days_to_harvest",
            "evaluation": {
                "metric": "MAE_days",
                "value": round(mae, 3) if mae is not None else None,
                "note": (
                    "Small-sample cross-validation MAE in days. "
                    "Not a guarantee of field accuracy."
                ),
            },
        }
        MODEL_META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        self._model = model
        self._meta = meta
        return {"status": "trained", "meta": meta}
