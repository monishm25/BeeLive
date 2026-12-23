#pragma once

#include <Arduino.h>

// =====================================================
// BeeLive - ESP32-S3 Pin Configuration
// =====================================================

// HX711
constexpr uint8_t HX711_DOUT_PIN = 5;
constexpr uint8_t HX711_SCK_PIN  = 6;

// DHT22 - Inside Hive
constexpr uint8_t DHT22_INSIDE_PIN = 4;   // Temporary

// DHT22 - Outside Hive
constexpr uint8_t DHT22_OUTSIDE_PIN = 7;  // Temporary