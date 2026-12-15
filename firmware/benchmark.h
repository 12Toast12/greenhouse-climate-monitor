// Optional startup measurements; include after selecting climate_model.
#pragma once
#include <esp_timer.h>

namespace model_benchmark {

constexpr unsigned int ITERATIONS = 100;
constexpr unsigned int WARMUP = 40;
constexpr unsigned int BATCHES = 9;

// Volatile inputs and a consumed checksum prevent constant-folded predictions.
volatile float inputs[4][2] = {{20, 80}, {24, 65}, {35, 80}, {20, 98}};
volatile float checksumSink = 0;

__attribute__((noinline)) float inferenceBatch(unsigned int count) {
  float sum = 0;
  for (unsigned int i = 0; i < count; ++i) {
    const unsigned int index = i % 4;
    sum += climate_model::changeScore(inputs[index][0], inputs[index][1]);
  }
  return sum;
}

inline void run() {
  unsigned int constants = climate_model::PARAMETER_BYTES +
      sizeof(climate_model::INPUT_MEAN) + sizeof(climate_model::INPUT_SCALE) +
      sizeof(climate_model::SCORE_THRESHOLD);
#if USE_INT8_WEIGHTS
  constants += sizeof(climate_model::WEIGHT_SCALE1) +
      sizeof(climate_model::WEIGHT_SCALE2) + sizeof(climate_model::WEIGHT_SCALE3);
#endif
  Serial.println("# benchmark_environment,wokwi_simulated_esp32");
  Serial.println("# benchmark_timer,esp_timer_get_time_us");
  Serial.printf("# benchmark_configured_cpu_mhz,%u\n", getCpuFrequencyMhz());
  Serial.println("# benchmark_simulated_cpu_limit_mhz,8");
  Serial.printf("# benchmark_compiler,%s\n", __VERSION__);
  Serial.printf("# benchmark_sdk,%s\n", ESP.getSdkVersion());
#ifdef __OPTIMIZE_SIZE__
  Serial.println("# benchmark_optimize_size,1");
#else
  Serial.println("# benchmark_optimize_size,0");
#endif
  Serial.printf("# benchmark_model_constant_bytes,%u\n", constants);
  Serial.printf("# benchmark_declared_activation_bytes,%u\n", unsigned(sizeof(float) * (2 + 16 + 8)));
  Serial.printf("# benchmark_input_buffer_bytes,%u\n", unsigned(sizeof(inputs)));
  Serial.printf("# benchmark_application_image_bytes,%u\n", ESP.getSketchSize());
  Serial.printf("# benchmark_heap_total_bytes,%u\n", ESP.getHeapSize());
  Serial.printf("# benchmark_warmup_calls,%u\n", WARMUP);

  checksumSink = inferenceBatch(WARMUP);
  Serial.printf("# benchmark_free_heap_before_bytes,%u\n", ESP.getFreeHeap());
  Serial.println("# benchmark_columns,batch,calls,total_us,us_per_call,checksum");
  for (unsigned int batch = 0; batch < BATCHES; ++batch) {
    Serial.flush();
    delay(10);  // Outside the timed interval, to let other tasks run.
    const int64_t start = esp_timer_get_time();
    const float checksum = inferenceBatch(ITERATIONS);
    const int64_t elapsed = esp_timer_get_time() - start;
    checksumSink = checksum;
    Serial.printf("# benchmark_batch,%u,%u,%lld,%.3f,%.6f\n", batch, ITERATIONS,
                  static_cast<long long>(elapsed), double(elapsed) / ITERATIONS,
                  double(checksum));
  }
  Serial.printf("# benchmark_free_heap_after_bytes,%u\n", ESP.getFreeHeap());
  Serial.printf("# benchmark_min_free_heap_since_boot_bytes,%u\n", ESP.getMinFreeHeap());
  Serial.println("# benchmark_complete");
}

}  // namespace model_benchmark
