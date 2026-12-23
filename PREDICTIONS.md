# Honey Harvest Prediction

## Honest status model

| Kind | Meaning |
|------|---------|
| `validated_ml` | Trained model artifact present and inference succeeded |
| `experimental_baseline` | Weight-trend heuristic only — **not** validated ML |
| `model_not_trained` | Enough sensors may exist, but no trained model |
| `insufficient_data` | Not enough weight history and/or harvest labels |

Predictions are **never fabricated** as trained-model output without a model file and harvest labels.

## APIs

- `GET /api/predictions/status`
- `GET /api/predictions/harvest?hive_id=HV-001`
- `GET /api/predictions/history?hive_id=HV-001`
- `GET /api/predictions/harvest-records`
- `POST /api/predictions/harvest-records` `{ hive_id, harvest_date, quantity_kg, notes? }`
- `POST /api/predictions/train` (dev; production needs `X-Train-Token`)

## Training requirements

Supervised training needs **at least 5 real harvest records** (date + kg) and sufficient pre-harvest telemetry per event (no future leakage).

```powershell
# After recording harvests via API or UI:
Invoke-RestMethod -Method POST http://127.0.0.1:5000/api/predictions/train
```

Artifacts: `backend/ml_artifacts/harvest_model.joblib`, `model_meta.json`. Actual harvest records and prediction history are persisted in SQLite at `backend/instance/predictions.sqlite3` by default. Configure `PREDICTION_DB_PATH` to change the location.

The current trained model predicts **days until a recorded harvest event only**. It does not predict harvest quantity in kilograms; `predicted_yield_kg` remains `null` until a separate yield model is implemented and evaluated. In production, set `TRAIN_TOKEN`; training requests must include the matching `X-Train-Token` header.

## What the model cannot do

- Treat total hive weight as pure honey weight
- Guarantee harvest readiness from climate alone
- Replace beekeeper inspection
