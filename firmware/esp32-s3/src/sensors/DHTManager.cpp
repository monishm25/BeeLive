//----Alert Generation based on temp and humidity increase/decrease-----------------------
#include <Arduino.h>
#include <DHTesp.h>
#include <math.h>
#include "DHTManager.h"
#include "pins.h"

namespace DHTEdge {

// BeeLive DHT22 sensor-level edge processing (independent of HX711).
// Tested pin choices inherited from the existing BeeLive project.
constexpr uint8_t INSIDE_PIN = DHT22_INSIDE_PIN;
constexpr uint8_t OUTSIDE_PIN = DHT22_OUTSIDE_PIN;
constexpr uint32_t READ_PERIOD_MS = 2500; // DHT22: allow >2 s per reading
constexpr uint32_t STALE_AFTER_MS = 8000;
constexpr float EMA_ALPHA = 0.30f;
constexpr uint8_t MEDIAN_N = 3;
constexpr uint8_t HISTORY_N = 24; // ~60 s at 2.5-second intervals
constexpr uint8_t FAULT_AFTER = 3;
constexpr uint8_t RECOVER_AFTER = 2;
constexpr bool VERBOSE_DIAGNOSTICS = false;

// DEMO PROFILE ONLY: not validated safety limits for live beehives.
// Switch to calibrated deployment-specific values after real hive observations.
constexpr float HUMIDITY_WARN_ON = 80.0f;   // %RH
constexpr float HUMIDITY_WARN_OFF = 77.0f;  // hysteresis
constexpr float HUMIDITY_CRIT_ON = 90.0f;
constexpr float HUMIDITY_CRIT_OFF = 87.0f;
constexpr float TEMP_WARN_ON = 29.0f;       // degrees C
constexpr float TEMP_WARN_OFF = 28.50f;
constexpr float TEMP_CRIT_ON = 33.0f;
constexpr float TEMP_CRIT_OFF = 32.0f;
constexpr float HUMIDITY_RISE_ON = 8.0f;    // percentage points / ~60s
constexpr float HUMIDITY_RISE_OFF = 3.0f;
constexpr float TEMP_RISE_ON = 1.5f;        // degrees C / ~60s
constexpr float TEMP_RISE_OFF = 0.5f;
constexpr uint32_t ALERT_CONFIRM_MS = 15000; // sustained condition
constexpr uint32_t ALERT_CLEAR_MS = 10000;   // sustained recovery
constexpr bool PRINT_SENSOR_VALUES = true;

struct SensorState {
  DHTesp dht;
  const char* label;
  uint8_t pin;
  float tRaw = NAN, hRaw = NAN;
  float tMedian = NAN, hMedian = NAN;
  float tFiltered = NAN, hFiltered = NAN;
  float tLast[MEDIAN_N] = {0}, hLast[MEDIAN_N] = {0};
  uint8_t nMedian = 0, medianPos = 0;
  float tHistory[HISTORY_N] = {0}, hHistory[HISTORY_N] = {0};
  uint8_t nHistory = 0, histPos = 0;
  uint32_t lastGoodMs = 0;
  uint8_t consecutiveBad = 0, consecutiveGood = 0;
  bool everValid = false, fault = false, fresh = false;
};
SensorState inside;
SensorState outside;
uint32_t previousReadMs = 0;

float median3(const float* a, uint8_t count) {
  float s[MEDIAN_N];
  for (uint8_t i = 0; i < count; ++i) s[i] = a[i];
  for (uint8_t i = 0; i < count; ++i)
    for (uint8_t j = i + 1; j < count; ++j)
      if (s[j] < s[i]) { float v = s[i]; s[i] = s[j]; s[j] = v; }
  return s[count / 2];
}

bool validDHT(float t, float h) {
  return isfinite(t) && isfinite(h) && t >= -40.0f && t <= 80.0f && h >= 0.0f && h <= 100.0f;
}

void readSensor(SensorState &s, uint32_t now) {
  const TempAndHumidity x = s.dht.getTempAndHumidity();
  const bool ok = (s.dht.getStatus() == 0) && validDHT(x.temperature, x.humidity);
  if (!ok) {
    s.fresh = false;
    s.consecutiveGood = 0;
    if (s.consecutiveBad < 255) ++s.consecutiveBad;
    if (s.consecutiveBad >= FAULT_AFTER && !s.fault) {
      s.fault = true;
      // Sensor fault tracked internally; normal Serial output stays concise.
    }
    return;
  }
  s.tRaw = x.temperature;
  s.hRaw = x.humidity;
  s.lastGoodMs = now;
  s.everValid = true;
  s.fresh = true;
  s.consecutiveBad = 0;
  if (s.consecutiveGood < 255) ++s.consecutiveGood;

  s.tLast[s.medianPos] = s.tRaw;
  s.hLast[s.medianPos] = s.hRaw;
  s.medianPos = (s.medianPos + 1) % MEDIAN_N;
  if (s.nMedian < MEDIAN_N) ++s.nMedian;
  s.tMedian = median3(s.tLast, s.nMedian);
  s.hMedian = median3(s.hLast, s.nMedian);
  if (!isfinite(s.tFiltered)) {
    s.tFiltered = s.tMedian;
    s.hFiltered = s.hMedian;
  } else {
    s.tFiltered += EMA_ALPHA * (s.tMedian - s.tFiltered);
    s.hFiltered += EMA_ALPHA * (s.hMedian - s.hFiltered);
  }
  s.tHistory[s.histPos] = s.tFiltered;
  s.hHistory[s.histPos] = s.hFiltered;
  s.histPos = (s.histPos + 1) % HISTORY_N;
  if (s.nHistory < HISTORY_N) ++s.nHistory;
  if (s.fault && s.consecutiveGood >= RECOVER_AFTER) {
    s.fault = false;
    // Recovery tracked internally; normal Serial output stays concise.
  }
}

bool usable(const SensorState &s, uint32_t now) {
  return s.everValid && !s.fault && s.fresh && (uint32_t)(now - s.lastGoodMs) <= STALE_AFTER_MS;
}

void trend(const SensorState &s, float &deltaT, float &deltaH) {
  deltaT = NAN;
  deltaH = NAN;
  if (s.nHistory < HISTORY_N) return;
  // histPos points at the oldest sample when buffer is full.
  deltaT = s.tFiltered - s.tHistory[s.histPos];
  deltaH = s.hFiltered - s.hHistory[s.histPos];
}

void printSensor(const SensorState &s, uint32_t now) {
  if (!usable(s, now)) {
    Serial0.printf("%s: Temp- NOT_READY, Humidity- NOT_READY\n", s.label);
    return;
  }
  // Display the filtered measurements only; all edge processing still runs.
  Serial0.printf("%s: Temp- %.2f C, Humidity- %.2f %%\n",
                 s.label, s.tFiltered, s.hFiltered);
}


// Alert decisions are separate from sensor acquisition/filtering.
// A rule emits one ACTIVE event, then one CLEARED event; no repeats each sample.
struct AlertRule {
  const char* code;
  const char* severity;
  float onLimit, offLimit;
  bool active;
  bool pending;
  uint32_t pendingSinceMs;

