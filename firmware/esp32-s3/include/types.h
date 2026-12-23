#pragma once
#include <Arduino.h>
#include <math.h>

struct EnvironmentalData {
  float temperatureC = NAN;
  float humidityPercent = NAN;
  bool temperatureValid = false;
  bool humidityValid = false;
  float tempTrend60s = NAN;
  float humidityTrend60s = NAN;
  bool sensorFault = false;
  bool sensorUsable = false;
  bool highTemperatureActive = false;
  bool criticalTemperatureActive = false;
  bool highHumidityActive = false;
  bool criticalHumidityActive = false;
  bool rapidTemperatureRiseActive = false;
  bool rapidHumidityRiseActive = false;
  uint32_t lastGoodMs = 0;
};

struct BeeLiveData {
  EnvironmentalData inside;
  EnvironmentalData outside;
  long rawWeight = 0; // Not provided by frozen standalone HX711 Reading
  float weightGrams = NAN;
  float weightKg = NAN;
  bool weightValid = false; // Must remain false until actual calibration
  bool weightQualified = false; // Algorithmic window stability, not accuracy
  float weightShortRangeGrams = NAN;
  float weightDrift30sGrams = NAN;
  float weightBenchDisplayGrams = NAN; // DISPLAY ONLY; not honey mass
  uint32_t timestamp = 0;
};
