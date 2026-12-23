import { useState } from "react";
import { useBeeLive } from "../context/BeeLiveContext";

export default function HiveWeightSetter() {
  const { weightDemo, applyWeightDemo, cancelWeightDemo } = useBeeLive();
  const [input, setInput] = useState(() => weightDemo?.base ?? "");
  const [error, setError] = useState("");
  function apply(event) {
    event.preventDefault();
    try { applyWeightDemo(input); setError(""); }
    catch (err) { setError(err.message); }
  }
  return (
    <section className="bl-panel p-5">
      <h2 className="text-sm font-semibold text-white">Hive Weight Setter</h2>
      <p className="mt-2 text-sm text-zinc-400">Expo demo backup. Generates readings within ±3 g of your input. Does not change hardware readings or saved telemetry.</p>
      <form onSubmit={apply} className="mt-4 flex flex-wrap items-end gap-3">
        <label className="text-sm text-zinc-400">Weight (g)
          <input type="number" min="0" max="25000" step="0.01" required value={input}
            onChange={event => setInput(event.target.value)}
            className="mt-1 block rounded-lg border border-white/10 bg-[#0f0f12] px-3 py-2 text-white" />
        </label>
        <button type="submit" className="rounded-lg bg-[#d4a017] px-4 py-2 text-sm text-black">Apply Changes</button>
        <button type="button" disabled={!weightDemo} onClick={() => { cancelWeightDemo(); setError(""); }}
          className="rounded-lg border border-white/15 px-4 py-2 text-sm text-zinc-200 disabled:opacity-40">Cancel Override</button>
      </form>
      {error && <p role="alert" className="mt-2 text-sm text-rose-400">{error}</p>}
      <p aria-live="polite" className="mt-3 text-xs text-amber-300">{weightDemo ? `Demo active: ${weightDemo.current.toFixed(2)} g · Base ${weightDemo.base} g` : "Hardware weight selected. Demo is off."}</p>
    </section>
  );
}
