# BeeLive Frontend Integration Guide

Minimal changes to connect your existing React + Tailwind dashboard to this backend.
**Do not redesign the UI.** Only replace local simulation with API + Socket.IO when ready.

## Base URL

```text
VITE_API_URL=http://127.0.0.1:5000
```

## Suggested service module

Create `src/services/api.js`:

```javascript
const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:5000";

export async function getHealth() {
  const r = await fetch(`${API}/api/health`);
  return r.json();
}

export async function getCurrentReading() {
  const r = await fetch(`${API}/api/telemetry/current`);
  return r.json();
}

export async function getHistory(limit = 30) {
  const r = await fetch(`${API}/api/telemetry/history?limit=${limit}`);
  return r.json();
}

export async function getDevices() {
  const r = await fetch(`${API}/api/devices`);
  return r.json();
}

export async function getAlerts(status) {
  const q = status ? `?status=${status}` : "";
  const r = await fetch(`${API}/api/alerts${q}`);
  return r.json();
}

export async function acknowledgeAlert(id) {
  const r = await fetch(`${API}/api/alerts/${id}/acknowledge`, { method: "POST" });
  return r.json();
}

export async function getThresholds() {
  const r = await fetch(`${API}/api/thresholds`);
  return r.json();
}

export async function putThresholds(body) {
  const r = await fetch(`${API}/api/thresholds`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return r.json();
}
```

## Socket.IO client

```bash
npm install socket.io-client
```

```javascript
// src/services/socket.js
import { io } from "socket.io-client";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:5000";

export function connectSocket(handlers = {}) {
  const socket = io(API, { transports: ["websocket", "polling"] });
  socket.on("reading", handlers.onReading || (() => {}));
  socket.on("alert", handlers.onAlert || (() => {}));
  socket.on("device_status", handlers.onDevice || (() => {}));
  socket.on("thresholds", handlers.onThresholds || (() => {}));
  return socket;
}
```

## BeeLiveContext changes (concept)

1. On mount: `getCurrentReading`, `getHistory`, `getAlerts`, `getDevices`, `getThresholds`.
2. Connect Socket.IO; on `reading` update `sensorData` / append `sensorHistory`.
3. On `alert` update `activeAlerts` / history.
4. On `device_status` update `devices` map.
5. Set `dataSource` from latest reading `source` (`simulation` vs `mqtt`).
6. Keep offline/demo fallback if `getHealth` fails — label **SIMULATION** / offline clearly.
7. **Never** set device status to CONNECTED unless API returns `status: "connected"`.

## Mapping

| Frontend field | Backend |
|----------------|---------|
| sensorData | `/api/telemetry/current` → data |
| sensorHistory | `/api/telemetry/history` → data |
| activeAlerts | `/api/alerts?status=active` → data |
| acknowledgeAlert | POST `/api/alerts/:id/acknowledge` |
| thresholds | GET/PUT `/api/thresholds` |
| devices | `/api/devices` |
| isSimulation | reading.source === "simulation" |

## Camera

ESP32-CAM is **not** provided by MQTT. Keep your Camera page stream URL logic; only show LIVE when the stream actually works.
