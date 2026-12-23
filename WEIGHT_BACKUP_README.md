# BeeLive expo weight backup

## Install
1. Stop the frontend terminal using Ctrl+C.
2. Back up your existing Frontend/src folder.
3. Extract this ZIP into a temporary folder.
4. Copy this ZIP's entire Frontend/src folder contents into your working Frontend/src; replace matching files. Include the new components and utils files.
5. Keep your existing backend, .env, node_modules, virtual environment and firmware. No new dependencies, backend changes or firmware uploads are required.
6. Run `npm run dev` inside your working Frontend folder; open its local URL and refresh.

## Use
Open Settings → Hive Weight Setter. Enter grams (0–25000), then Apply Changes.
Overview weight card/graph, Analytics weight graph/statistics and Hives weight value use the demo weight. A global amber notice identifies simulated readings.
Every 2 seconds a random offset within ±3 g is generated. For 1000 g the range is 997.00–1003.00 g. At zero the lower end is clipped to zero.
Each Apply starts a fresh history with your entered value; after 2 seconds a second point appears. Up to 60 demo points are retained.
Click Cancel Override in Settings or the amber notice to immediately restore the latest hardware value and original hardware history. If hardware weight is unavailable, it shows unavailable.
Reloading clears the override. It is local to this browser tab, not persisted or shared with other tabs.

## Hardware separation
Hardware polling continues throughout. Actual values and history stay separate. The demo selects only the displayed bench weight; it never submits readings to the backend or firmware. Temperature/humidity histories, actual connectivity, calibration flags, calibrated weight, alerts, predictions and backend storage are unchanged. Random fluctuations are illustrative and do not measure bee movement.
The small Hives weight graph has been removed as previously requested. Overview and Analytics keep their graphs. Existing sensor thresholds remain available.

## Verification
Production Vite build passed with the existing large-bundle warning.
Validation, zero input, 10000 random samples and exact ±3 g boundaries passed.
Frozen hardware objects/history remained unchanged under override.
Actual React context hooks tested: apply, sampling, 60-point cap, concurrent hardware update, reapply, cancel returning to newer hardware value, zero base, unmount timer cleanup.
Backend file bytes match R2. Physical-board and browser visual testing were not available.
Optional utility tests: from Frontend run `node --test tests/demoWeight.test.mjs` (tests folder is included in this ZIP).
