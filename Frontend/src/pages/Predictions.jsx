/*
import { useEffect, useMemo, useState } from "react";
import { Brain } from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  ReferenceDot,
} from "recharts";

import { useBeeLive } from "../context/BeeLiveContext";
import { API_BASE } from "../services/api";

function SimulationForecast() {
  const { weightDemo } = useBeeLive();

  const manualBaseGrams = weightDemo?.base;

  const manualWeightKg =
    typeof manualBaseGrams === "number" &&
    Number.isFinite(manualBaseGrams) &&
    manualBaseGrams >= 0
      ? manualBaseGrams / 1000
      : null;

  const [targetInput, setTargetInput] = useState("3.5");
  const [target, setTarget] = useState(3.5);
  const [refresh, setRefresh] = useState(0);
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadSimulation() {
      setPrediction(null);
      setError("");

      if (manualWeightKg === null) {
        setLoading(false);
        return;
      }

      setLoading(true);

      try {
        const params = new URLSearchParams({
          target_kg: String(target),
          current_kg: String(manualWeightKg),
        });

        const base = API_BASE.replace(/\/+$/, "");

        const response = await fetch(
          `${base}/api/predictions/simulation?${params.toString()}`,
          {
            signal: controller.signal,
            cache: "no-store",
          }
        );

        const body = await response.json();

        if (!response.ok || body.status !== "ok") {
          throw new Error(body.message || "Simulation request failed.");
        }

        const result = body.data;

        if (
          result?.data_source !== "simulation" ||
          !Array.isArray(result?.forecast) ||
          !Number.isFinite(result?.input_weight_kg) ||
          Math.abs(result.input_weight_kg - manualWeightKg) > 0.000001 ||
          result.target_weight_kg !== target
        ) {
          throw new Error(
            "Forecast response does not match the selected input."
          );
        }

        if (!controller.signal.aborted) {
          setPrediction(result);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(
            err.message || "Could not load the simulation forecast."
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadSimulation();

    return () => controller.abort();
  }, [target, refresh, manualWeightKg]);

  const chartData = useMemo(() => {
    if (!prediction) return [];

    const past = prediction.simulated_history || [];

    return [
      ...past.map((row, index) => ({
        date: row.date,
        historical: row.weight_kg,
        forecast:
          index === past.length - 1 ? row.weight_kg : null,
        target: prediction.target_weight_kg,
      })),
      ...prediction.forecast.map((row) => ({
        date: row.date,
        historical: null,
        forecast: row.weight_kg,
        target: prediction.target_weight_kg,
      })),
    ];
  }, [prediction]);

  function submitTarget(event) {
    event.preventDefault();

    const value = Number(targetInput);

    if (!Number.isFinite(value) || value <= 0) {
      setError("Enter a target weight greater than zero.");
      return;
    }

    setTarget(value);
    setRefresh((previous) => previous + 1);
  }

  const kg = (value) =>
    typeof value === "number" && Number.isFinite(value)
      ? `${value.toFixed(3)} kg`
      : "—";

  const finalRow = prediction?.forecast?.at(-1);

  const targetMessage = !prediction
    ? "—"
    : prediction.target_status === "already_reached"
      ? "Already reached in simulated history"
      : prediction.estimated_days_to_target != null
        ? `${prediction.estimated_days_to_target} days from the last simulated reading`
        : `Not reached within ${prediction.forecast_horizon_days} days`;

  return (
    <section className="bl-panel space-y-5 p-5">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <Brain size={18} className="text-[#d4a017]" />

          <h2 className="text-sm font-semibold text-white">
            Hive Weight Forecast
          </h2>

          <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-xs text-amber-300">
            SIMULATION
          </span>
        </div>

        <p className="mt-2 text-xs text-zinc-400">
          Chronos-Bolt Tiny uses simulated weight history adjusted to your
          weight setter input. The forecast assumes the example history’s
          percentage growth pattern; it does not use measured hive growth.
        </p>
      </div>

      <div className="rounded-xl border border-amber-500/20 bg-amber-500/10 p-4">
        <p className="text-xs text-zinc-400">
          Weight setter input — Manual simulation
        </p>

        <p className="mt-2 text-lg font-semibold text-amber-200">
          {manualWeightKg !== null
            ? kg(manualWeightKg)
            : "No manual override active"}
        </p>

        <p className="mt-1 text-xs text-zinc-400">
          {manualWeightKg !== null
            ? "This base value is now used as the starting weight for the simulation forecast."
            : "Apply a weight using Hive Weight Setter to select a manual input."}
        </p>
      </div>

      <form
        onSubmit={submitTarget}
        className="flex flex-wrap items-end gap-3"
      >
        <label className="text-xs text-zinc-400">
          Target simulated hive weight (kg)

          <input
            type="number"
            min="0.001"
            step="0.001"
            required
            disabled={loading}
            value={targetInput}
            onChange={(event) => setTargetInput(event.target.value)}
            className="mt-1 block w-48 rounded-lg border border-white/10 bg-black/30 px-3 py-2 text-sm text-white"
          />
        </label>

        <button
          type="submit"
          disabled={loading || manualWeightKg === null}
          className="rounded-lg bg-[#d4a017] px-4 py-2 text-sm font-semibold text-black disabled:opacity-50"
        >
          {loading ? "Generating forecast…" : "Generate / Refresh"}
        </button>
      </form>

      {error && (
        <p role="alert" className="text-sm text-rose-300">
          {error}
        </p>
      )}

      {loading && (
        <p className="text-sm text-zinc-400">
          Loading the model and forecast. The first request may take longer.
        </p>
      )}

      {prediction && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              [
                "Latest simulated weight",
                kg(prediction.latest_simulated_weight_kg),
              ],
              [
                `Forecast after ${prediction.forecast_horizon_days} days`,
                kg(prediction.predicted_final_weight_kg),
              ],
              ["Target weight", kg(prediction.target_weight_kg)],
              ["Estimated time to target", targetMessage],
            ].map(([label, value]) => (
              <div
                key={label}
                className="rounded-xl border border-white/10 bg-white/[0.02] p-4"
              >
                <p className="text-xs text-zinc-500">{label}</p>

                <p className="mt-2 text-sm font-medium text-white">
                  {value}
                </p>
              </div>
            ))}
          </div>

          {prediction.estimated_target_date && (
            <p className="text-sm text-zinc-300">
              Estimated target date: {prediction.estimated_target_date}
            </p>
          )}

          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <ReferenceDot
                  x={prediction.history_end_date}
                  y={prediction.latest_simulated_weight_kg}
                  r={7}
                  fill="#f59e0b"
                  stroke="#ffffff"
                  strokeWidth={2}
                  ifOverflow="extendDomain"
                  label={{
                    value: `Manual start: ${kg(
                      prediction.latest_simulated_weight_kg
                    )}`,
                    position: "top",
                    fill: "#fbbf24",
                    fontSize: 12,
                  }}
                />

                <CartesianGrid stroke="rgba(255,255,255,0.06)" />

                <XAxis
                  dataKey="date"
                  tick={{ fill: "#71717a", fontSize: 10 }}
                  tickFormatter={(date) => date.slice(5)}
                  minTickGap={30}
                />

                <YAxis
                  domain={["auto", "auto"]}
                  tick={{ fill: "#71717a", fontSize: 10 }}
                />

                <Tooltip
                  formatter={(value, name) => [kg(value), name]}
                  contentStyle={{
                    background: "#18181b",
                    border: "1px solid rgba(255,255,255,0.1)",
                    borderRadius: 8,
                  }}
                />

                <Legend />

                <Line
                  dataKey="historical"
                  name="Simulated history (kg)"
                  stroke="#a78bfa"
                  dot={false}
                  strokeWidth={2}
                  connectNulls={false}
                />

                <Line
                  dataKey="forecast"
                  name="Median forecast (kg)"
                  stroke="#34d399"
                  strokeDasharray="6 4"
                  dot={false}
                  strokeWidth={2}
                  connectNulls={false}
                />

                <Line
                  dataKey="target"
                  name="Target weight (kg)"
                  stroke="#d4a017"
                  strokeDasharray="3 3"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div
            aria-live="polite"
            className="rounded-xl border border-amber-500/20 bg-amber-500/10 p-4"
          >
            <p className="text-sm font-semibold text-amber-200">
              {prediction.target_status === "already_reached"
                ? "Weight target already reached — inspect honey before harvesting."
                : prediction.estimated_days_to_target != null
                  ? `Estimated time to target: ${prediction.estimated_days_to_target} days from the last simulated-history date.`
                  : `Target not reached within the next ${prediction.forecast_horizon_days} forecast days.`}
            </p>

            {prediction.estimated_target_date && (
              <p className="mt-2 text-sm text-zinc-300">
                Target date: {prediction.estimated_target_date}
              </p>
            )}

            <p className="mt-2 text-xs text-zinc-400">
              Manual-input simulation based on assumed growth.
              Reaching the weight target does not confirm honey
              maturity or harvest readiness.
            </p>
          </div>

          <div className="space-y-1 text-xs text-zinc-400">
            <p>Predicted trend: {prediction.weight_trend}</p>

            <p>
              Final-day 10th–90th percentile range:{" "}
              {kg(finalRow?.p10_kg)} to {kg(finalRow?.p90_kg)}
            </p>

            <p>
              Generated:{" "}
              {new Date(prediction.generated_at).toLocaleString()}
            </p>

            <p>
              This estimates time to a weight target, not honey
              maturity or harvest readiness. Accuracy on real hives
              has not been validated.
            </p>
          </div>
        </>
      )}
    </section>
  );
}

export default function Predictions() {
  const { hiveConfig } = useBeeLive();
  const hiveId = hiveConfig?.id || "HV-001";

  return (
    <div className="bl-page space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
          ML Prediction Analysis
        </h1>

        <p className="mt-1 text-sm text-zinc-500">
          Hive {hiveId} · Simulated hive weight forecast
        </p>
      </div>

      <SimulationForecast />
    </div>
  );
}
*/


