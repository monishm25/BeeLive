import { useBeeLive } from "../context/BeeLiveContext";

export default function DataFreshness() {
  const { getDataFreshness, isSimulation, lastChecked } = useBeeLive();
  const freshness = getDataFreshness();

  return (
    <div className="flex items-center gap-2 text-[11px]">
      <span
        className={`bl-dot ${
          freshness.stale ? "bl-dot-disconnected" : isSimulation ? "bl-dot-simulation" : "bl-dot-connected"
        }`}
      />
      <span className={freshness.stale ? "text-zinc-500" : "text-zinc-400"}>
        {isSimulation ? "Simulated" : "Telemetry"} · {freshness.label}
      </span>
    </div>
  );
}
