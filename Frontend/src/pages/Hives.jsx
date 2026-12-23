import {
  Hexagon,
  MapPin,
  Thermometer,
  Droplets,
  Scale,
  Shield,
  Radio,
} from "lucide-react";

import { useBeeLive } from "../context/BeeLiveContext";
import StatusBadge from "../components/StatusBadge";
import DeviceStatus from "../components/DeviceStatus";
import DataFreshness from "../components/DataFreshness";

export default function Hives() {
  const {
    sensorData,
    weightDemo,
    devices,
    isSimulation,
    connectionStatus,
    hiveConfig,
    thresholds,
    calculateHealth,
    activeCount,
  } = useBeeLive();

  const healthScore = calculateHealth();
  const healthStatus =
    healthScore >= 85
      ? "Excellent"
      : healthScore >= 70
      ? "Good"
      : healthScore >= 50
      ? "Fair"
      : "Attention";
  const healthColor =
    healthScore >= 85
      ? "#34d399"
      : healthScore >= 70
      ? "#fbbf24"
      : healthScore >= 50
      ? "#fb923c"
      : "#f87171";

  return (
    <div className="bl-page space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
            Hive Management
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            IoT asset registry and profile for monitored hives
          </p>
        </div>
        <DataFreshness />
      </div>

      {/* Hive profile card */}
      <div className="bl-panel overflow-hidden">
        <div className="border-b border-white/[0.05] bg-[#0f0f12] px-6 py-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-4">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-[#d4a017]/20 bg-[#d4a017]/10">
                <Hexagon size={26} className="text-[#d4a017]" strokeWidth={1.5} />
              </div>
              <div>
                <div className="flex items-center gap-2.5">
                  <h2 className="text-lg font-semibold text-white">
                    {hiveConfig.name}
                  </h2>
                  <StatusBadge
                    status={isSimulation ? "simulation" : connectionStatus}
                    size="xs"
                  />
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-3 text-[12px] text-zinc-500">
                  <span className="font-mono">{hiveConfig.id}</span>
                  <span className="flex items-center gap-1">
                    <MapPin size={12} />
                    {hiveConfig.location}
                  </span>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="text-right">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                  Health
                </p>
                <p className="text-lg font-bold tabular-nums" style={{ color: healthColor }}>
                  {healthScore}
                  <span className="text-sm font-normal text-zinc-500">/100</span>
                </p>
              </div>
              <div
                className="rounded-lg px-2.5 py-1 text-[11px] font-semibold"
                style={{
                  color: healthColor,
                  backgroundColor: `${healthColor}15`,
                  border: `1px solid ${healthColor}30`,
                }}
              >
                {healthStatus}
              </div>
            </div>
          </div>
        </div>

        {/* Telemetry grid */}
        <div className="grid grid-cols-2 gap-px bg-white/[0.04] sm:grid-cols-3 lg:grid-cols-5">
          {[
            {
              icon: Thermometer,
              label: "Inner Temperature",
              value: sensorData.innerTemperature != null ? `${sensorData.innerTemperature}°C` : "Not available",
              range: `${thresholds.innerTemperatureMin}–${thresholds.innerTemperatureMax}°C`,
            },
            {
              icon: Thermometer,
              label: "Outer Temperature",
              value: sensorData.outerTemperature != null ? `${sensorData.outerTemperature}°C` : "Not available",
              range: `${thresholds.outerTemperatureMin}–${thresholds.outerTemperatureMax}°C`,
            },
            {
              icon: Droplets,
              label: "Inner Humidity",
              value: sensorData.innerHumidity != null ? `${sensorData.innerHumidity}%` : "Not available",
              range: `${thresholds.innerHumidityMin}–${thresholds.innerHumidityMax}%`,
            },
            {
              icon: Droplets,
              label: "Outer Humidity",
              value: sensorData.outerHumidity != null ? `${sensorData.outerHumidity}%` : "Not available",
              range: `${thresholds.outerHumidityMin}–${thresholds.outerHumidityMax}%`,
            },
            {
              icon: Scale,
              label: "Bench Weight",
              value: Number.isFinite(sensorData.benchWeightGrams)
                ? `${sensorData.benchWeightGrams.toFixed(2)} g`
                : "Not available",
              range: weightDemo ? "Demo · Simulated weight" : "Prototype bench display",
            },
          ].map((m) => (
            <div key={m.label} className="bg-[#141418] p-5">
              <div className="flex items-center gap-2 text-zinc-500">
                <m.icon size={14} />
                <span className="text-[11px] font-medium uppercase tracking-wider">
                  {m.label}
                </span>
              </div>
              <p className="mt-2 text-xl font-semibold tabular-nums text-white">
                {m.value}
              </p>

            </div>
          ))}
        </div>
      </div>

      {/* Device & alert summary */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="bl-panel p-6">
          <div className="mb-4 flex items-center gap-2">
            <Radio size={16} className="text-zinc-400" />
            <h3 className="text-sm font-semibold text-white">Attached Devices</h3>
          </div>
          <div className="space-y-2">
            {Object.values(devices).map((d) => (
              <DeviceStatus key={d.id} device={d} />
            ))}
          </div>
        </div>

        <div className="bl-panel p-6">
          <div className="mb-4 flex items-center gap-2">
            <Shield size={16} className="text-zinc-400" />
            <h3 className="text-sm font-semibold text-white">Status Summary</h3>
          </div>
          <div className="space-y-3">
            <div className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-4 py-3">
              <span className="text-sm text-zinc-400">Active Alerts</span>
              <span
                className={`text-sm font-semibold ${
                  activeCount > 0 ? "text-rose-400" : "text-emerald-400"
                }`}
              >
                {activeCount}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-4 py-3">
              <span className="text-sm text-zinc-400">Data Source</span>
              <StatusBadge
                status={isSimulation ? "simulation" : connectionStatus}
                size="xs"
              />
            </div>
            <div className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-4 py-3">
              <span className="text-sm text-zinc-400">Analysis Engine</span>
              <span className="text-[12px] font-medium text-zinc-300">
                Rule-Based
              </span>
            </div>
            <div className="rounded-lg border border-violet-500/15 bg-violet-500/5 px-4 py-3">
              <p className="text-[12px] leading-relaxed text-violet-300/80">
                {isSimulation
                  ? "Waiting for ESP32 telemetry. Device status reflects actual last-seen data from the backend."
                  : "Component indicators reflect fresh device telemetry and the camera status check."}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
