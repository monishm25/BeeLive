import { DEVICE_STATUS } from "../context/BeeLiveContext";

const STATUS_CONFIG = {
  disabled: {
    label: "Disabled", dotClass: "bl-dot-disconnected",
    textClass: "text-zinc-500", bgClass: "bg-zinc-500/10 border-zinc-500/20",
  },
  unknown: {
    label: "Not Verified", dotClass: "bl-dot-disconnected",
    textClass: "text-zinc-400", bgClass: "bg-zinc-500/10 border-zinc-500/20",
  },
  [DEVICE_STATUS.DISCONNECTED]: {
    label: "Not Connected",
    dotClass: "bl-dot-disconnected",
    textClass: "text-zinc-400",
    bgClass: "bg-zinc-500/10 border-zinc-500/20",
  },
  [DEVICE_STATUS.CONNECTING]: {
    label: "Connecting",
    dotClass: "bl-dot-connecting",
    textClass: "text-amber-400",
    bgClass: "bg-amber-500/10 border-amber-500/20",
  },
  [DEVICE_STATUS.CONNECTED]: {
    label: "Connected",
    dotClass: "bl-dot-connected",
    textClass: "text-emerald-400",
    bgClass: "bg-emerald-500/10 border-emerald-500/20",
  },
  [DEVICE_STATUS.ERROR]: {
    label: "Connection Error",
    dotClass: "bl-dot-error",
    textClass: "text-rose-400",
    bgClass: "bg-rose-500/10 border-rose-500/20",
  },
  [DEVICE_STATUS.SIMULATION]: {
    label: "Simulation",
    dotClass: "bl-dot-simulation",
    textClass: "text-violet-400",
    bgClass: "bg-violet-500/10 border-violet-500/20",
  },
  [DEVICE_STATUS.STALE]: {
    label: "Stale",
    dotClass: "bl-dot-stale",
    textClass: "text-orange-400",
    bgClass: "bg-orange-500/10 border-orange-500/20",
  },
};

export default function StatusBadge({ status, size = "sm", showDot = true }) {
  const config = STATUS_CONFIG[status] || STATUS_CONFIG[DEVICE_STATUS.DISCONNECTED];
  const sizeClasses =
    size === "xs"
      ? "px-2 py-0.5 text-[9px] gap-1.5"
      : size === "md"
      ? "px-3 py-1.5 text-[11px] gap-2"
      : "px-2.5 py-1 text-[10px] gap-1.5";

  return (
    <span
      className={`inline-flex items-center rounded-full border font-semibold uppercase tracking-wider ${sizeClasses} ${config.bgClass} ${config.textClass}`}
    >
      {showDot && <span className={`bl-dot ${config.dotClass}`} />}
      {config.label}
    </span>
  );
}

export function StatusDot({ status }) {
  const config = STATUS_CONFIG[status] || STATUS_CONFIG[DEVICE_STATUS.DISCONNECTED];
  return <span className={`bl-dot ${config.dotClass}`} title={config.label} />;
}