import { useEffect, useMemo, useState } from "react";
import { Brain } from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  ReferenceDot,
} from "recharts";

import { useBeeLive } from "../context/BeeLiveContext";
import { API_BASE } from "../services/api";

function SimulationForecast() {
  const { weightDemo } = useBeeLive();

  const manualBaseGrams = weightDemo?.base;

  const manualWeightKg =
    typeof manualBaseGrams === "number" &&
    Number.isFinite(manualBaseGrams) &&
    manualBaseGrams >= 0
      ? manualBaseGrams / 1000
      : null;

  const [targetInput, setTargetInput] = useState("3.5");
  const [target, setTarget] = useState(3.5);
  const [refresh, setRefresh] = useState(0);
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadSimulation() {
      setPrediction(null);
      setError("");

      if (manualWeightKg === null) {
        setLoading(false);
        return;
      }

      setLoading(true);

      try {
        const params = new URLSearchParams({
          target_kg: String(target),
          current_kg: String(manualWeightKg),
        });

        const base = API_BASE.replace(/\/+$/, "");

        const response = await fetch(
          `${base}/api/predictions/simulation?${params.toString()}`,
          {
            signal: controller.signal,
            cache: "no-store",
          }
        );

        const body = await response.json();

        if (!response.ok || body.status !== "ok") {
          throw new Error(body.message || "Forecast request failed.");
        }

        const result = body.data;

        if (
          result?.data_source !== "simulation" ||
          !Array.isArray(result?.forecast) ||
          !Number.isFinite(result?.input_weight_kg) ||
          Math.abs(result.input_weight_kg - manualWeightKg) > 0.000001 ||
          result.target_weight_kg !== target
        ) {
          throw new Error(
            "Forecast response does not match the selected input."
          );
        }

        if (!controller.signal.aborted) {
          setPrediction(result);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message || "Could not load the forecast.");
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadSimulation();

    return () => controller.abort();
  }, [target, refresh, manualWeightKg]);

  const chartData = useMemo(() => {
    if (!prediction) return [];

    const past = prediction.simulated_history || [];

    return [
      ...past.map((row, index) => ({
        date: row.date,
        historical: row.weight_kg,
        forecast: index === past.length - 1 ? row.weight_kg : null,
        target: prediction.target_weight_kg,
      })),
      ...prediction.forecast.map((row) => ({
        date: row.date,
        historical: null,
        forecast: row.weight_kg,
        target: prediction.target_weight_kg,
      })),
    ];
  }, [prediction]);

  function submitTarget(event) {
    event.preventDefault();

    const value = Number(targetInput);

    if (!Number.isFinite(value) || value <= 0) {
      setError("Enter a target weight greater than zero.");
      return;
    }

    setTarget(value);
    setRefresh((previous) => previous + 1);
  }

  const kg = (value) =>
    typeof value === "number" && Number.isFinite(value)
      ? `${value.toFixed(3)} kg`
      : "—";

  const finalRow = prediction?.forecast?.at(-1);

  const targetMessage = !prediction
    ? "—"
    : prediction.target_status === "already_reached"
      ? "Target already reached at starting weight"
      : prediction.estimated_days_to_target != null
        ? `${prediction.estimated_days_to_target} days from the forecast starting date`
        : `Not reached within ${prediction.forecast_horizon_days} days`;

  return (
    <section className="bl-panel space-y-5 p-5">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <Brain size={18} className="text-[#d4a017]" />

          <h2 className="text-sm font-semibold text-white">
            Hive Weight Forecast
          </h2>

          <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-xs text-amber-300">
            DEMO
          </span>
        </div>

        <p className="mt-2 text-xs text-zinc-400">
          Powered by the Chronos-Bolt Tiny pretrained forecasting model.
          Estimates use an assumed growth pattern for demonstration.
        </p>
      </div>

      <div className="rounded-xl border border-amber-500/20 bg-amber-500/10 p-4">
        <p className="text-xs text-zinc-400">
          Current hive weight
        </p>

        <p className="mt-2 text-lg font-semibold text-amber-200">
          {manualWeightKg !== null
            ? kg(manualWeightKg)
            : "Awaiting weight input"}
        </p>

        <p className="mt-1 text-xs text-zinc-400">
          {manualWeightKg !== null
            ? "Starting weight selected for the forecast."
            : "Provide a starting weight to generate the forecast."}
        </p>
      </div>

      <form
        onSubmit={submitTarget}
        className="flex flex-wrap items-end gap-3"
      >
        <label className="text-xs text-zinc-400">
          Target hive weight (kg)

          <input
            type="number"
            min="0.001"
            step="0.001"
            required
            disabled={loading}
            value={targetInput}
            onChange={(event) => setTargetInput(event.target.value)}
            className="mt-1 block w-48 rounded-lg border border-white/10 bg-black/30 px-3 py-2 text-sm text-white"
          />
        </label>

        <button
          type="submit"
          disabled={loading || manualWeightKg === null}
          className="rounded-lg bg-[#d4a017] px-4 py-2 text-sm font-semibold text-black disabled:opacity-50"
        >
          {loading ? "Generating forecast…" : "Generate / Refresh"}
        </button>
      </form>

      {error && (
        <p role="alert" className="text-sm text-rose-300">
          {error}
        </p>
      )}

      {loading && (
        <p className="text-sm text-zinc-400">
          Loading the model and forecast. The first request may take longer.
        </p>
      )}

      {prediction && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              [
                "Starting hive weight",
                kg(prediction.latest_simulated_weight_kg),
              ],
              [
                `Forecast after ${prediction.forecast_horizon_days} days`,
                kg(prediction.predicted_final_weight_kg),
              ],
              ["Target weight", kg(prediction.target_weight_kg)],
              ["Estimated time to target", targetMessage],
            ].map(([label, value]) => (
              <div
                key={label}
                className="rounded-xl border border-white/10 bg-white/[0.02] p-4"
              >
                <p className="text-xs text-zinc-500">
                  {label}
                </p>

                <p className="mt-2 text-sm font-medium text-white">
                  {value}
                </p>
              </div>
            ))}
          </div>

          <p className="text-xs text-zinc-400">
            Forecast starting date: {prediction.history_end_date}
          </p>

          {prediction.estimated_target_date && (
            <p className="text-sm text-zinc-300">
              Estimated target date: {prediction.estimated_target_date}
            </p>
          )}

          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <ReferenceDot
                  x={prediction.history_end_date}
                  y={prediction.latest_simulated_weight_kg}
                  r={7}
                  fill="#f59e0b"
                  stroke="#ffffff"
                  strokeWidth={2}
                  ifOverflow="extendDomain"
                  label={{
                    value: `Starting weight: ${kg(
                      prediction.latest_simulated_weight_kg
                    )}`,
                    position: "top",
                    fill: "#fbbf24",
                    fontSize: 12,
                  }}
                />

                <CartesianGrid stroke="rgba(255,255,255,0.06)" />

                <XAxis
                  dataKey="date"
                  tick={{ fill: "#71717a", fontSize: 10 }}
                  tickFormatter={(date) => date.slice(5)}
                  minTickGap={30}
                />

                <YAxis
                  domain={["auto", "auto"]}
                  tick={{ fill: "#71717a", fontSize: 10 }}
                />

                <Tooltip
                  formatter={(value, name) => [kg(value), name]}
                  contentStyle={{
                    background: "#18181b",
                    border: "1px solid rgba(255,255,255,0.1)",
                    borderRadius: 8,
                  }}
                />

                <Legend />

                <Line
                  dataKey="historical"
                  name="Example growth history (kg)"
                  stroke="#a78bfa"
                  dot={false}
                  strokeWidth={2}
                  connectNulls={false}
                />

                <Line
                  dataKey="forecast"
                  name="Median forecast (kg)"
                  stroke="#34d399"
                  strokeDasharray="6 4"
                  dot={false}
                  strokeWidth={2}
                  connectNulls={false}
                />

                <Line
                  dataKey="target"
                  name="Target weight (kg)"
                  stroke="#d4a017"
                  strokeDasharray="3 3"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div
            aria-live="polite"
            className="rounded-xl border border-amber-500/20 bg-amber-500/10 p-4"
          >
            <p className="text-sm font-semibold text-amber-200">
              {prediction.target_status === "already_reached"
                ? "Weight target already reached — inspect honey before harvesting."
                : prediction.estimated_days_to_target != null
                  ? `Estimated time to target: ${prediction.estimated_days_to_target} days from the forecast starting date.`
                  : `Target not reached within the next ${prediction.forecast_horizon_days} forecast days.`}
            </p>

            {prediction.estimated_target_date && (
              <p className="mt-2 text-sm text-zinc-300">
                Target date: {prediction.estimated_target_date}
              </p>
            )}

            <p className="mt-2 text-xs text-zinc-400">
              Demonstration forecast based on assumed growth.
              Reaching the weight target does not confirm honey
              maturity or harvest readiness.
            </p>
          </div>

          <div className="space-y-1 text-xs text-zinc-400">
            <p>
              Predicted trend: {prediction.weight_trend}
            </p>

            <p>
              Final-day 10th–90th percentile range:{" "}
              {kg(finalRow?.p10_kg)} to {kg(finalRow?.p90_kg)}
            </p>

            <p>
              Generated:{" "}
              {new Date(prediction.generated_at).toLocaleString()}
            </p>

            <p>
              This estimates time to a weight target, not honey
              maturity or harvest readiness. Accuracy on real hives
              has not been validated.
            </p>
          </div>
        </>
      )}
    </section>
  );
}


