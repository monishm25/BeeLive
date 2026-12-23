import StatusBadge from "./StatusBadge";

export default function DeviceStatus({ device, compact = false }) {
  if (!device) return null;

  if (compact) {
    return (
      <div className="flex items-center justify-between gap-3 py-2">
        <span className="text-sm text-zinc-300">{device.name}</span>
        <StatusBadge status={device.status} size="xs" />
      </div>
    );
  }

  return (
    <div className="bl-panel flex items-center justify-between gap-4 p-4">
      <div>
        <p className="text-sm font-medium text-zinc-100">{device.name}</p>
        <p className="mt-0.5 text-[11px] text-zinc-500 capitalize">{device.type}</p>
      </div>
      <StatusBadge status={device.status} size="sm" />
    </div>
  );
}
