/*
 * BeeLive ESP32 — real hardware telemetry
 *
 * Fields (any subset may be present; missing sensors are omitted, not invented):
 *   innerTemperature, outerTemperature, innerHumidity, outerHumidity, weight
 *   device_id, hive_id, source, timestamp
 *
 * Two independent DHT22 sensors + optional HX711 load cell.
 * MQTT topic: beelive/<device_id>/telemetry
 *
 * Set Wi-Fi / MQTT credentials before flashing. Do not commit secrets.
 * Confirm GPIO pins against your physical wiring — values below are examples only.
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include "HX711.h"
#include <time.h>

// ========== USER CONFIG ==========
const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* MQTT_HOST     = "192.168.1.10";
const uint16_t MQTT_PORT  = 1883;
const char* MQTT_USER     = "";
const char* MQTT_PASS     = "";
const char* DEVICE_ID     = "esp32-hive-01";
const char* HIVE_ID       = "HV-001";
const char* MQTT_TOPIC    = "beelive/esp32-hive-01/telemetry";

// Example pins — change to match your board
#define DHT_INNER_PIN  4
#define DHT_OUTER_PIN  15
#define DHT_TYPE       DHT22
#define HX711_DOUT     16
#define HX711_SCK      17

// Set true only after HX711 calibration (set_scale + tare)
const bool WEIGHT_ENABLED = false;
// const float HX711_SCALE = 1.0;  // replace after calibration

const unsigned long PUBLISH_INTERVAL_MS = 5000;

DHT dhtInner(DHT_INNER_PIN, DHT_TYPE);
DHT dhtOuter(DHT_OUTER_PIN, DHT_TYPE);
HX711 scale;
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    delay(400);
  }
}

void connectMqtt() {
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  while (!mqtt.connected()) {
    String clientId = String("beelive-") + DEVICE_ID;
    bool ok = strlen(MQTT_USER) > 0
      ? mqtt.connect(clientId.c_str(), MQTT_USER, MQTT_PASS)
      : mqtt.connect(clientId.c_str());
    if (!ok) delay(2000);
  }
}

void setupTime() {
  // Optional NTP for real timestamps (UTC)
  configTime(0, 0, "pool.ntp.org", "time.nist.gov");
}

String isoTimestamp() {
  time_t now = time(nullptr);
  if (now < 1600000000) {
    // Clock not synced yet — omit rather than invent
    return String("");
  }
  struct tm timeinfo;
  gmtime_r(&now, &timeinfo);
  char buf[32];
  strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%SZ", &timeinfo);
  return String(buf);
}

void setup() {
  Serial.begin(115200);
  dhtInner.begin();
  dhtOuter.begin();
  if (WEIGHT_ENABLED) {
    scale.begin(HX711_DOUT, HX711_SCK);
    // scale.set_scale(HX711_SCALE);
    // scale.tare();
  }
  connectWifi();
  setupTime();
  connectMqtt();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) connectWifi();
  if (!mqtt.connected()) connectMqtt();
  mqtt.loop();

  float innerT = dhtInner.readTemperature();
  float innerH = dhtInner.readHumidity();
  float outerT = dhtOuter.readTemperature();
  float outerH = dhtOuter.readHumidity();

  float weightKg = NAN;
  if (WEIGHT_ENABLED && scale.is_ready()) {
    weightKg = scale.get_units(8);
  }

  StaticJsonDocument<384> doc;
  doc["device_id"] = DEVICE_ID;
  doc["hive_id"] = HIVE_ID;
  doc["source"] = "device";

  String ts = isoTimestamp();
  if (ts.length() > 0) {
    doc["timestamp"] = ts;
  }

  // Only include valid readings — never invent values
  if (!isnan(innerT)) doc["innerTemperature"] = round(innerT * 10) / 10.0;
  if (!isnan(outerT)) doc["outerTemperature"] = round(outerT * 10) / 10.0;
  if (!isnan(innerH)) doc["innerHumidity"] = round(innerH * 10) / 10.0;
  if (!isnan(outerH)) doc["outerHumidity"] = round(outerH * 10) / 10.0;
  if (!isnan(weightKg)) doc["weight"] = round(weightKg * 100) / 100.0;

  if (isnan(innerT) && isnan(outerT) && isnan(innerH) && isnan(outerH) && isnan(weightKg)) {
    Serial.println("No valid sensor readings this cycle");
    delay(PUBLISH_INTERVAL_MS);
    return;
  }

  char buffer[384];
  size_t n = serializeJson(doc, buffer);
  mqtt.publish(MQTT_TOPIC, buffer, n);
  Serial.println(buffer);

  delay(PUBLISH_INTERVAL_MS);
}
