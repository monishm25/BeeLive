# BeeLive — Hardware Integration (Four Environmental Metrics)

## Measurements

| Field | Meaning | Unit |
|-------|---------|------|
| `innerTemperature` | Inside hive | °C |
| `outerTemperature` | Outside / ambient | °C |
| `innerHumidity` | Inside hive | % |
| `outerHumidity` | Outside / ambient | % |
| `weight` | Hive weight (HX711) | kg |

Battery is **not** shown on the frontend. Backend may still store `battery` if sent.

## Weight sensor (HX711)

Weight is **optional**. If the load cell is not ready or not calibrated, omit `weight` from the MQTT payload. The backend accepts climate-only readings and the frontend shows weight as unavailable — values are never invented.

In firmware, set `WEIGHT_ENABLED = true` only after calibration.

## MQTT

- Topic: `beelive/<device_id>/telemetry`
- Subscribe pattern (backend): `beelive/+/telemetry`

### Example payload

```json
{
  "device_id": "esp32-hive-01",
  "hive_id": "HV-001",
  "innerTemperature": 34.2,
  "outerTemperature": 28.1,
  "innerHumidity": 61.5,
  "outerHumidity": 48.0,
  "weight": 42.8,
  "source": "device",
  "timestamp": "2026-10-16T08:00:00Z"
}
```

## Suggested wiring (confirm on your board)

| Component | Role | Example GPIO |
|-----------|------|--------------|
| DHT22 #1 | Inner temp + humidity | GPIO 4 |
| DHT22 #2 | Outer temp + humidity | GPIO 15 |
| HX711 DOUT / SCK | Weight | GPIO 16 / 17 |

**No original pin map was in the project.** Match pins to your physical wiring before flashing.

## Run

**Backend**
```powershell
cd BeeLive-2.0-FINAL\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# MQTT_ENABLED=true, MQTT_BROKER_HOST=<broker>
python app.py
```

**Frontend**
```powershell
cd BeeLive-2.0-FINAL\Frontend
npm install
npm run dev
```

**ESP32**
1. Install DHT, HX711, PubSubClient, ArduinoJson libraries.
2. Edit Wi-Fi/MQTT in `firmware/esp32_beelive/esp32_beelive.ino`.
3. Calibrate HX711.
4. Flash; Serial 115200.

## Status honesty

- Metrics show **—** / **Not available** until real telemetry arrives.
- Device **Connected** only after recent valid readings.
- Simulator disabled by default (`SIMULATOR_ENABLED=false`).
