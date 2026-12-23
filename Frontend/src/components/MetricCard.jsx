export default function MetricCard({
  icon: Icon,
  label,
  value,
  unit,
  statusLabel,
  trend,
  accent = "amber",
}) {
  const accentMap = {
    amber: "text-[#d4a017] bg-[#d4a017]/10",
    cyan: "text-sky-400 bg-sky-400/10",
    emerald: "text-emerald-400 bg-emerald-400/10",
    sky: "text-sky-300 bg-sky-300/10",
    rose: "text-rose-400 bg-rose-400/10",
    violet: "text-violet-400 bg-violet-400/10",
  };

  return (
    <div className="bl-panel group min-w-0 p-5">
      <div className="flex items-start justify-between">
        <div
          className={`flex h-9 w-9 items-center justify-center rounded-lg ${
            accentMap[accent] || accentMap.amber
          }`}
        >
          {Icon && (
            <Icon size={18} strokeWidth={1.75} />
          )}
        </div>

        {statusLabel && (
          <span className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">
            {statusLabel}
          </span>
        )}
      </div>

      <div className="mt-4 min-w-0">
        <p className="bl-label">{label}</p>

        <div className="mt-1 flex items-baseline gap-1.5">
          <span className="bl-value text-2xl tracking-tight">
            {value ?? "—"}
          </span>

          {unit && (
            <span className="text-sm text-zinc-500">
              {unit}
            </span>
          )}
        </div>

        {trend && (
          <div
            className="mt-3 w-full min-w-0"
            style={{ height: 40 }}
          >
            {trend}
          </div>
        )}
      </div>
    </div>
  );
}