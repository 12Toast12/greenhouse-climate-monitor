#include <Arduino.h>
#include <DHTesp.h>
#include <math.h>

constexpr uint8_t DHT_PIN = 15;
constexpr unsigned long SAMPLE_INTERVAL_MS = 2000;

DHTesp sensor;
unsigned long lastSampleMs = 0;

void setup() {
  Serial.begin(115200);
  sensor.setup(DHT_PIN, DHTesp::DHT22);
  Serial.println("time_ms,temperature_c,relative_humidity_pct,status");
}

void loop() {
  const unsigned long now = millis();
  if (now - lastSampleMs < SAMPLE_INTERVAL_MS) {
    delay(1);
    return;
  }
  lastSampleMs = now;

  const TempAndHumidity reading = sensor.getTempAndHumidity();
  if (sensor.getStatus() != DHTesp::ERROR_NONE ||
      !isfinite(reading.temperature) || !isfinite(reading.humidity)) {
    Serial.printf("%lu,,,sensor_error\n", now);
    return;
  }

  Serial.printf("%lu,%.1f,%.1f,ok\n", now,
                reading.temperature, reading.humidity);
}
