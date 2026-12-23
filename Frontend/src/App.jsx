import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, NavLink, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  Hexagon,
  BarChart3,
  Camera,
  Bell,
  Settings,
  Brain,
  Menu,
  X,
  Activity,
} from "lucide-react";

import { BeeLiveProvider, useBeeLive } from "./context/BeeLiveContext";
import StatusBadge from "./components/StatusBadge";

import Dashboard from "./pages/Dashboard";
import Hives from "./pages/Hives";
import Analytics from "./pages/Analytics";
import CameraPage from "./pages/Camera";
import Alerts from "./pages/Alerts";
import SettingsPage from "./pages/Settings";
import Predictions from "./pages/Predictions";

const NAV_ITEMS = [
  { name: "Overview", path: "/", icon: LayoutDashboard },
  { name: "Hives", path: "/hives", icon: Hexagon },
  { name: "Analytics", path: "/analytics", icon: BarChart3 },
  { name: "Camera", path: "/camera", icon: Camera },
  { name: "Alerts", path: "/alerts", icon: Bell },
  { name: "ML Prediction Analysis", path: "/predictions", icon: Brain },
  { name: "Settings", path: "/settings", icon: Settings },
];

function Sidebar({ mobileOpen, onClose }) {
  const { activeCount, isSimulation, connectionStatus } = useBeeLive();
  const location = useLocation();

  useEffect(() => {
    onClose();
  }, [location.pathname]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-60 flex-col border-r border-white/[0.06] bg-[#0c0c0f] transition-transform duration-200 ease-out lg:static lg:z-auto lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand */}
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-white/[0.06] px-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#d4a017]/25 bg-[#d4a017]/10">
              <Hexagon size={16} className="text-[#d4a017]" strokeWidth={2} />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-white">
                BeeLive
              </p>
              <p className="text-[9px] font-medium uppercase tracking-[0.14em] text-zinc-500">
                Hive Intelligence
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition hover:bg-white/[0.06] hover:text-white lg:hidden"
            aria-label="Close menu"
          >
            <X size={18} />
          </button>
        </div>

        {/* Nav */}
        <nav className="flex-1 overflow-y-auto px-3 py-4">
          <ul className="space-y-0.5">
            {NAV_ITEMS.map((item) => (
              <li key={item.path}>
                <NavLink
                  to={item.path}
                  end={item.path === "/"}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors ${
                      isActive
                        ? "bg-white/[0.07] text-white"
                        : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
                    }`
                  }
                >
                  <item.icon size={17} strokeWidth={1.75} className="shrink-0" />
                  <span className="truncate">{item.name}</span>
                  {item.name === "Alerts" && activeCount > 0 && (
                    <span className="ml-auto flex h-5 min-w-[20px] items-center justify-center rounded-full bg-rose-500/20 px-1.5 text-[10px] font-semibold text-rose-400">
                      {activeCount}
                    </span>
                  )}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        {/* System mode footer */}
        <div className="shrink-0 border-t border-white/[0.06] p-3">
          <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2.5">
            <div className="flex items-center gap-2">
              <Activity size={13} className="text-zinc-500" />
              <span className="text-[11px] text-zinc-500">System Mode</span>
            </div>
            <div className="mt-1.5">
              <StatusBadge
                status={isSimulation ? "simulation" : connectionStatus}
                size="xs"
              />
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}

function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const onResize = () => {
      if (window.innerWidth >= 1024) setMobileOpen(false);
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  return (
    <div className="flex min-h-screen bg-[#09090b]">
      <Sidebar mobileOpen={mobileOpen} onClose={() => setMobileOpen(false)} />

      {/* Main column — fluid, takes remaining width */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile top bar */}
        <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b border-white/[0.06] bg-[#09090b]/95 px-4 backdrop-blur-xl lg:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/[0.08] text-zinc-400 transition hover:bg-white/[0.04] hover:text-white"
            aria-label="Open menu"
          >
            <Menu size={18} />
          </button>
          <div className="flex items-center gap-2">
            <Hexagon size={16} className="text-[#d4a017]" strokeWidth={2} />
            <span className="text-sm font-semibold text-white">BeeLive</span>
          </div>
        </header>

        {/* Page content — full remaining width, responsive padding */}
        <main className="min-w-0 flex-1 overflow-x-hidden px-4 py-5 sm:px-6 lg:px-8 lg:py-6 xl:px-10">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/hives" element={<Hives />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/camera" element={<CameraPage />} />
            <Route path="/alerts" element={<Alerts />} />
            <Route path="/predictions" element={<Predictions />} />
          <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <BeeLiveProvider>
        <AppShell />
      </BeeLiveProvider>
    </BrowserRouter>
  );
}
