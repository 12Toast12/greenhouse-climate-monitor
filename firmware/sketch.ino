#include <Arduino.h>
#include <DHTesp.h>
#include <esp_sleep.h>
#include <math.h>
#include "model.h"

constexpr uint8_t DHT_PIN = 21;
constexpr unsigned long SAMPLE_INTERVAL_MS = 2000;
constexpr bool USE_LIGHT_SLEEP = true;

DHTesp sensor;
bool modelReady = false;

void sleepUntilNextSample(unsigned long cycleStartMs) {
  Serial.flush();
  while (true) {
    const unsigned long elapsed = millis() - cycleStartMs;
    if (elapsed >= SAMPLE_INTERVAL_MS) return;
    const unsigned long remaining = SAMPLE_INTERVAL_MS - elapsed;
    // The diagnostic mode changes only how the interval is spent.
    if (!USE_LIGHT_SLEEP || remaining < 5) {
      delay(remaining);
      continue;
    }
    esp_err_t result = esp_sleep_enable_timer_wakeup(static_cast<uint64_t>(remaining) * 1000ULL);
    if (result == ESP_OK) {
      result = esp_light_sleep_start();
      // Re-arm the DHT input and allow a short idle period after wakeup.
      pinMode(DHT_PIN, INPUT_PULLUP);
      delayMicroseconds(5000);
    }
    if (result != ESP_OK || esp_sleep_get_wakeup_cause() != ESP_SLEEP_WAKEUP_TIMER) {
      Serial.printf("# sleep_error,%d\n", static_cast<int>(result));
      delay(remaining);  // Keep the sensor interval even if sleep is unavailable.
    }
  }
}

void setup() {
  Serial.begin(115200);
  sensor.setup(DHT_PIN, DHTesp::DHT22);
  modelReady = greenhouse::selfTest();
  Serial.printf("# model_self_test,%s\n", modelReady ? "passed" : "failed");
  Serial.printf("# model_numeric_parameter_bytes,%u\n", greenhouse::PARAMETER_BYTES);
  Serial.printf("# power_mode,%s\n", USE_LIGHT_SLEEP ? "timer_light_sleep" : "scheduler_delay_diagnostic");
  Serial.println("time_ms,temperature_c,relative_humidity_pct,sensor_status,change_score,climate_status");
  delay(SAMPLE_INTERVAL_MS);  // First reading before entering light sleep.
}

void loop() {
  const unsigned long now = millis();
  const TempAndHumidity reading = sensor.getTempAndHumidity();
  const bool valuesValid = isfinite(reading.temperature) && isfinite(reading.humidity) &&
                           reading.humidity >= 0 && reading.humidity <= 100;
  if (sensor.getStatus() != DHTesp::ERROR_NONE || !valuesValid) {
    Serial.printf("%lu,,,sensor_error,,unavailable\n", now);
    Serial.printf("# sensor_detail,pin=%u,driver=%s,values=%s\n", DHT_PIN,
                  sensor.getStatusString(), valuesValid ? "valid" : "invalid");
  } else if (!modelReady) {
    Serial.printf("%lu,%.1f,%.1f,ok,,model_error\n", now,
                  reading.temperature, reading.humidity);
  } else {
    const float score = greenhouse::changeScore(reading.temperature, reading.humidity);
    const char* status = score >= greenhouse::SCORE_THRESHOLD ? "unusual" : "reference_like";
    Serial.printf("%lu,%.1f,%.1f,ok,%.6f,%s\n", now,
                  reading.temperature, reading.humidity, score, status);
  }
  sleepUntilNextSample(now);
}
