import { nextDemoWeight, parseDemoWeight, selectWeightDisplay } from "../utils/demoWeight";
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  useCallback,
} from "react";

import {
  DEFAULT_THRESHOLDS,
} from "../utils/alertEngine";

import {
  fetchCurrentReading,
  fetchHistory,
  fetchAlerts,
  fetchThresholds,
  fetchHive,
  acknowledgeAlertApi,
  API_BASE,
} from "../services/api";

import { environmentalHealth } from "../utils/environmentalHealth";

const BeeLiveContext = createContext(null);

export const DEVICE_STATUS = {
  DISCONNECTED: "disconnected",
  CONNECTING: "connecting",
  CONNECTED: "connected",
  ERROR: "error",
  SIMULATION: "simulation",
  STALE: "stale",
  DISABLED: "disabled",
  UNKNOWN: "unknown",
};

const EMPTY_READING = {
  innerTemperature: null,
  outerTemperature: null,
  innerHumidity: null,
  outerHumidity: null,
  temperature: null,
  humidity: null,
  weight: null,
  benchWeightGrams: null,
  weightCalibrated: false,
  timestamp: null,
  received_at: null,
};

const INITIAL_DEVICES = {
  esp32: {
    id: "esp32",
    name: "esp32-s3-beelive-01",
    status: DEVICE_STATUS.DISCONNECTED,
    lastSeen: null,
    type: "controller",
  },
  dht22: {
    id: "dht22",
    name: "Inner Climate (DHT22)",
    status: DEVICE_STATUS.DISCONNECTED,
    lastSeen: null,
    type: "sensor",
  },
  outerTemp: {
    id: "outerTemp",
    name: "Outer Climate (DHT22)",
    status: DEVICE_STATUS.DISCONNECTED,
    lastSeen: null,
    type: "sensor",
  },
  hx711: {
    id: "hx711",
    name: "HX711 Load Cell",
    status: DEVICE_STATUS.DISCONNECTED,
    lastSeen: null,
    type: "sensor",
  },
  esp32Cam: {
    id: "esp32Cam",
    name: "ESP32-CAM",
    status: DEVICE_STATUS.DISCONNECTED,
    lastSeen: null,
    type: "camera",
  },
  wifi: {
    id: "wifi",
    name: "Wi-Fi",
    status: DEVICE_STATUS.DISCONNECTED,
    lastSeen: null,
    type: "connectivity",
  },
  mqtt: {
    id: "mqtt",
    name: "MQTT Broker",
    status: DEVICE_STATUS.UNKNOWN,
    lastSeen: null,
    type: "connectivity",
  },
};

function numberOrNull(value) {
  if (
    value === null ||
    value === undefined ||
    value === "" ||
    typeof value === "boolean"
  ) {
    return null;
  }

  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function normalizeReading(raw) {
  if (!raw || typeof raw !== "object") {
    return null;
  }

  const innerTemperature = numberOrNull(
    raw.innerTemperature ??
      raw.inner_temperature ??
      raw.temperature
  );

  const outerTemperature = numberOrNull(
    raw.outerTemperature ?? raw.outer_temperature
  );

  const innerHumidity = numberOrNull(
    raw.innerHumidity ??
      raw.inner_humidity ??
      raw.humidity
  );

  const outerHumidity = numberOrNull(
    raw.outerHumidity ?? raw.outer_humidity
  );

  return {
    innerTemperature,
    outerTemperature,
    innerHumidity,
    outerHumidity,

    temperature: innerTemperature,
    humidity: innerHumidity,

    // Calibrated hive mass remains separate from bench display.
    weight:
      raw.weightCalibrated === false
        ? null
        : numberOrNull(raw.weight),

    benchWeightGrams: numberOrNull(raw.benchWeightGrams),
    weightCalibrated: raw.weightCalibrated === true,

    environmentalAlertMode: raw.environmentalAlertMode,
    environmentalAlerts: raw.environmentalAlerts,

    insideUsable: raw.insideUsable,
    outsideUsable: raw.outsideUsable,
    insideFault: raw.insideFault,
    outsideFault: raw.outsideFault,

    timestamp: raw.timestamp || raw.received_at || null,
    received_at: raw.received_at || null,
    source: raw.source || "api",
    data_source_label: raw.data_source_label || null,
    device_id: raw.device_id || null,
    hive_id: raw.hive_id || null,
  };
}

function readingTime(reading) {
  const value = Date.parse(
    reading?.received_at || reading?.timestamp || ""
  );

  return Number.isFinite(value) ? value : null;
}

function readingKey(reading) {
  return [
    reading.device_id,
    reading.hive_id,
    reading.received_at || reading.timestamp,
  ].join("|");
}

function mergeHistory(existing, incoming) {
  const readings = new Map();

  for (const reading of [...existing, ...incoming]) {
    if (reading) {
      readings.set(readingKey(reading), reading);
    }
  }

  return [...readings.values()]
    .sort(
      (a, b) =>
        (readingTime(a) ?? 0) - (readingTime(b) ?? 0)
    )
    .slice(-30);
}

function mapComponents(states = {}) {
  return Object.fromEntries(
    Object.entries(INITIAL_DEVICES).map(([key, device]) => [
      key,
      {
        ...device,
        status: states[key] || DEVICE_STATUS.UNKNOWN,
        name: device.name,
      },
    ])
  );
}

async function fetchComponentStates() {
  const base = API_BASE.replace(/\/+$/, "");

  const response = await fetch(`${base}/api/components`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`Component status HTTP ${response.status}`);
  }

  const body = await response.json();

  if (body.status !== "ok" || !body.data) {
    throw new Error("Invalid component status response");
  }

  return body.data;
}

