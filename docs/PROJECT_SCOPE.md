# Greenhouse Climate Monitor Scope Draft

## Objective

Detect unusual combinations of air temperature and relative humidity, motivated by established tomato plants in an unheated greenhouse during summer. The first experiment learns unchanged professional-greenhouse reference conditions versus explicitly synthetic changes. It does not define universal safe cultivation ranges.

## Proposed prototype

| Component | Proposal |
| --- | --- |
| Device | ESP32 |
| Environment | Wokwi simulation |
| Sensor | DHT22, data connected to GPIO21 |
| Sensing | At least 2000 ms between reading starts; report invalid readings separately |
| Power | Timer light sleep; restore the input pull-up and wait actively for 5000 microseconds after waking |
| Inputs | Air temperature and relative humidity |
| Model output | Reference-like or synthetic-change-like, with a score |
| Feedback | Serial output and a simple status indicator |
| Reference method | A documented threshold-based rule |
| Model | Small 2 → 16 → 8 → 1 neural network; float32 export |
| Model optimization | Symmetric per-layer INT8 weights with float32 biases/activations; conversion, validation comparison, C++ checks and Wokwi pipeline verified |

## Evaluation

1. Define the operating profile, data source, and label meaning.
2. Keep training and test scenarios separate.
3. Evaluate the rule and trained model on the same held-out cases.
4. Compare the original and optimized model using the same inputs.
5. Record predictive quality, inference time, and memory use with reproducible procedures.

## Reference data

The initial reference table uses temperature and relative humidity from the AGC
edition 2 Reference compartment, with separate chronological blocks from April and
May 2020. These measurements come from a professionally controlled greenhouse.
The model will first be evaluated on deviations from this external reference;
the intended unheated home application requires local validation. See
[the data plan](DATA_PLAN.md) for provenance, preparation and planned perturbations.

The desktop training pipeline and threshold baseline are defined in
[the model plan](MODEL_PLAN.md). The generated C++ forward pass passes host parity
checks. Its Wokwi startup self-test passes. The 24/65, 20/80 and 35/80 input cases
match their expected model scores and statuses with timer light sleep enabled.
The disconnected-data error path and recovery after restoring the connection and
restarting also pass. See [the recorded checks](../results/wokwi_checks.json).
Validation was used for calibration. The final test is now recorded in
[results/test.json](../results/test.json), using unchanged models and thresholds.

The quantized version has also passed the Wokwi climate-input, sensor-failure and
restart-recovery checks. The original float model remains selectable in the same
sketch. See [quantized checks](../results/wokwi_quantized_checks.json). Numeric
model constants decrease from 792 to 300 bytes; validation balanced accuracy is
87.0435% versus 87.1785%. This is a provisional quality comparison and a model-data
size count, rather than a full ESP32 memory or timing result. Final test balanced
accuracy is 80.56% versus 80.51%; simulated timing and image/heap observations are
recorded in [MEASUREMENTS.md](MEASUREMENTS.md).

## Open decisions

- Check the sampling interval and warning behaviour with local data before any home deployment.

## Intended deployment

The first deliverable is a working simulation. A later physical deployment requires checking sensor readings and model behavior at the intended location.
