import pandas as pd
import torch
from chronos import BaseChronosPipeline

print("Loading Chronos-Bolt Tiny on CPU...")

pipeline = BaseChronosPipeline.from_pretrained(
    "amazon/chronos-bolt-tiny",
    device_map="cpu",
    torch_dtype=torch.float32,
)

# Artificial test data: one simulated weight per day.
# These are NOT measurements from your load cell.
weights_kg = [
    2.00, 2.04, 2.03, 2.08, 2.13, 2.16,
    2.15, 2.21, 2.26, 2.29, 2.34, 2.32,
    2.38, 2.43, 2.47, 2.50, 2.49, 2.55,
    2.61, 2.65, 2.68, 2.73, 2.71, 2.77,
    2.83, 2.88, 2.91, 2.96, 3.02, 3.07,
]

history = pd.DataFrame({
    "item_id": ["HV-001-SIMULATION"] * len(weights_kg),
    "timestamp": pd.date_range(
        start="2026-10-01",
        periods=len(weights_kg),
        freq="D",
    ),
    "weight_kg": weights_kg,
})

print("Model loaded. Generating a 7-day simulation forecast...")

with torch.inference_mode():
    forecast = pipeline.predict_df(
        history,
        prediction_length=7,
        quantile_levels=[0.1, 0.5, 0.9],
        id_column="item_id",
        timestamp_column="timestamp",
        target="weight_kg",
    )

print("\nDATA SOURCE: SIMULATION")
print("Latest simulated weight:", weights_kg[-1], "kg")
print("\nForecast:")
print(forecast.to_string(index=False))
print("\nSUCCESS: Pretrained model generated a forecast.")