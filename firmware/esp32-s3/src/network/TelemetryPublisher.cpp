#include "TelemetryPublisher.h"
#include "telemetry_config.h"
#include <WiFi.h>
#include <HTTPClient.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>
#include <math.h>

namespace TelemetryPublisher {
static QueueHandle_t snapshots = nullptr;
static uint32_t lastQueued = 0;
static String number(float value, bool valid) {
  return valid && isfinite(value) ? String(value, 3) : String("null");
}
static String alertStates(const EnvironmentalData &sensor) {
  String result;
  result.reserve(240);
  result = "{\"highTemperatureActive\":";
  result += sensor.highTemperatureActive ? "true" : "false";
  result += ",\"criticalTemperatureActive\":";
  result += sensor.criticalTemperatureActive ? "true" : "false";
  result += ",\"highHumidityActive\":";
  result += sensor.highHumidityActive ? "true" : "false";
  result += ",\"criticalHumidityActive\":";
  result += sensor.criticalHumidityActive ? "true" : "false";
  result += ",\"rapidTemperatureRiseActive\":";
  result += sensor.rapidTemperatureRiseActive ? "true" : "false";
  result += ",\"rapidHumidityRiseActive\":";
  result += sensor.rapidHumidityRiseActive ? "true" : "false";
  result += "}";
  return result;
}
static void worker(void *) {
  BeeLiveData data;
  uint32_t lastReconnect = 0;
  for (;;) {
    if (xQueueReceive(snapshots, &data, pdMS_TO_TICKS(1000)) != pdTRUE) continue;
    if (WiFi.status() != WL_CONNECTED) {
      if ((uint32_t)(millis() - lastReconnect) >= 10000UL) {
        lastReconnect = millis();
        WiFi.reconnect();
      }
      continue;
    }
    // Send health/alert snapshots even when all measurements are unavailable.
    // Updated validation accepts these explicitly identified edge snapshots.
    String body;
    body.reserve(1600);
    body = "{\"device_id\":\"" BEELIVE_DEVICE_ID "\",\"hive_id\":\"" BEELIVE_HIVE_ID "\",\"source\":\"device\"";
    body += ",\"innerTemperature\":" + number(data.inside.temperatureC, data.inside.temperatureValid);
    body += ",\"outerTemperature\":" + number(data.outside.temperatureC, data.outside.temperatureValid);
    body += ",\"innerHumidity\":" + number(data.inside.humidityPercent, data.inside.humidityValid);
    body += ",\"outerHumidity\":" + number(data.outside.humidityPercent, data.outside.humidityValid);
    body += ",\"weight\":" + number(data.weightKg, data.weightValid);
    body += ",\"benchWeightGrams\":" + number(data.weightBenchDisplayGrams, true);
    body += ",\"weightCalibrated\":" + String(data.weightValid ? "true" : "false");
    body += ",\"insideUsable\":" + String(data.inside.sensorUsable ? "true" : "false");
    body += ",\"outsideUsable\":" + String(data.outside.sensorUsable ? "true" : "false");
    body += ",\"insideFault\":" + String(data.inside.sensorFault ? "true" : "false");
    body += ",\"outsideFault\":" + String(data.outside.sensorFault ? "true" : "false");
    body += ",\"environmentalAlertMode\":\"edge-v1\"";
    body += ",\"environmentalAlerts\":{\"inside\":";
    body += alertStates(data.inside);
    body += ",\"outside\":";
    body += alertStates(data.outside);
    body += "}";
    body += ",\"insideTempTrend60s\":" + number(data.inside.tempTrend60s, data.inside.sensorUsable);
    body += ",\"outsideTempTrend60s\":" + number(data.outside.tempTrend60s, data.outside.sensorUsable);
    body += ",\"insideHumidityTrend60s\":" + number(data.inside.humidityTrend60s, data.inside.sensorUsable);
    body += ",\"outsideHumidityTrend60s\":" + number(data.outside.humidityTrend60s, data.outside.sensorUsable);
    body += ",\"uptimeMs\":" + String(data.timestamp) + "}";
    // No timestamp: backend assigns UTC reception time, not device millis().
    WiFiClient client;
    HTTPClient http;
    http.setConnectTimeout(1500);
    http.setTimeout(1500);
    if (http.begin(client, BEELIVE_TELEMETRY_URL)) {
      http.addHeader("Content-Type", "application/json");
      int code = http.POST(body);
      Serial0.printf("TELEMETRY: HTTP %d%s\n", code, code == 201 ? " accepted" : " failed");
      http.end();
    } else Serial0.println("TELEMETRY: invalid backend URL");
  }
}
void begin() {
  snapshots = xQueueCreate(1, sizeof(BeeLiveData));
  if (!snapshots) {
    Serial0.println("TELEMETRY: queue allocation failed");
    return;
  }
  if (xTaskCreate(worker, "telemetry", 8192, nullptr, 1, nullptr) != pdPASS) {
    vQueueDelete(snapshots);
    snapshots = nullptr;
    Serial0.println("TELEMETRY: task creation failed");
  }
}
void tick(const BeeLiveData &data, uint32_t now) {
  if (!snapshots || (uint32_t)(now - lastQueued) < 5000UL) return;
  lastQueued = now;
  // Latest snapshot wins; outages do not create an unbounded backlog.
  xQueueOverwrite(snapshots, &data);
}
}