function WeightHistoryChart() {
  const { hardwareSensorHistory, weightDemo } = useBeeLive();

  const usingSetter = weightDemo != null;

  const chartData = useMemo(() => {
    const history = usingSetter
      ? weightDemo.history || []
      : hardwareSensorHistory || [];

    return history
      .map((row) => {
        const time = new Date(row.timestamp).getTime();

        const weight = usingSetter
          ? Number.isFinite(row.benchWeightGrams)
            ? row.benchWeightGrams / 1000
            : null
          : Number.isFinite(row.benchWeightGrams)
            ? row.benchWeightGrams / 1000
            : Number.isFinite(row.weight)
              ? row.weight
              : null;

        return { time, weight };
      })
      .filter(
        (row) =>
          Number.isFinite(row.time) &&
          Number.isFinite(row.weight)
      )
      .sort((a, b) => a.time - b.time);
  }, [hardwareSensorHistory, weightDemo, usingSetter]);

  return (
    <div className="bl-panel p-5">
      <h2 className="mb-4 text-sm font-semibold text-white">
        Hive weight history
      </h2>

      {chartData.length > 0 ? (
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" />

              <XAxis
                dataKey="time"
                type="number"
                domain={["dataMin", "dataMax"]}
                tick={{ fill: "#71717a", fontSize: 10 }}
                tickFormatter={(time) =>
                  new Date(time).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                    second: "2-digit",
                  })
                }
                minTickGap={35}
              />

              <YAxis
                domain={["auto", "auto"]}
                tick={{ fill: "#71717a", fontSize: 10 }}
                tickFormatter={(value) => value.toFixed(3)}
                width={65}
              />

              <Tooltip
                labelFormatter={(time) =>
                  new Date(time).toLocaleString()
                }
                formatter={(value) => [
                  `${Number(value).toFixed(3)} kg`,
                  "Hive weight",
                ]}
                contentStyle={{
                  background: "#18181b",
                  border: "1px solid rgba(255,255,255,0.1)",
                  borderRadius: 8,
                }}
              />

              <Legend />

              <Line
                dataKey="weight"
                name="Hive weight (kg)"
                stroke="#a78bfa"
                strokeWidth={2}
                dot={chartData.length === 1 ? { r: 4 } : false}
                activeDot={{ r: 4 }}
                connectNulls={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="text-sm text-zinc-500">
          Waiting for weight readings.
        </p>
      )}

      <p className="mt-3 text-xs text-zinc-500">
        {usingSetter
          ? "Source: entered reference weight with generated fluctuations."
          : "Source: load cell. Bench display values are used when available."}
      </p>
    </div>
  );
}


