import { useEffect, useRef, useState } from "react";
import {
  Camera as CameraIcon, WifiOff, Maximize, Play, Square, Link2, AlertCircle,
} from "lucide-react";
import { useBeeLive } from "../context/BeeLiveContext";
import StatusBadge from "../components/StatusBadge";
import EmptyState from "../components/EmptyState";

export default function Camera() {
  const { devices, cameraConfig, configureCamera } = useBeeLive();
  const [streamUrl, setStreamUrl] = useState(
    () => localStorage.getItem("beelive-camera-stream-url") || ""
  );
  const [activeUrl, setActiveUrl] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [cameraError, setCameraError] = useState(false);
  const [message, setMessage] = useState("");
  const edited = useRef(false);
  const viewer = useRef(null);

  useEffect(() => {
    if (!edited.current && cameraConfig.stream_url) {
      setStreamUrl(cameraConfig.stream_url);
    }
  }, [cameraConfig.stream_url, cameraConfig.status_url]);

  useEffect(() => {
    const saved = localStorage.getItem("beelive-camera-stream-url");
    if (saved && !cameraConfig.stream_url) {
      configureCamera(saved).catch(() => {});
    }
  }, [configureCamera, cameraConfig.stream_url]);

  const status = devices.esp32Cam?.status || "unknown";

  // Start the browser viewer immediately, as in the original dashboard.
  // Metadata/config failures must never block a working MJPEG URL.
  function startStream() {
    const url = streamUrl.trim();
    try {
      const parsed = new URL(url);
      if (!["http:", "https:"].includes(parsed.protocol)) throw new Error();
    } catch {
      setMessage("Enter a complete http:// or https:// stream URL.");
      return;
    }
    setActiveUrl(url);
    setCameraError(false);
    setIsStreaming(true);
    setMessage("");
    localStorage.setItem("beelive-camera-stream-url", url);
    configureCamera(url).then((saved) => {
      edited.current = false;
      setStreamUrl(saved.stream_url);
      setMessage(saved.status === "connected" ? "" : saved.last_error || "");
    }).catch(() => {
      setMessage("Viewer started directly. To sync camera badges, restart the updated backend.");
    });
  }

  function stopStream() {
    setIsStreaming(false);
    setActiveUrl("");
    setCameraError(false);
  }

  return (
    <div className="bl-page space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white sm:text-2xl">Camera</h1>
          <p className="mt-1 text-sm text-zinc-500">On-demand video monitoring for ESP32-CAM</p>
        </div>
        <StatusBadge status={status} size="sm" />
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="bl-panel overflow-hidden lg:col-span-2">
          <div className="flex items-center justify-between border-b border-white/[0.05] px-5 py-3">
            <span className="flex items-center gap-2 text-sm text-zinc-200">
              <CameraIcon size={15} /> Stream Viewer
            </span>
            <span className="text-[11px] text-zinc-400">
              {isStreaming ? (cameraError ? "Stream error" : "Viewing requested") : "Stopped"}
            </span>
          </div>
          <div ref={viewer} className="relative flex aspect-video items-center justify-center bg-[#0a0a0c]">
            {isStreaming && activeUrl && !cameraError ? (
              <img src={activeUrl} alt="ESP32-CAM live stream"
                className="h-full w-full object-contain"
                onError={() => setCameraError(true)} />
            ) : (
              <EmptyState icon={cameraError ? AlertCircle : WifiOff}
                title={cameraError ? "Stream unavailable" : "Video monitoring stopped"}
                description={cameraError
                  ? "Check the stream URL and camera power, then Stop and reconnect."
                  : "Enter the stream URL and press Start Video Monitoring."} />
            )}
          </div>
          <div className="flex flex-wrap gap-2 border-t border-white/[0.05] px-5 py-3">
            {isStreaming ? (
              <button type="button" onClick={stopStream}
                className="flex items-center gap-2 rounded-lg border border-rose-500/30 px-4 py-2 text-sm text-rose-400">
                <Square size={15} /> Stop
              </button>
            ) : (
              <button type="button" onClick={startStream}
                disabled={!streamUrl.trim()}
                className="flex items-center gap-2 rounded-lg bg-[#d4a017] px-4 py-2 text-sm text-black disabled:opacity-40">
                <Play size={15} /> Start Video Monitoring
              </button>
            )}
            <button type="button" disabled={!isStreaming || cameraError}
              onClick={() => viewer.current?.requestFullscreen?.()}
              className="flex items-center gap-2 rounded-lg border border-white/10 px-4 py-2 text-sm text-zinc-300 disabled:opacity-40">
              <Maximize size={15} /> Fullscreen
            </button>
          </div>
        </div>
        <div className="space-y-4">
          <div className="bl-panel space-y-3 p-5">
            <label className="block text-sm font-semibold text-white" htmlFor="camera-url">Stream URL</label>
            <div className="relative">
              <Link2 size={14} className="absolute left-3 top-3.5 text-zinc-500" />
              <input id="camera-url" type="url" value={streamUrl}
                disabled={isStreaming}
                onChange={(event) => {
                  edited.current = true;
                  setStreamUrl(event.target.value);
                  // Derive the status address again when the stream host changes.
                }}
                placeholder="http://192.168.1.10/stream"
                className="w-full rounded-lg border border-white/10 bg-white/[0.03] py-2.5 pl-9 pr-3 text-sm text-zinc-200" />
            </div>
            {message && <p role="status" className="text-[12px] text-zinc-400">{message}</p>}
          </div>
          <div className="bl-panel space-y-3 p-5 text-sm">
            <h3 className="font-semibold text-white">Camera Information</h3>
            <div className="flex justify-between"><span className="text-zinc-500">Device</span><span>ESP32-CAM</span></div>
            <div className="flex justify-between"><span className="text-zinc-500">Status</span><StatusBadge status={status} size="xs" /></div>
            <div className="flex justify-between"><span className="text-zinc-500">Stream</span><span>{isStreaming ? (cameraError ? "Error" : "Requested") : "Stopped"}</span></div>
            {cameraConfig.last_error && <p className="text-[11px] text-amber-400">{cameraConfig.last_error}</p>}
          </div>
          <p className="rounded-xl border border-white/[0.06] p-4 text-[12px] text-zinc-500">
            The stream address is saved automatically when you start video.
            Camera connectivity is checked across all pages.
            Video starts only when you press Start Video Monitoring.
            Stop closes the viewer without marking the powered camera offline.
          </p>
        </div>
      </div>
    </div>
  );
}
