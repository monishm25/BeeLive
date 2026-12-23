import { weightChartHistory, weightChartDomain } from "../utils/weightChart";
import {
  Thermometer,
  Droplets,
  Scale,
  Activity,
} from "lucide-react";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

import { useBeeLive } from "../context/BeeLiveContext";
import StatusBadge from "../components/StatusBadge";
import DataFreshness from "../components/DataFreshness";

function CustomTooltip({
  active,
  payload,
  label,
  unit,
  decimals,
}) {
  if (!active || !payload?.length) return null;

  const values = payload.filter((item) =>
    Number.isFinite(item.value)
  );

  if (!values.length) return null;

  return (
    <div className="rounded-lg border border-white/10 bg-[#141418] px-3 py-2 shadow-xl">
      <p className="mb-1 text-[10px] text-zinc-500">
        Reading #{label}
      </p>

      {values.map((item) => (
        <p
          key={item.dataKey}
          className="text-sm font-medium"
          style={{ color: item.color }}
        >
          {item.name}: {item.value.toFixed(decimals)} {unit}
        </p>
      ))}
    </div>
  );
}

function StatBlock({ label, value, unit }) {
  return (
    <div className="min-w-0 rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-2.5">
      <p className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">
        {label}
      </p>

      <p className="mt-0.5 break-words text-base font-semibold tabular-nums text-white">
        {value}

        {unit && value !== "—" && (
          <span className="ml-1 text-xs font-normal text-zinc-500">
            {unit}
          </span>
        )}
      </p>
    </div>
  );
}

function computeStats(history, currentReading, key, decimals) {
  const values = history
    .map((reading) => reading[key])
    .filter((value) => Number.isFinite(value));

  const current = Number.isFinite(currentReading?.[key])
    ? currentReading[key].toFixed(decimals)
    : "—";

  if (!values.length) {
    return {
      current,
      avg: "—",
      min: "—",
      max: "—",
    };
  }

  const average =
    values.reduce((sum, value) => sum + value, 0) /
    values.length;

  return {
    current,
    avg: average.toFixed(decimals),
    min: Math.min(...values).toFixed(decimals),
    max: Math.max(...values).toFixed(decimals),
  };
}

