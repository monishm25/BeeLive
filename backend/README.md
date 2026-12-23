# BeeLive Backend — Complete

Full Flask backend for **BeeLive: IoT-Based Beehive Monitoring and Alert System**.

Includes Stages 1–6 in one package:
1. Flask foundation + health
2. Sensor simulator + telemetry REST API
3. MQTT integration + device tracker
4. MongoDB persistence (optional) + rule-based alerts
5. WebSocket push (Flask-SocketIO)
6. Tests, docs, deployment notes

## Folder structure

```
backend/
  app.py                 # Flask + SocketIO application factory
  config.py              # Environment configuration
  requirements.txt
  .env.example
  .gitignore
  README.md
  FRONTEND_INTEGRATION.md
  docker-compose.yml     # Optional MongoDB + Mosquitto
  mosquitto/mosquitto.conf
  services/
    telemetry_store.py   # In-memory ring buffer
    simulator.py         # SIMULATION publisher
    validation.py        # Reading validation
    mqtt_service.py      # Paho MQTT subscriber
    device_tracker.py    # Freshness-based device status
    alert_engine.py      # Threshold rules + dedupe
    mongo_repo.py        # Optional MongoDB persistence
  tests/
    conftest.py
    test_stage2.py
    test_stage3.py
    test_complete.py
```

## Truthfulness rules (critical)

| Claim | When allowed |
|-------|----------------|
| Device **CONNECTED** | Recent valid telemetry via authorized path (MQTT/device), within `DEVICE_STALE_SEC` |
| **STALE** | Last telemetry between stale and disconnect timeouts |
| **DISCONNECTED** | Never seen or older than `DEVICE_DISCONNECT_SEC` |
| **SIMULATION** | Data source is the simulator — never shown as physical CONNECTED |
| Broker connected | **Does not** mean ESP32 is connected |

HTTP `POST /api/telemetry` cannot prove physical ESP32 identity. MQTT path uses `force_source="mqtt"`. Production: use broker auth + topic ACLs per device.

## Windows PowerShell — quick start (VS Code)

```powershell
# 1. Extract ZIP and open folder in VS Code
cd path\to\BeeLive\backend

# 2. Virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1
# If blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# 3. Install
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Environment
copy .env.example .env
# Edit .env if needed — defaults work offline

# 5. Run backend (terminal 1)
python app.py
# http://127.0.0.1:5000

# 6. Tests (terminal 2)
pytest -v
```

### Optional: MongoDB + Mosquitto via Docker

```powershell
docker compose up -d
# Then in .env:
# MONGO_ENABLED=true
# MQTT_ENABLED=true
# Restart python app.py
```

### Terminal map

| Terminal | Command | Purpose |
|----------|---------|---------|
| 1 | `python app.py` | Backend + WebSocket |
| 2 | `pytest -v` | Automated tests |
| 3 | React `npm run dev` | Frontend (separate project) |
| 4 | `docker compose up` | Optional Mongo/MQTT |

## REST API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health, mongo, mqtt, alerts count |
| GET | `/api/telemetry/current` | Latest reading |
| GET | `/api/telemetry/history?limit=50` | History (Mongo if available) |
| POST | `/api/telemetry` | Submit reading (JSON) |
| GET/POST | `/api/simulator/status\|start\|stop` | Simulator |
| GET/POST | `/api/mqtt/status\|start\|stop` | MQTT client |
| GET | `/api/devices` | All devices |
| GET | `/api/devices/<id>/status` | One device |
| GET | `/api/alerts?status=active` | Alerts |
| GET | `/api/alerts/<id>` | Alert detail |
| POST | `/api/alerts/<id>/acknowledge` | Acknowledge |
| GET/PUT | `/api/thresholds` | Alert thresholds |
| GET/PUT | `/api/hive` | Hive metadata |