  AlertRule(const char* ruleCode, const char* ruleSeverity,
            float activationLimit, float clearingLimit)
      : code(ruleCode), severity(ruleSeverity),
        onLimit(activationLimit), offLimit(clearingLimit),
        active(false), pending(false), pendingSinceMs(0) {}
};

struct EnvironmentalAlerts {
  AlertRule humidityWarn = {"HIGH_HUMIDITY", "WARNING", HUMIDITY_WARN_ON, HUMIDITY_WARN_OFF};
  AlertRule humidityCritical = {"VERY_HIGH_HUMIDITY", "CRITICAL", HUMIDITY_CRIT_ON, HUMIDITY_CRIT_OFF};
  AlertRule temperatureWarn = {"HIGH_TEMPERATURE", "WARNING", TEMP_WARN_ON, TEMP_WARN_OFF};
  AlertRule temperatureCritical = {"VERY_HIGH_TEMPERATURE", "CRITICAL", TEMP_CRIT_ON, TEMP_CRIT_OFF};
  AlertRule humidityRise = {"RAPID_HUMIDITY_RISE_60S", "WARNING", HUMIDITY_RISE_ON, HUMIDITY_RISE_OFF};
  AlertRule temperatureRise = {"RAPID_TEMPERATURE_RISE_60S", "WARNING", TEMP_RISE_ON, TEMP_RISE_OFF};
  bool previouslyUsable = false;
};

EnvironmentalAlerts insideAlerts, outsideAlerts;

void emitAlert(const SensorState &sensor, const AlertRule &rule,
               const char* transition, float value) {
  Serial0.printf("ALERT: %s | %s | %s | %s | value=%.2f\n",
                 sensor.label, rule.severity, rule.code, transition, value);
}

// Rule hysteresis + confirmation on BOTH activation and clearing.
void updateRule(const SensorState &sensor, AlertRule &rule,
                bool measurementAvailable, float value, uint32_t now) {
  if (!measurementAvailable || !isfinite(value)) {
    // Invalidate decisions during sensor failure, without falsely claiming recovery.
    if (rule.active) {
      rule.active = false;
      Serial0.printf("ALERT: %s | %s | %s | SUSPENDED_SENSOR_UNAVAILABLE\n",
                     sensor.label, rule.severity, rule.code);
    }
    rule.pending = false;
    return;
  }
  const bool thresholdMet = rule.active ? (value <= rule.offLimit)
                                         : (value >= rule.onLimit);
  if (!thresholdMet) {
    rule.pending = false;
    return;
  }
  if (!rule.pending) {
    rule.pending = true;
    rule.pendingSinceMs = now;
    return;
  }
  const uint32_t duration = rule.active ? ALERT_CLEAR_MS : ALERT_CONFIRM_MS;
  if ((uint32_t)(now - rule.pendingSinceMs) < duration) return;
  rule.active = !rule.active;
  rule.pending = false;
  emitAlert(sensor, rule, rule.active ? "ACTIVE" : "CLEARED", value);
}

void evaluateEnvironmentalAlerts(const SensorState &s, EnvironmentalAlerts &alerts,
                                 uint32_t now) {
  const bool ok = usable(s, now);
  if (alerts.previouslyUsable && !ok)
    Serial0.printf("EVENT: %s SENSOR_DATA_UNAVAILABLE (environmental alerts suspended)\n", s.label);
  else if (!alerts.previouslyUsable && ok && s.everValid)
    Serial0.printf("EVENT: %s SENSOR_DATA_AVAILABLE\n", s.label);
  alerts.previouslyUsable = ok;

  float deltaT, deltaH;
  trend(s, deltaT, deltaH);
  updateRule(s, alerts.humidityWarn, ok, s.hFiltered, now);
  updateRule(s, alerts.humidityCritical, ok, s.hFiltered, now);
  updateRule(s, alerts.temperatureWarn, ok, s.tFiltered, now);
  updateRule(s, alerts.temperatureCritical, ok, s.tFiltered, now);
  updateRule(s, alerts.humidityRise, ok && isfinite(deltaH), deltaH, now);
  updateRule(s, alerts.temperatureRise, ok && isfinite(deltaT), deltaT, now);
}

void begin() {
  inside.label = "INSIDE"; inside.pin = INSIDE_PIN;
  outside.label = "OUTSIDE"; outside.pin = OUTSIDE_PIN;
  inside.dht.setup(INSIDE_PIN, DHTesp::DHT22);
  outside.dht.setup(OUTSIDE_PIN, DHTesp::DHT22);
  // First read occurs after a full sample interval.
  previousReadMs = millis();
}

void tick(uint32_t now) {
  if ((uint32_t)(now - previousReadMs) < READ_PERIOD_MS) return;
  previousReadMs = now;
  readSensor(inside, now);
  readSensor(outside, now);
  if (PRINT_SENSOR_VALUES) {
    printSensor(inside, now);
    printSensor(outside, now);
  }
  evaluateEnvironmentalAlerts(inside, insideAlerts, now);
  evaluateEnvironmentalAlerts(outside, outsideAlerts, now);
}

static void copySensor(const SensorState &source,
                       const EnvironmentalAlerts &alerts,
                       EnvironmentalData &target, uint32_t now) {
  const bool ok = usable(source, now);
  target.sensorUsable = ok;
  target.sensorFault = source.fault;
  target.lastGoodMs = source.lastGoodMs;
  target.temperatureValid = ok;
  target.humidityValid = ok;
  target.temperatureC = ok ? source.tFiltered : NAN;
  target.humidityPercent = ok ? source.hFiltered : NAN;
  float deltaT = NAN, deltaH = NAN;
  if (ok) trend(source, deltaT, deltaH);
  target.tempTrend60s = deltaT;
  target.humidityTrend60s = deltaH;
  target.highTemperatureActive = ok && alerts.temperatureWarn.active;
  target.criticalTemperatureActive = ok && alerts.temperatureCritical.active;
  target.highHumidityActive = ok && alerts.humidityWarn.active;
  target.criticalHumidityActive = ok && alerts.humidityCritical.active;
  target.rapidTemperatureRiseActive = ok && alerts.temperatureRise.active;
  target.rapidHumidityRiseActive = ok && alerts.humidityRise.active;
}

void getSnapshot(EnvironmentalData &insideData,
                 EnvironmentalData &outsideData, uint32_t now) {
  copySensor(inside, insideAlerts, insideData, now);
  copySensor(outside, outsideAlerts, outsideData, now);
}

} // namespace DHTEdge
