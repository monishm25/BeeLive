const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:5000";

async function getJson(path) {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) {
    const err = new Error(`HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export async function fetchHealth() {
  return getJson("/api/health");
}

export async function fetchCurrentReading() {
  return getJson("/api/telemetry/current");
}

export async function fetchHistory(limit = 30) {
  return getJson(`/api/telemetry/history?limit=${limit}`);
}

export async function fetchDevices() {
  return getJson("/api/devices");
}

export async function fetchAlerts(status) {
  const q = status ? `?status=${status}` : "";
  return getJson(`/api/alerts${q}`);
}

export async function acknowledgeAlertApi(id) {
  const res = await fetch(`${API_BASE}/api/alerts/${id}/acknowledge`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function fetchThresholds() {
  return getJson("/api/thresholds");
}

export async function fetchHive() {
  return getJson("/api/hive");
}

export { API_BASE };


export async function fetchPredictionStatus(hiveId) {
  const q = hiveId ? `?hive_id=${encodeURIComponent(hiveId)}` : "";
  return getJson(`/api/predictions/status${q}`);
}

export async function fetchHarvestPrediction(hiveId) {
  const q = hiveId ? `?hive_id=${encodeURIComponent(hiveId)}` : "";
  return getJson(`/api/predictions/harvest${q}`);
}

export async function fetchPredictionHistory(hiveId, limit = 20) {
  const params = new URLSearchParams();
  if (hiveId) params.set("hive_id", hiveId);
  params.set("limit", String(limit));
  return getJson(`/api/predictions/history?${params}`);
}

export async function fetchHarvestRecords(hiveId) {
  const q = hiveId ? `?hive_id=${encodeURIComponent(hiveId)}` : "";
  return getJson(`/api/predictions/harvest-records${q}`);
}

export async function postHarvestRecord(body) {
  const res = await fetch(`${API_BASE}/api/predictions/harvest-records`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}
