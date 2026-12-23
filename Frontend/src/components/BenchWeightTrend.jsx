import { Area, AreaChart, ResponsiveContainer, YAxis } from "recharts";
import { weightChartHistory, weightChartDomain } from "../utils/weightChart";

export default function BenchWeightTrend({ history, current }) {
  const points = weightChartHistory(history, current);
  if (points.filter((p) => Number.isFinite(p.benchWeightGrams)).length < 2) {
    return <p className="mt-2 text-[10px] text-zinc-500">Collecting weight trend…</p>;
  }
  return (
    <div className="mt-3 min-w-0" style={{ height: 40, width: "100%" }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={points} margin={{ top: 3, bottom: 3, left: 2, right: 2 }}>
          <defs>
            <linearGradient id="hives-bench-gradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#a78bfa" stopOpacity={0.25} />
              <stop offset="100%" stopColor="#a78bfa" stopOpacity={0} />
            </linearGradient>
          </defs>
          <YAxis hide domain={weightChartDomain(points)} />
          <Area type="monotone" dataKey="benchWeightGrams" stroke="#a78bfa"
            strokeWidth={2} fill="url(#hives-bench-gradient)"
            connectNulls isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