function ChartPanel({
  title,
  icon: Icon,
  color,
  dataKey,
  unit,
  history,
  currentReading,
  decimals = 1,
}) {
  const displayHistory = dataKey === "benchWeightGrams"
    ? weightChartHistory(history, currentReading?.benchWeightGrams)
    : history;
  const chartData = displayHistory.map((reading, index) => ({
    idx: index + 1,
    [dataKey]: Number.isFinite(reading[dataKey])
      ? reading[dataKey]
      : null,
  }));

  const validCount = chartData.filter((point) =>
    Number.isFinite(point[dataKey])
  ).length;

  const stats = computeStats(
    history,
    currentReading,
    dataKey,
    decimals
  );

  const isBenchWeight = dataKey === "benchWeightGrams";

  return (
    <div className="bl-panel min-w-0 p-5">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <div
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg"
            style={{
              backgroundColor: `${color}15`,
              color,
            }}
          >
            <Icon size={15} />
          </div>

          <h3 className="text-sm font-semibold text-white">
            {title}
          </h3>
        </div>

        <span className="text-[11px] text-zinc-500">
          Recent Readings
        </span>
      </div>

      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <StatBlock
          label="Current"
          value={stats.current}
          unit={unit}
        />
        <StatBlock
          label="Avg"
          value={stats.avg}
          unit={unit}
        />
        <StatBlock
          label="Min"
          value={stats.min}
          unit={unit}
        />
        <StatBlock
          label="Max"
          value={stats.max}
          unit={unit}
        />
      </div>

      <div
        className="w-full min-w-0"
        style={{ height: 200 }}
      >
        {validCount < 2 ? (
          <div className="flex h-full items-center justify-center text-sm text-zinc-500">
            Collecting graph readings…
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={chartData}
              margin={{
                top: 10,
                right: 12,
                bottom: 0,
                left: 0,
              }}
            >
              <defs>
                <linearGradient
                  id={`analytics-${dataKey}`}
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="0%"
                    stopColor={color}
                    stopOpacity={0.25}
                  />
                  <stop
                    offset="100%"
                    stopColor={color}
                    stopOpacity={0}
                  />
                </linearGradient>
              </defs>

              <CartesianGrid
                stroke="rgba(255,255,255,0.04)"
                vertical={false}
              />

              <XAxis
                dataKey="idx"
                tick={{
                  fill: "#71717a",
                  fontSize: 10,
                }}
                axisLine={false}
                tickLine={false}
                minTickGap={12}
              />

              <YAxis
                domain={isBenchWeight
                  ? weightChartDomain(displayHistory)
                  : [(minimum) => minimum - 1, (maximum) => maximum + 1]}
                tick={{
                  fill: "#71717a",
                  fontSize: 10,
                }}
                tickFormatter={(value) =>
                  Number(value).toFixed(
                    isBenchWeight ? 0 : 1
                  )
                }
                axisLine={false}
                tickLine={false}
                width={55}
              />

              <Tooltip
                content={
                  <CustomTooltip
                    unit={unit}
                    decimals={decimals}
                  />
                }
              />

              <Area
                type="monotone"
                dataKey={dataKey}
                name={title}
                stroke={color}
                strokeWidth={2}
                fill={`url(#analytics-${dataKey})`}
                connectNulls={isBenchWeight}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>

      {isBenchWeight && (
        <p className="mt-3 text-[11px] leading-relaxed text-zinc-500">
          Prototype bench display in grams. The line connects
          across unavailable readings. A loaded graph focuses on the
          latest load interval; statistics use the full displayed history window.
        </p>
      )}
    </div>
  );
}

export default function Analytics() {
  const {
    sensorHistory,
    weightHistory,
    sensorData,
    devices,
    isSimulation,
    backendOnline,
    getDataFreshness,
  } = useBeeLive();

  const history = Array.isArray(sensorHistory)
    ? sensorHistory
    : [];

  const freshness = getDataFreshness();

  const controllerStatus =
    devices.esp32?.status || "disconnected";

  const metrics = [
    {
      title: "Inner Temperature",
      icon: Thermometer,
      color: "#d4a017",
      dataKey: "innerTemperature",
      unit: "°C",
      decimals: 1,
    },
    {
      title: "Outer Temperature",
      icon: Thermometer,
      color: "#f97316",
      dataKey: "outerTemperature",
      unit: "°C",
      decimals: 1,
    },
    {
      title: "Inner Humidity",
      icon: Droplets,
      color: "#34d399",
      dataKey: "innerHumidity",
      unit: "%",
      decimals: 1,
    },
    {
      title: "Outer Humidity",
      icon: Droplets,
      color: "#38bdf8",
      dataKey: "outerHumidity",
      unit: "%",
      decimals: 1,
    },
    {
      title: "Bench Weight",
      icon: Scale,
      color: "#a78bfa",
      dataKey: "benchWeightGrams",
      unit: "g",
      decimals: 2,
    },
  ];

  return (
    <div className="bl-page space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
            Analytics
          </h1>

          <p className="mt-1 text-sm text-zinc-500">
            Recent sensor readings and weight trends
          </p>
        </div>

        <div className="flex items-center gap-3">
          <StatusBadge
            status={
              isSimulation
                ? "simulation"
                : backendOnline
                ? controllerStatus
                : "disconnected"
            }
            size="xs"
          />

          <DataFreshness />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-white/[0.06] bg-[#0f0f12] px-5 py-3 text-[12px] text-zinc-400">
        <span className="flex items-center gap-1.5">
          <Activity size={13} />
          Data Source:{" "}
          <strong className="text-zinc-200">
            {isSimulation
              ? "Simulation"
              : "Device Telemetry"}
          </strong>
        </span>

        <span>
          Readings:{" "}
          <strong className="text-zinc-200">
            {history.length}
          </strong>
        </span>

        <span>
          Freshness:{" "}
          <strong className="text-zinc-200">
            {freshness.label}
          </strong>
        </span>

        <span className="text-zinc-500">
          Statistics cover the displayed history window.
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {metrics.map((metric) => (
          <ChartPanel
            key={metric.dataKey}
            {...metric}
            history={metric.dataKey === "benchWeightGrams" ? weightHistory : history}
            currentReading={sensorData}
          />
        ))}
      </div>
    </div>
  );
}