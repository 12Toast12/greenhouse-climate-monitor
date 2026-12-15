# Wokwi measurements

Set RUN_MODEL_BENCHMARK to 1 in sketch.ino. Run once with USE_INT8_WEIGHTS 0 and
once with 1, restarting each time and keeping every other file unchanged.
The saved normal mode uses INT8 weights with the benchmark disabled.

Both runs use the diagram's explicit 8-MHz instruction limit. The Arduino API
reports 240 MHz, but [Wokwi limits instruction execution separately from peripheral
timing](https://docs.wokwi.com/guides/esp32#cpu-frequency-limit). These results describe
the simulation. Compiler: GCC 14.2.0, SDK v5.5.5, size optimization enabled.

Each run has 40 warmup calls, then nine batches of 100 predictions. Inputs 20/80,
24/65, 35/80 and 20/98 occur equally often. Volatile inputs and a consumed checksum
keep the calculations observable. esp_timer_get_time brackets each batch; divide
elapsed microseconds by 100. The interval includes input selection, loop and
checksum addition, and excludes sensor reads, Serial output, delays and sleep.

| Observation | Float32 | INT8 weights |
| --- | ---: | ---: |
| Median time per call | 144.55 microseconds | 192.05 microseconds |
| Instrumented application image | 285,680 bytes | 285,264 bytes |
| Model numeric constants | 792 bytes | 300 bytes |
| Declared activation arrays | 104 bytes | 104 bytes |
| Free heap before measured batches | 329,616 bytes | 329,616 bytes |
| Free heap after measured batches | 329,340 bytes | 329,340 bytes |
| Minimum free heap since boot | 297,544 bytes | 297,544 bytes |

All nine batch means were identical within each run. INT8 weights take 32.86%
longer here and save 416 bytes in the instrumented image. The heap observations
are identical. Raw batches, settings and source hashes are in
[device_benchmark.json](../results/device_benchmark.json), with adjacent
[float](../results/device_benchmark_float.txt) and [INT8](../results/device_benchmark_int8.txt) serial logs.

ESP.getSketchSize includes framework and benchmark code. Model constants exclude
self-test fixtures, code and runtime data. The 104-byte activation count is based
on declared arrays, not total stack. Heap snapshots include the instrumented
application and logging; they do not isolate inference peak RAM or show a leak.
The benchmark adds a 32-byte input array and checksum. Physical timing and energy
were not measured. The normal sensor mode was restored and checked afterward.

References: [Espressif timing procedure](https://docs.espressif.com/projects/esp-idf/en/v4.4.5/esp32/api-guides/performance/speed.html#basic-performance-measurements)
and [Arduino memory API](https://github.com/espressif/arduino-esp32/blob/2.0.5/cores/esp32/Esp.h).
