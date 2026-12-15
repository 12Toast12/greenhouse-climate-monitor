# Greenhouse Climate Monitor

A simulation-based prototype for detecting unusual temperature and relative humidity conditions in an unheated tomato greenhouse during summer, using an ESP32.

## Planned scope

- Read temperature and relative humidity from a DHT22 sensor in Wokwi.
- Run a small trained model on the simulated ESP32.
- Display whether an input resembles the reference or a synthetic climate change.
- Compare the model with a simple threshold-based reference.
- Compare the original model and one optimized version using predictive quality, inference time, and memory measurements.

## Current status

Desktop model training, validation and the final held-out comparison are complete. The model firmware runs on the simulated ESP32 with timer light sleep between readings. Three input cases produce the expected scores and statuses; a disconnected data wire produces sensor_error, and valid readings resume after reconnecting and restarting. The tested configuration uses GPIO21, restores the input pull-up after waking and waits actively for 5000 microseconds before the next sensor transaction. Captured reading intervals are 2004–2007 ms. Quantization and simulated resource measurements are complete. The report and demonstration video remain to be prepared.

The research data source and chronological split are documented in [the data plan](docs/DATA_PLAN.md). [The model plan](docs/MODEL_PLAN.md) defines the synthetic cases and label meaning. These labels do not establish plant health or safe growing conditions.

## Reference data

