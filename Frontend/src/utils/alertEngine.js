// src/utils/alertEngine.js — dual temp + dual humidity thresholds

const DEFAULT_THRESHOLDS = {
  innerTemperatureMin: 32,
  innerTemperatureMax: 36,
  outerTemperatureMin: 5,
  outerTemperatureMax: 45,
  innerHumidityMin: 55,
  innerHumidityMax: 72,
  outerHumidityMin: 30,
  outerHumidityMax: 90,
  weightChange: 1,
};

export function evaluateSensorAlerts(
  currentData,
  previousData = null,
  thresholds = DEFAULT_THRESHOLDS
) {
  const alerts = [];
  if (!currentData) return alerts;

  const {
    innerTemperature,
    outerTemperature,
    innerHumidity,
    outerHumidity,
    weight,
  } = currentData;

  const checkRange = (value, min, max, category, unit, label) => {
    if (typeof value !== "number") return;
    if (value > max) {
      alerts.push({
        type: "warning",
        category,
        title: `High ${label} Detected`,
        description: `${label} is above the configured safe range.`,
        value: `${value.toFixed(1)}${unit}`,
      });
    }
    if (value < min) {
      alerts.push({
        type: "warning",
        category,
        title: `Low ${label} Detected`,
        description: `${label} is below the configured safe range.`,
        value: `${value.toFixed(1)}${unit}`,
      });
    }
  };

  checkRange(
    innerTemperature,
    thresholds.innerTemperatureMin,
    thresholds.innerTemperatureMax,
    "Inner Temperature",
    "°C",
    "Inner Temperature"
  );
  checkRange(
    outerTemperature,
    thresholds.outerTemperatureMin,
    thresholds.outerTemperatureMax,
    "Outer Temperature",
    "°C",
    "Outer Temperature"
  );
  checkRange(
    innerHumidity,
    thresholds.innerHumidityMin,
    thresholds.innerHumidityMax,
    "Inner Humidity",
    "%",
    "Inner Humidity"
  );
  checkRange(
    outerHumidity,
    thresholds.outerHumidityMin,
    thresholds.outerHumidityMax,
    "Outer Humidity",
    "%",
    "Outer Humidity"
  );

  if (
    previousData &&
    typeof previousData.weight === "number" &&
    typeof weight === "number"
  ) {
    const diff = weight - previousData.weight;
    if (Math.abs(diff) >= thresholds.weightChange) {
      alerts.push({
        type: "critical",
        category: "Hive Weight",
        title: "Unusual Weight Change",
        description:
          "Hive weight changed significantly from the previous reading.",
        value: `${diff > 0 ? "+" : ""}${diff.toFixed(2)} kg`,
      });
    }
  }

  return alerts;
}

export { DEFAULT_THRESHOLDS };
