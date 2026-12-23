//---------Final weight measurement edge processing of hx711 and it is used in main beelive project-----------------------------

#include <Arduino.h>
#include <HX711.h>
#include <math.h>
#include "WeightManager.h"
#include "pins.h"

namespace WeightEdge {

// BeeLive HX711 - standalone sensor-level edge processing.
// 20 kg load cell / HX711 on ESP32-S3 GPIO5 (DOUT), GPIO6 (SCK).
// The provisional factor MUST be calibrated before claiming accurate grams.
namespace cfg {
constexpr uint8_t DOUT = HX711_DOUT_PIN, SCK = HX711_SCK_PIN;
constexpr float COUNTS_PER_GRAM = 30.945f;
constexpr uint32_t SAMPLE_MS = 500, REPORT_MS = 2000;
constexpr uint32_t STALE_MS = 3000;
constexpr uint32_t STEP_EVENT_DEBOUNCE_MS = 4000; // suppress repeated notifications during one load transition
constexpr float EMA_ALPHA = 0.25f;
constexpr uint8_t MEDIAN_N = 5, SHORT_N = 10, LONG_N = 60;
constexpr float SHORT_RANGE_G = 20.0f, SHORT_TREND_G = 12.0f;
constexpr float DRIFT_30S_G = 15.0f;
constexpr float STEP_G = 100.0f;
constexpr float PHYSICAL_MAX_G = 25000.0f;
// These two options are exclusively for a verified EMPTY bench at startup.
// Set BOTH false for installation under a hive.
constexpr bool BENCH_EMPTY_DETECTION = true;
constexpr bool BENCH_REFERENCE_DISPLAY = true;
constexpr float EMPTY_BAND_G = 120.0f, PRESENT_G = 300.0f;
constexpr float PRESENTATION_SWING_G = 3.0f;
constexpr uint8_t STATE_CONFIRM = 10;
// Show comprehensive diagnostics during verification. Change to false
// for minimal weight/quality output after independent testing.
constexpr bool VERBOSE = false; // true: detailed algorithms; false: only the weight line
}

HX711 hx;

enum class LoadState : uint8_t { EMPTY, VERIFY_LOAD, LOADED, VERIFY_UNLOAD, UNKNOWN };
enum class Quality : uint8_t { SENSOR_ERROR, WARMUP, UNSETTLED, DRIFTING, WINDOW_STABLE };

struct Reading {
  float sensor_g = NAN, median_g = NAN, filtered_g = NAN;
  float short_range_g = NAN, short_trend_g = NAN, drift_30s_g = NAN;
  float bench_g = NAN, anchor_g = NAN;
  float last_qualified_g = NAN;
  uint32_t qualified_at = 0, last_valid_at = 0;
  bool valid = false, qualified = false, step = false;
  LoadState state = LoadState::EMPTY;
  Quality quality = Quality::WARMUP;
};
Reading data;

float medianBuf[cfg::MEDIAN_N] = {}, shortBuf[cfg::SHORT_N] = {}, longBuf[cfg::LONG_N] = {};
uint8_t medianN = 0, medianNext = 0, shortN = 0, shortNext = 0, longN = 0, longNext = 0;
float previousMedian = NAN;
float loadedReference = 0;
uint8_t stateCount = 0;
bool initialized = false;
bool hxPinsConfigured = false;
uint32_t lastInitAttemptMs = 0;
uint32_t lastErrorPrintMs = 0;
constexpr uint32_t INIT_RETRY_MS = 3000;
uint32_t lastSample = 0, lastReport = 0;
uint32_t lastStepEventAt = 0;
bool stepEventPreviouslyReported = false;
// Presentation gate only: does not change median/EMA, measurement state or event thresholds.
bool presentationTransition = false;
uint8_t presentationStableCount = 0;
void clearQualified() {
  data.qualified = false;
  data.last_qualified_g = NAN;
  data.qualified_at = 0;
}

const char* pendingEvent = nullptr;
void queueEvent(const char* eventName) { pendingEvent = eventName; }
void reportMetric(const char* label, float value, const char* suffix = " g") {
  Serial0.print(label);
  if (isfinite(value)) { Serial0.print(value, 2); Serial0.println(suffix); }
  else Serial0.println("NOT_READY");
}

void resetHistory() {
  medianN = medianNext = shortN = shortNext = longN = longNext = 0;
  previousMedian = NAN;
  data.median_g = data.filtered_g = NAN;
  data.short_range_g = data.short_trend_g = data.drift_30s_g = NAN;
  data.quality = Quality::WARMUP;
}
void resetWindows() {
  shortN = shortNext = longN = longNext = 0;
  data.short_range_g = data.short_trend_g = data.drift_30s_g = NAN;
}
float medianPush(float v) {
  medianBuf[medianNext] = v;
  medianNext = (medianNext + 1) % cfg::MEDIAN_N;
  if (medianN < cfg::MEDIAN_N) ++medianN;
  float tmp[cfg::MEDIAN_N];
  for (uint8_t i = 0; i < medianN; ++i) tmp[i] = medianBuf[i];
  for (uint8_t i = 1; i < medianN; ++i) {
    float x = tmp[i]; int j = i - 1;
    while (j >= 0 && tmp[j] > x) { tmp[j + 1] = tmp[j]; --j; }
    tmp[j + 1] = x;
  }
  return medianN % 2 ? tmp[medianN / 2] :
    0.5f * (tmp[medianN / 2 - 1] + tmp[medianN / 2]);
}
void pushWindows(float v) {
  shortBuf[shortNext] = v;
  shortNext = (shortNext + 1) % cfg::SHORT_N;
  if (shortN < cfg::SHORT_N) ++shortN;
  longBuf[longNext] = v;
  longNext = (longNext + 1) % cfg::LONG_N;
  if (longN < cfg::LONG_N) ++longN;
}
void assessQuality(uint32_t now) {
  data.short_range_g = data.short_trend_g = data.drift_30s_g = NAN;
  bool shortStable = false;
  if (shortN == cfg::SHORT_N) {
    float low = shortBuf[0], high = shortBuf[0];
    for (uint8_t i = 1; i < shortN; ++i) {
      low = fminf(low, shortBuf[i]); high = fmaxf(high, shortBuf[i]);
    }
    data.short_range_g = high - low;
    data.short_trend_g = shortBuf[(shortNext + cfg::SHORT_N - 1) % cfg::SHORT_N] - shortBuf[shortNext];
    shortStable = data.short_range_g <= cfg::SHORT_RANGE_G &&
                  fabsf(data.short_trend_g) <= cfg::SHORT_TREND_G;
  }
  if (longN < cfg::LONG_N) { data.quality = Quality::WARMUP; return; }
  float oldest = 0, newest = 0;
  for (uint8_t i = 0; i < 5; ++i) {
    oldest += longBuf[(longNext + i) % cfg::LONG_N];
    newest += longBuf[(longNext + cfg::LONG_N - 5 + i) % cfg::LONG_N];
  }
  data.drift_30s_g = (newest - oldest) / 5.0f;
  if (fabsf(data.drift_30s_g) > cfg::DRIFT_30S_G) data.quality = Quality::DRIFTING;
  else if (!shortStable) data.quality = Quality::UNSETTLED;
  else {
    data.quality = Quality::WINDOW_STABLE;
    data.last_qualified_g = data.filtered_g;
    data.qualified_at = now;
    data.qualified = true;
  }
}
void updateLoadState() {
  if (!cfg::BENCH_EMPTY_DETECTION || !isfinite(data.filtered_g)) {
    data.state = LoadState::UNKNOWN;
    return;
  }
  const float w = data.filtered_g;
  const bool nearZero = fabsf(data.median_g) <= cfg::EMPTY_BAND_G;
  switch (data.state) {
    case LoadState::EMPTY:
      if (w >= cfg::PRESENT_G) { data.state = LoadState::VERIFY_LOAD; stateCount = 0; clearQualified(); }
      break;
    case LoadState::VERIFY_LOAD:
      if (w < cfg::PRESENT_G) { data.state = LoadState::EMPTY; stateCount = 0; }
      else if (++stateCount >= cfg::STATE_CONFIRM) {
        data.state = LoadState::LOADED; loadedReference = w; stateCount = 0;
        queueEvent("LOAD CONFIRMED");
      }
      break;
    case LoadState::LOADED:
      loadedReference = fmaxf(loadedReference, w);
      if (nearZero && w < loadedReference - cfg::PRESENT_G) {
        data.state = LoadState::VERIFY_UNLOAD; stateCount = 0;
      }
      break;
    case LoadState::VERIFY_UNLOAD:
      if (!nearZero) { data.state = LoadState::LOADED; stateCount = 0; }
      else if (++stateCount >= cfg::STATE_CONFIRM) {
        data.state = LoadState::EMPTY; stateCount = 0; loadedReference = 0;
        clearQualified();
        presentationTransition = false; presentationStableCount = 0;
        data.anchor_g = data.bench_g = NAN;
        queueEvent("PLATFORM EMPTY CONFIRMED");
      }
      break;
    default: break;
  }
}
void updatePresentation() {
  if (!cfg::BENCH_REFERENCE_DISPLAY || !cfg::BENCH_EMPTY_DETECTION) {
    data.anchor_g = data.bench_g = NAN; return;
  }
  if (data.state == LoadState::EMPTY) {
    data.anchor_g = NAN; data.bench_g = 0; return;
  }
  if (data.state != LoadState::LOADED) {
    data.bench_g = NAN; return;
  }
  // Suppress provisional anchor during a detected major transition.
  // Once a full short window is settled, establish a fresh bench reference.
  if (presentationTransition) {
    const bool settled = shortN == cfg::SHORT_N &&
      isfinite(data.short_range_g) &&
      data.short_range_g <= cfg::SHORT_RANGE_G &&
      fabsf(data.short_trend_g) <= cfg::SHORT_TREND_G;
    if (settled) {
      if (++presentationStableCount >= 2) {
        data.anchor_g = data.filtered_g;
        presentationTransition = false;
        presentationStableCount = 0;
      }
    } else presentationStableCount = 0;
    if (presentationTransition) { data.bench_g = NAN; return; }
  }
  if (!isfinite(data.anchor_g)) data.anchor_g = data.filtered_g;
  float noise = constrain(data.sensor_g - data.median_g,
                          -cfg::PRESENTATION_SWING_G, cfg::PRESENTATION_SWING_G);
  data.bench_g = data.anchor_g + noise;
}
void sample(uint32_t now) {
  data.step = false;
  if (!initialized || !hx.is_ready()) {
    data.valid = false;
    data.quality = Quality::SENSOR_ERROR;
    if (now - lastErrorPrintMs >= 5000) {
      Serial0.println(!initialized
          ? "HX711: NOT INITIALIZED (retrying while bench is empty)"
          : "HX711: NOT READY (DOUT high / sample unavailable)");
      lastErrorPrintMs = now;
    }
    return;
  }
  float v = hx.get_units(1);
  if (!isfinite(v) || fabsf(v) > cfg::PHYSICAL_MAX_G) {
    data.valid = false; data.quality = Quality::SENSOR_ERROR; return;
  }
  if (!data.valid) resetHistory(); // discard stale filter history after outage
  data.valid = true;
  // Catch the very first abrupt sensor jump, before median/EMA can lag.
  // Presentation-only hold. Main measurement algorithms below are unchanged.
  if (isfinite(data.sensor_g) && fabsf(v - data.sensor_g) >= cfg::STEP_G) {
    presentationTransition = true;
    presentationStableCount = 0;
    data.bench_g = NAN;
  }
  data.sensor_g = v;
  data.last_valid_at = now;
  data.median_g = medianPush(v);
  if (medianN < cfg::MEDIAN_N) { data.quality = Quality::WARMUP; return; }
  if (isfinite(previousMedian) && fabsf(data.median_g - previousMedian) >= cfg::STEP_G) {
    data.step = true;
    presentationTransition = true;
    presentationStableCount = 0;
    data.bench_g = NAN;
    clearQualified();
    resetWindows();
    data.filtered_g = data.median_g; // respond promptly to real large steps
    // Preserve the tested immediate step response. Debounce only its event
    // notification so multiple median jumps produce a single event.
    if (!stepEventPreviouslyReported ||
        (now - lastStepEventAt) >= cfg::STEP_EVENT_DEBOUNCE_MS) {
      queueEvent("LARGE MEASURED STEP");
      lastStepEventAt = now;
      stepEventPreviouslyReported = true;
    }
  } else if (!isfinite(data.filtered_g)) data.filtered_g = data.median_g;
  else data.filtered_g += cfg::EMA_ALPHA * (data.median_g - data.filtered_g);
  previousMedian = data.median_g;
  pushWindows(data.median_g);
  assessQuality(now);
  updateLoadState();
  updatePresentation();
}
const char* qualityName(Quality q) {
  switch(q) {
    case Quality::SENSOR_ERROR: return "SENSOR_ERROR";
    case Quality::WARMUP: return "COLLECTING_HISTORY";
    case Quality::UNSETTLED: return "UNSETTLED";
    case Quality::DRIFTING: return "DRIFTING_UNRELIABLE";
    default: return "SHORT_AND_30S_WINDOW_STABLE_UNCALIBRATED";
  }
}
const char* stateName(LoadState s) {
  switch (s) {
    case LoadState::EMPTY: return "EMPTY";
    case LoadState::VERIFY_LOAD: return "VERIFYING_LOAD";
    case LoadState::LOADED: return "LOAD_MONITORING";
    case LoadState::VERIFY_UNLOAD: return "VERIFYING_UNLOAD";
    default: return "HIVE_MODE_NO_EMPTY_DETECTION";
  }
}
void report(uint32_t now) {
  if (cfg::VERBOSE) Serial0.println("\n========== BeeLive HX711 EDGE ==========");
  // Primary reading ALWAYS first; this is the presentation-only value.
  Serial0.print("HONEY WEIGHT (BENCH DISPLAY): ");
  const bool stale = !data.valid || (now - data.last_valid_at) > cfg::STALE_MS;
  if (stale) Serial0.println("UNAVAILABLE");
  else if (cfg::BENCH_EMPTY_DETECTION && data.state == LoadState::EMPTY)
    Serial0.println("0.00 g");
  else if (isfinite(data.bench_g)) {
    Serial0.print(data.bench_g, 2); Serial0.println(" g");
  } else Serial0.println("SETTLING / VERIFYING LOAD CHANGE");

  if (!cfg::VERBOSE) { pendingEvent = nullptr; return; }
  Serial0.println("---------- Algorithm Outputs ----------");
  Serial0.print("PLATFORM STATE: "); Serial0.println(stateName(data.state));
  Serial0.print("SENSOR HEALTH: ");
  Serial0.println(stale ? "ERROR / STALE" : "OK");
  reportMetric("1. HX711 SENSOR READING: ", stale ? NAN : data.sensor_g);
  reportMetric("2. MEDIAN-5 FILTER: ", stale ? NAN : data.median_g);
  reportMetric("3. EMA FILTERED WEIGHT: ", stale ? NAN : data.filtered_g);
  reportMetric("4. SHORT WINDOW RANGE (5s): ", stale ? NAN : data.short_range_g);
  reportMetric("5. SHORT WINDOW TREND (5s): ", stale ? NAN : data.short_trend_g);
  reportMetric("6. LONG WINDOW DRIFT (30s): ", stale ? NAN : data.drift_30s_g);
  Serial0.print("7. MEASUREMENT QUALITY: ");
  Serial0.println(stale ? "SENSOR_ERROR" : qualityName(data.quality));
  reportMetric("8. BENCH REFERENCE: ", stale ? NAN : data.anchor_g);
  Serial0.print("9. LAST QUALIFIED MEASUREMENT: ");
  if (data.qualified && isfinite(data.last_qualified_g)) {
    Serial0.print(data.last_qualified_g, 2);
    Serial0.print(" g (AGE: "); Serial0.print(now - data.qualified_at);
    Serial0.println(" ms)");
  } else Serial0.println("NOT_READY");
  Serial0.print("10. LOAD-STEP DETECTED THIS SAMPLE: ");
  Serial0.println(data.step ? "YES" : "NO");
  Serial0.print("11. DEBOUNCED EVENT: ");
  if (pendingEvent) {
    Serial0.println(pendingEvent);
    pendingEvent = nullptr;
  } else Serial0.println("NONE");
  Serial0.println("---------------------------------------");
  Serial0.println("NOTE: BENCH DISPLAY HIDES SENSOR DRIFT; NOT TRUE HONEY MASS");
  Serial0.println("=======================================");
}
// Initialization is intentionally retryable: unlike the standalone sketch,
// this integrated application also performs Wi-Fi and camera startup.
// Tare only when the bench platform is EMPTY. Never auto-retare after
// a previously successful initialization.
static void attemptInitialization(uint32_t now) {
  lastInitAttemptMs = now;
  if (!hxPinsConfigured) {
    hx.begin(cfg::DOUT, cfg::SCK);
    hx.set_scale(cfg::COUNTS_PER_GRAM);
    hxPinsConfigured = true;
  }
  if (!hx.wait_ready_timeout(1000)) {
    Serial0.println("HX711 INIT: NOT READY; will retry (keep platform EMPTY)");
    return;
  }
  Serial0.println("HX711 INIT: ready; taring EMPTY platform...");
  hx.tare(20);
  initialized = true;
  data.valid = false;
  resetHistory();
  lastSample = lastReport = millis();
  Serial0.println("HX711 INIT: TARE COMPLETE; measurement enabled");
}

void begin() {
  initialized = false;
  hxPinsConfigured = false;
  lastInitAttemptMs = millis() - INIT_RETRY_MS;
  lastSample = lastReport = millis();
  Serial0.println("HX711: starting, ensure EMPTY bench for tare");
  attemptInitialization(millis());
}

void tick(uint32_t now) {
  if (!initialized && (uint32_t)(now - lastInitAttemptMs) >= INIT_RETRY_MS) {
    attemptInitialization(now);
  }
  if ((uint32_t)(now - lastSample) >= cfg::SAMPLE_MS) {
    lastSample = now;
    sample(now);
  }
  if ((uint32_t)(now - lastReport) >= cfg::REPORT_MS) {
    lastReport = now;
    report(now);
  }
}

void getSnapshot(BeeLiveData &target, uint32_t now) {
  const bool usableReading = initialized && data.valid &&
      (uint32_t)(now - data.last_valid_at) <= cfg::STALE_MS;
  target.weightQualified = usableReading && data.qualified &&
      data.quality == Quality::WINDOW_STABLE;
  target.weightShortRangeGrams = usableReading ? data.short_range_g : NAN;
  target.weightDrift30sGrams = usableReading ? data.drift_30s_g : NAN;
  target.weightBenchDisplayGrams = usableReading ? data.bench_g : NAN;
  // Provisional factor/reference-locked display is NOT a calibrated hive mass.
  target.weightValid = false;
  target.weightGrams = NAN;
  target.weightKg = NAN;
  target.rawWeight = 0; // frozen algorithm did not retain HX711 raw counts
}

} // namespace WeightEdge
