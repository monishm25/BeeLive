import HiveWeightSetter from "../components/HiveWeightSetter";
import { API_BASE } from "../services/api";
import { useState } from "react";
import {
  Save,
  Thermometer,
  Droplets,
  Scale,
  Hexagon,
  Radio,
  Cpu,
  Camera,
  Wifi,
  Info,
  CheckCircle2,
} from "lucide-react";

import { useBeeLive } from "../context/BeeLiveContext";
import StatusBadge from "../components/StatusBadge";
import DeviceStatus from "../components/DeviceStatus";

export default function Settings() {
  const {
    thresholds,
    setThresholds,
    hiveConfig,
    setHiveConfig,
    devices,
    isSimulation,
    connectionStatus,
    dataSource,
  } = useBeeLive();

  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [localThresholds, setLocalThresholds] = useState({ ...thresholds });
  const [localHive, setLocalHive] = useState({ ...hiveConfig });

  const updateThreshold = (key, value) => {
    setLocalThresholds((prev) => ({ ...prev, [key]: value }));
    setSaved(false);
  };

  const updateHive = (key, value) => {
    setLocalHive((prev) => ({ ...prev, [key]: value }));
    setSaved(false);
  };

const save = async () => {
  setSaved(false);
  setSaveError("");

  const fields = {
    innerTemperatureMin:
      localThresholds.innerTemperatureMin ??
      localThresholds.temperatureMin,

    innerTemperatureMax:
      localThresholds.innerTemperatureMax ??
      localThresholds.temperatureMax,

    innerHumidityMin:
      localThresholds.innerHumidityMin ??
      localThresholds.humidityMin,

    innerHumidityMax:
      localThresholds.innerHumidityMax ??
      localThresholds.humidityMax,

    weightChange: localThresholds.weightChange,
  };

  const updates = {};

  for (const [key, value] of Object.entries(fields)) {
    if (
      value == null ||
      String(value).trim() === "" ||
      !Number.isFinite(Number(value))
    ) {
      setSaveError("Enter a valid number in every threshold field.");
      return;
    }

    updates[key] = Number(value);
  }

  setSaving(true);

  try {
    const base = API_BASE.replace(/\/+$/, "");

    const response = await fetch(`${base}/api/thresholds`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(updates),
    });

    const body = await response.json();

    if (!response.ok || body.status !== "ok" || !body.data) {
      throw new Error(body.message || "Could not save thresholds.");
    }

    setThresholds(body.data);
    setLocalThresholds({ ...body.data });

    // Preserve the existing local hive configuration behavior.
    setHiveConfig({ ...localHive });

    setSaved(true);
    setTimeout(() => setSaved(false), 3000);
  } catch (err) {
    setSaveError(err.message || "Could not save thresholds.");
  } finally {
    setSaving(false);
  }
};

  const Field = ({ label, value, onChange, type = "text", unit, min, max, step }) => (
    <div>
      <label className="mb-1.5 block text-[11px] font-medium uppercase tracking-wider text-zinc-500">
        {label}
      </label>
      <div className="relative">
        <input
          type={type}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          min={min}
          max={max}
          step={step}
          className="w-full rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-2.5 text-sm text-zinc-200 placeholder:text-zinc-600 focus:border-[#d4a017]/40 focus:outline-none"
        />
        {unit && (
          <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[12px] text-zinc-500">
            {unit}
          </span>
        )}
      </div>
    </div>
  );

  return (
    <div className="bl-page space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
            Settings
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            Hive configuration, thresholds, and device status
          </p>
        </div>
        <button
          type="button"
          onClick={save}
          disabled={saving}
          className="flex items-center gap-2 rounded-lg bg-[#d4a017] px-5 py-2.5 text-sm font-medium text-black transition hover:bg-[#e8b84a] active:scale-[0.98]"
        >
          {saved ? <CheckCircle2 size={16} /> : <Save size={16} />}
          {saved ? "Saved" : "Save Changes"}
        </button>
      </div>

      <HiveWeightSetter />

      {saveError && (
  <p
    role="alert"
    className="rounded-xl border border-rose-500/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
  >
    {saveError}
  </p>
)}

      {saved && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-400">
          <CheckCircle2 size={16} />
          Settings saved successfully.
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Hive Configuration */}
        <div className="bl-panel p-6">
          <div className="mb-5 flex items-center gap-2">
            <Hexagon size={16} className="text-[#d4a017]" />
            <h2 className="text-sm font-semibold text-white">Hive Configuration</h2>
          </div>
          <div className="space-y-4">
            <Field
              label="Hive Name"
              value={localHive.name}
              onChange={(v) => updateHive("name", v)}
            />
            <Field
              label="Hive ID"
              value={localHive.id}
              onChange={(v) => updateHive("id", v)}
            />
            <Field
              label="Location"
              value={localHive.location}
              onChange={(v) => updateHive("location", v)}
            />
          </div>
        </div>

        {/* Sensor Thresholds */}
        <div className="bl-panel p-6">
          <div className="mb-5 flex items-center gap-2">
            <Thermometer size={16} className="text-zinc-400" />
            <h2 className="text-sm font-semibold text-white">Sensor Thresholds</h2>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Field
              label="Inner Temp Warning"
              value={localThresholds.innerTemperatureMin ?? localThresholds.temperatureMin}
              onChange={(v) => updateThreshold("innerTemperatureMin", v)}
              type="number"
              unit="°C"
              step="0.5"
            />
            <Field
              label="Inner Temp Critical"
              value={localThresholds.innerTemperatureMax ?? localThresholds.temperatureMax}
              onChange={(v) => updateThreshold("innerTemperatureMax", v)}
              type="number"
              unit="°C"
              step="0.5"
            />
            <Field
              label="Inner Humidity Warning"
              value={localThresholds.innerHumidityMin ?? localThresholds.humidityMin}
              onChange={(v) => updateThreshold("innerHumidityMin", v)}
              type="number"
              unit="%"
              step="1"
            />
            <Field
              label="Inner Humidity Critical"
              value={localThresholds.innerHumidityMax ?? localThresholds.humidityMax}
              onChange={(v) => updateThreshold("innerHumidityMax", v)}
              type="number"
              unit="%"
              step="1"
            />
            <Field
              label="Weight Change"
              value={localThresholds.weightChange}
              onChange={(v) => updateThreshold("weightChange", v)}
              type="number"
              unit="kg"
              step="0.1"
            />

          </div>
        </div>

        {/* Device Configuration */}
        <div className="bl-panel p-6">
          <div className="mb-5 flex items-center gap-2">
            <Radio size={16} className="text-zinc-400" />
            <h2 className="text-sm font-semibold text-white">Device Configuration</h2>
          </div>
          <div className="space-y-2">
            {Object.values(devices)
              .filter((d) => d.type === "controller" || d.type === "sensor" || d.type === "camera")
              .map((d) => (
                <DeviceStatus key={d.id} device={d} />
              ))}
          </div>
        </div>

        {/* Connectivity */}
        <div className="bl-panel p-6">
          <div className="mb-5 flex items-center gap-2">
            <Wifi size={16} className="text-zinc-400" />
            <h2 className="text-sm font-semibold text-white">Connectivity</h2>
          </div>
          <div className="space-y-2">
            {Object.values(devices)
              .filter((d) => d.type === "connectivity")
              .map((d) => (
                <DeviceStatus key={d.id} device={d} />
              ))}
          </div>
        </div>
      </div>

      {/* Data Source & System Info */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="bl-panel p-6">
          <div className="mb-4 flex items-center gap-2">
            <Cpu size={16} className="text-zinc-400" />
            <h2 className="text-sm font-semibold text-white">Data Source</h2>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-white/[0.05] bg-white/[0.02] px-4 py-3">
            <span className="text-sm text-zinc-400">Current Mode</span>
            <StatusBadge
              status={isSimulation ? "simulation" : connectionStatus}
              size="sm"
            />
          </div>
          <p className="mt-3 text-[12px] leading-relaxed text-zinc-500">
            {isSimulation
              ? "The application is running in Simulation Mode. Sensor values are generated locally. Physical ESP32, sensors, and camera are not connected."
              : "Receiving live telemetry from connected hardware."}
          </p>
        </div>

        <div className="bl-panel p-6">
          <div className="mb-4 flex items-center gap-2">
            <Info size={16} className="text-zinc-400" />
            <h2 className="text-sm font-semibold text-white">System Information</h2>
          </div>
          <div className="space-y-2.5 text-sm">
            <div className="flex justify-between">
              <span className="text-zinc-500">Product</span>
              <span className="text-zinc-300">BeeLive 2.0</span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-500">Platform</span>
              <span className="text-zinc-300">Hive Intelligence</span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-500">Analysis</span>
              <span className="text-zinc-300">Rule-Based Engine</span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-500">Data Source</span>
              <span className="text-zinc-300 capitalize">{dataSource}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
