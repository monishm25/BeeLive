import {
  Bell,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Shield,
} from "lucide-react";

import { useBeeLive } from "../context/BeeLiveContext";
import StatusBadge from "../components/StatusBadge";
import EmptyState from "../components/EmptyState";

function AlertItem({ alert, onAcknowledge }) {
  const isCritical = alert.type === "critical";
  const isActive = alert.status === "active";

  return (
    <div
      className={`rounded-xl border p-4 transition ${
        isActive
          ? isCritical
            ? "border-rose-500/20 bg-rose-500/[0.04]"
            : "border-amber-500/20 bg-amber-500/[0.04]"
          : "border-white/[0.05] bg-white/[0.015]"
      }`}
    >
      <div className="flex items-start gap-3">
        <div
          className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
            isCritical
              ? "bg-rose-500/15 text-rose-400"
              : "bg-amber-500/15 text-amber-400"
          }`}
        >
          {isCritical ? <AlertCircle size={16} /> : <AlertTriangle size={16} />}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold text-zinc-100">{alert.title}</h3>
            <span
              className={`rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider ${
                isCritical
                  ? "bg-rose-500/15 text-rose-400"
                  : "bg-amber-500/15 text-amber-400"
              }`}
            >
              {alert.type}
            </span>
            {!isActive && (
              <span className="rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider bg-zinc-500/15 text-zinc-400">
                Resolved
              </span>
            )}
          </div>
          <p className="mt-1 text-[13px] text-zinc-400">{alert.description}</p>
          <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-zinc-500">
            <span className="font-mono text-zinc-300">{alert.value}</span>
            <span>·</span>
            <span>{alert.category}</span>
            <span>·</span>
            <span>{alert.time}</span>
          </div>
          {isActive && onAcknowledge && (
            <button
              type="button"
              onClick={() => onAcknowledge(alert.id)}
              className="mt-3 flex items-center gap-1.5 text-[12px] font-medium text-[#d4a017] transition hover:text-[#e8b84a]"
            >
              <CheckCircle2 size={13} />
              Acknowledge & Resolve
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default function Alerts() {
  const {
    activeAlerts,
    alertHistory,
    activeCount,
    resolvedCount,
    totalCount,
    acknowledgeAlert,
    isSimulation,
    connectionStatus,
  } = useBeeLive();

  return (
    <div className="bl-page space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
            Alert Center
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            Threshold-based monitoring events from the alert engine
          </p>
        </div>
        <StatusBadge
          status={isSimulation ? "simulation" : connectionStatus}
          size="xs"
        />
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: "Active", value: activeCount, color: "text-rose-400" },
          { label: "Resolved", value: resolvedCount, color: "text-emerald-400" },
          { label: "Total Events", value: totalCount, color: "text-zinc-200" },
        ].map((s) => (
          <div key={s.label} className="bl-panel px-5 py-4 text-center">
            <p className={`text-2xl font-bold tabular-nums ${s.color}`}>
              {s.value}
            </p>
            <p className="mt-0.5 text-[11px] font-medium uppercase tracking-wider text-zinc-500">
              {s.label}
            </p>
          </div>
        ))}
      </div>

      {/* Active */}
      <section>
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <Bell size={15} className="text-zinc-400" />
          Active Alerts
        </h2>
        {activeAlerts.length === 0 ? (
          <div className="bl-panel">
            <EmptyState
              icon={Shield}
              title="All monitored conditions are within configured limits"
              description="No active alerts. The rule-based engine continues evaluating inner temperature, outer temperature, humidity, and weight thresholds."
            />
          </div>
        ) : (
          <div className="space-y-2">
            {activeAlerts.map((a) => (
              <AlertItem
                key={a.id}
                alert={a}
                onAcknowledge={acknowledgeAlert}
              />
            ))}
          </div>
        )}
      </section>

      {/* History */}
      <section>
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <CheckCircle2 size={15} className="text-zinc-400" />
          Resolved Alerts
        </h2>
        {alertHistory.length === 0 ? (
          <div className="bl-panel">
            <EmptyState
              icon={CheckCircle2}
              title="No resolved alerts yet"
              description="Acknowledged and auto-resolved events will appear here."
            />
          </div>
        ) : (
          <div className="space-y-2">
            {alertHistory.map((a) => (
              <AlertItem key={a.id} alert={a} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