export function BeeLiveProvider({ children }) {
  const [dataSource, setDataSource] = useState("live");
  const [backendOnline, setBackendOnline] = useState(false);
  const [devices, setDevices] = useState(INITIAL_DEVICES);
  const [cameraConfig, setCameraConfig] = useState({
    stream_url: "", status_url: "", status: "unknown", last_error: null,
  });

  const configureCamera = useCallback(async (streamUrl, statusUrl = "") => {
    const response = await fetch(
      `${API_BASE.replace(/\/+$/, "")}/api/camera/config`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stream_url: streamUrl, status_url: statusUrl }),
      }
    );
    const body = await response.json();
    if (!response.ok || !body.data) {
      throw new Error(body.message || "Could not save camera address");
    }
    setCameraConfig(body.data);
    setDevices((previous) => ({
      ...previous,
      esp32Cam: { ...previous.esp32Cam, status: body.data.status },
    }));
    return body.data;
  }, []);
  const [sensorData, setSensorData] = useState(EMPTY_READING);
  const [sensorHistory, setSensorHistory] = useState([]);
  // Ephemeral demo state is isolated from the hardware polling and API writes.
  const [weightDemo, setWeightDemo] = useState(null);
  const applyWeightDemo = useCallback((input) => {
    const base = parseDemoWeight(input);
    const timestamp = new Date().toISOString();
    setWeightDemo({ base, current: base, history: [
      { timestamp, benchWeightGrams: base, weightSource: "demo" },
    ] });
  }, []);
  const cancelWeightDemo = useCallback(() => setWeightDemo(null), []);
  const demoBase = weightDemo?.base;
  useEffect(() => {
    if (demoBase == null) return;
    const timer = setInterval(() => {
      setWeightDemo(previous => {
        if (!previous || previous.base !== demoBase) return previous;
        const current = nextDemoWeight(previous.base);
        const point = { timestamp: new Date().toISOString(),
          benchWeightGrams: current, weightSource: "demo" };
        return { ...previous, current,
          history: [...previous.history, point].slice(-60) };
      });
    }, 2000);
    return () => clearInterval(timer);
  }, [demoBase]);

  const [activeAlerts, setActiveAlerts] = useState([]);
  const [alertHistory, setAlertHistory] = useState([]);
  const [lastChecked, setLastChecked] = useState(null);
  const [thresholds, setThresholds] = useState(
    DEFAULT_THRESHOLDS
  );

  const [hiveConfig, setHiveConfig] = useState({
    name: "BeeLive",
    id: "HV-001",
    location: "Bangalore",
  });

  const lastTelemetryTime = useRef(null);

  const applyReading = useCallback((raw) => {
    const normalized = normalizeReading(raw);

    if (!normalized) return;

    const timestamp = readingTime(normalized);

    // Do not replace a newer socket reading with an older poll.
    if (
      timestamp !== null &&
      lastTelemetryTime.current !== null &&
      timestamp < lastTelemetryTime.current
    ) {
      return;
    }

    lastTelemetryTime.current = timestamp;

    setSensorData(normalized);
    setDataSource(
      normalized.source === "simulation"
        ? "simulation"
        : "live"
    );

    setSensorHistory((history) =>
      mergeHistory(history, [normalized])
    );

    setLastChecked(new Date());
  }, []);

  // Poll measurements, history, component status, and backend alerts.
  useEffect(() => {
    let cancelled = false;
    let timer;

    async function refresh() {
      try {
        const [
          currentResult,
          historyResult,
          componentResult,
          alertResult,
          thresholdResult,
          hiveResult,
          cameraResult,
        ] = await Promise.allSettled([
          fetchCurrentReading(),
          fetchHistory(30),
          fetchComponentStates(),
          fetchAlerts("active"),
          fetchThresholds(),
          fetchHive(),
          fetch(`${API_BASE.replace(/\/+$/, "")}/api/camera/config`,
            { cache: "no-store" }).then(async (response) => {
              if (!response.ok) throw new Error("Camera status unavailable");
              return response.json();
            }),
        ]);

        if (cancelled) return;

        if (cameraResult.status === "fulfilled" && cameraResult.value?.data) {
          setCameraConfig(cameraResult.value.data);
        }

        const currentAvailable =
          currentResult.status === "fulfilled";

        setBackendOnline(currentAvailable);
        setLastChecked(new Date());

        if (currentAvailable) {
          const body = currentResult.value;

          if (body?.status === "ok" && body.data) {
            applyReading(body.data);
          } else if (body?.status === "empty") {
            lastTelemetryTime.current = null;
            setSensorData(EMPTY_READING);
          }
        }

        if (
          historyResult.status === "fulfilled" &&
          Array.isArray(historyResult.value?.data)
        ) {
          const incoming = historyResult.value.data
            .map(normalizeReading)
            .filter(Boolean);

          setSensorHistory((history) =>
            mergeHistory(history, incoming)
          );
        }

        if (componentResult.status === "fulfilled") {
          setDevices(mapComponents(componentResult.value));
        } else {
          // Avoid leaving old Connected indicators after a failed check.
          setDevices(mapComponents());
        }

        if (
          alertResult.status === "fulfilled" &&
          Array.isArray(alertResult.value?.data)
        ) {
          setActiveAlerts(
            alertResult.value.data
              .filter(
                (alert) =>
                  alert.status === "active" || !alert.status
              )
              .map((alert) => ({
                ...alert,
                time: alert.created_at || alert.time || "—",
              }))
          );
        }

        if (
          thresholdResult.status === "fulfilled" &&
          thresholdResult.value?.data
        ) {
          const incoming = thresholdResult.value.data;

          setThresholds((previous) => ({
            ...previous,
            innerTemperatureMin:
              incoming.innerTemperatureMin ??
              incoming.temperatureMin ??
              previous.innerTemperatureMin,
            innerTemperatureMax:
              incoming.innerTemperatureMax ??
              incoming.temperatureMax ??
              previous.innerTemperatureMax,
            outerTemperatureMin:
              incoming.outerTemperatureMin ??
              previous.outerTemperatureMin,
            outerTemperatureMax:
              incoming.outerTemperatureMax ??
              previous.outerTemperatureMax,
            innerHumidityMin:
              incoming.innerHumidityMin ??
              incoming.humidityMin ??
              previous.innerHumidityMin,
            innerHumidityMax:
              incoming.innerHumidityMax ??
              incoming.humidityMax ??
              previous.innerHumidityMax,
            outerHumidityMin:
              incoming.outerHumidityMin ??
              previous.outerHumidityMin,
            outerHumidityMax:
              incoming.outerHumidityMax ??
              previous.outerHumidityMax,
            weightChange:
              incoming.weightChange ?? previous.weightChange,
          }));
        }

        if (
          hiveResult.status === "fulfilled" &&
          hiveResult.value?.data
        ) {
          const hive = hiveResult.value.data;

          setHiveConfig({
            name: hive.name || "BeeLive",
            id: hive.id || "HV-001",
            location: hive.location || "",
          });
        }
      } catch {
        if (!cancelled) {
          setBackendOnline(false);
          setDevices(mapComponents());
        }
      } finally {
        if (!cancelled) {
          // Schedule after completion so requests cannot overlap.
          timer = setTimeout(refresh, 5000);
        }
      }
    }

    refresh();

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [applyReading]);

  // Optional socket updates; polling remains available.
  useEffect(() => {
    let socket;
    let cancelled = false;

    async function connectSocket() {
      try {
        const { io } = await import("socket.io-client");

        if (cancelled) return;

        socket = io(API_BASE, {
          transports: ["websocket", "polling"],
        });

        socket.on("reading", (payload) => {
          if (!cancelled) {
            applyReading(payload);
          }
        });

        socket.on("alert", (alert) => {
          if (cancelled || !alert?.id) return;

          if (alert.status === "active") {
            setActiveAlerts((previous) => {
              const exists = previous.some(
                (item) => item.id === alert.id
              );

              return exists
                ? previous.map((item) =>
                    item.id === alert.id
                      ? { ...item, ...alert }
                      : item
                  )
                : [
                    { ...alert, time: alert.created_at || "Just now" },
                    ...previous,
                  ];
            });
          } else {
            setActiveAlerts((previous) =>
              previous.filter((item) => item.id !== alert.id)
            );

            setAlertHistory((previous) => [
              {
                ...alert,
                time: alert.updated_at || "Just now",
              },
              ...previous.filter(
                (item) => item.id !== alert.id
              ),
            ]);
          }
        });

        // Component status comes from /api/components.
        // Do not add duplicate dynamic controller entries.
      } catch {
        // HTTP polling continues if sockets are unavailable.
      }
    }

    connectSocket();

    return () => {
      cancelled = true;
      socket?.disconnect();
    };
  }, [applyReading]);

  const acknowledgeAlert = useCallback(
    async (id) => {
      try {
        const response = await acknowledgeAlertApi(id);
        const existing = activeAlerts.find(
          (alert) => alert.id === id
        );

        const acknowledged = response?.data || (
          existing
            ? { ...existing, status: "acknowledged" }
            : null
        );

        if (acknowledged) {
          setAlertHistory((previous) => [
            {
              ...acknowledged,
              time: acknowledged.updated_at || "Just now",
            },
            ...previous.filter((alert) => alert.id !== id),
          ]);
        }

        setActiveAlerts((previous) =>
          previous.filter((alert) => alert.id !== id)
        );
      } catch (error) {
        console.error("Could not acknowledge alert:", error);
      }
    },
    [activeAlerts]
  );

  const getDataFreshness = useCallback(() => {
    if (lastTelemetryTime.current === null) {
      return { label: "No telemetry", stale: true };
    }

    if (!backendOnline) {
      return { label: "Backend offline", stale: true };
    }

    const age = Math.max(
      0,
      Date.now() - lastTelemetryTime.current
    );

    if (age < 5000) {
      return { label: "Just now", stale: false };
    }

    if (age < 60000) {
      return {
        label: `${Math.floor(age / 1000)}s ago`,
        stale: age >= 15000,
      };
    }

    return { label: "Stale", stale: true };
  }, [backendOnline, lastChecked]);

  /*const calculateHealth = useCallback(() => {
    if (!Number.isFinite(sensorData.innerTemperature)) {
      return 0;
    }

    let score = 100;
    const { innerTemperature, innerHumidity } = sensorData;

    if (innerTemperature > thresholds.innerTemperatureMax) {
      score -= 20;
    } else if (
      innerTemperature < thresholds.innerTemperatureMin
    ) {
      score -= 15;
    }

    if (Number.isFinite(innerHumidity)) {
      if (innerHumidity > thresholds.innerHumidityMax) {
        score -= 15;
      } else if (
        innerHumidity < thresholds.innerHumidityMin
      ) {
        score -= 10;
      }
    }

    score -= activeAlerts.filter(
      (alert) => alert.type === "critical"
    ).length * 15;

    score -= activeAlerts.filter(
      (alert) => alert.type === "warning"
    ).length * 5;

    return Math.max(0, Math.min(100, Math.round(score)));
  }, [sensorData, thresholds, activeAlerts]);*/

  const getEnvironmentalHealth = useCallback(() => {
  return environmentalHealth(sensorData, {
    backendOnline,
    stale: getDataFreshness().stale,
  });
  }, [sensorData, backendOnline, getDataFreshness]);

  const calculateHealth = useCallback(() => {
  return getEnvironmentalHealth().score;
  }, [getEnvironmentalHealth]);


  const hasTelemetry = [
    sensorData.innerTemperature,
    sensorData.outerTemperature,
    sensorData.innerHumidity,
    sensorData.outerHumidity,
    sensorData.weight,
    sensorData.benchWeightGrams,
  ].some((value) => Number.isFinite(value));

  const display = selectWeightDisplay(sensorData, sensorHistory, weightDemo);
  const value = {
    sensorData: display.sensorData,
    sensorHistory,
    weightHistory: weightDemo ? display.sensorHistory : sensorHistory,
    hardwareSensorData: sensorData,
    hardwareSensorHistory: sensorHistory,
    weightDemo,
    applyWeightDemo,
    cancelWeightDemo,
    lastChecked,
    getDataFreshness,
    hasTelemetry,
    backendOnline,

    activeAlerts,
    alertHistory,
    allAlerts: [...activeAlerts, ...alertHistory],
    activeCount: activeAlerts.length,
    resolvedCount: alertHistory.length,
    totalCount: activeAlerts.length + alertHistory.length,
    acknowledgeAlert,

    thresholds,
    setThresholds,
    hiveConfig,
    setHiveConfig,

    devices,
    cameraConfig,
    configureCamera,
    connectionStatus: devices.esp32.status,
    dataSource,
    isSimulation: dataSource === "simulation",
    calculateHealth,
    getEnvironmentalHealth,
    DEVICE_STATUS,
  };

  return (
    <BeeLiveContext.Provider value={value}>
      {children}
    </BeeLiveContext.Provider>
  );
}

export function useBeeLive() {
  const context = useContext(BeeLiveContext);

  if (!context) {
    throw new Error(
      "useBeeLive must be used inside BeeLiveProvider"
    );
  }

  return context;
}