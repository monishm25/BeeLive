import { weightChartHistory, weightChartDomain } from "../utils/weightChart";
import {
  Thermometer,
  Droplets,
  Scale,
  Shield,
  Activity,
  Radio,
  AlertTriangle,
  Cpu,
  Camera,
  Wifi,
} from "lucide-react";

import {
  AreaChart,
  Area,
  ResponsiveContainer,
  YAxis,
} from "recharts";

import { useBeeLive } from "../context/BeeLiveContext";
import StatusBadge from "../components/StatusBadge";
import MetricCard from "../components/MetricCard";
import DataFreshness from "../components/DataFreshness";
import DeviceStatus from "../components/DeviceStatus";


function Sparkline({ data, dataKey, color }) {
  const allPoints = Array.isArray(data) ? data : [];
  const latest = allPoints[allPoints.length - 1]?.benchWeightGrams;
  const points = dataKey === "benchWeightGrams"
    ? weightChartHistory(allPoints, latest) : allPoints;

  const numericCount = points.filter((point) =>
    Number.isFinite(point?.[dataKey])
  ).length;

  if (numericCount < 2) {
    return (
      <div
        style={{
          height: 40,
          display: "flex",
          alignItems: "center",
        }}
      >
        <span className="text-[10px] text-zinc-500">
          Waiting for graph readings…
        </span>
      </div>
    );
  }

  return (
    <div style={{ width: "100%", height: 40, minWidth: 0 }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={points}
          margin={{ top: 3, right: 2, bottom: 3, left: 2 }}
        >
          <defs>
            <linearGradient
              id={`spark-${dataKey}`}
              x1="0"
              y1="0"
              x2="0"
              y2="1"
            >
              <stop
                offset="0%"
                stopColor={color}
                stopOpacity={0.3}
              />
              <stop
                offset="100%"
                stopColor={color}
                stopOpacity={0}
              />
            </linearGradient>
          </defs>

          <YAxis
            hide
            domain={[
              (minimum) => minimum - 1,
              (maximum) => maximum + 1,
            ]}
          />

          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={2}
            fill={`url(#spark-${dataKey})`}
            connectNulls={dataKey === "benchWeightGrams"}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function HealthRing({ score, label }) {
  // const color =
  //   score >= 85
  //     ? "#34d399"
  //     : score >= 70
  //     ? "#fbbf24"
  //     : score >= 50
  //     ? "#fb923c"
  //     : "#f87171";

  // const status =
  //   score >= 85
  //     ? "Excellent"
  //     : score >= 70
  //     ? "Good"
  //     : score >= 50
  //     ? "Fair"
  //     : "Attention";
  const color =
  score <= 40
    ? "#f87171"
    : score <= 80
    ? "#fbbf24"
    : "#34d399";

const status = label;

  const circumference = 2 * Math.PI * 52;
  const offset = circumference - (score / 100) * circumference;

  return (
    <div className="flex flex-col items-center">
      <div className="relative h-32 w-32">
        <svg
          className="h-32 w-32 -rotate-90"
          viewBox="0 0 120 120"
        >
          <circle
            cx="60"
            cy="60"
            r="52"
            fill="none"
            stroke="rgba(255,255,255,0.04)"
            strokeWidth="7"
          />

          <circle
            cx="60"
            cy="60"
            r="52"
            fill="none"
            stroke={color}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            style={{
              transition:
                "stroke-dashoffset 0.8s ease, stroke 0.4s ease",
            }}
          />
        </svg>

        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span
            className="text-3xl font-bold tabular-nums"
            style={{ color }}
          >
            {score}
          </span>

          <span className="text-[9px] font-medium uppercase tracking-widest text-zinc-500">
            / 100
          </span>
        </div>
      </div>

      <p
        className="mt-3 text-sm font-semibold"
        style={{ color }}
      >
        {status}
      </p>

      <p className="mt-0.5 text-[11px] text-zinc-500">
        Prototype Environmental Score
      </p>
    </div>
  );
}

export default function Dashboard() {
  const {
    sensorData,
    sensorHistory,
    weightHistory,
    weightDemo,
    activeAlerts,
    activeCount,
    devices,
    isSimulation,
    backendOnline,
    hiveConfig,
    thresholds,
    getEnvironmentalHealth,
    acknowledgeAlert,
    getDataFreshness,
  } = useBeeLive();

  const history = Array.isArray(sensorHistory)
    ? sensorHistory
    : [];

  const freshness = getDataFreshness();

  const controllerStatus =
    devices.esp32?.status || "disconnected";

  const cameraStatus =
    devices.esp32Cam?.status || "disconnected";

  const mqttStatus =
    devices.mqtt?.status || "unknown";

  const hasWeight = Number.isFinite(
    sensorData.benchWeightGrams
  );

  const statusFor = (
    value,
    minimum,
    maximum,
    goodLabel = "Stable"
  ) => {
    if (!Number.isFinite(value)) return "Unavailable";
    if (value > maximum) return "High";
    if (value < minimum) return "Low";
    return goodLabel;
  };

  const innerTempStatus = statusFor(
    sensorData.innerTemperature,
    thresholds.innerTemperatureMin,
    thresholds.innerTemperatureMax
  );

  const outerTempStatus = statusFor(
    sensorData.outerTemperature,
    thresholds.outerTemperatureMin,
    thresholds.outerTemperatureMax
  );

  const innerHumStatus = statusFor(
    sensorData.innerHumidity,
    thresholds.innerHumidityMin,
    thresholds.innerHumidityMax,
    "Optimal"
  );

  const outerHumStatus = statusFor(
    sensorData.outerHumidity,
    thresholds.outerHumidityMin,
    thresholds.outerHumidityMax,
    "Optimal"
  );

  const environmentMetrics = [
    {
      key: "innerTemperature",
      label: "Inner Temperature",
      icon: Thermometer,
      unit: "°C",
      status: innerTempStatus,
      accent: "amber",
      color: "#d4a017",
    },
    {
      key: "outerTemperature",
      label: "Outer Temperature",
      icon: Thermometer,
      unit: "°C",
      status: outerTempStatus,
      accent: "cyan",
      color: "#38bdf8",
    },
    {
      key: "innerHumidity",
      label: "Inner Humidity",
      icon: Droplets,
      unit: "%",
      status: innerHumStatus,
      accent: "emerald",
      color: "#34d399",
    },
    {
      key: "outerHumidity",
      label: "Outer Humidity",
      icon: Droplets,
      unit: "%",
      status: outerHumStatus,
      accent: "sky",
      color: "#7dd3fc",
    },
  ];

  const fresh = backendOnline && !freshness.stale;

  // const healthAvailable =
  //   fresh &&
  //   Number.isFinite(sensorData.innerTemperature) &&
  //   Number.isFinite(sensorData.innerHumidity);

  const health = getEnvironmentalHealth();

const healthAvailable = Number.isFinite(health.score);

const temperatureHealth = health.metrics.find(
  (metric) => metric.key === "temperature"
);

const humidityHealth = health.metrics.find(
  (metric) => metric.key === "humidity"
);



  const weightStatus = weightDemo ? "Demo · Simulated" : !hasWeight
    ? "Unavailable"
    : fresh
    ? "Prototype"
    : "Stale";

  const connectionMessage = isSimulation
    ? "Simulation data is being displayed."
    : !backendOnline
    ? "Backend unavailable. Check the Flask server."
    : controllerStatus === "connected"
    ? "Receiving live ESP32-S3 telemetry over Wi-Fi."
    : controllerStatus === "stale"
    ? "Telemetry is stale. Check the ESP32-S3 connection."
    : "Waiting for fresh ESP32-S3 telemetry.";

  return (
    <div className="bl-page space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
              {hiveConfig.name}
            </h1>

            <StatusBadge
              status={
                isSimulation
                  ? "simulation"
                  : controllerStatus
              }
              size="xs"
            />
          </div>

          <p className="mt-1 text-sm text-zinc-500">
            {hiveConfig.id} · {hiveConfig.location}
          </p>
        </div>

        <DataFreshness />
      </div>

      {/* Sensor cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {environmentMetrics.map((metric) => {
          const available = Number.isFinite(
            sensorData[metric.key]
          );

          return (
            <MetricCard
              key={metric.key}
              icon={metric.icon}
              label={metric.label}
              value={
                available ? sensorData[metric.key] : "—"
              }
              unit={available ? metric.unit : ""}
              statusLabel={metric.status}
              accent={metric.accent}
              trend={
                <Sparkline
                  data={history}
                  dataKey={metric.key}
                  color={metric.color}
                />
              }
            />
          );
        })}

        <MetricCard
          icon={Scale}
          label="Bench Weight"
          value={
            hasWeight
              ? sensorData.benchWeightGrams.toFixed(2)
              : "—"
          }
          unit={hasWeight ? "g" : ""}
          statusLabel=""
          accent="violet"
          trend={
            <Sparkline
              data={weightHistory}
              dataKey="benchWeightGrams"
              color="#a78bfa"
            />
          }
        />
      </div>

      {/* Main panels */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="bl-panel relative overflow-hidden p-6 lg:col-span-4">
          <div className="absolute inset-0 bl-hive-pattern opacity-60" />

          <div className="relative">
            <div className="mb-5 flex items-center gap-2">
              <Shield
                size={16}
                className="text-[#d4a017]"
              />
              <h2 className="text-sm font-semibold text-white">
                Hive Health
              </h2>
            </div>

            {/* {healthAvailable ? (
              <HealthRing score={calculateHealth()} />
            ) : (
              <div className="flex h-44 items-center justify-center text-sm text-zinc-500">
                Waiting for fresh climate readings
              </div>
            )} */}
            {healthAvailable ? (
  <HealthRing
    score={health.score}
    label={health.label}
  />
) : (
  <div className="flex h-44 flex-col items-center justify-center gap-2 text-center">
    <p className="text-sm text-zinc-400">
      Score unavailable
    </p>

    <p className="text-xs text-zinc-500">
      {health.reason}
    </p>
  </div>
)}



            <div className="mt-6 grid grid-cols-3 gap-2">


{[
  {
    label: "In Temp",
    text: healthAvailable
      ? temperatureHealth?.range ?? "—"
      : "—",
  },
  {
    label: "In Hum",
    text: healthAvailable
      ? humidityHealth?.range ?? "—"
      : "—",
  },
  {
    label: "Bench Weight",
    text: weightDemo
      ? "Demo"
      : hasWeight && fresh
      ? "Available"
      : "—",
  },
].map((item) => (
                <div
                  key={item.label}
                  className="rounded-lg border border-white/[0.05] bg-white/[0.02] px-2 py-2 text-center"
                >
                  <p className="text-[10px] text-zinc-500">
                    {item.label}
                  </p>
                  <p className="mt-0.5 text-[11px] font-semibold text-zinc-300">
                    {item.text}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Component connectivity */}
        <div className="bl-panel p-6 lg:col-span-4">
          <div className="mb-4 flex items-center gap-2">
            <Radio size={16} className="text-zinc-400" />
            <h2 className="text-sm font-semibold text-white">
              Device Connectivity
            </h2>
          </div>

          <div className="space-y-1">
            {Object.values(devices).map((device) => (
              <DeviceStatus
                key={device.id}
                device={device}
                compact
              />
            ))}
          </div>

          <div className="mt-4 rounded-lg border border-violet-500/15 bg-violet-500/5 px-3 py-2.5">
            <p className="text-[11px] leading-relaxed text-violet-300/80">
              {connectionMessage}
            </p>
          </div>
        </div>

        {/* Alerts */}
        <div className="bl-panel p-6 lg:col-span-4">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle
                size={16}
                className="text-zinc-400"
              />
              <h2 className="text-sm font-semibold text-white">
                Active Alerts
              </h2>
            </div>

            {activeCount > 0 && (
              <span className="rounded-full bg-rose-500/15 px-2 py-0.5 text-[10px] font-semibold text-rose-400">
                {activeCount}
              </span>
            )}
          </div>

          {activeAlerts.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-10 text-center">
              <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-emerald-500/10">
                <Shield
                  size={18}
                  className="text-emerald-400"
                />
              </div>

              <p className="text-sm font-medium text-zinc-300">
                No active alerts reported
              </p>

              <p className="mt-1 text-[12px] text-zinc-500">
                {fresh
                  ? "The backend currently reports no active alerts."
                  : "Waiting for a fresh monitoring update."}
              </p>
            </div>
          ) : (
            <div className="max-h-[280px] space-y-2 overflow-y-auto">
              {activeAlerts.map((alert) => (
                <div
                  key={alert.id}
                  className="rounded-lg border border-white/[0.05] bg-white/[0.02] p-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-medium text-zinc-200">
                        {alert.title}
                      </p>
                      <p className="mt-0.5 text-[11px] text-zinc-500">
                        {alert.value} · {alert.category}
                      </p>
                    </div>

                    <span
                      className={`shrink-0 rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase ${
                        alert.type === "critical"
                          ? "bg-rose-500/15 text-rose-400"
                          : "bg-amber-500/15 text-amber-400"
                      }`}
                    >
                      {alert.type}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() =>
                      acknowledgeAlert(alert.id)
                    }
                    className="mt-2 text-[11px] font-medium text-[#d4a017] hover:text-[#e8b84a]"
                  >
                    Acknowledge
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* System summary */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.06] bg-[#0f0f12] px-5 py-3.5">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/10">
            <Activity
              size={15}
              className="text-violet-400"
            />
          </div>

          <div>
            <p className="text-sm font-medium text-zinc-200">
              System Mode:{" "}
              <span className="text-violet-400">
                {isSimulation ? "Simulation" : "Live Device"}
              </span>
            </p>
            <p className="text-[11px] text-zinc-500">
              Bench weight is a prototype display in grams.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-4 text-[11px] text-zinc-500">
          <span className="flex items-center gap-1.5">
            <Cpu size={12} /> ESP32-S3:
            <StatusBadge
              status={controllerStatus}
              size="xs"
            />
          </span>

          <span className="hidden items-center gap-1.5 sm:flex">
            <Camera size={12} /> CAM:
            <StatusBadge
              status={cameraStatus}
              size="xs"
            />
          </span>

          <span className="hidden items-center gap-1.5 md:flex">
            <Wifi size={12} /> {devices.mqtt?.name || "Telemetry"}:
            <StatusBadge
              status={mqttStatus}
              size="xs"
            />
          </span>
        </div>
      </div>
    </div>
  );
}