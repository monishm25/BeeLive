# BeeLive dashboard fixes — Revision 2, 27 October 2026

## Requested changes
1. Camera uses only a Stream URL field. No Status URL field or Save & Check button.
2. Start Video Monitoring opens the browser's stream immediately, like the original dashboard.
   A failed backend save/status request no longer prevents the viewer from starting.
3. The URL is saved automatically on Start. The backend derives /api/status from the camera host.
   All camera indicators use that shared backend status. No extra video starts automatically.
4. Hives includes bench weight in grams and a weight sparkline.
5. Overview/Hives/Analytics weight charts focus on the latest loaded interval and use a minimum
   20 g vertical span so real small fluctuations remain visible without excessive magnification.
   Earlier empty-platform samples do not flatten the loaded graph. Values are never fabricated.
   Connecting lines across unavailable readings are visual interpolation only.
6. The row name is MQTT Broker again in every section. Status is actual MQTT status:
   Disabled when MQTT_ENABLED=false, Connected only when the backend really connects to a broker.
   USB power and Wi-Fi connection are not MQTT connections. Your S3 currently sends HTTP.
7. Existing no-Snapshot behavior retained. Video controls are Start Video Monitoring, Stop, Fullscreen.
8. No firmware or database credentials changed.

## Apply to YOUR EXISTING PROJECT
1. Stop backend and frontend with Ctrl+C. Back up your existing BeeLive-2.0-FINAL folder.
2. Extract this ZIP.
3. Merge the extracted Frontend/src into YOUR existing Frontend/src. Replace included files.
   Do not create a nested src/src folder.
4. Replace YOUR backend/app.py with the extracted backend/app.py.
5. Copy the extracted backend/services/camera_status.py into YOUR backend/services.
   The backend update is required for saving camera addresses and synchronizing badges.
6. Keep YOUR existing .env, .venv, node_modules, instance folder, MongoDB setup and tested firmware.
   Do not replace your PlatformIO firmware with the dashboard's basic sample firmware.
7. Start backend from YOUR backend folder:
   .venvScriptspython.exe app.py
8. Open http://127.0.0.1:5000/api/health and confirm:
   "dashboard_revision": "2026-10-27-r2"
   If missing, you are running an older app.py or a different project folder.
9. Start frontend from YOUR Frontend folder:
   npm run dev
10. Open the EXACT URL printed by Vite and hard-refresh with Ctrl+F5.
No new dependencies are required when merging into your existing installed project.

## Camera
- Power the camera, connect it and the laptop to the same Wi-Fi.
- Open the camera's actual working /stream URL in a browser first.
- In Camera, paste that full URL (e.g. http://192.168.1.10/stream only if that is its current IP).
- Press Start Video Monitoring. The video request starts immediately.
- Saving the address and refreshing the shared connectivity indicators happens in the background.
- Wait normally 5–10 seconds for the other pages to show the updated camera status.
- Stop closes the viewer but does not mark a powered, reachable camera offline.
- If the IP changes, enter the new URL and press Start again.
- Check http://127.0.0.1:5000/api/camera/config for the saved stream/status URLs and last_error.
- USB alone cannot be detected as a camera connection by this Wi-Fi application.
- Firmware must provide a reachable /api/status returning {"status":"online"} for verified badges.
- For a stream on port 81, the backend derives status on default HTTP port 80.
- If using custom ports, CAMERA_STATUS_URL in .env is an initial advanced default; a saved camera
  configuration takes precedence. The UI intentionally has no optional status URL field.

## Weight visualization
- Place a load only after the firmware's empty-platform startup tare.
- During settling, unavailable weights stay null; the curve may connect across that gap.
- After two valid readings in the new load interval, the focused sparkline appears.
- A flat line means identical reported values. Small real variations make the line rise/fall.
- Empty platform remains 0.00 g. No artificial fluctuations are added.
- Bench values remain separate from calibrated hive weight and ML harvest predictions.

## MQTT
- The existing S3 telemetry publisher uses HTTP POST, not MQTT.
- With MQTT_ENABLED=false, the MQTT Broker indicator correctly says Disabled.
- To show a real MQTT broker connection, configure a running MQTT broker in backend/.env,
  enable MQTT, and restart Flask. Actual USB attachment cannot substitute for that handshake.
- ESP32-S3, Wi-Fi and sensor indicators still follow fresh S3 readings.
- Your screenshot showed 48-second-old telemetry. Keep the S3 sending new HTTP 201 packets;
  old readings correctly become Stale and then Not Connected.

## Checks completed
- Production frontend build passed.
- Six backend regression tests passed with a local fake camera.
- Weight chart tests passed for real fluctuations, zero/load transitions and a second load step.
- Physical camera streaming and LAN status need verification on your own laptop.
- Browser visual checks could not run here because the browser runtime download failed.

The archive contains source code only, without .env credentials, databases, .venv or node_modules.
