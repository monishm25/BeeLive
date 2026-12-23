// DISABLED for real-hardware mode. Not imported by BeeLiveContext.
// Kept only for reference; do not use as live data.
let temperature = 34.5;
let humidity = 67;
let weight = 42.8;
let battery = 81;


function randomChange(value, amount) {
  return value + (Math.random() - 0.5) * amount;
}


export function getDemoSensorData() {
  temperature = randomChange(temperature, 0.3);
  humidity = randomChange(humidity, 0.8);
  weight = randomChange(weight, 0.04);

  battery -= 0.002;


  temperature = Math.max(
    30,
    Math.min(38, temperature)
  );

  humidity = Math.max(
    50,
    Math.min(75, humidity)
  );

  weight = Math.max(
    40,
    Math.min(45, weight)
  );

  battery = Math.max(
    0,
    battery
  );


  return {
    temperature: Number(temperature.toFixed(1)),
    humidity: Number(humidity.toFixed(1)),
    weight: Number(weight.toFixed(2)),
    battery: Number(battery.toFixed(0)),
    timestamp: new Date(),
  };
}