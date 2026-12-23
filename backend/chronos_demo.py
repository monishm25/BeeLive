"""Pretrained hive weight forecasting using SIMULATED data."""

import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=8)
def _cached_forecast(reference_date, target_kg, current_kg):
    backend_dir = Path(__file__).resolve().parent
    ml_python = backend_dir / ".venv-ml" / "Scripts" / "python.exe"

    if not ml_python.is_file():
        raise RuntimeError("The backend/.venv-ml Python was not found.")

    process = subprocess.run(
        [
            str(ml_python),
            str(Path(__file__).resolve()),
            "--worker",
            reference_date,
            str(target_kg),
            str(current_kg),
        ],
        cwd=str(backend_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )

    if process.returncode != 0:
        raise RuntimeError(
            "Chronos inference failed: " + process.stderr[-2000:]
        )

    # Ignore any library messages printed before our JSON result.
    for line in reversed(process.stdout.splitlines()):
        if line.startswith("BEELIVE_RESULT="):
            return json.loads(line.split("=", 1)[1])

    raise RuntimeError("Chronos did not return a forecast.")


def get_simulation_forecast(target_kg=3.5, current_kg=3.07):
    target_kg = float(target_kg)
    current_kg = float(current_kg)

    if not math.isfinite(target_kg) or target_kg <= 0:
        raise ValueError("target_kg must be a positive finite number.")

    if not math.isfinite(current_kg) or not 0 <= current_kg <= 25:
        raise ValueError("current_kg must be between 0 and 25 kg.")

    today = datetime.now(timezone.utc).date().isoformat()

    return _cached_forecast(today, target_kg, current_kg)


def run_worker(reference_date, target_kg, current_kg):
    import pandas as pd
    import torch
    from chronos import BaseChronosPipeline

    weights = [
        2.00, 2.04, 2.03, 2.08, 2.13, 2.16,
        2.15, 2.21, 2.26, 2.29, 2.34, 2.32,
        2.38, 2.43, 2.47, 2.50, 2.49, 2.55,
        2.61, 2.65, 2.68, 2.73, 2.71, 2.77,
        2.83, 2.88, 2.91, 2.96, 3.02, 3.07,
    ]

    # DEMONSTRATION ASSUMPTION:
    # Preserve the artificial history's percentage growth pattern,
    # while making its final weight equal the selected manual input.
    scale = current_kg / weights[-1]
    weights = [weight * scale for weight in weights]
    weights[-1] = current_kg

    # Synthetic daily history ends yesterday in UTC.
    end = pd.Timestamp(reference_date) - pd.Timedelta(days=1)
    dates = pd.date_range(end=end, periods=len(weights), freq="D")

    history = pd.DataFrame({
        "item_id": ["HV-001-SIMULATION"] * len(weights),
        "timestamp": dates,
        "weight_kg": weights,
    })

    pipeline = BaseChronosPipeline.from_pretrained(
        "amazon/chronos-bolt-tiny",
        device_map="cpu",
        torch_dtype=torch.float32,
    )

    with torch.inference_mode():
        predicted = pipeline.predict_df(
            history,
            prediction_length=14,
            quantile_levels=[0.1, 0.5, 0.9],
            id_column="item_id",
            timestamp_column="timestamp",
            target="weight_kg",
        )

    predicted = predicted.sort_values("timestamp")
    rows = []

    for day, (_, row) in enumerate(predicted.iterrows(), start=1):
        rows.append({
            "day": day,
            "date": pd.Timestamp(row["timestamp"]).date().isoformat(),
            "weight_kg": float(row["0.5"]),
            "p10_kg": float(row["0.1"]),
            "p90_kg": float(row["0.9"]),
        })

    if weights[-1] >= target_kg:
        days_to_target = 0
        target_date = end.date().isoformat()
        target_status = "already_reached"
    else:
        crossing = next(
            (r for r in rows if r["weight_kg"] >= target_kg),
            None,
        )
        days_to_target = crossing["day"] if crossing else None
        target_date = crossing["date"] if crossing else None
        target_status = (
            "reached_in_forecast"
            if crossing
            else "not_reached_within_forecast"
        )

    final_change = rows[-1]["weight_kg"] - weights[-1]

    result = {
        "status": "forecast_available",
        "kind": "pretrained_simulation",
        "data_source": "simulation",
        "input_weight_kg": current_kg,
        "history_basis": (
            "Artificial history scaled to the supplied current weight; "
            "assumes the template percentage growth pattern."
        ),
        "hive_id": "HV-001-SIMULATION",
        "model_version": "amazon/chronos-bolt-tiny",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "history_end_date": end.date().isoformat(),
        "forecast_horizon_days": 14,
        "latest_simulated_weight_kg": weights[-1],
        "target_weight_kg": target_kg,
        "target_status": target_status,
        "estimated_days_to_target": days_to_target,
        "estimated_target_date": target_date,
        "predicted_final_weight_kg": rows[-1]["weight_kg"],
        "weight_trend": (
            "increasing" if final_change > 0.01
            else "decreasing" if final_change < -0.01
            else "stable"
        ),
        "features_used": ["simulated_daily_weight_kg"],
        "simulated_history": [
            {
                "date": date.date().isoformat(),
                "weight_kg": weight,
            }
            for date, weight in zip(dates, weights)
        ],
        "forecast": rows,
        "limitations": [
            "Artificial data: not based on live load-cell readings.",
            "Target crossing uses the median weight forecast.",
            "Quantile ranges are not guaranteed limits.",
            "This is not a honey maturity or harvest-readiness assessment.",
            "Prediction accuracy has not been validated on real hives.",
            "Starting weight alone does not establish actual growth speed.",
        ],
    }

    print("BEELIVE_RESULT=" + json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] != "--worker":
        raise SystemExit("This module is called by the BeeLive API.")

    run_worker(
        sys.argv[2],
        float(sys.argv[3]),
        float(sys.argv[4]),
    )