export default function Predictions() {
  const { hiveConfig, hardwareSensorHistory } = useBeeLive();
  const hiveId = hiveConfig?.id || "HV-001";

  const observedData = useMemo(() => {
    return (hardwareSensorHistory || [])
      .filter((row) => row != null)
      .map((row, index) => ({
        index: index + 1,
        weight: row.weight,
        innerTemperature: row.innerTemperature,
        outerTemperature: row.outerTemperature,
        innerHumidity: row.innerHumidity,
        outerHumidity: row.outerHumidity,
      }));
  }, [hardwareSensorHistory]);

  const hasWeight = observedData.some(
    (row) => Number.isFinite(row.weight)
  );

  const hasEnvironment = observedData.some((row) =>
    [
      row.innerTemperature,
      row.outerTemperature,
      row.innerHumidity,
      row.outerHumidity,
    ].some((value) => Number.isFinite(value))
  );

  const tooltipStyle = {

    background: "#18181b",
    border: "1px solid rgba(255,255,255,0.1)",
    borderRadius: 8,
  };

  return (
    <div className="bl-page space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
          ML Prediction Analysis


        </h1>

        <p className="mt-1 text-sm text-zinc-500">
          Hive {hiveId} · Hive weight forecast
        </p>
      </div>

      <SimulationForecast />

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <WeightHistoryChart />

        <div className="bl-panel p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">
            Environment (observed)
          </h2>

          {hasEnvironment ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={observedData}>
                  <CartesianGrid stroke="rgba(255,255,255,0.06)" />

                  <XAxis
                    dataKey="index"
                    tick={{ fill: "#71717a", fontSize: 10 }}
                  />

                  <YAxis
                    yAxisId="temperature"
                    tick={{ fill: "#71717a", fontSize: 10 }}
                    unit="°C"
                  />

                  <YAxis
                    yAxisId="humidity"
                    orientation="right"
                    domain={[0, 100]}
                    tick={{ fill: "#71717a", fontSize: 10 }}
                    unit="%"
                  />

                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />

                  <Line
                    yAxisId="temperature"
                    dataKey="innerTemperature"
                    name="Inside temperature (°C)"
                    stroke="#d4a017"
                    strokeWidth={1.5}
                    dot={false}
                    connectNulls={false}
                  />

                  <Line
                    yAxisId="temperature"
                    dataKey="outerTemperature"
                    name="Outside temperature (°C)"
                    stroke="#f97316"
                    strokeWidth={1.5}
                    dot={false}
                    connectNulls={false}
                  />

                  <Line
                    yAxisId="humidity"
                    dataKey="innerHumidity"
                    name="Inside humidity (%)"
                    stroke="#34d399"
                    strokeWidth={1.5}
                    dot={false}
                    connectNulls={false}
                  />

                  <Line
                    yAxisId="humidity"
                    dataKey="outerHumidity"
                    name="Outside humidity (%)"
                    stroke="#38bdf8"
                    strokeWidth={1.5}
                    dot={false}
                    connectNulls={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-sm text-zinc-500">
              No environmental measurements available yet.
            </p>
          )}

          <p className="mt-3 text-xs text-zinc-500">
            Inside and outside sensor measurements. Environmental
            readings are not inputs to the current weight forecast.
          </p>
        </div>
      </section>
    </div>
  );
}