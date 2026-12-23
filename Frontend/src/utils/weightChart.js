// Focus on the latest load interval so earlier empty-platform readings
// do not flatten real +/- gram fluctuations. Never invent or alter values.
export function weightChartHistory(history, current) {
  const points = Array.isArray(history) ? history : [];
  if (!Number.isFinite(current) || current <= 0) return points;
  let start = 0;
  let previous = current;
  for (let index = points.length - 1; index >= 0; index -= 1) {
    const value = points[index]?.benchWeightGrams;
    if (!Number.isFinite(value)) continue;
    if (value <= 0 || Math.abs(previous - value) >= 100) {
      start = index + 1;
      break;
    }
    previous = value;
  }
  return points.slice(start);
}

export function weightChartDomain(points) {
  const values = points.map((point) => point.benchWeightGrams)
    .filter((value) => Number.isFinite(value));
  if (!values.length) return [0, 20];
  const low = Math.min(...values);
  const high = Math.max(...values);
  const middle = (low + high) / 2;
  const halfRange = Math.max(10, (high - low) * 0.65);
  return [middle - halfRange, middle + halfRange];
}
