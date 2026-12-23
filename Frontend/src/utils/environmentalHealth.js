// Mirrors the current demo thresholds in DHTManager.cpp.
// Update these values if you change the firmware thresholds.
export const FIRMWARE_PROFILE = {
  temperature: {
    clear: 28,
    warning: 29,
    critical: 33,
  },
  humidity: {
    clear: 77,
    warning: 80,
    critical: 90,
  },
};

function measurementScore(value, limits) {
  if (value <= limits.clear) {
    return 100;
  }

  if (value < limits.warning) {
    return (
      100 -
      20 *
        ((value - limits.clear) /
          (limits.warning - limits.clear))
    );
  }

  if (value < limits.critical) {
    return (
      80 -
      40 *
        ((value - limits.warning) /
          (limits.critical - limits.warning))
    );
  }

  return 40;
}

export function environmentalHealth(
  reading,
  { backendOnline = false, stale = true } = {}
) {
  const unavailable = (reason) => ({
    score: null,
    label: "Unavailable",
    reason,
    metrics: [],
  });

  if (!backendOnline) {
    return unavailable("Backend offline");
  }

  if (stale) {
    return unavailable("Waiting for fresh inside readings");
  }

  if (
    reading?.insideUsable !== true ||
    reading?.insideFault !== false
  ) {
    return unavailable("Inside DHT22 unavailable");
  }

  const temperature = reading.innerTemperature;
  const humidity = reading.innerHumidity;

  if (
    !Number.isFinite(temperature) ||
    !Number.isFinite(humidity) ||
    temperature < -40 ||
    temperature > 80 ||
    humidity < 0 ||
    humidity > 100
  ) {
    return unavailable(
      "Valid inside temperature and humidity are required"
    );
  }

  const flags = reading.environmentalAlerts?.inside;

  const requiredFlags = [
    "highTemperatureActive",
    "criticalTemperatureActive",
    "highHumidityActive",
    "criticalHumidityActive",
    "rapidTemperatureRiseActive",
    "rapidHumidityRiseActive",
  ];

  if (
    reading.environmentalAlertMode !== "edge-v1" ||
    !flags ||
    requiredFlags.some(
      (field) => typeof flags[field] !== "boolean"
    )
  ) {
    return unavailable("Waiting for firmware alert states");
  }

  const metrics = [
    {
      key: "temperature",
      name: "Inside Temperature",
      value: temperature,
      unit: "°C",
      warningActive: flags.highTemperatureActive,
      criticalActive: flags.criticalTemperatureActive,
      riseActive: flags.rapidTemperatureRiseActive,
    },
    {
      key: "humidity",
      name: "Inside Humidity",
      value: humidity,
      unit: "% RH",
      warningActive: flags.highHumidityActive,
      criticalActive: flags.criticalHumidityActive,
      riseActive: flags.rapidHumidityRiseActive,
    },
  ].map((metric) => {
    const limits = FIRMWARE_PROFILE[metric.key];

    let score = measurementScore(metric.value, limits);

    // Apply the strongest condition once.
    if (metric.warningActive || metric.riseActive) {
      score = Math.min(score, 60);
    }

    if (metric.criticalActive) {
      score = Math.min(score, 30);
    }

    const range =
      metric.value >= limits.critical
        ? "Critical range"
        : metric.value >= limits.warning
        ? "Warning range"
        : metric.value > limits.clear
        ? "Near warning"
        : "Within demo limits";

    const firmwareStates = [
      metric.criticalActive ? "Critical active" : null,
      metric.warningActive ? "Warning active" : null,
      metric.riseActive ? "Rapid-rise active" : null,
    ].filter(Boolean);

    return {
      ...metric,
      limits,
      score,
      range,
      firmware:
        firmwareStates.join(" · ") || "No confirmed alert",
    };
  });

  // Equal temperature/humidity weighting.
  let score = (metrics[0].score + metrics[1].score) / 2;

  const warningRange = metrics.some(
    (metric) => metric.value >= metric.limits.warning
  );

  const criticalRange = metrics.some(
    (metric) => metric.value >= metric.limits.critical
  );

const insideWarningActive = metrics.some(
  (metric) => metric.warningActive || metric.riseActive
);

const insideCriticalActive = metrics.some(
  (metric) => metric.criticalActive
);

// Outside alerts also affect the overall prototype score.
const outsideFlags = reading.environmentalAlerts?.outside;

const outsideAvailable =
  reading.outsideUsable === true &&
  reading.outsideFault === false;

const outsideWarningActive =
  outsideAvailable &&
  (
    outsideFlags?.highTemperatureActive === true ||
    outsideFlags?.highHumidityActive === true ||
    outsideFlags?.rapidTemperatureRiseActive === true ||
    outsideFlags?.rapidHumidityRiseActive === true
  );

const outsideCriticalActive =
  outsideAvailable &&
  (
    outsideFlags?.criticalTemperatureActive === true ||
    outsideFlags?.criticalHumidityActive === true
  );

const warningActive =
  insideWarningActive || outsideWarningActive;

const criticalActive =
  insideCriticalActive || outsideCriticalActive;

  // A normal measurement must not hide the other one's risk.
  if (warningRange) score = Math.min(score, 80);
  if (criticalRange) score = Math.min(score, 40);
  if (warningActive) score = Math.min(score, 60);
  if (criticalActive) score = Math.min(score, 30);

const label = criticalActive
  ? insideCriticalActive
    ? "Inside critical confirmed"
    : "Outside critical confirmed"
  : warningActive
  ? insideWarningActive
    ? "Inside warning confirmed"
    : "Outside warning confirmed"
  : criticalRange
  ? "Critical range"
  : warningRange
  ? "Warning range"
  : score < 100
  ? "Near warning"
  : "Within demo limits";

  return {
    score: Math.round(score),
    label,
    reason: "Prototype environmental score",
    metrics,
  };
}