### PowerShell examples

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/health
Invoke-RestMethod http://127.0.0.1:5000/api/telemetry/current
Invoke-RestMethod http://127.0.0.1:5000/api/alerts?status=active
Invoke-RestMethod http://127.0.0.1:5000/api/thresholds
Invoke-RestMethod -Method POST http://127.0.0.1:5000/api/simulator/start
```

### MQTT test publish (no ESP32)

```powershell
mosquitto_pub -h localhost -t beelive/esp32-hive-01/telemetry -m "{\"device_id\":\"esp32-hive-01\",\"hive_id\":\"HV-001\",\"temperature\":34.2,\"humidity\":42,\"weight\":42.8,\"battery\":81,\"timestamp\":\"2026-10-14T12:00:00Z\"}"
```

Low humidity (42%) will create a **Low Humidity Detected** alert if threshold min is 55.

## WebSocket events (Socket.IO)

Connect to the same host/port as the Flask app (e.g. `http://127.0.0.1:5000`).

| Event | When | Payload |
|-------|------|---------|
| `reading` | New telemetry | Full reading object |
| `alert` | Alert created / resolved / acknowledged | Alert object |
| `device_status` | Device status change | Device record |
| `thresholds` | Thresholds updated | Threshold map |

See `FRONTEND_INTEGRATION.md` for React examples.

## Alert rules (defaults)

- Temperature outside 32–36 °C → warning
- Humidity outside 55–72 % → warning (e.g. 42% → Low Humidity)
- Battery below 25 % → warning
- Weight change ≥ 1 kg between readings → critical

Deduplication: one active alert per (category, title) until condition clears or acknowledged.

## MongoDB document shapes

**readings:** temperature, humidity, weight, battery, hive_id, device_id, source, timestamp, …
**alerts:** id, type, category, title, description, value, status, created_at, …
**devices:** device_id, status, last_seen, last_source, …

Indexes: timestamp, hive_id+timestamp, device_id, alert status, alert id.

If `MONGO_ENABLED=false` or Mongo is down, the API still runs using memory only.

## Deployment notes

1. Set strong `SECRET_KEY`, disable debug.
2. Use managed MongoDB (Atlas, etc.) with TLS URI.
3. Use authenticated MQTT broker (TLS + username/password or certificates).
4. Serve with a WebSocket-capable process:
   `gunicorn -k eventlet -w 1 --bind 0.0.0.0:5000 app:app`
   (or use `socketio.run` behind nginx with `/socket.io` proxy).
5. Restrict `CORS_ORIGINS` to your frontend domain.
6. Put backend, MongoDB, and MQTT as separate services.
7. Health check: `GET /api/health`.
8. Rotate credentials by updating env vars and restarting.

**Production limitations to address later:** per-device broker credentials/topic ACLs, API authentication (JWT/API keys), rate limiting, HTTPS termination.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Port in use | Change `PORT` in `.env` |
| Module not found | Activate venv; `pip install -r requirements.txt` |
| Mongo errors | Set `MONGO_ENABLED=false` for local-only |
| MQTT never connects | Broker running? `MQTT_ENABLED=true`? |
| No WebSocket | Ensure `flask-socketio` installed; use Socket.IO client |
| No alerts | Check thresholds; force humidity < 55 via MQTT/simulator |

## What still needs hardware / your input

- Physical ESP32 firmware publishing to MQTT
- ESP32-CAM stream URL (separate from MQTT telemetry)
- Production secrets and cloud accounts
- Wiring the React app to these APIs (guide included)


## ML harvest predictions — backend reliability notes

- Actual harvest records and prediction history are stored in SQLite by default at `backend/instance/predictions.sqlite3`; they survive backend restarts. Set `PREDICTION_DB_PATH` to override this path.
- Sensor history is still held in memory unless MongoDB persistence is enabled. For model training across restarts, enable MongoDB and ensure readings are being persisted, or export/import a real telemetry history before training.
- The current supervised model predicts **days until a recorded harvest event only**. It does not predict honey yield in kilograms; the API intentionally returns `predicted_yield_kg: null` until a separate yield model is trained and evaluated.
- Record only real harvest outcomes. The training endpoint requires `TRAIN_TOKEN` and a matching `X-Train-Token` header in production. Never expose this endpoint without authentication.
- A predicted date is an estimate, not a harvest instruction. The experimental weight-trend baseline is not validated ML.