We use temperature and relative humidity from the Reference compartment of the [Autonomous Greenhouse Challenge, edition 2, version 2](https://data.4tu.nl/articles/_/12764777/2), published under CC0. The prepared [reference table](data/reference_climate.csv) contains 16,992 rows from April and May 2020.

To reproduce the table, download the source archive from that page and run:

    python3 training/prepare_data.py --archive /path/to/AutonomousGreenhouseChallenge_edition2.7z

Python 3 and 7z are required for preparation. The script checks source hashes and preserves complete days in separate training, validation and test blocks. The data plan records the date boundaries, source units and limits of transferring this professional-greenhouse reference to an unheated family greenhouse.

## Train the desktop model

Run from the repository directory. The pinned environment was tested with CPython 3.14.8 on Linux x86_64; no GPU is needed.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r training/requirements.txt
.venv/bin/python training/train_model.py
.venv/bin/python training/export_firmware.py
```

The script uses the prepared CSV already in this repository. It creates:

- [models/model_float.json](models/model_float.json): the 2 → 16 → 8 → 1 network, input scaler and selected threshold used for firmware export.
- [results/validation.json](results/validation.json): validation metrics for the network and baseline, calibration trials, provenance hashes and package versions.
- [firmware/model.h](firmware/model.h): generated constants and C++ forward pass for Wokwi. Regenerate it after changing or retraining the model.

Labels are unchanged reference (0) and deliberately modified reference (1). The changes represent heat, lower humidity and higher humidity. The network has 193 learned parameters. Its sigmoid output is a synthetic-change score, not a calibrated probability of plant damage.

Training uses only the training block; threshold selection uses validation. The test block is not evaluated by this script; the separate final comparison below uses it for the fixed baseline and both models on identical cases. Validation results were used for selection. CPU training results can vary slightly across numerical-library platforms.

The exported float32 model is checked against scikit-learn predictions before files are written. Reported numeric parameter bytes exclude firmware, intermediate arrays and runtime memory. Simulated timing and instrumented image/heap observations are recorded in [MEASUREMENTS.md](docs/MEASUREMENTS.md); physical timing and energy were not measured.

For an additional Linux host check, with g++ installed, run:

```bash
.venv/bin/python training/check_firmware.py
```

This compiles the model header and compares its scores and decisions with Python on validation cases plus a sensor-range grid. It writes [results/firmware_host_check.json](results/firmware_host_check.json). This is a C++ host check, separate from an ESP32 build or runtime measurement.

## Generate the quantized model

Run the weight-only INT8 converter and its C++ host check:

```bash
.venv/bin/python training/quantize_model.py
.venv/bin/python training/check_quantized_firmware.py
```

These commands produce a separate quantized model/header and validation reports.
Biases and activations remain float32, and the decision threshold is retained.
The recorded run reduces numeric model constants from 792 to 300 bytes (62.12%).
Validation balanced accuracy is 87.0435% for float and 87.1785% for INT8 weights;
this small difference is provisional. The quantized C++ and Python implementations
agree on all decisions across 10,893 validation/grid inputs. See
[the quantization procedure](docs/QUANTIZATION.md) for score changes, exact storage
scope and results. The final test is reported below. The separate
[simulator measurements](docs/MEASUREMENTS.md) record the storage/latency trade-off.

## Final test

After model selection, evaluate the existing baseline and both exported models
on the reserved test days using seed 44:

```bash
.venv/bin/python training/evaluate_test.py
```

The recorded run on 2026-12-15 evaluated 2,880 reference pairs and their three
synthetic modifications: 11,520 cases. It wrote [results/test.json](results/test.json)
without fitting models or selecting new thresholds.

| Test metric | Threshold baseline | Float32 | INT8 weights |
| --- | ---: | ---: | ---: |
| Balanced accuracy | 72.75% | 80.56% | 80.51% |
| Reference false-alarm rate | 26.42% | 27.60% | 27.74% |
| Synthetic-change recall | 71.93% | 88.73% | 88.76% |

INT8 and float differ on 65 decisions out of 11,520. Quantization retains nearly
the same quality. The INT8 reference false-alarm rate rises from 13.12% on
validation to 27.74% on test, limiting practical usefulness. These are synthetic
change labels, not plant-health labels; adjacent records are correlated. No
retuning was performed after the test.

## Run the sensor prototype

The [Wokwi project](https://wokwi.com/projects/483187894007835649) was used for the manual checks below. To reproduce this repository version, use the firmware files and setup steps below.

To recreate it from the repository files:

1. Open a [new ESP32 Arduino project in Wokwi](https://wokwi.com/projects/new/esp32).
2. Replace sketch.ino with [firmware/sketch.ino](firmware/sketch.ino).
3. Replace diagram.json with [firmware/diagram.json](firmware/diagram.json).
4. Open the file menu in the file-tab row and add [firmware/model.h](firmware/model.h), [firmware/model_int8.h](firmware/model_int8.h) and [firmware/benchmark.h](firmware/benchmark.h). Use New file and paste the contents, or Upload file(s) if available. Wokwi rejects uploads with an existing filename; replace the contents of existing files in the editor instead.
5. In Library Manager, add DHT sensor library for ESPx. In the generated libraries.txt, use the contents of [firmware/libraries.txt](firmware/libraries.txt) to select version 1.19.
6. Start the simulation. The Serial Monitor uses 115200 baud. Check for model_format,int8_weights_float32_activations, model_self_test,passed, model_numeric_parameter_bytes,268, power_mode,timer_light_sleep and repeated CSV rows.
7. Click the DHT22 and change its temperature and humidity. Use the manual checks below.

All six firmware files belong together in the root of the Wokwi project. When updating an earlier version, replace sketch.ino and diagram.json together: both must select GPIO21. Both model headers, benchmark.h and the pinned library must also be present. The sketch defaults to USE_INT8_WEIGHTS 1; set it to 0 and restart to run the original float model. The same sensor, sleep and error-handling code is used for both selections. RUN_MODEL_BENCHMARK normally stays 0; set it to 1 to reproduce the startup measurements before normal sensing resumes.

The DHT22 is connected to 3V3, GND and GPIO21. Reading starts are separated by at least 2000 ms, matching the library's minimum sensor interval. The short active wait after waking adds a few milliseconds. Failed readings produce empty values with sensor_error and unavailable, with no inference. The status ok confirms a successful sensor reading. The model score and climate_status are separate fields.

The original 24 degrees Celsius and 65 percent humidity remain simulator test settings. This model flags that combination as unusual; the settings were never a certified healthy reference. Scores at or above 0.5 produce unusual; smaller scores produce reference_like. These names refer to the synthetic training task.

## Wokwi checks of INT8 weights

The selectable sketch and generated INT8-weight header were compiled and checked
on the simulated ESP32 on 2026-12-15 with timer light sleep enabled:

| DHT22 input | Observed score | climate_status |
| --- | ---: | --- |
| 24 degrees Celsius, 65 percent RH | 0.848768 | unusual |
| 20 degrees Celsius, 80 percent RH | 0.107085 | reference_like |
| 35 degrees Celsius, 80 percent RH | 1.000000 | unusual |
| 20 degrees Celsius, 98 percent RH | 0.999997 | unusual |

Startup self-tests passed. Disconnecting the data wire produced TIMEOUT errors,
empty measurements and scores, and unavailable status. Restoring the wire and
restarting restored valid output. Setting USE_INT8_WEIGHTS to 0 also compiled and
ran the original float version, reporting 772 parameter bytes and score 0.857210
at 24/65. The saved project defaults to INT8 weights and reports 268 parameter
bytes. These parameter counts exclude the scaler, threshold and weight scales;
the complete numeric-constant counts are 792 and 300 bytes as described above.

The five saved firmware files were compared with the local files after reopening
the project. See [the captured checks](results/wokwi_quantized_checks.json) for
settings and serial excerpts. These are pipeline checks, separate from the final
classifier test and device resource/timing measurements.

## Manual checks of the float model

Select USE_INT8_WEIGHTS 0 for these original-model results. Expected examples,
computed from the trained model:

| DHT22 input | Approximate score | Expected climate_status |
| --- | ---: | --- |
| 24 degrees Celsius, 65 percent RH | 0.857210 | unusual |
| 20 degrees Celsius, 80 percent RH | 0.097036 | reference_like |
| 35 degrees Celsius, 80 percent RH | 1.000000 | unusual |

For exact inputs, stop the simulation and edit the DHT22 part's temperature and
humidity strings in its attrs object in diagram.json, then restart. For example,
use {"temperature": "20", "humidity": "80"} for the first case, then change
temperature to "35" for the second. These attributes set the initial sensor values
([Wokwi DHT22 reference](https://docs.wokwi.com/parts/wokwi-dht22)). Leave the wiring
and model unchanged. If using the live sliders instead, retain their actual values
in the CSV and compare the model at those values rather than at rounded targets.

The earlier GPIO15 diagnostic runs with sleep disabled passed the three input
cases and the disconnected-wire/restart checks. On 2026-12-14 the GPIO21 version
with light sleep enabled passed these captured checks:

| Check | Captured result |
| --- | --- |
| 35 degrees Celsius / 80 percent RH | 24 valid rows, score 1.000000, unusual |
| 20 degrees Celsius / 80 percent RH | 11 valid rows, score 0.097036, reference_like |
| 24 degrees Celsius / 65 percent RH | 18 valid rows, score 0.857210, unusual |
| Data wire disconnected | 31 sensor_error rows with empty values and score, unavailable status and TIMEOUT details |
| Wire restored and simulation restarted | 16 valid 24/65 rows with score 0.857210 and unusual status |

After saving and reopening the project on 2026-12-15, another 49 consecutive
24/65 readings matched the expected result without sensor or sleep errors.

Every run passed the startup model self-test. No sleep_error lines occurred in
the captured excerpts. The settings and interval ranges are recorded in
[results/wokwi_checks.json](results/wokwi_checks.json). These are simulator checks
of the pipeline, not the held-out classifier evaluation. Reconnecting during the
same execution was not tested.

To reproduce the fault check, stop the simulation, disconnect the data wire and
restart. Check for sensor_error with an empty score. Stop again, restore the
dht:SDA to esp:21 connection and restart; valid readings should resume.

The sketch has a USE_LIGHT_SLEEP switch. It is true in the tested version.
Setting it to false provides a scheduler-delay control at the same minimum interval.
Failed reads also print a sensor_detail comment with the DHT driver status and
whether the values are valid. These comments are separate from the six CSV fields.

When USE_LIGHT_SLEEP is true, the firmware configures timer wakeup and calls
esp_light_sleep_start between readings. A failed sleep request or unexpected
wakeup prints sleep_error and uses scheduler delay to preserve the interval. The
initial GPIO15 version produced repeated errors after its first light sleep.
Changing only the pin or adding delay(10) did not make readings reliable. The
tested configuration uses GPIO21 and calls pinMode(DHT_PIN, INPUT_PULLUP) followed by
delayMicroseconds(5000) after waking. The initial two-second settling period uses
ordinary delay, so the first sensor reading occurs before any light sleep.
This establishes a working configuration in the tested simulator; the precise
cause of the earlier failure is not established. The DHT22 remains powered;
Wi-Fi and Bluetooth are not initialized. No battery-life or energy-saving
percentage is inferred from this code or simulation.

## Sensor checks

The sensor prototype was checked in Wokwi on 2026-12-11:

| Check | Observation |
| --- | --- |
| Initial input: 24 degrees Celsius, 65 percent RH | CSV rows contain 24.0,65.0,ok at 2000 ms intervals |
| Change input to 35 degrees Celsius, 80 percent RH | Subsequent rows contain 35.0,80.0,ok |
| Disconnect the DHT22 data wire and restart | Rows contain empty readings and sensor_error |
| Restore the data wire and restart | Valid readings resume |

## Project scope

See [the scope draft](docs/PROJECT_SCOPE.md) for the initial requirements and open decisions.

## Reference

[Developing the Artificial Intelligence of Things course project](https://courses.mooc.fi/org/uh-cs/courses/developing-the-artificial-intelligence-of-things-2026-2027/chapter-3/course-project)

[Wokwi DHT22 reference](https://docs.wokwi.com/parts/wokwi-dht22) · [DHTesp library API](https://github.com/beegee-tokyo/DHTesp/blob/master/DHTesp.h)

[scikit-learn MLPClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPClassifier.html)

[Espressif sleep modes and timer wakeup](https://docs.espressif.com/projects/esp-idf/en/v4.4.5/esp32/api-reference/system/sleep_modes.html) · [Wokwi ESP32 simulation features](https://docs.wokwi.com/guides/esp32)
