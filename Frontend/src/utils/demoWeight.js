// Display-only demo helpers. Never submit these values as device telemetry.
export function parseDemoWeight(input) {
  if (String(input).trim() === "") throw new Error("Enter a weight in grams.");
  const grams = Number(input);
  if (!Number.isFinite(grams) || grams < 0 || grams > 25000)
    throw new Error("Enter a weight between 0 and 25000 g.");
  return grams;
}
export function nextDemoWeight(base, random = Math.random) {
  return Number(Math.max(0, base + random() * 6 - 3).toFixed(2));
}
export function selectWeightDisplay(live, history, demo) {
  if (!demo) return { sensorData: live, sensorHistory: history };
  // Overlay only bench weight; preserve the hardware's calibration and all other sensors.
  return {
    sensorData: { ...live, benchWeightGrams: demo.current },
    sensorHistory: demo.history.map(point => ({
      ...live, ...point, benchWeightGrams: point.benchWeightGrams,
    })),
  };
}
